"""Where the blend radius comes from: the section radius at the joint, or the caller.

A chain joint at a fixed 60 degree bend, parent 0.10, child 0.05, and three questions:
  1. what does the default (0.75 x the smaller section radius) give?
  2. what happens when the child tapers into the joint - does the default follow the taper, and does the crease
     get better or worse?
  3. can the caller set it, and what does an explicit radius buy in crease against added material?

Reported for each: the sharpest concave angle near the joint, and the cross-section area of the child at u = 0.30
against its own nominal section (inflation along the limb, not just at the joint).

Run: python3 core/test_skin_radius.py
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import skin1 as S


def joint(child_sec, k=None, ang=60.0, h=0.005, fillet=0.75):
    par = S.Bone('parent', [(0.0, 0, 0), (0.30, 0, 0)], lambda u: (0.10, 0.10, 2.0))
    ch = S.Bone('child', [(0.30, 0, 0), (0.60, 0, 0)], child_sec, parent='parent', k=k)
    net = S.Network([par, ch], h=h, fillet=fillet, cap='round')
    net.pose({'child': ((0, 1, 0), -ang)})
    V, F = net.mesh()
    j = net.joints[0]
    q, rm = j[3], j[7]
    _, ca, mid = S.edge_dihedral(V, F)
    d = np.linalg.norm(mid - q, axis=1) < 1.6 * rm
    crease = float(ca[d].max()) if d.any() else 0.0
    b = net.bones[1]
    p = net.paths[1]
    pt = p[int(round(0.30 * (len(p) - 1)))]
    a = S.section_area(V, F, pt, S._tangent(b.ctrl, 0.30))
    a0 = S.nominal_area(b.section, 0.30)
    return crease, j[2], 100.0 * (a / a0 - 1.0), S.volume(V, F)


flat = lambda u: (0.050, 0.050, 2.0)


def taper(u):
    u = np.asarray(u, float)
    r = 0.034 + 0.030 * np.clip(u / 0.30, 0, 1) ** 0.8      # enters thin, swells to 0.064 by u=0.30
    return (r, r, 2.0)


print('%-34s %8s %7s %9s %9s' % ('case', 'crease', 'rho', 'child u.3', 'volume'))
for name, sec, k in (('flat child, default rho', flat, None),
                     ('tapered child, default rho', taper, None),
                     ('flat child, k = 0.020', flat, 0.020),
                     ('flat child, k = 0.0375 (default)', flat, 0.0375),
                     ('flat child, k = 0.060', flat, 0.060),
                     ('tapered child, k = 0.0375', taper, 0.0375),
                     ('tapered child, k = 0.060', taper, 0.060)):
    c, rho, da, vol = joint(sec, k)
    print('%-34s %7.1f  %6.4f %+8.1f%% %9.5f' % (name, c, rho, da, vol))
