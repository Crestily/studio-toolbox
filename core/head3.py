"""Entry 2 (a) fix candidate: what does the poll cost if the collar's DEPTH is reduced and its WIDTH kept?

head2 proved the poll's 26.0 mm is the collar's depth term (HCOLLAR_D = 0.040 m, symmetric). The collar exists for a
different defect - the head-neck joint's edge count - so the fix cannot simply remove it. This run sweeps HCOLLAR_D
with HCOLLAR_W left at 0.034 and prints, for each setting, the peak's height above the neck line and the lower line
at the root, which is the material the joint keeps. The edge count is the other half of the question and this script
does not measure it; it is the next run.

PREDICTION, written before the run:
 P1. The peak's height above the neck line falls monotonically with HCOLLAR_D and is 26.0 mm at 0.040. At 0.010 it is
     between 0 and 10 mm; at 0.000 it is 0.0 mm, the poll exactly on the neck line.
 P2. The lower line at x 0.900 does not move at any setting: the collar's depth is symmetric and the jaw's root sits
     inside the head there, so the underside at the root is the JAW's surface, not the head's.
 WHAT MUST NOT MOVE: the top line at x 1.100 and beyond, at every setting, to within 1 mm.

USAGE  python3 core/head3.py
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

XS = np.arange(0.850, 1.1501, 0.005); ZS = np.arange(1.150, 1.8001, 0.002)
X, Z = np.meshgrid(XS, ZS, indexing='ij')
G = np.c_[X.ravel(), np.zeros(X.size), Z.ravel()]
print('WINDOW x %.3f-%.3f m (%d at 5 mm) | z %.3f-%.3f m (%d at 2 mm) | y = 0 | h 0.010'
      % (XS[0], XS[-1], XS.size, ZS[0], ZS[-1], ZS.size))


def profile(cd):
    os.environ['HCOLLAR'] = '1.0'; os.environ['HCOLLAR_D'] = str(cd)
    importlib.reload(HH)
    net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
    top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
    bot = np.where(m.any(1), ZS[np.argmax(m, 1)], np.nan)
    return top, bot


i9 = int(np.argmin(np.abs(XS - 0.900))); i15 = int(np.argmin(np.abs(XS - 1.100)))
ref = None
print('\n  HCOLLAR_D | peak mm | above neck line | lower x0.900 | lower x0.850 | top x1.100 | d(top x1.100)')
for cd in (0.040, 0.030, 0.025, 0.015, 0.010, 0.000):
    t, b = profile(cd)
    if ref is None: ref = t[i15]
    print('  %9.3f | %7.1f | %15.1f | %13.1f | %13.1f | %10.1f | %+12.1f'
          % (cd, 1000 * t[i9], 1000 * (t[i9] - t[0]), 1000 * b[i9], 1000 * b[0], 1000 * t[i15], 1000 * (t[i15] - ref)))
