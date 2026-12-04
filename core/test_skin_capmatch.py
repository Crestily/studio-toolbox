"""A chain joint whose two round caps coincide: which radius ratios are safe, and which make a sliver.

Every chain joint in this toolbox is built by starting the child at the parent's last control point, so the two
proximal/distal caps are coincident by construction. That is normal and it is fine - unless the two radii are
nearly the same but not the same, in which case two almost-identical spheres cross in a thin ring and the surface
gets a knife edge out of nothing.

Measured at two resolutions, because a single-resolution maximum is not evidence (a 178 degree edge appeared at
h = 0.008 on the horse that was absent at 0.010).

Run: python3 core/test_skin_capmatch.py
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import skin1 as S


def probe(ratio, h, ang=0.0, rp=0.10):
    rc = ratio * rp
    par = S.Bone('parent', [(0.0, 0, 0), (0.30, 0, 0)], lambda u: (rp, rp, 2.0))
    ch = S.Bone('child', [(0.30, 0, 0), (0.60, 0, 0)], lambda u: (rc, rc, 2.0), parent='parent')
    net = S.Network([par, ch], h=h, cap='round')
    if ang:
        net.pose({'child': ((0, 1, 0), -ang)})
    V, F = net.mesh()
    j = net.joints[0]
    q, rm = j[3], j[7]
    _, ca, mid = S.edge_dihedral(V, F)
    d = np.linalg.norm(mid - q, axis=1) < 1.6 * rm
    return float(ca[d].max()) if d.any() else 0.0


print('straight joint, parent r 0.10, child r = ratio x parent')
print('%7s %9s %9s' % ('ratio', 'h=0.005', 'h=0.008'))
for ratio in (1.00, 0.98, 0.95, 0.90, 0.85, 0.75, 1.05, 1.10, 1.20, 1.30):
    a, b = probe(ratio, 0.005), probe(ratio, 0.008)
    print('%7.2f %8.1f  %8.1f' % (ratio, a, b))
