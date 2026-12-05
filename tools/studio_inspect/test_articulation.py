"""Articulation proof in the REAL viewer page (a browser, about 20 s per body on a one-core box; NOT a pin).
A two-link body (base, link1, link2) with hinges about y at p1 and p2 is written three ways and each joint is driven in the viewer;
every vertex the page puts on screen is compared with independent forward kinematics in numpy.
  chain    j2 is parented to j1 (write_glb joints/attach)   -> must match FK to 1e-3 mm at four poses
  sibling  j2 is NOT parented to j1                         -> the control: must be caught (the disarticulation the viewer shows)
  flat     today's flat write, joints on the mesh nodes     -> the original defect: must be caught
usage: python3 test_articulation.py [outdir]    exit 0 only if chain passes AND both controls fail."""
import sys, os, json, math, hashlib, tempfile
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

def build(mode, out):
    os.makedirs(out, exist_ok=True)
    if mode == 'flat':
        write_glb(out + '/twolink.glb', BODY); jn = ['link1', 'link2']
    else:
        write_glb(out + '/twolink.glb', BODY,
                  joints=[{'name': 'j1', 'parent': None, 'pivot': P1.tolist()}, {'name': 'j2', 'parent': ('j1' if mode == 'chain' else None), 'pivot': P2.tolist()}],
                  attach={'link1': 'j1', 'link2': 'j2'}); jn = ['j1', 'j2']
    sha = hashlib.sha256(open(out + '/twolink.glb', 'rb').read()).hexdigest()
    T = {}
    for j in jn:
        T[j + '.joint_range'] = {'state': 'rule', 'value': [-60, 60], 'source': 'test body'}
        T[j + '.joint_axis'] = {'state': 'rule', 'value': 'y', 'source': 'test body'}
    json.dump(T, open(out + '/spec_table.json', 'w'))
    regs = [{'id': k, 'part': k, 'state': 'rule', 'rule': 'box', 'confidence': 1.0} for k in BODY]
    P = {'schema': 'studio.provenance/0', 'build': {'commit': 'test', 'tree_clean': True, 'mesh': 'twolink.glb', 'mesh_sha256': sha, 'spec_table': 'spec_table.json', 'gate': 'open', 'gate_refusal': []},
         'parts': [{'name': k, 'region_ids': [k]} for k in BODY], 'regions': regs}
    json.dump(P, open(out + '/provenance.json', 'w'))
    rc = R.main(out + '/provenance.json', out + '/art', 'twolink'); return rc, jn

def drive(out, jn, vals):
    from playwright.sync_api import sync_playwright
    html = os.path.abspath(out + '/art/twolink_viewer.html')
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('STUDIO_CHROME') or '/usr/bin/google-chrome', args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + html); pg.wait_for_timeout(600)
        res = pg.evaluate('''(vals)=>{for(const k in vals){JOINT[k].val=vals[k];} computeWorld();
          const c=D.centre; const out={centre:c,parts:{},msg:(document.getElementById('msg')||{}).textContent||''};
          for(const p of parts){out.parts[p.rid]=Array.from(partM(p));} return out;}''', dict(zip(jn, vals)))
        b.close()
    return res, errs

def apply(M, x, c):   # column-major partM acts on centred data: out = M (x - c) + c
    M = np.array(M).reshape(4, 4).T; y = np.asarray(x, float) - c; return M[:3, :3] @ y + M[:3, 3] + c

def fk(vals):
    """independent forward kinematics in numpy: world vertices of link1, link2"""
    a1, a2 = vals
    def rot(a, p): A = np.eye(4); A[:3, :3] = R._rmat(1, a); T = np.eye(4); T[:3, 3] = p; U = np.eye(4); U[:3, 3] = -p; return T @ A @ U
    M1 = rot(a1, P1); M2 = M1 @ rot(a2, P2)
    ap = lambda M, V: V @ M[:3, :3].T + M[:3, 3]
    return {'link1': ap(M1, BODY['link1'][0]), 'link2': ap(M2, BODY['link2'][0]), 'base': BODY['base'][0]}

def worst(mode, out):
    rc, jn = build(mode, out); w = 0.0
    assert rc == 0, 'run.py refused the %s body' % mode
    for vals in ([0, 0], [40, 0], [40, 30], [-25, 50]):
        res, errs = drive(out, jn, vals)
        assert not errs and not res['msg'], (mode, errs, res['msg'])
        c = np.array(res['centre']); want = fk(vals)
        e = max(np.linalg.norm(apply(res['parts'][k], v, c) - want[k][i]) for k in ('link1', 'link2') for i, v in enumerate(BODY[k][0]))
        g = np.linalg.norm(apply(res['parts']['link1'], P2, c) - apply(res['parts']['link2'], P2, c))   # a point ON the hinge axis
        print('%-8s pose %-10s max vertex error %9.4f mm, hinge-axis gap %9.4f mm' % (mode, vals, e * 1000, g * 1000)); w = max(w, e, g)
    return w * 1000

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
    r = {m: worst(m, os.path.join(out, m)) for m in ('chain', 'sibling', 'flat')}
    ok = r['chain'] < 1e-3 and r['sibling'] > 1.0 and r['flat'] > 1.0
    print('chain worst %.5f mm (must be < 0.001); sibling control %.1f mm and flat %.1f mm (must be caught, > 1)' % (r['chain'], r['sibling'], r['flat']))
    print('ARTICULATION OK' if ok else 'ARTICULATION FAIL'); sys.exit(0 if ok else 1)
