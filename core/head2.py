"""Entry 2 (a): the poll's 26.0 mm is the head root's COLLAR - tested by switching the collar off.

head1 measured the poll peak 26.0 mm above the neck line, unmoved by FILLET 0.0. The head section carries a collar
term COLLAR_D * exp(-(u/0.09)^2) with COLLAR_D = 0.040 m (HCOLLAR_D), which adds 40 mm to the head's half-depth at
u = 0 and dies by u ~ 0.2. If the poll's bulge is that term and nothing else, HCOLLAR=0 must drop the peak by about
40 mm - enough to put the poll BELOW the neck line - while leaving the face beyond u 0.2 untouched.

PREDICTION, written before the run:
 P1. At HCOLLAR=0 the top line at x 0.900 drops by 30-45 mm, and the peak at x 0.900 no longer stands above the neck
     line at x 0.850.
 P2. At x >= 1.100 (u > 0.4) the two top lines agree to within 2 mm: the collar's footprint does not reach the face.
 P3. The ANALYTIC section at u = 0 is dep 135.0 mm, wid 102.0 mm; collar off, dep 95.0, wid 68.0. Printed beside
     the measured peak so the field is checked against its own section and not against my arithmetic.
 WHAT MUST NOT MOVE: the lower line at x 1.150 (the jaw's underside) to within 1 mm, and the muzzle tip's x.

USAGE  python3 core/head2.py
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


def profile(collar):
    os.environ['HCOLLAR'] = str(collar)
    importlib.reload(HH)
    net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
    top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
    bot = np.where(m.any(1), ZS[np.argmax(m, 1)], np.nan)
    print('  built HCOLLAR=%s' % collar)
    return top, bot


t1, b1 = profile(1.0)
t0, b0 = profile(0.0)
print('\n  x mm | top collar ON | top collar OFF | drop | lower ON | lower OFF')
for i in range(0, XS.size, 10):
    print('  %5.0f | %13.1f | %14.1f | %+5.1f | %8.1f | %9.1f'
          % (1000 * XS[i], 1000 * t1[i], 1000 * t0[i], 1000 * (t1[i] - t0[i]), 1000 * b1[i], 1000 * b0[i]))
i9 = int(np.argmin(np.abs(XS - 0.900)))
neck = t1[0]
print('\n  peak: collar ON %.1f at x %.3f (%.1f above the neck line %.1f) | OFF %.1f (%.1f above)'
      % (1000 * t1[i9], XS[i9], 1000 * (t1[i9] - neck), 1000 * neck, 1000 * t0[i9], 1000 * (t0[i9] - t0[0])))
print('  drop at x 0.900: %.1f mm (P1 asks 30-45): %s'
      % (1000 * (t1[i9] - t0[i9]), 'HOLDS' if 0.030 <= (t1[i9] - t0[i9]) <= 0.045 else 'REFUTED'))
m = XS >= 1.100
print('  beyond x 1.100: largest |drop| %.1f mm over %d stations (P2 asks 2.0): %s'
      % (1000 * np.nanmax(np.abs(t1[m] - t0[m])), int(m.sum()),
         'HOLDS' if np.nanmax(np.abs(t1[m] - t0[m])) <= 0.002 else 'REFUTED'))
i15 = int(np.argmin(np.abs(XS - 1.150)))
print('  CONTROL lower line at x 1.150: %.1f vs %.1f (moved %.1f mm, asks <= 1.0)'
      % (1000 * b1[i15], 1000 * b0[i15], 1000 * abs(b1[i15] - b0[i15])))
for c in (1.0, 0.0):
    os.environ['HCOLLAR'] = str(c); importlib.reload(HH)
    d, w, n = HH.head_section(np.array([0.0, 0.1, 0.2, 0.32, 0.5, 1.0]))
    print('  ANALYTIC head_section HCOLLAR=%s  dep mm %s' % (c, np.round(1000 * d, 1)))
    print('                                    wid mm %s' % np.round(1000 * w, 1))
