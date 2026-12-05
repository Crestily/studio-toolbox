#!/usr/bin/env python3
"""studio_inspect: GLB + provenance.json -> viewer.html, clay sheet, inspection sheet, inspection.json, artifacts.json.
usage: python3 run.py <provenance.json> <outdir> [--name NAME]   (the GLB is build.mesh next to provenance.json)"""
import sys, os, json, shutil, subprocess, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from glbio import read_glb, read_scene
from topo import analyze
from prov import load, validate, sha256, normalise, norm_refusal
from pack import build_data, write_viewer, world_matrices
import wall as wallmod
import sheets


def tool_commit():
    """the commit of the tool that drew the artifacts: the body's commit says which build, this says which instrument.
    An artifact that cannot name its instrument is a defect, so this never returns a quiet 'unknown'."""
    d = os.path.dirname(os.path.abspath(__file__))
    try:
        h = subprocess.check_output(['git', '-C', d, 'rev-parse', 'HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
        st = subprocess.run(['git', '-C', d, 'status', '--porcelain', '--', '.'], capture_output=True, text=True).stdout.strip()
        return h + ('-dirty' if st else '')
    except Exception:
        pass
    env = (os.environ.get('STUDIO_TOOL_COMMIT') or '').strip()
    if env:
        return env
    return 'UNVERSIONED-COPY'


def _norm_state(s):
    t = str(s or '').lower()
    if 'unres' in t: return 'unresolved'
    if 'assum' in t: return 'assumed'
    if 'rule' in t: return 'rule'
    if 'user' in t: return 'user'
    return t or 'unknown'


RANK = {'unresolved': 3, 'assumed': 2, 'rule': 1, 'user': 0, 'unknown': 0}


def spec_table(P, base):
    st = (P.get('build') or {}).get('spec_table')
    if not st: return {}
    for cand in (st, os.path.basename(st)):
        p = os.path.join(base, cand)
        if os.path.exists(p):
            try: return json.load(open(p))
            except Exception: return {}
    return {}


def joints_for(P, scene, T):
    """a joint is a node that has a <node>.joint_range cell: limits from the spec table, not from the animation"""
    pose = (P.get('measured') or {}).get('pose') or {}
    out = []
    for n in scene['nodes']:
        nm = n['name']; rng = T.get(nm + '.joint_range')
        if not rng: continue
        ax = T.get(nm + '.joint_axis') or {}
        v = rng.get('value') if isinstance(rng, dict) else rng
        if not (isinstance(v, list) and len(v) == 2): continue
        axis = str(((ax.get('value') if isinstance(ax, dict) else ax) or 'y'))[-1].lower()
        # the spec table names the axis in the asset's own frame, which is y-up: asset y is the
        # world vertical, asset z is world -y. Map it once here so nothing downstream guesses.
        ai, sg, wname = {'x': (0, 1.0, 'x'), 'y': (2, 1.0, 'z (vertical)'), 'z': (1, -1.0, '-y')}.get(axis, (1, 1.0, 'y'))
        out.append({'node': nm, 'axis': axis, 'axis_index': ai, 'axis_sign': sg, 'axis_world': wname,
                    'min': float(v[0]), 'max': float(v[1]),
                    'pose': float(pose.get(nm, 0.0)), 'range_cell': nm + '.joint_range',
                    'range_state': rng.get('state') if isinstance(rng, dict) else None,
                    'axis_cell': nm + '.joint_axis', 'axis_state': ax.get('state') if isinstance(ax, dict) else None})
    return out


def _axis_world(letter):
    """the spec table names the axis in the asset's own frame, which is y-up: asset y is the world
    vertical, asset z is world -y. Return the world axis as a unit triple."""
    return {'x': (1.0, 0.0, 0.0), 'y': (0.0, 0.0, 1.0), 'z': (0.0, -1.0, 0.0)}.get(str(letter)[-1].lower(), (0.0, 0.0, 1.0))


def tree_check(P, scene, T, regs=None):
    """Two files, one truth. The GLB's node tree is checked against declarations it did not write:
    the spec table's joints, and the manifest's own measured joint positions. A check that reads its
    expectation out of the file it is checking cannot see an error in that file - a wrong parent
    moves the expectation with the error - so these expectations come from outside the tree.
    Returns (errors, warnings); errors refuse the run."""
    err = []; warn = []
    regs = regs or {}
    nodes = scene['nodes']; byname = {n['name']: i for i, n in enumerate(nodes)}
    Wm = world_matrices(nodes)
    declared = {k.split('.')[0] for k in T if k.endswith('.joint_range')}
    innodes = set(byname)
    for d in sorted(declared - innodes):
        err.append('%s: the spec table declares this joint (its .joint_range cell) but the GLB has no node of that name' % d)
    for n in nodes:
        nm = n['name']
        if nm.startswith('j_') and nm not in declared and not any(k.startswith(nm + '.') for k in T):
            warn.append('%s: a node named like a joint that the spec table says nothing about' % nm)
    # 1. the node tree's own pivot against the manifest's measured joint position. A wrong parent
    #    moves a joint by decimetres; this is not a tolerance argument.
    jx = (P.get('measured') or {}).get('joint_xyz') or {}
    for nm, want in jx.items():
        if nm not in byname:
            err.append('%s: measured.joint_xyz names this joint but the GLB has no such node' % nm); continue
        W = Wm[byname[nm]]
        got = [float(W[0][3]), float(-W[2][3]), float(W[1][3])]
        d = sum((got[i] - float(want[i])) ** 2 for i in range(3)) ** 0.5
        if d > 1e-3:
            err.append('%s: the node tree puts this joint at (%.4f, %.4f, %.4f) but measured.joint_xyz says '
                       '(%.4f, %.4f, %.4f) - %.1f mm apart, which is what a wrong parent or a wrong pivot looks like'
                       % (nm, got[0], got[1], got[2], want[0], want[1], want[2], d * 1000))
    # 2. the axis the GLB actually rotates about, against the axis the table declares
    for a in (scene.get('anims') or []):
        nm = a.get('node'); quats = a.get('quats') or []
        if not nm or not quats or (nm + '.joint_axis') not in T: continue
        comp = [0.0, 0.0, 0.0]
        for q in quats:
            for k in range(3):
                if abs(q[k]) > abs(comp[k]): comp[k] = q[k]
        n = sum(c * c for c in comp) ** 0.5 or 1.0
        gl = [c / n for c in comp]
        world = [gl[0], -gl[2], gl[1]]                      # asset y-up -> world z-up
        want = _axis_world((T[nm + '.joint_axis'] or {}).get('value'))
        if abs(abs(world[0] * want[0] + world[1] * want[1] + world[2] * want[2]) - 1.0) > 1e-3:
            err.append('%s: the GLB sweeps about (%.2f, %.2f, %.2f) in world terms but %s.joint_axis declares %s, '
                       'which is (%.2f, %.2f, %.2f) - the sliders would turn the wrong way'
                       % (nm, world[0], world[1], world[2], nm, (T[nm + '.joint_axis'] or {}).get('value'), want[0], want[1], want[2]))
        # 3. the sweep against the declared range: a disagreement to print, not to refuse on
        rng = (T.get(nm + '.joint_range') or {}).get('value')
        if isinstance(rng, list) and len(rng) == 2:
            ang = []
            for q in quats:
                v = sum(q[k] * q[k] for k in range(3)) ** 0.5
                a2 = 2.0 * math.degrees(math.atan2(v, q[3]))
                if sum(q[k] * comp[k] for k in range(3)) < 0: a2 = -a2
                ang.append(a2)
            lo, hi = min(ang), max(ang)
            if lo < rng[0] - 0.5 or hi > rng[1] + 0.5:
                warn.append('%s: the GLB sweeps %.1f to %.1f deg but %s.joint_range is %.1f to %.1f - the animation '
                            'leaves the declared range, so the sweep is not the limit' % (nm, lo, hi, nm, rng[0], rng[1]))
    return err, warn


def cells_for(P, T):
    """per region: every spec-table cell it reads, grouped by the region prefix of the cell id, worst first"""
    for r in P['regions']:
        rid = r['id']
        cells = []
        for k, v in T.items():
            if not (k == rid or k.startswith(rid + '.')): continue
            if not isinstance(v, dict): continue
            cells.append({'id': k, 'state': _norm_state(v.get('state')), 'state_raw': v.get('state'),
                          'settle': v.get('settle'), 'who': v.get('who')})
        cells.sort(key=lambda c: (-RANK.get(c['state'], 0), c['id']))
        r['cells'] = cells
        r['worst'] = cells[0] if cells else None
    return P


def main(provp, outdir, name=None):
    P = load(provp); P, notes = normalise(P)
    glb = os.path.join(os.path.dirname(os.path.abspath(provp)), P['build']['mesh'])
    regs, names, tnodes, js = read_glb(glb)
    err, warn = validate(P, glb, names)
    for w in warn: print('WARN ', w)
    for n in notes: print('NOTE ', n)
    if err:
        for e in err: print('ERROR', e)
        print('contract violated: no artifacts written'); return 2
    name = name or os.path.splitext(os.path.basename(glb))[0]; outdir = os.path.abspath(outdir); os.makedirs(outdir, exist_ok=True)
    scene = read_scene(glb)
    T = spec_table(P, os.path.dirname(os.path.abspath(provp)))
    P = cells_for(P, T)
    J = joints_for(P, scene, T)
    terr, twarn = tree_check(P, scene, T, regs)
    if terr:
        for e in terr: print('ERROR', e)
        print('contract violated: no artifacts written')
        return 2
    for w in twarn: print('WARN ', w)
    A = analyze(regs, {r['id']: r['part'] for r in P['regions']})
    W = wallmod.measure(A)
    P['_notes'] = notes
    P['_tool_commit'] = tool_commit()
    P['_refusals'] = [norm_refusal(e) for e in (P['build'].get('gate_refusal') or [])]
    P['_transform_nodes'] = [t for t in tnodes if t]
    for f in (provp, glb): shutil.copy(f, os.path.join(outdir, 'provenance.json' if f == provp else os.path.basename(glb)))
    vp = os.path.join(outdir, name + '_viewer.html'); D = build_data(P, A, name, scene=scene, joints=J); sz = write_viewer(D, vp)
    e1 = sheets.clay_sheet(vp, P, A, name, os.path.join(outdir, name + '_clay_sheet.png'))
    e2 = sheets.inspection_sheet(vp, P, A, name, os.path.join(outdir, name + '_inspection_sheet.png'), W)
    rep = {k: A[k] for k in ('bbox', 'tris', 'verts', 'edges', 'boundary_edges', 'nonmanifold_edges', 'inconsistent_edges', 'boundary_loops', 'n_sharp', 'volume', 'area', 'comps', 'regions')}
    rep['build'] = P['build']; rep['notes'] = notes; rep['refusals'] = P['_refusals']
    rep['joints'] = J; rep['transform_nodes'] = P['_transform_nodes']; rep['wall'] = W; rep['tool_commit'] = P['_tool_commit']
    json.dump(rep, open(os.path.join(outdir, name + '_inspection.json'), 'w'), indent=1)
    art = {'build': P['build'], 'notes': notes, 'tool_commit': P['_tool_commit'], 'artifacts': {}}
    for f in sorted(os.listdir(outdir)):
        if f != name + '_artifacts.json': art['artifacts'][f] = {'sha256': sha256(os.path.join(outdir, f)), 'bytes': os.path.getsize(os.path.join(outdir, f))}
    json.dump(art, open(os.path.join(outdir, name + '_artifacts.json'), 'w'), indent=1)
    print('viewer %d bytes; page errors: %s' % (sz, e1 + e2)); return 0


if __name__ == '__main__':
    a = sys.argv[1:]; nm = a[a.index('--name') + 1] if '--name' in a else None
    sys.exit(main(a[0], a[1], nm))
