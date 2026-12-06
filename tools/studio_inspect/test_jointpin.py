"""PIN: a joint's KIND and its AXIS, driven in the REAL viewer page. One body, one render, three poses - the reduced form of
test_jointkind.py (which is the deep test: four bodies, eight poses, about 66 s, run by hand when the joint code changes).
This exists because a 66 s test outside pins.txt is a test nobody runs, and it was the only proof that a slide and an
arbitrary axis work at all.
Three joints on one chain, one pose each, everything else at its built value:
  j1 revolute about y (a world axis: the old letter path)   40 deg
  j2 PRISMATIC along z (a slide)                            0.100 m
  j3 revolute about [-0.309017, -0.951057, 0] (72 deg off x, no letter can name it)   90 deg
Every vertex the page puts on screen is compared with independent forward kinematics in numpy. Exit 0 only if all three
poses match AND the page's own slider units are right (mm for the slide, degrees for the turns)."""
import sys, os, json, hashlib, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from samples import cube
from glbio import write_glb
import run as R

def box(lo, hi):
    V, F = cube(1.0); return (V + 0.5) * (np.array(hi) - np.array(lo)) + np.array(lo), F

P1 = np.array([0.0, 0.0, 0.10]); P2 = np.array([0.20, 0.0, 0.20]); P3 = np.array([0.40, 0.0, 0.20])
SLANT = [-0.309017, -0.951057, 0.0]
BODY = {'base': box((-0.05, -0.05, 0.0), (0.05, 0.05, 0.05)),
        'link1': box((0.0, -0.03, 0.10), (0.20, 0.03, 0.16)),
        'link2': box((0.20, -0.03, 0.20), (0.40, 0.03, 0.26)),
        'link3': box((0.40, -0.03, 0.20), (0.55, 0.03, 0.26))}
JOINTS = [{'name': 'j1', 'parent': None, 'pivot': P1.tolist(), 'kind': 'revolute', 'axis': 'y'},
          {'name': 'j2', 'parent': 'j1', 'pivot': P2.tolist(), 'kind': 'prismatic', 'axis': 'z'},
          {'name': 'j3', 'parent': 'j2', 'pivot': P3.tolist(), 'kind': 'revolute', 'axis': SLANT}]
ATTACH = {'link1': 'j1', 'link2': 'j2', 'link3': 'j3'}


def build(out):
    os.makedirs(out, exist_ok=True)
    write_glb(out + '/body.glb', BODY, joints=JOINTS, attach=ATTACH)
    sha = hashlib.sha256(open(out + '/body.glb', 'rb').read()).hexdigest()
    T = {'j1.joint_range': {'state': 'rule', 'value': [-60, 60], 'unit': 'deg', 'motion': 'rotation'},
         'j1.joint_axis': {'state': 'rule', 'value': 'y'},
         'j2.joint_range': {'state': 'rule', 'value': [0.0, 0.100], 'unit': 'm', 'motion': 'prismatic'},
         'j2.joint_axis': {'state': 'rule', 'value': 'z'},
         'j3.joint_range': {'state': 'assumed', 'value': [0.0, 360.0], 'unit': 'deg', 'motion': 'rotation'},
         'j3.joint_axis': {'state': 'unresolved', 'value': SLANT}}
    json.dump(T, open(out + '/spec_table.json', 'w'))
    P = {'schema': 'studio.provenance/0',
         'build': {'commit': 'pin', 'tree_clean': True, 'mesh': 'body.glb', 'mesh_sha256': sha,
                   'spec_table': 'spec_table.json', 'gate': 'open', 'gate_refusal': []},
         'parts': [{'name': k, 'region_ids': [k]} for k in BODY],
         'regions': [{'id': k, 'part': k, 'state': 'rule', 'rule': 'box', 'confidence': 1.0} for k in BODY]}
    json.dump(P, open(out + '/provenance.json', 'w'))
    return R.main(out + '/provenance.json', out + '/art', 'body')


def drive(out, vals):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('STUDIO_CHROME') or '/usr/bin/google-chrome',
                              args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + os.path.abspath(out + '/art/body_viewer.html')); pg.wait_for_timeout(500)
        res = pg.evaluate('''(vals)=>{for(const k in vals){JOINT[k].val=vals[k];} computeWorld();
          const c=D.centre,out={centre:c,parts:{},msg:(document.getElementById('msg')||{}).textContent||'',
            joints:(D.joints||[]).map(j=>({node:j.node,kind:j.kind,unit:j.unit})),bar:(document.getElementById('jbar')||{}).innerHTML||''};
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


def rot(a, p):
    A = np.eye(4); A[:3, :3] = a; Tp = np.eye(4); Tp[:3, 3] = p; Tm = np.eye(4); Tm[:3, 3] = -p; return Tp @ A @ Tm


def want(a1, slide, a3):
    """the viewer's composition: WORLD[j] = WORLD[parent] @ A, A = T(p) R T(-p) for a turn and T(axis*travel) for a slide"""
    W1 = rot(R._rmat(1, a1), P1)
    A2 = np.eye(4); A2[:3, 3] = np.array([0.0, 0.0, 1.0]) * slide
    W2 = W1 @ A2
    W3 = W2 @ rot(rv(SLANT, a3), P3)
    ap = lambda M, V: V @ M[:3, :3].T + M[:3, 3]
    return {'base': BODY['base'][0], 'link1': ap(W1, BODY['link1'][0]), 'link2': ap(W2, BODY['link2'][0]), 'link3': ap(W3, BODY['link3'][0])}


def cam_probe(out):
    """The camera must not move when a JOINT moves. Driven through the real slider event, not by setting JOINT, because the
    defect lived in the input handler: it called fitPosed(), which refits the camera to the posed bounding box, so a 100 mm
    slide threw the camera from 0.44 m to 3.40 m. The control is that the joint DID move - a camera that holds still because
    nothing happened is not the behaviour being pinned."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('STUDIO_CHROME') or '/usr/bin/google-chrome',
                              args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + os.path.abspath(out + '/art/body_viewer.html')); pg.wait_for_timeout(500)
        res = pg.evaluate('''()=>{const cam=()=>({az:__viewer.az,el:__viewer.el,dist:__viewer.dist,tgt:__viewer.tgt.slice()});
          const before=cam();
          const inp=document.querySelector('input[data-j="1"]');
          if(!inp) return {error:'no slider for joint 1'};
          inp.value=inp.max; inp.dispatchEvent(new Event('input',{bubbles:true}));
          return {before,after:cam(),moved:JOINT['j2'].val,sliderMax:+inp.max,
                  nt:(document.getElementById('nt')||{}).textContent||''};}''')
        b.close()
    return res, errs


def main():
    out = tempfile.mkdtemp()
    rc = build(out)
    if rc != 0:
        print('FAIL the joint pin body did not render (rc %s)' % rc); return 1
    ok = True
    poses = [('slide j2 by 0.100 m along z', (0.0, 0.100, 0.0)),
             ('turn j3 90 deg about the 72-degree caster axis', (0.0, 0.0, 90.0)),
             ('turn j1 40 deg about y (the old letter path)', (40.0, 0.0, 0.0))]
    for name, (a1, sl, a3) in poses:
        res, errs = drive(out, {'j1': a1, 'j2': sl, 'j3': a3})
        if errs or res['msg']:
            print('FAIL %s: page error %s / self-check %r' % (name, errs, res['msg'])); ok = False; continue
        c = np.array(res['centre']); w = want(a1, sl, a3)
        e = max(np.linalg.norm(apply(res['parts'][k], v, c) - w[k][i]) for k in w for i, v in enumerate(BODY[k][0]))
        good = e < 1e-3
        ok = ok and good
        print('%s %s: max vertex error %.5f mm' % ('PASS' if good else 'FAIL', name, e * 1000))
    js = {j['node']: j for j in res['joints']}
    bar = res['bar']
    u1 = js.get('j2', {}).get('unit') == 'm' and js.get('j2', {}).get('kind') == 'prismatic'
    u2 = js.get('j1', {}).get('unit') == 'deg' and js.get('j3', {}).get('unit') == 'deg'
    units = u1 and u2 and ' mm' in bar and ('\u00b0' in bar or 'deg' in bar)
    ok = ok and units
    print('%s the slide slider reads in millimetres and the turn sliders in degrees (j2 %s/%s, j1 %s, j3 %s)'
          % ('PASS' if units else 'FAIL', js.get('j2', {}).get('kind'), js.get('j2', {}).get('unit'),
             js.get('j1', {}).get('unit'), js.get('j3', {}).get('unit')))
    # A SELF-CONTAINED FOLDER MUST RE-CUT IN PLACE. Rendering with the output directory set to the manifest's own directory
    # used to die in shutil.copy with SameFileError (provenance.json onto itself), so a folder that ships its manifest and
    # mesh could never be rendered again where it sits. rc must be 0 and no SameFileError may appear.
    try:
        rc2 = R.main(out + '/provenance.json', out, 'body')
        same_ok = rc2 == 0
        same_note = 'rc=%s' % rc2
    except Exception as ex:
        same_ok = False; same_note = '%s: %s' % (type(ex).__name__, ex)
    ok = ok and same_ok
    print('%s a folder that ships its own manifest re-cuts in place (outdir = the manifest directory): %s'
          % ('PASS' if same_ok else 'FAIL', same_note))

    res2, errs2 = cam_probe(out)
    if errs2 or res2.get('error'):
        print('FAIL the camera probe did not run: %s %s' % (errs2, res2.get('error'))); ok = False
    else:
        b0, a0 = res2['before'], res2['after']
        d = max(abs(b0['az'] - a0['az']), abs(b0['el'] - a0['el']), abs(b0['dist'] - a0['dist']),
                max(abs(x - y) for x, y in zip(b0['tgt'], a0['tgt'])))
        moved = abs(res2['moved'] - 0.100) < 1e-6
        cam_ok = d < 1e-9 and moved
        ok = ok and cam_ok
        print('%s a joint move does not move the camera: az %.6f el %.6f dist %.4f m tgt [%.4f, %.4f, %.4f], largest change '
              '%.2e (the joint itself moved to %.4f m, slider max %s mm)'
              % ('PASS' if cam_ok else 'FAIL', a0['az'], a0['el'], a0['dist'], a0['tgt'][0], a0['tgt'][1], a0['tgt'][2],
                 d, res2['moved'], res2['sliderMax']))
    # THE CAPTION MUST NOT BORROW ANOTHER BODY'S NUMBERS. The edge-count caption carried "the same body reads 128 built and 2
    # at base -15 / elbow 90 / head 30" from the lamp into every body's page; this body reads 0 open edges at its built pose,
    # so 128 was never true here. Asserted on the rendered caption text, not on the source string.
    nt = (res2 or {}).get('nt', '') if isinstance(res2, dict) else ''
    cap_ok = ('128' not in nt) and ('edge count without its pose' in nt)
    ok = ok and cap_ok
    print('%s the edge-count caption carries no numbers from another body: %r' % ('PASS' if cap_ok else 'FAIL', nt[-140:]))
    print('ALL OK' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
