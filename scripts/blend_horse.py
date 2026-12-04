import sys, os, json, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(ROOT, 'core')]; sys.path.append(os.path.join(ROOT, 'scenes'))
import numpy as np, blend1 as BL, skin1 as S, core41 as C
import skin_horse as H0
from core12 import mesh_extract

def window(net, name, span=0.12):
    j = [x for x in net.joints if net.bones[x[1]].name == name][0]
    return j[3]

EARS = np.array([[0.968, 0.048, 1.642], [0.968, -0.048, 1.642]])
def pop(V, F, q, rad):
    m = lambda mid: np.linalg.norm(mid - q, axis=1) < rad
    # head-neck band with the ear roots excluded (ears start 0.07 from q): edges farther than 0.07 from either ear root
    m2 = lambda mid: m(mid) & (np.linalg.norm(mid[:, None] - EARS[None], axis=2).min(1) > 0.07)
    return dict(concave=BL.crease_pop(V, F, 25, m, 'concave'), any=BL.crease_pop(V, F, 25, m, 'any'),
                any_no_ear=BL.crease_pop(V, F, 25, m2, 'any'), concave_no_ear=BL.crease_pop(V, F, 25, m2, 'concave'))

def run(h, collar, mode, r=None, rad=0.12):
    """mode: 'net' (the network's own head-neck blend) | 'hard' (no blend at this joint) | 'blend1' (blend1 at radius r or its cap)"""
    if not collar:
        orig = H0.head_section
        def hs(u):
            u = np.asarray(u, float)
            return (0.095 - 0.042 * u + 0.024 * H0._g(u, 0.32, 0.18), 0.068 - 0.028 * u + 0.014 * H0._g(u, 0.36, 0.20), 2.30)
        H0.head_section = hs
    jk = dict(H0.JOINT_K)
    if mode != 'net': jk['head'] = 0.0
    net = S.Network(H0.bones(), h=h, fillet=H0.FILLET, muscle=H0.MUSCLE, cap='round', joint_k=jk)
    pose, soles = H0.plant(net); net.pose(pose)
    if not collar: H0.head_section = orig
    q = window(net, 'head')
    ip, ic = net.index['neck'], net.index['head']
    A, B = net.fields[ip], net.fields[ic]
    out = dict(h=h, collar=collar, mode=mode, q=q.round(3).tolist())
    field = net.field
    if mode == 'blend1':
        # junction between neck and head only: sample window around q
        fs = BL.feature_size(A, B, h)
        out['lfs'] = fs['lfs_min']; out['cap'] = 0.5 * fs['lfs_min']
        rr = r if r else out['cap']
        out['r'] = rr; out['r_cells'] = rr / h
        try:
            BL.blend  # refuse checks by hand because blend() meshes pair only
            if rr > out['cap'] * 1.001: raise BL.BlendRefused('r %.4f > cap %.4f (lfs %.4f)' % (rr, out['cap'], fs['lfs_min']))
            if rr < BL.MIN_CELLS * h: raise BL.BlendRefused('r %.4f m = %.2f cells at h=%.4f, under %.1f cells' % (rr, rr / h, h, BL.MIN_CELLS))
        except BL.BlendRefused as e:
            out['refused'] = str(e); return out, None
        g = lambda P: np.minimum(net.field(P), C._runion(A(P), B(P), rr))
        field = g
    bmin, bmax = net.bounds(); V, F = mesh_extract(field, bmin, bmax, h=h)[:2]
    V, F = np.asarray(V, float), np.asarray(F, int)
    out.update(pop(V, F, q, rad)); out['mesh'] = BL.mesh_report(V, F)
    return out, (V, F)

if __name__ == '__main__':
    for h in (0.010,):
        for collar, mode, r in ((True, 'net', None), (False, 'net', None), (False, 'hard', None), (False, 'blend1', None), (False, 'blend1', 0.04)):
            o, _ = run(h, collar, mode, r); print(json.dumps(o, default=str), flush=True)
