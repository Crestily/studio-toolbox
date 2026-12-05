"""Entry 2 (a), the fix candidate: does the collar's UPPER half do any work? Symmetric vs asymmetric vs lower-only.

head2 proved the collar's depth (HCOLLAR_D = 0.040 m) is what makes the poll stand 26.0 mm above the neck line, and
that the term is symmetric: 40 mm up and 40 mm down. The collar was added for the head-neck joint's edge count, so
the question is whether the UPPER half contributes to that. This script measures the geometry at four settings of the
new scene knob HCOLLAR_UP (1.0 = as built, 0.5 = half the upper depth, 0.0 = upper half gone, and HCOLLAR = 0 for the
deletion extreme); the joint's edge count for each is core/census1.py, run separately with its cache cleared.

PREDICTION, written before the run:
 P1. The top line at x 0.900 drops 40.0 mm from HCOLLAR_UP 1.0 to 0.0, landing on the no-collar reading (1752.0),
     and drops 20.0 mm at 0.5. The peak's height above the neck line therefore goes 26.0 / 6.0 / 14.0 - NOT monotone,
     because the neck line at x 0.850 is itself inside the collar's footprint and moves with it.
 P2. The LOWER line at x 0.850 and x 0.900 does not move at all between HCOLLAR_UP 1.0 and 0.0: the lower half is
     kept exactly, which is what makes this a split and not a reduction.
 P3. The top line at x 1.100 and beyond is identical at every setting (0.0 mm): the footprint still ends at u ~ 0.2.
 WHAT MUST NOT MOVE: the lower line at x 0.850 and x 0.900 (P2), and the top line at x >= 1.100 (P3).

USAGE  python3 core/head4.py
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

XS = np.arange(0.850, 1.2501, 0.005); ZS = np.arange(1.150, 1.8001, 0.002)
X, Z = np.meshgrid(XS, ZS, indexing='ij')
G = np.c_[X.ravel(), np.zeros(X.size), Z.ravel()]
print('WINDOW x %.3f-%.3f m (%d at 5 mm) | z %.3f-%.3f m (%d at 2 mm) | y = 0 | h 0.010'
      % (XS[0], XS[-1], XS.size, ZS[0], ZS[-1], ZS.size))


def profile(collar, up):
    os.environ['HCOLLAR'] = str(collar); os.environ['HCOLLAR_UP'] = str(up)
    importlib.reload(HH)
    net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
    top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
    bot = np.where(m.any(1), ZS[np.argmax(m, 1)], np.nan)
    return top, bot


sets = [('symmetric  UP=1.0', 1.0, 1.0), ('asymmetric UP=0.5', 1.0, 0.5),
        ('lower only UP=0.0', 1.0, 0.0), ('no collar  HCOLLAR=0', 0.0, 1.0)]
i9 = int(np.argmin(np.abs(XS - 0.900))); i15 = int(np.argmin(np.abs(XS - 1.100)))
res = {}
for tag, c, up in sets:
    t, b = profile(c, up); res[tag] = (t, b)
    print('  built %s' % tag)
print('\n  setting             | top x0.900 | lower x0.850 | lower x0.900 | top x1.100 | peak above neck line')
for tag, _, _ in sets:
    t, b = res[tag]
    print('  %-19s | %10.1f | %12.1f | %12.1f | %10.1f | %+18.1f'
          % (tag, 1000 * t[i9], 1000 * b[0], 1000 * b[i9], 1000 * t[i15], 1000 * (t[i9] - t[0])))
s1, b1 = res['symmetric  UP=1.0']; s0, b0 = res['lower only UP=0.0']
print('\n  P1 drop at x 0.900, symmetric -> lower-only: %.1f mm (asks 40.0): %s'
      % (1000 * (s1[i9] - s0[i9]), 'HOLDS' if abs((s1[i9] - s0[i9]) - 0.040) <= 0.004 else 'REFUTED'))
sa, _ = res['asymmetric UP=0.5']
print('     at UP=0.5: %.1f mm (asks 20.0): %s' % (1000 * (s1[i9] - sa[i9]),
      'HOLDS' if abs((s1[i9] - sa[i9]) - 0.020) <= 0.004 else 'REFUTED'))
print('  P2 lower line moves %.1f mm at x 0.850, %.1f mm at x 0.900 (asks 0.0): %s'
      % (1000 * abs(b1[0] - b0[0]), 1000 * abs(b1[i9] - b0[i9]),
         'HOLDS' if max(abs(b1[0] - b0[0]), abs(b1[i9] - b0[i9])) <= 0.001 else 'REFUTED'))
m = XS >= 1.100
print('  P3 top line beyond x 1.100: largest |difference| %.1f mm over %d stations (asks 0.0): %s'
      % (1000 * np.nanmax(np.abs(s1[m] - s0[m])), int(m.sum()),
         'HOLDS' if np.nanmax(np.abs(s1[m] - s0[m])) <= 0.001 else 'REFUTED'))
