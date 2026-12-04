"""Where the blend radius comes from: the section radius at the joint, or the caller.

A thin appendage on a fat mass - the ear on the skull, reduced to its geometry: a 0.015 rod leaving a 0.10
sphere. The shipped default is 0.75 x the smaller section radius = 0.011, which is smaller than the contact it
is asked to round. This sweeps the radius the caller can set, at two cell sizes.

Reported: sharpest concave angle near the junction, and the fraction of junction edges over 20 degrees (a
population, not a peak, because a peak alone is not evidence).

Run: python3 core/test_skin_radius.py
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import skin1 as S


def ear(k, h, rp=0.10, rc=0.015, ang=45.0):
    par = S.Bone('skull', [(0.0, 0, 0), (0.20, 0, 0)], lambda u: (rp, rp, 2.0))
    ch = S.Bone('ear', [(0.10, 0, 0), (0.10 + 0.12 * np.cos(np.radians(ang)), 0.12 * np.sin(np.radians(ang)), 0)],
                lambda u: (rc, rc * 0.6, 2.5), parent='skull')
    net = S.Network([par, ch], h=h, cap='round', joint_k=k)
    V, F = net.mesh()
    j = net.joints[0]
    q, rm = j[3], j[7]
    _, ca, mid = S.edge_dihedral(V, F)
    d = np.linalg.norm(mid - q, axis=1) < 2.5 * rm
    c = ca[d]
    return float(c.max()), 100.0 * float(np.mean(c > 20)), j[2]


print('ear 0.015 on skull 0.10, 45 deg. joint_k is a MULTIPLIER on the derived default (0.0067 here);')
print('a dict {bone name: radius} sets an absolute radius instead. Bone.k on the bone beats both.')
print('%8s %8s %9s %9s' % ('joint_k', 'h', 'max', '%>20deg'))
for k in (None, 2.0, 4.0, 8.0):
    for h in (0.004, 0.006):
        mx, frac, rho = ear(k, h)
        print('%8s %8.3f %8.1f  %8.1f%%' % ('default' if k is None else '%.3f' % k, h, mx, frac))
