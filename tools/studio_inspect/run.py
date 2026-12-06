#!/usr/bin/env python3
"""studio_inspect: GLB + provenance.json -> viewer.html, clay sheet, inspection sheet, inspection.json, artifacts.json.
usage: python3 run.py <provenance.json> <outdir> [--name NAME] [--notes TEXT ...]
       (the GLB is build.mesh next to provenance.json; --notes is the calling lane's qualifier, printed verbatim under the
        caption of both sheets, repeatable, and absent from a sheet when it is not supplied)"""
import sys, os, json, shutil, subprocess, math, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from glbio import read_glb, read_scene, _joint_axis
from topo import analyze
from prov import load, validate, sha256, normalise, norm_refusal, refusal_list, required_errors
from pack import build_data, write_viewer, world_matrices, contacts_missing, ContactCheckError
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
    """(cells, note, error). The spec table is where joint ranges, axes and cell states live, so an empty answer is never
    silent: a file that exists but cannot be read as a JSON object is an ERROR (refuse), and a name that is not a file next to
    the manifest is read as an empty table WITH a note that is printed on every artifact, because a sheet with no joints
    because the table was not found reads exactly like a body that has none."""
    st = (P.get('build') or {}).get('spec_table')
    if not st: return {}, None, None
    for cand in (st, os.path.basename(st)):
        p = os.path.join(base, cand)
        if os.path.isfile(p):
            try: T = json.load(open(p))
            except Exception as e: return {}, None, 'build.spec_table %r is a file but cannot be read as JSON (%s: %s): refusing rather than reading it as an empty table' % (st, type(e).__name__, e)
            if not isinstance(T, dict): return {}, None, 'build.spec_table %r must hold a JSON object of cells, got %s: refusing rather than reading it as an empty table' % (st, type(T).__name__)
            return T, None, None
    return {}, ('SPEC TABLE: build.spec_table %r is not a file next to the manifest, so it was read as EMPTY: no joint range, joint axis or '
                'cell state was read, and no slider can exist on this body' % st), None


def _axis_letter(s):
    """the axis a declaration names: "y", or "y in the asset frame (world z, vertical)". The letter
    is the first standalone x, y or z; a sentence about the frame does not change the axis."""
    t = str(s or '').strip().lower()
    m = re.match(r'\s*([xyz])\b', t) or re.search(r'\b([xyz])\b', t)
    return m.group(1) if m else 'y'


def _rot_expr(s):
    """evaluate a declared node-rotation formula in theta, e.g. "90 - theta" or "theta".
    Only digits, theta, + - * / and spaces are allowed; anything else returns None."""
    s = str(s or '').strip().lower()
    if not s: return None
    if set(s) - set('0123456789.+-*/ ()theta'): return None
    try:
        f = lambda th: eval(s.replace('theta', '(%r)' % th), {'__builtins__': {}}, {})
        f(0.0); f(1.0); return f
    except Exception:
        return None


def _decl_for(P, scene):
    """the joint declarations, from the animation channels' extras if the file carries them, and
    from measured.joint_declarations otherwise. Never from the sweep."""
    out = {}
    for a in (scene.get('anims') or []):
        d = a.get('declared') or {}
        if d.get('joint'): out[d['joint']] = dict(d)
    for nm, d in ((P.get('measured') or {}).get('joint_declarations') or {}).items():
        out.setdefault(nm, dict(d))
    return out


def joints_for(P, scene, T):
    """A joint is a node that carries a declared range. The range, the axis, the sign and the
    node-rotation formula come from the declaration (channel extras, else the manifest's
    joint_declarations, else the spec table cells) - never from the sweep, which is an animation
    of the body and not a statement of its limits. A declared fixed offset (dof 0) is not a joint
    and never becomes a slider."""
    pose = (P.get('measured') or {}).get('pose') or {}
    decl = _decl_for(P, scene)
    out = []
    for n in scene['nodes']:
        nm = n['name']; rng = T.get(nm + '.joint_range'); ax = T.get(nm + '.joint_axis') or {}
        d = decl.get(nm) or {}
        v = d.get('range_deg') or (rng.get('value') if isinstance(rng, dict) else rng)
        if not (isinstance(v, list) and len(v) == 2): continue
        axis_raw = d.get('axis') if d.get('axis') is not None else (ax.get('value') if isinstance(ax, dict) else ax)
        # the joint KIND. A declaration says what the joint does, not only how far: a rotation about a pivot or a
        # slide along a line. "motion" is the cell's own word; a range in metres or millimetres says the same thing.
        motion = str(d.get('motion') or (rng.get('motion') if isinstance(rng, dict) else '')
                     or (ax.get('motion') if isinstance(ax, dict) else '') or '').strip().lower()
        unit = str(d.get('unit') or (rng.get('unit') if isinstance(rng, dict) else '')
                   or (ax.get('unit') if isinstance(ax, dict) else '') or '').strip().lower()
        kind = 'prismatic' if (motion == 'prismatic' or unit in ('m', 'mm')) else 'revolute'
        if kind == 'prismatic' and motion == 'rotation':
            raise ValueError('%s: the range cell says unit %r and motion rotation; a rotation cannot be measured in '
                             'metres, so the declaration contradicts itself' % (nm, unit))
        axv, letter = _joint_axis(nm, kind, axis_raw)
        ai = 'xyz'.index(letter) if letter else -1
        # the letter names the axis in the body's own frame, which is z-up here: the base and the
        # arm joints pitch about y, the vertical is z. No y-up remap: the tool reads the mesh into
        # the same z-up frame, so the letter is used as it is and then checked against the sweep.
        sg = 1.0
        # the sign. The node's own rotation is the declared formula of theta; the declaration also
        # says which way positive runs ("a rotation about -y in the asset frame"). A slider delta is
        # f(theta) - f(built theta), and the two flips cancel or they do not - so take the slope off
        # the formula and the handedness off the declaration instead of guessing either.
        sign = sg
        f = None if kind == 'prismatic' else _rot_expr(d.get('node_rotation_deg'))
        if f is not None:
            slope = 1.0 if (f(1.0) - f(0.0)) > 0 else -1.0
            neg = ('about -' in str(d.get('positive') or '').lower())
            sign = sg * (-slope if neg else slope)
        axis_text = letter if letter else '[%s]' % ', '.join('%.4f' % x for x in axv)
        out.append({'node': nm, 'axis': letter or axis_text, 'axis_index': ai, 'axis_sign': sign,
                    'axis_vec': [float(x) for x in axv], 'axis_world_letter': letter,
                    'kind': kind, 'unit': ('m' if kind == 'prismatic' else 'deg'),
                    'min': float(v[0]), 'max': float(v[1]),
                    'pose': float(pose.get(nm, 0.0)), 'range_cell': nm + '.joint_range',
                    'range_state': rng.get('state') if isinstance(rng, dict) else None,
                    'range_source': ('animation channel extras' if d.get('range_deg') else
                                     ('manifest joint_declarations' if d else 'spec table cell')),
                    'declared_range': d.get('range_deg'),
                    'node_rotation_deg': d.get('node_rotation_deg'),
                    'positive': d.get('positive'),
                    'axis_cell': nm + '.joint_axis', 'axis_state': ax.get('state') if isinstance(ax, dict) else None})
    return out


def _rmat(ax, deg):
    t = math.radians(deg); c, s = math.cos(t), math.sin(t)
    if ax == 0: return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)
    if ax == 1: return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def _chain_of(scene):
    nodes = scene['nodes']; out = {}
    for i, n in enumerate(nodes):
        c = [n['name']]; p = n['parent']
        while p is not None and p >= 0:
            c.append(nodes[p]['name']); p = nodes[p]['parent']
        out[n['name']] = list(reversed(c))
    return out


def verify_motion(P, scene, joints, pivots):
    """The sliders against the body's own measured motion. The manifest carries tip_from_file for
    a set of poses; drive the viewer's own pose math to those poses and compare. A slider that
    moves the body the wrong way still draws a plausible picture, so this is the check that says
    whether the picture is the body's motion or only a motion."""
    meas = P.get('measured') or {}; motion = meas.get('motion_glb') or []
    pose = meas.get('pose') or {}
    notes = []; err = []
    J = {j['node']: j for j in joints}
    if not motion or not J: return err, notes
    key = {'j_base': 'base', 'j_elbow': 'elbow', 'j_head': 'head'}
    built = None
    for m in motion:
        if all(abs(float(m.get(key[j]) or 0.0) - float(pose.get(j, 0.0))) < 1e-6 for j in J):
            built = m; break
    if built is None: return err, ['motion_glb: no pose in the manifest equals measured.pose, so the sliders were not '
                                   'checked against the body\'s own motion']
    tip = np.array(built['tip_from_file'], float)
    chains = _chain_of(scene)
    host = None
    for nm, c in chains.items():
        if 'j_head' in c or 'head' in c:
            host = nm if nm == 'head' else host
    host = host or 'head'
    worst = (0.0, None)
    for m in motion:
        M = np.eye(4)
        for nm in chains[host]:
            j = J.get(nm)
            if not j: continue
            dv = j['axis_sign'] * (float(m.get(key[nm]) or 0.0) - float(j['pose']))
            if abs(dv) < 1e-12: continue
            p = np.array(pivots.get(nm, [0, 0, 0]), float)
            A = np.eye(4)
            if j.get('kind') == 'prismatic':
                A[:3, 3] = np.asarray(j.get('axis_vec') or [0.0, 0.0, 1.0], float) * dv
            elif j.get('axis_world_letter'):
                A[:3, :3] = _rmat(j['axis_index'], dv)
            else:
                A[:3, :3] = _rmat_v(j.get('axis_vec'), dv)
            Tp = np.eye(4); Tp[:3, 3] = p
            Tm = np.eye(4); Tm[:3, 3] = -p
            M = M @ (Tp @ A @ Tm)
        got = M[:3, :3] @ tip + M[:3, 3]
        e = float(np.linalg.norm(got - np.array(m['tip_from_file'], float)))
        if e > worst[0]: worst = (e, m.get('pose'))
    if worst[0] > 1e-3:
        err.append('the sliders do not reproduce the body\'s own motion: at "%s" the shade tip lands %.2f mm from '
                   'measured.motion_glb tip_from_file, worst of %d poses. The declared axis or sign is wrong for this '
                   'body, and a viewer that moves a joint the wrong way still draws a plausible picture'
                   % (worst[1], worst[0] * 1000, len(motion)))
    else:
        notes.append('slider motion checked against measured.motion_glb: %d poses, worst shade-tip error %.3f mm'
                     % (len(motion), worst[0] * 1000))
    return err, notes


def _rmat_v(vec, deg):
    """rotation by deg about an arbitrary unit axis (Rodrigues), the form a joint whose axis is not a world axis
    needs: a caster roll is a horizontal tangent and no letter can name it."""
    v = np.asarray(vec, float).reshape(3); v = v / (np.linalg.norm(v) or 1.0)
    t = np.deg2rad(deg); c, sn = np.cos(t), np.sin(t)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) * c + sn * K + (1 - c) * np.outer(v, v)


def _axis_world(letter):
    """the spec table names the axis in the asset's own frame, which is y-up: asset y is the world
    vertical, asset z is world -y. Return the world axis as a unit triple."""
    return {'x': (1.0, 0.0, 0.0), 'y': (0.0, 0.0, 1.0), 'z': (0.0, -1.0, 0.0)}.get(str(letter)[-1].lower(), (0.0, 0.0, 1.0))


def tree_check(P, scene, T, regs=None):
    """Two files, one truth. The GLB's node tree is checked against declarations it did not write:
    the animation channels' own extras, the spec table's cells, and the manifest's measured joint
    positions. A check that reads its expectation out of the file it is checking cannot see an
    error in that file - a wrong parent moves the expectation along with the error.
    Returns (errors, warnings); errors refuse the run."""
    err = []; warn = []
    regs = regs or {}
    nodes = scene['nodes']; byname = {n['name']: i for i, n in enumerate(nodes)}
    Wm = world_matrices(nodes)
    meas = P.get('measured') or {}
    decl = {}
    for a in (scene.get('anims') or []):
        d = a.get('declared') or {}
        if d.get('joint'): decl[d['joint']] = d
    declared = {k.split('.')[0] for k in T if k.endswith('.joint_range')} | set(decl)
    innodes = set(byname)
    for d in sorted(declared - innodes):
        err.append('%s: declared as a joint (animation channel extras or spec table .joint_range) but the GLB has no '
                   'node of that name' % d)
    for i, n in enumerate(nodes):
        nm = n['name']
        kids = any(m['parent'] == i for m in nodes)
        if nm.startswith('j_') and nm not in declared and kids and n.get('mesh') is None \
           and not any(k.startswith(nm + '.') for k in T):
            warn.append('%s: a node that holds children and no geometry, named like a joint, that nothing declares' % nm)

    # 0. a declared fixed offset is a rigid spacer, not a joint: it must not carry a range, must not
    #    become a slider, and its name must not shadow a node.
    for o in (meas.get('fixed_offsets') or []):
        onm = o.get('name')
        if o.get('dof') not in (0, None):
            warn.append('fixed offset "%s" declares dof %s - only dof 0 is a rigid spacer; anything with a degree of '
                        'freedom belongs in the joint declarations' % (onm, o.get('dof')))
        if any(k.endswith('.joint_range') and k.split('.')[0] == onm for k in T):
            err.append('fixed offset "%s" (%.3f m, dof %s) also carries a .joint_range cell: a rigid offset is not a '
                       'joint and must not get a slider' % (onm, float(o.get('value_m') or 0), o.get('dof')))
        if onm in innodes:
            warn.append('fixed offset "%s" has the same name as a GLB node, so a reader cannot tell the spacer from '
                        'the part' % onm)

    # 1. the node tree's pivot against the manifest's measured joint position. A wrong parent moves
    #    ONE joint and everything under it; a declared fixed offset moves every joint by the same
    #    vector. Compare the displacement pattern instead of putting a tolerance on each joint.
    jx = meas.get('joint_xyz') or {}
    disp = {}
    for nm, want in jx.items():
        if nm not in byname:
            err.append('%s: measured.joint_xyz names this joint but the GLB has no such node' % nm); continue
        W = Wm[byname[nm]]
        got = [float(W[0][3]), float(-W[2][3]), float(W[1][3])]
        disp[nm] = [got[k] - float(want[k]) for k in range(3)]
    if disp:
        vecs = list(disp.values())
        mx = max(sum(c * c for c in v) ** 0.5 for v in vecs)
        same = all(sum((v[k] - vecs[0][k]) ** 2 for k in range(3)) ** 0.5 < 1e-4 for v in vecs)
        if same and mx > 1e-3:
            match = None
            for o in (meas.get('fixed_offsets') or []):
                if o.get('value_m') is not None and abs(mx - abs(float(o['value_m']))) < 1e-4:
                    match = o; break
            if match:
                warn.append('every joint sits %.1f mm from measured.joint_xyz, the same vector on all of them: that is '
                            'the declared fixed offset "%s" (%.3f m, dof %s - %s). joint_xyz records the position '
                            'before the offset, the node tree carries it. Not a hierarchy fault.'
                            % (mx * 1000, match.get('name'), float(match['value_m']), match.get('dof'), match.get('reason')))
            else:
                err.append('every joint sits %.1f mm from measured.joint_xyz by the same vector, but no fixed offset of '
                           'that size is declared - either the file applies an offset it does not declare, or the tree '
                           'is wrong' % (mx * 1000))
            disp = {}
        for nm, v in disp.items():
            d = sum(c * c for c in v) ** 0.5
            if d > 1e-3:
                W = Wm[byname[nm]]; want = jx[nm]
                got = [float(W[0][3]), float(-W[2][3]), float(W[1][3])]
                err.append('%s: the node tree puts this joint at (%.4f, %.4f, %.4f) but measured.joint_xyz says '
                           '(%.4f, %.4f, %.4f) - %.1f mm apart, and the other joints do not share that displacement, '
                           'which is what a wrong parent or a wrong pivot looks like'
                           % (nm, got[0], got[1], got[2], want[0], want[1], want[2], d * 1000))

    # 2. the axis the GLB actually sweeps about, against the axis the declaration names
    dmap0 = _decl_for(P, scene)
    for a in (scene.get('anims') or []):
        nm = a.get('node'); quats = a.get('quats') or []
        if not nm or not quats: continue
        d = dmap0.get(nm) or a.get('declared') or {}
        ax_val = (d.get('axis') or (T.get(nm + '.joint_axis') or {}).get('value') or '')
        if not ax_val: continue
        comp = [0.0, 0.0, 0.0]
        for q in quats:
            for k in range(3):
                if abs(q[k]) > abs(comp[k]): comp[k] = q[k]
        nrm = sum(c * c for c in comp) ** 0.5 or 1.0
        gl = [c / nrm for c in comp]
        # the node's local frames sit in the body's own z-up frame (the y-up conversion is a single
        # root node), so the sweep's axis is read as it stands. Reading it as a y-up asset and
        # remapping it is what turned a pitch into a yaw on the first pass.
        world = gl
        rng_c = T.get(nm + '.joint_range')
        motion_a = str(d.get('motion') or (rng_c.get('motion') if isinstance(rng_c, dict) else '') or '').lower()
        try:
            want, _l = _joint_axis(nm, ('prismatic' if motion_a == 'prismatic' else 'revolute'), ax_val)
        except ValueError as e:
            err.append(str(e)); continue
        if motion_a == 'prismatic':
            err.append('%s is declared PRISMATIC (it slides) but the GLB animates a rotation about it: a rotation '
                       'sample on a slide means the declaration and the body disagree about what the joint does' % nm)
            continue
        if abs(abs(world[0] * want[0] + world[1] * want[1] + world[2] * want[2]) - 1.0) > 1e-3:
            err.append('%s: the GLB sweeps about (%.2f, %.2f, %.2f) in world terms but the declaration names "%s", '
                       'which is (%.2f, %.2f, %.2f) - the sliders would turn the wrong way'
                       % (nm, world[0], world[1], world[2], ax_val, want[0], want[1], want[2]))

    # 3. the declared range against the spec table's cell, and the sweep against both - the sweep is
    #    an animation, so leaving the range is a fact to print, not a limit to adopt.
    dmap = _decl_for(P, scene)
    for a in (scene.get('anims') or []):
        nm = a.get('node') or (a.get('declared') or {}).get('joint')
        if not nm: continue
        d = dmap.get(nm) or a.get('declared') or {}
        dr = d.get('range_deg'); rng = (T.get(nm + '.joint_range') or {}).get('value')
        if isinstance(dr, list) and isinstance(rng, list) and (abs(dr[0] - rng[0]) > 0.5 or abs(dr[1] - rng[1]) > 0.5):
            warn.append('%s: the animation channel declares %.1f to %.1f deg but %s.joint_range says %.1f to %.1f - the '
                        'two files disagree about the range, so the sliders use the channel and the panel says so'
                        % (nm, dr[0], dr[1], nm, rng[0], rng[1]))
        rng_use = dr if isinstance(dr, list) else rng
        if not isinstance(rng_use, list) or len(rng_use) != 2: continue
        f = _rot_expr(d.get('node_rotation_deg'))
        # the declaration says which way positive runs ("a rotation about -y"): the quaternion reads
        # the other way, so compare the physical rotation -f(theta) against the sweep's -angle.
        lo_n, hi_n = (min(-f(rng_use[0]), -f(rng_use[1])), max(-f(rng_use[0]), -f(rng_use[1]))) if f else (rng_use[0], rng_use[1])
        ang = []
        for q in (a.get('quats') or []):
            v = sum(q[k] * q[k] for k in range(3)) ** 0.5
            a2 = 2.0 * math.degrees(math.atan2(v, q[3]))
            if sum(q[k] * (a.get('quats')[0][k]) for k in range(3)) < 0: a2 = -a2
            ang.append(a2)
        ang = [-x for x in ang]
        if ang and (min(ang) < lo_n - 0.5 or max(ang) > hi_n + 0.5):
            warn.append('%s: the sampled sweep runs %.1f to %.1f deg of node rotation against %.1f to %.1f for the '
                        'declared range (%s); the sweep is an animation of the body, not its limit, so the sliders '
                        'use the declaration' % (nm, min(ang), max(ang), lo_n, hi_n, d.get('node_rotation_deg') or 'direct'))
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


def load_corrections(path):
    """A measured field can be wrong in the manifest that carries it. A corrections file names the
    field, the value that replaces it, the pose it was taken at, and who measured it - so a sheet can
    print both numbers and their sources instead of quietly preferring one. Absent file, no change."""
    if not path or not os.path.exists(path): return None
    try:
        c = json.load(open(path))
    except Exception as e:
        print('WARN  corrections file %s could not be read (%s); the manifest stands as shipped' % (path, e)); return None
    return c


def apply_corrections(P, corr):
    """returns the list of applied corrections for the sheet; mutates P['measured'] in place"""
    if not corr: return []
    src = corr.get('source') or 'an unstated source'
    out = []
    for dotted, spec in (corr.get('measured') or {}).items():
        parts = dotted.split('.'); node = P.get('measured') or {}
        for k in parts[:-1]:
            node = node.get(k) or {}
        old = node.get(parts[-1]) if isinstance(node, dict) else None
        val = spec.get('value') if isinstance(spec, dict) else spec
        if isinstance(node, dict): node[parts[-1]] = val
        out.append({'field': dotted, 'manifest': old, 'value': val,
                    'pose': (spec or {}).get('pose') if isinstance(spec, dict) else None,
                    'label': (spec or {}).get('label') if isinstance(spec, dict) else None,
                    'note': (spec or {}).get('note') if isinstance(spec, dict) else None,
                    'source': src})
    if corr.get('sampled_angle_caveat'):
        old = (P.get('measured') or {}).get('sampled_angle_caveat')
        (P.get('measured') or {})['sampled_angle_caveat'] = corr['sampled_angle_caveat']
        out.append({'field': 'sampled_angle_caveat', 'manifest': old, 'value': corr['sampled_angle_caveat'],
                    'pose': None, 'label': 'interference caveat', 'note': None, 'source': src})
    P['_corrections'] = out
    return out



def cell_checks(P, A, T):
    """DECLARED AGAINST MEASURED, per cell, and the cells it cannot answer are named rather than skipped.

    A spec table read only for joint ranges leaves its geometry cells as decoration: a hole declared 0.55 m in a body with a
    0.50 m bore printed nothing anywhere, because nothing ever compared the two. Every cell that states a length is looked at
    here, and each one gets a row - compared where an instrument in this file can measure that quantity on that region, and
    NOT COMPARED with the reason where none can. A silent skip is the same fault as a silent pass: the reader cannot tell the
    difference between a cell that agreed and a cell nobody looked at.

    Instruments, both of them proxies and both named: the region's largest bbox extent (an outside measurement) and, for a
    bore, the region's wall area divided by its height (a cylinder's side area is exactly 2 pi r h, so r falls out without a
    circle fit). A cell in millimetres is NOT compared against a bbox extent - the unit mismatch would manufacture a
    disagreement, and a false alarm on a proxy instrument is worse than an honest 'not compared'."""
    rows = []
    regions = list((A.get('regions') or {}).keys())
    for cid, c in sorted(T.items()):
        if not isinstance(c, dict): continue
        owner = None
        for rid in regions:
            if cid == rid or cid.startswith(rid + '.'):
                if owner is None or len(rid) > len(owner): owner = rid
        v = c.get('value'); unit = str(c.get('unit') or '').strip().lower()
        what = c.get('what') or cid
        def row(measured, instrument, kind):
            d = float(measured[0]); m = float(measured[1])
            pct = abs(m - d) / abs(d) * 100.0 if d else None
            rows.append({'cell': cid, 'region': owner, 'what': kind, 'declared': d, 'measured': round(m, 6),
                         'instrument': instrument, 'delta_pct': None if pct is None else round(pct, 4),
                         'verdict': 'agree' if (pct is not None and pct <= 1.0) else 'DISAGREES'})
        def skip(reason):
            rows.append({'cell': cid, 'region': owner, 'what': what, 'declared': v if isinstance(v, (int, float)) else None,
                         'measured': None, 'instrument': reason, 'delta_pct': None, 'verdict': 'not compared'})
        if owner is None:
            skip('no region in this body owns this cell'); continue
        reg = (A.get('regions') or {}).get(owner) or {}
        bb = reg.get('bbox')
        if not bb:
            skip('the region carries no bounding box'); continue
        lo, hi = bb; ext = [hi[i] - lo[i] for i in range(3)]
        if isinstance(v, dict) and ('diameter_m' in v or 'height_m' in v):
            h = ext[2]
            if isinstance(v.get('height_m'), (int, float)):
                row((v['height_m'], h), 'z extent of the region bounding box', 'height')
            if isinstance(v.get('diameter_m'), (int, float)):
                area = reg.get('area')
                if area and h:
                    row((v['diameter_m'], area / (math.pi * h)), 'wall area / (pi x height): the bore surface unwrapped', 'diameter')
                row((v['diameter_m'], 0.5 * (ext[0] + ext[1])), 'mean of the x and y extents of the region bounding box', 'diameter')
            continue
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if unit in ('m', ''):
                row((v, max(ext)), 'largest extent of the region bounding box', c.get('what') or 'size')
            elif unit == 'mm':
                skip('states a length in millimetres; no instrument here converts a bbox extent into this quantity, and a '
                     'unit mismatch would manufacture a disagreement')
            else:
                skip('states a number in %r; no instrument here measures that quantity on a region' % (unit or 'no unit'))
            continue
        skip('states %r; no instrument here measures that quantity on a region' % (v,))
    return rows


def cell_check_warnings(rows):
    """The WARN lines a run prints for cells that disagree, as data so a pin can read them. A warning that only exists as a
    print is untestable, and an untestable warning is the same as no warning the first time it stops printing."""
    out = []
    for r in rows:
        if r['verdict'] != 'DISAGREES':
            continue
        out.append('WARN  cell %s declares %s %.4f m and the mesh measures %.4f m (%.2f per cent off, by %s)'
                   % (r['cell'], r['what'], r['declared'], r['measured'], r['delta_pct'] or 0.0, r['instrument']))
    return out


def joint_reconciliation(P, scene, J):
    """What the declaration says each joint does, what the file's animation actually sweeps, and
    whether the two are the same motion. Three facts, measured separately: the declared range in
    theta, the sweep as the node's own rotation angle, and the verdict from mapping one onto the
    other. A title that asserts agreement or disagreement before the numbers are in is how a sheet
    ends up teaching the opposite of what it measured."""
    decl = _decl_for(P, scene)
    rows = []
    for j in J:
        nm = j['node']; d = decl.get(nm) or {}
        a = next((x for x in (scene.get('anims') or []) if x.get('node') == nm), None)
        quats = (a or {}).get('quats') or []
        ang = []
        for q in quats:
            v = sum(q[k] * q[k] for k in range(3)) ** 0.5
            if v < 1e-12: ang.append(0.0); continue
            a2 = 2.0 * math.degrees(math.atan2(v, q[3]))
            if sum(q[k] * quats[0][k] for k in range(3)) < 0: a2 = -a2
            ang.append(a2)
        lo, hi = float(j['min']), float(j['max'])
        # the declared range is in theta; the sweep is in the node's own rotation. A formula that is
        # declared and then not applied here is the defect this panel exists to catch: map first.
        f = _rot_expr(d.get('node_rotation_deg'))
        mapped = sorted([f(lo), f(hi)]) if f else [lo, hi]
        row = {'joint': nm, 'declared': [lo, hi], 'declared_src': j.get('range_source'),
               # the KIND travels with the row so the sheet can print the unit the joint is actually measured in:
               # a slide's range is a distance and a degree sign on it is a wrong number, not a formatting choice.
               'kind': j.get('kind') or 'revolute', 'unit': j.get('unit') or 'deg',
               'mapped': [round(mapped[0], 2), round(mapped[1], 2)],
               'formula': d.get('node_rotation_deg'), 'positive': d.get('positive'),
               'sweep': [round(min(ang), 2), round(max(ang), 2)] if ang else None,
               'samples': len(ang), 'verdict': 'no animation channel for this joint', 'sign': None}
        if ang:
            A = sorted(ang); span_s = A[-1] - A[0]; span_m = mapped[1] - mapped[0]
            form = (d.get('node_rotation_deg') or '').strip()
            if abs(A[0] - mapped[0]) < 0.5 and abs(A[-1] - mapped[1]) < 0.5:
                row['verdict'] = ('same motion. theta %.1f to %.1f is node rotation %.1f to %.1f under the declared '
                                  'formula "%s", and the sweep is exactly that range - the same two stops in two '
                                  'parameters' % (lo, hi, mapped[0], mapped[1], form or 'theta'))
            elif abs(A[0] + mapped[1]) < 0.5 and abs(A[-1] + mapped[0]) < 0.5:
                row['verdict'] = ('the same %.1f deg read the other way: the sweep is the declared range mirrored, which '
                                  'is the handedness the declaration names ("%s"), not a different limit'
                                  % (span_s, (d.get('positive') or 'a rotation about the negative axis')))
            elif abs(span_s - span_m) < 0.5:
                row['verdict'] = ('same length, %.1f deg, but a different span: the sweep sits %.1f to %.1f against '
                                  '%.1f to %.1f expected from the declaration, so the animation\'s end stops are not the '
                                  'declared limits' % (span_s, A[0], A[-1], mapped[0], mapped[1]))
            else:
                row['verdict'] = ('different length: the sweep is %.1f deg against %.1f expected from the declaration - '
                                  'not the same motion' % (span_s, span_m))
        rows.append(row)
    return rows


def joint_classification(scene, J):
    """Which nodes are joints and why: a joint is declared (a range in the declaration, or a
    .joint_range cell), and a part is a node that carries geometry. A name beginning j_ is not
    evidence either way, so the sheet prints the rule and what it decided for each node."""
    declared = {j['node'] for j in J}
    out = []
    for i, n in enumerate(scene['nodes']):
        nm = n['name']; kids = any(m['parent'] == i for m in scene['nodes'])
        has_mesh = n.get('mesh') is not None
        if nm in declared: why = 'declared: it carries a joint range'
        elif has_mesh and kids: why = 'part with children: it carries geometry, so the children hang off a part'
        elif has_mesh: why = 'part: it carries geometry and no children'
        elif kids: why = 'transform node: no geometry, holds children (a frame, not a joint)'
        else: why = 'leaf without geometry'
        out.append({'node': nm, 'kind': ('joint' if nm in declared else ('part' if has_mesh else 'transform')),
                    'mesh': has_mesh, 'children': kids, 'why': why})
    return out


def main(provp, outdir, name=None, lane_notes=None):
    # THE LANE'S NOTES ARE CHECKED FIRST, before the manifest is read for geometry and before the renderer is looked
    # for: a note too wide to print verbatim is the CALLER's error, not this box's limitation, so it refuses the same
    # way on a box with no renderer rather than being reported as a pin that could not run here.
    lane = list(lane_notes or [])
    try:
        sheets.lane_note_lines(lane, sheets.SHEET_W)
    except sheets.LaneNoteTooWide as e:
        print('ERROR', e); print('notes too wide: no artifacts written'); return 2
    for t in lane: print('LANE NOTE  %s' % t)
    P = load(provp)
    pre = required_errors(P)
    if pre:
        for e in pre: print('ERROR', e)
        print('contract violated: no artifacts written'); return 2
    P, notes = normalise(P)
    glb = os.path.join(os.path.dirname(os.path.abspath(provp)), P['build']['mesh'])
    regs, names, tnodes, js = read_glb(glb)
    err, warn = validate(P, glb, names)
    for w in warn: print('WARN ', w)
    for n in notes: print('NOTE ', n)
    if err:
        for e in err: print('ERROR', e)
        print('contract violated: no artifacts written'); return 2
    name = name or os.path.splitext(os.path.basename(glb))[0]; outdir = os.path.abspath(outdir); os.makedirs(outdir, exist_ok=True)
    miss = sheets.renderer_missing()
    if miss:
        print('ERROR', miss); print('cannot render: no artifacts written'); return 3
    cm = contacts_missing()
    if cm:
        print('ERROR', cm); print('cannot check joint contacts: no artifacts written'); return 3
    scene = read_scene(glb)
    T, spec_note, spec_err = spec_table(P, os.path.dirname(os.path.abspath(provp)))
    if spec_err:
        print('ERROR', spec_err); print('contract violated: no artifacts written'); return 2
    if spec_note: notes.append(spec_note); print('NOTE ', spec_note)
    cpath = os.path.join(os.path.dirname(os.path.abspath(provp)), 'corrections.json')
    for w in apply_corrections(P, load_corrections(cpath)):
        print('NOTE  correction: %s = %s (manifest had %s) - %s' % (w['field'], w['value'], w['manifest'], w['source']))
    P = cells_for(P, T)
    J = joints_for(P, scene, T)
    terr, twarn = tree_check(P, scene, T, regs)
    Wm0 = world_matrices(scene["nodes"])
    pivots = {n['name']: [float(Wm0[i][0][3]), float(-Wm0[i][2][3]), float(Wm0[i][1][3])]
              for i, n in enumerate(scene['nodes'])}
    merr, mnotes = verify_motion(P, scene, J, pivots)
    terr = terr + merr; twarn = twarn + mnotes
    if terr:
        for e in terr: print('ERROR', e)
        print('contract violated: no artifacts written')
        return 2
    for w in twarn: print('WARN ', w)
    P['_warnings'] = twarn
    P['_jointrows'] = joint_reconciliation(P, scene, J)
    P['_jointclass'] = joint_classification(scene, J)
    A = analyze(regs, {r['id']: r['part'] for r in P['regions']})
    P['_cellcheck'] = cell_checks(P, A, T)
    for _l in cell_check_warnings(P['_cellcheck']):
        print(_l)
    W = wallmod.measure(A)
    P['_notes'] = notes
    P['_lane_notes'] = lane
    P['_tool_commit'] = tool_commit()
    P['_refusals'] = [norm_refusal(e) for e in refusal_list(P['build'].get('gate_refusal'))]
    P['_transform_nodes'] = [t for t in tnodes if t]
    try:
        D = build_data(P, A, name, scene=scene, joints=J)
    except ContactCheckError as e:
        print('ERROR', e); print('cannot check joint contacts: no artifacts written'); return 3
    for f in (provp, glb):
        dst = os.path.join(outdir, 'provenance.json' if f == provp else os.path.basename(glb))
        # A SELF-CONTAINED FOLDER IS RE-CUT IN PLACE. When the output directory IS the manifest's directory, this copy is a
        # copy onto itself and shutil raises SameFileError - so a folder that ships its own manifest and mesh could not be
        # rendered again where it sits. The same file is not an error; it is the layout the folder was shipped in.
        try:
            same = os.path.exists(dst) and os.path.samefile(f, dst)
        except OSError:
            same = False
        if not same:
            shutil.copy(f, dst)
    vp = os.path.join(outdir, name + '_viewer.html')
    D['warnings'] = twarn; sz = write_viewer(D, vp)
    e1 = sheets.clay_sheet(vp, P, A, name, os.path.join(outdir, name + '_clay_sheet.png'))
    e2 = sheets.inspection_sheet(vp, P, A, name, os.path.join(outdir, name + '_inspection_sheet.png'), W)
    rep = {k: A[k] for k in ('bbox', 'tris', 'verts', 'edges', 'boundary_edges', 'nonmanifold_edges', 'inconsistent_edges', 'boundary_loops', 'n_sharp', 'volume', 'area', 'comps', 'regions')}
    rep['build'] = P['build']; rep['notes'] = notes; rep['refusals'] = P['_refusals']
    rep['joints'] = J; rep['corrections'] = P.get('_corrections') or []
    rep['cell_checks'] = P['_cellcheck']; rep['joint_reconciliation'] = P['_jointrows']; rep['joint_classification'] = P['_jointclass']; rep['transform_nodes'] = P['_transform_nodes']; rep['wall'] = W; rep['tool_commit'] = P['_tool_commit']
    json.dump(rep, open(os.path.join(outdir, name + '_inspection.json'), 'w'), indent=1)
    art = {'build': P['build'], 'notes': notes, 'tool_commit': P['_tool_commit'], 'artifacts': {}}
    for f in sorted(os.listdir(outdir)):
        fp = os.path.join(outdir, f)
        # A DIRECTORY IN THE OUTPUT DIR IS NOT AN ARTIFACT. Hashing every entry made a folder that had already been rendered
        # once (it holds art/) die on its own subdirectory - the same self-contained-folder case as the SameFileError above,
        # one line later, which is why the guard and this skip belong in the same commit.
        if os.path.isdir(fp) or f == name + '_artifacts.json':
            continue
        art['artifacts'][f] = {'sha256': sha256(fp), 'bytes': os.path.getsize(fp)}
    json.dump(art, open(os.path.join(outdir, name + '_artifacts.json'), 'w'), indent=1)
    print('viewer %d bytes; page errors: %s' % (sz, e1 + e2)); return 0


def _argv(a):
    """--name and --notes take a value; the two positionals are the manifest and the outdir. A flag placed before the
    positionals must not be read AS one of them, which is what a[0], a[1] did to '--name' the moment a caller put a
    flag first (the flag's value then became the manifest path)."""
    pos, name, notes = [], None, []
    i = 0
    while i < len(a):
        t = a[i]
        if t == '--name' and i + 1 < len(a): name = a[i + 1]; i += 2; continue
        if t == '--notes' and i + 1 < len(a): notes.append(a[i + 1]); i += 2; continue
        if t.startswith('--'): i += 1; continue
        pos.append(t); i += 1
    return pos, name, notes


if __name__ == '__main__':
    pos, nm, nt = _argv(sys.argv[1:])
    if len(pos) != 2:
        print('usage: python3 run.py <provenance.json> <outdir> [--name NAME] [--notes TEXT ...]'); sys.exit(2)
    sys.exit(main(pos[0], pos[1], nm, nt))
