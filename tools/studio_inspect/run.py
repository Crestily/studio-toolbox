#!/usr/bin/env python3
"""studio_inspect: GLB + provenance.json -> viewer.html, clay sheet, inspection sheet, inspection.json, artifacts.json.
usage: python3 run.py <provenance.json> <outdir> [--name NAME]   (the GLB is build.mesh next to provenance.json)"""
import sys, os, json, shutil, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from glbio import read_glb, read_scene
from topo import analyze
from prov import load, validate, sha256, normalise, norm_refusal
from pack import build_data, write_viewer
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
