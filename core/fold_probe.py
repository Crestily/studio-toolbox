"""What a fold-back is: how much material is on the far side of it.

A dihedral over 150 deg means two faces meet and the surface turns back on itself. That happens in two very different
ways and they need different answers: a knife edge (the material is thin there, so the surface wraps round nothing) or a
pinch on a thick limb (material on both sides and the surface still folds). The first is a cap or a taper; the second is
the defect class this project is about.

Measured by walking IN along the field's own gradient from the fold point to the far surface: the distance is the local
material thickness, and it needs no mesh convention.

    python3 -u core/fold_probe.py <h> <x,y,z> [<x,y,z> ...]
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import prov1 as prov
import skin1 as S
import skin_horse as HH

prov.assert_clean(None, 'core/fold_probe.py')
st = prov.stamp_fields()
H = float(sys.argv[1])
pts = [np.array([float(x) for x in a.split(',')]) for a in sys.argv[2:]]
CFG = dict(h=H, cap_follow=True, cap=HH.HORSE_CAP, tip_search=__import__('core41').SWEEP_TIP_SEARCH,
           fillet=HH.FILLET, muscle=HH.MUSCLE, collar_d=HH.COLLAR_D, collar_w=HH.COLLAR_W,
           joint_k_head=HH.JOINT_K['head'], joint_k_jaw=HH.JOINT_K.get('jaw', 'derived'))
print('config ' + ' '.join('%s=%s' % kv for kv in sorted(CFG.items())), flush=True)
net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K,
                cap_follow=True)
pose, _ = HH.plant(net); net.pose(pose)
Fld = net.field
z = np.load('/tmp/seam_mesh_%s.npz' % ('%.4f' % H).replace('.', '')); V, F = z['V'], z['F']
from scipy.spatial import cKDTree as KDT
ang, ca, mid = S.edge_dihedral(V, F)


def thickness(p, eps=1e-4):
    """Walk in along -gradient from p until the field turns positive again: the material's own thickness there."""
    Q = np.vstack([p + eps * e for e in np.eye(3)] + [p - eps * e for e in np.eye(3)])
    v = np.asarray(Fld(Q), float).reshape(-1)
    g = (v[:3] - v[3:]) / (2 * eps)
    n = np.linalg.norm(g)
    if n < 1e-9:
        return None, None, n
    d = -g / n
    ts = np.linspace(0.0, 0.30, 1201)
    P = p[None, :] + ts[:, None] * d[None, :]
    f = np.asarray(Fld(P), float).reshape(-1)
    out = np.where(f > 0)[0]
    if not len(out):
        return None, d, n
    k = int(out[0])
    if k == 0:
        return 0.0, d, n
    a, b = ts[k - 1], ts[k]
    for _ in range(30):
        m = 0.5 * (a + b)
        if float(np.asarray(Fld((p + m * d)[None, :]), float)[0]) > 0:
            b = m
        else:
            a = m
    return 0.5 * (a + b), d, n


# WHERE is it: the nearest bone names the anatomy, and the sorted angles within 10 mm say whether a legitimate hard edge
# (a hoof wall meeting a sole is about 90 deg) sits beside an inversion (over 150). A defect you cannot point at is a
# statistic; a defect at a named place with a legitimate edge next to it is a modelling error.
bones = HH.bones(); paths = [np.asarray(q, float) for q in net.paths]; bnames = [b.name for b in bones]
btree = [KDT(q) for q in paths]
near = KDT(mid)
for p in pts:
    idx = near.query_ball_point(p, 0.02)
    c = ca[idx] if idx else np.array([0.0])
    t, d, gmag = thickness(p)
    print('fold near (%.3f, %.3f, %.3f): edges within 20 mm %d, max dihedral %.0f deg, over 90 deg %d'
          % (p[0], p[1], p[2], len(idx), c.max(), int((c > 90).sum())), flush=True)
    print('    material thickness through the fold: %s m  (|grad| %.2f, direction %s)'
          % ('%.4f' % t if t is not None else 'no far surface within 0.30 m', gmag, np.round(d, 2) if d is not None else '-'), flush=True)
    dd = np.array([tr.query(p)[0] for tr in btree])
    print('    nearest bone: %s at %.1f mm' % (bnames[int(np.argmin(dd))], 1000 * float(dd.min())), flush=True)
    ii = near.query_ball_point(p, 0.010)
    if ii:
        a10 = np.sort(ca[ii])[::-1]
        print('    edges within 10 mm: %d; the sharpest: %s deg' % (len(ii), ', '.join('%.0f' % x for x in a10[:8])), flush=True)
try:
    print(prov.stamp(prov.snapshot()), flush=True)
except Exception as e:
    print('(stamp unavailable: %s)' % e, flush=True)
sys.stdout.flush(); os._exit(0)
