"""The rho-pinned root sweep: is the cheek crease's bump at 0.75 rho's, or something else's?

The unpinned sweep moved THREE things at once - the jaw's root section, rho (54.0 -> 42.4 -> 25.5 mm, since
rho = 0.75 x min(rp, rc) and rc is the root) and reach (301.8 -> 288 mm). The crease in the fixed box was
NOT monotone (4 -> 25 -> 12 edges over 25 deg), so the sweep cannot attribute it. This run pins rho:
joint_k gains 'jaw': 0.054, so rho is 54.0 mm at every root setting and the sweep moves the section and the
4.6 per cent of reach that follows from it, and nothing else.

IT IS A TWO-WAY SPLIT AND ONLY A TWO-WAY SPLIT: rho against geometry-plus-reach. Reach cannot be pinned
(there is no joint-level reach override; reach = 4.0 x max(rp, rc, rho) and rc moves with the knob), so if
the bump survives this run, rho is EXCLUDED and the cause is not identified.

PREDICTION, written before the run:
 P1. rho reads 54.0 mm at all three settings and reach reads 301.8 / ~295 / 288 mm - the knob is pinned and
     reach moves by under 5 per cent. If rho is not 54.0 everywhere the pin failed and nothing else is readable.
 P2. The crease's bump DISAPPEARS: with rho held, the count of concave edges over 25 deg in the fixed box
     (x 0.90-1.02, z 1.50-1.60) falls monotonically or stays flat as the root shrinks, instead of going
     4 -> 25 -> 12. That would say the bump was rho's.
 P3. If the bump SURVIVES with rho pinned, rho is excluded and the cause is the geometry or the 4.6 per cent
     of reach - and I will say exactly that and not name a cause.
 WHAT MUST NOT MOVE: rho (54.0), and the proud step at (1.080, 1.440) must stay 42.38 mm, because that
 station is at u ~ 0.6 of the jaw, outside a root knob's reach by construction.

USAGE  python3 core/rhopin1.py
"""
import sys, os, importlib, time
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

ST = ((0.960, 1.530), (1.020, 1.500), (1.080, 1.440), (0.930, 1.560))
JK = dict(HH.JOINT_K); JK['jaw'] = 0.054


def build():
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=JK, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def half(f, x, z):
    lo, hi = 0.0, 0.16
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        v = np.asarray(f(np.array([[x, mid, z]]))).ravel()[0]
        lo, hi = (mid, hi) if v < 0 else (lo, mid)
    return 1000 * 0.5 * (lo + hi)


print('rho PINNED at 54.0 mm via joint_k[jaw]; one knob: HJAW_ROOTR. FILLET %.3f, h 0.010' % HH.FILLET)
print(' setting | rho mm | reach mm | proud step (0.960,1.530) | (1.020,1.500) | (1.080,1.440) | (0.930,1.560) | crease over 25 deg / p99')
for k in (1.0, 0.75, 0.45):
    os.environ['HJAW_ROOTR'] = str(k)
    importlib.reload(HH)
    JK = dict(HH.JOINT_K); JK['jaw'] = 0.054
    net = build()
    i, j = net.index['head'], net.index['jaw']
    for (a, b_, rho, q, reach, gate, bis, rm) in net.joints:
        if a == i and b_ == j:
            break
    st = [half(net.fields[j], x, z) - half(net.fields[i], x, z) for (x, z) in ST]
    V, F = net.mesh()
    ang, sgn, mid = S.edge_dihedral(V, F)
    m = (mid[:, 0] > 0.90) & (mid[:, 0] < 1.02) & (mid[:, 2] > 1.50) & (mid[:, 2] < 1.60)
    c = ang[m][sgn[m] > 0]
    print('  %5.2f   | %6.1f | %8.1f | %22.2f | %13.2f | %13.2f | %13.2f | %3d / %.1f'
          % (k, 1000 * rho, 1000 * reach, st[0], st[1], st[2], st[3], int((c > 25).sum()),
             np.percentile(c, 99) if len(c) else 0.0))
