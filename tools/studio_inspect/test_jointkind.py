"""Joint KIND and an ARBITRARY AXIS, driven in the REAL viewer page (a browser; NOT a pin - see LOG_inspect.md).
The articulated path assumed every joint was a rotation about a world axis. That one assumption failed twice: a
gas column that slides along z cannot be expressed, and a caster roll whose axis is a horizontal tangent 72 degrees
off x cannot be driven. This drives three bodies in the page and compares every vertex with independent numpy:
  slide    j2 is PRISMATIC along z, travel 100 mm            -> must match the closed-form translation
  rotated  the same body with j2 declared as a ROTATION      -> the control: the slide comparison must catch it
  slant    j2 turns about [-0.309017, -0.951057, 0] (72 deg) -> must match closed-form Rodrigues
  yaxis    j2 turns about y, the old letter path             -> must match, i.e. the old behaviour is unchanged
usage: python3 test_jointkind.py [outdir]    exit 0 only if slide, slant and yaxis pass AND rotated is caught."""
import sys, os, json, hashlib, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from samples import cube
from glbio import write_glb
import run as R

def box(lo, hi):
    V, F = cube(1.0); V = (V + 0.5) * (np.array(hi) - np.array(lo)) + np.array(lo); return V, F

P1 = np.array([0.0, 0.0, 0.15]); P2 = np.array([0.3, 0.0, 0.15])
BODY = {'base': box((-0.1, -0.1, 0.0), (0.1, 0.1, 0.1)),
        'link1': box((0.0, -0.05, 0.1), (0.3, 0.05, 0.2)),
        'link2': box((0.3, -0.05, 0.1), (0.5, 0.05, 0.2))}
SLANT = [-0.309017, -0.951057, 0.0]      # a caster roll: a horizontal tangent 72 degrees off x
TRAVEL = 0.100                            # metres, the column's declared travel


def build(mode, out):
    """mode: slide | rotated | slant | yaxis. The GEOMETRY is identical in all four; only the declaration differs,
    so a failure points at the tool's handling of the declaration and not at the body."""
    os.makedirs(out, exist_ok=True)
    prismatic = (mode == 'slide')
    slant = (mode == 'slant')
    j2 = {'name': 'j2', 'parent': 'j1', 'pivot': P2.tolist()}
    if prismatic:
        j2.update(kind='prismatic', axis='z')
    elif slant:
        j2.update(kind='revolute', axis=SLANT)
    write_glb(out + '/body.glb', BODY,
              joints=[{'name': 'j1', 'parent': None, 'pivot': P1.tolist()}, j2],
              attach={'link1': 'j1', 'link2': 'j2'})
    sha = hashlib.sha256(open(out + '/body.glb', 'rb').read()).hexdigest()
    T = {'j1.joint_range': {'state': 'rule', 'value': [-60, 60], 'unit': 'deg', 'motion': 'rotation', 'source': 'test body'},
         'j1.joint_axis': {'state': 'rule', 'value': 'y', 'source': 'test body'},
         'j2.joint_axis': {'state': 'rule',
                           'value': (SLANT if slant else ('y' if mode == 'yaxis' else 'z')), 'source': 'test body'}}
    if prismatic:
        T['j2.joint_range'] = {'state': 'rule', 'value': [0.0, TRAVEL], 'unit': 'm', 'motion': 'prismatic', 'source': 'test body'}
    else:
        # the 'rotated' control declares the slide as a rotation: same numbers, the wrong kind. 100 units of travel
        # become 100 degrees about z, which is the mistake a viewer without a kind field cannot even notice.
        T['j2.joint_range'] = {'state': 'rule', 'value': [0.0, 100.0], 'unit': 'deg', 'motion': 'rotation', 'source': 'test body'}
    json.dump(T, open(out + '/spec_table.json', 'w'))
    regs = [{'id': k, 'part': k, 'state': 'rule', 'rule': 'box', 'confidence': 1.0} for k in BODY]
    P = {'schema': 'studio.provenance/0',
         'build': {'commit': 'test', 'tree_clean': True, 'mesh': 'body.glb', 'mesh_sha256': sha,
                   'spec_table': 'spec_table.json', 'gate': 'open', 'gate_refusal': []},
         'parts': [{'name': k, 'region_ids': [k]} for k in BODY], 'regions': regs}
    json.dump(P, open(out + '/provenance.json', 'w'))
    rc = R.main(out + '/provenance.json', out + '/art', 'body')
    return rc


def drive(out, vals):
    from playwright.sync_api import sync_playwright
    html = os.path.abspath(out + '/art/body_viewer.html')
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('STUDIO_CHROME') or '/usr/bin/google-chrome',
                              args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + html); pg.wait_for_timeout(600)
        res = pg.evaluate('''(vals)=>{for(const k in vals){JOINT[k].val=vals[k];} computeWorld();
          const c=D.centre; const out={centre:c,parts:{},msg:(document.getElementById('msg')||{}).textContent||'',
            joints:(D.joints||[]).map(j=>({node:j.node,kind:j.kind,unit:j.unit,min:j.min,max:j.max})),
            bar:(document.getElementById('jbar')||{}).innerHTML||''};
          for(const p of parts){out.parts[p.rid]=Array.from(partM(p));} return out;}''', vals)
        b.close()
    return res, errs


def apply(M, x, c):
    M = np.array(M).reshape(4, 4).T; y = np.asarray(x, float) - c; return M[:3, :3] @ y + M[:3, 3] + c


def rv(v, deg):
    v = np.asarray(v, float); v = v / np.linalg.norm(v)
    t = np.deg2rad(deg); c, s = np.cos(t), np.sin(t)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) * c + s * K + (1 - c) * np.outer(v, v)


def want_verts(a1, j2val, kind, axis):
    """independent kinematics: j1 always a rotation about y at P1; j2 either a slide along `axis` by j2val metres
    or a rotation about `axis` by j2val degrees."""
    A1 = np.eye(4); A1[:3, :3] = R._rmat(1, a1)
    Tp = np.eye(4); Tp[:3, 3] = P1; Tm = np.eye(4); Tm[:3, 3] = -P1
    M1 = Tp @ A1 @ Tm
    A2 = np.eye(4)
    if kind == 'prismatic':
        A2[:3, 3] = np.asarray(axis, float) * j2val
    else:
        A2[:3, :3] = rv(axis, j2val)
    Tp2 = np.eye(4); Tp2[:3, 3] = P2; Tm2 = np.eye(4); Tm2[:3, 3] = -P2
    M2 = M1 @ (Tp2 @ A2 @ Tm2)
    ap = lambda M, V: V @ M[:3, :3].T + M[:3, 3]
    return {'link1': ap(M1, BODY['link1'][0]), 'link2': ap(M2, BODY['link2'][0])}


def measure(mode, out, poses, kind, axis, want_j2=None):
    rc = build(mode, out)
    assert rc == 0, 'run.py refused the %s body (rc %s)' % (mode, rc)
    worst = 0.0
    for a1, j2v in poses:
        res, errs = drive(out, {'j1': a1, 'j2': j2v})
        assert not errs and not res['msg'], (mode, errs, res['msg'])
        c = np.array(res['centre']); want = want_verts(a1, j2v if want_j2 is None else want_j2, kind, axis)
        e = max(np.linalg.norm(apply(res['parts'][k], v, c) - want[k][i])
                for k in ('link1', 'link2') for i, v in enumerate(BODY[k][0]))
        print('%-8s pose j1 %6.1f  j2 %8.4f   max vertex error %10.4f mm' % (mode, a1, j2v, e * 1000))
        worst = max(worst, e)
    return worst * 1000, res


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
    slide, res_s = measure('slide', out + '/slide', [(0, 0.0), (0, TRAVEL), (25, TRAVEL * 0.5)], 'prismatic', [0, 0, 1])
    # the control: the same body declared a rotation. 100 units of travel become 100 degrees, and the comparison
    # against the closed-form slide of 0.100 m is what catches it.
    rotated, _ = measure('rotated', out + '/rotated', [(0, 100.0)], 'prismatic', [0, 0, 1], want_j2=TRAVEL)
    slant, _ = measure('slant', out + '/slant', [(0, 0.0), (0, 90.0), (20, -35.0)], 'revolute', SLANT)
    yaxis, _ = measure('yaxis', out + '/yaxis', [(0, 0.0), (0, 90.0)], 'revolute', [0, 1, 0])
    js = {j['node']: j for j in res_s['joints']}
    unit_ok = js.get('j2', {}).get('unit') == 'm' and js.get('j2', {}).get('kind') == 'prismatic' and js.get('j1', {}).get('unit') == 'deg'
    bar_ok = ' mm' in res_s['bar'] and ('\u00b0' in res_s['bar'] or 'deg' in res_s['bar'])
    print('slide %.5f mm (must be < 0.001); rotated control %.1f mm (must be caught, > 50); slant %.5f mm; yaxis %.5f mm (both < 0.001)'
          % (slide, rotated, slant, yaxis))
    print('the slide slider reads in millimetres and the rotation slider in degrees: %s; j2 is a prismatic joint in metres: %s' % (bar_ok, unit_ok))
    ok = slide < 1e-3 and rotated > 50 and slant < 1e-3 and yaxis < 1e-3 and unit_ok and bar_ok
    print('JOINT KIND OK' if ok else 'JOINT KIND FAIL'); sys.exit(0 if ok else 1)
