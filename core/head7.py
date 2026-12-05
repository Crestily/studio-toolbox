"""Entry 2 (b), the muzzle as a LENGTH rather than a profile.

head1 measured the muzzle's END (a 28.0 mm fall over the last 20 mm, a rounded nose, not a flat cap) and could not say
anything about its LENGTH, which is what "blunt" is about. This script measures the length: where the head's top line
stops being the forehead and becomes the muzzle (the STOP), how long the muzzle is from there to the tip, and what
fraction of the poll-to-tip length that is. Two settings of one knob are not involved - this is the body as built.

Method, so the number can be re-run: the top line at y = 0 on a 2 mm z grid at 5 mm in x, its slope over a 20 mm
baseline (x-10 mm to x+10 mm), and the STOP defined as the FIRST station, forward of the poll, where that slope reaches
1.0 (45 degrees). The muzzle is everything forward of the stop. The tip is the last station with material.

PREDICTION, written before the run:
 P1. The stop is between x 1.080 and 1.120, i.e. the face turns within 20-40 mm of the head bone's third node.
 P2. The muzzle is 120-150 mm long and is 36-45 per cent of the poll-to-tip length.
 P3. Forward of the stop the top line's slope is at least 1.2 (50 degrees) at every station, i.e. the muzzle's top is
     a steep face rather than a shallow one - which is the geometric content of "blunt" if it is real.
 WHAT MUST NOT MOVE: nothing is changed by this run; the two controls are printed so a later change can be checked
     against them - the poll's top at x 0.900 and the jaw's underside at x 1.150.

A NOTE ON WHAT THIS DOES NOT SETTLE: whether 36-45 per cent is too much for a horse is a claim about a real animal and
needs a named source, not my memory. This script measures the body; the comparison is a separate step with its source.

USAGE  python3 core/head7.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

XS = np.arange(0.850, 1.2501, 0.005); ZS = np.arange(1.150, 1.8001, 0.002)
X, Z = np.meshgrid(XS, ZS, indexing='ij'); G = np.c_[X.ravel(), np.zeros(X.size), Z.ravel()]
net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
bot = np.where(m.any(1), ZS[np.argmax(m, 1)], np.nan)
print('BODY skin_horse, h = 0.010, FILLET 0.75, HCOLLAR_D 0.040 (as built) | window x %.3f-%.3f m at 5 mm, '
      'z %.3f-%.3f m at 2 mm, y = 0' % (XS[0], XS[-1], ZS[0], ZS[-1]))

k = 2  # +-10 mm baseline
slope = np.full(XS.size, np.nan)
for i in range(k, XS.size - k):
    dx = XS[i + k] - XS[i - k]
    if np.isfinite(top[i + k]) and np.isfinite(top[i - k]):
        slope[i] = (top[i - k] - top[i + k]) / dx     # positive = falling forward
ip = int(np.argmin(np.abs(XS - 0.900)))
tip_i = int(np.nanmax(np.where(np.isfinite(top), np.arange(XS.size), -1)))
print('\n  x mm | top mm | slope | zmin mm')
for i in range(int(np.argmin(np.abs(XS - 1.000))), tip_i + 1, 4):
    print('  %5.0f | %6.1f | %5.2f | %6.1f' % (1000 * XS[i], 1000 * top[i], slope[i], 1000 * bot[i]))

stop = next((i for i in range(ip, tip_i) if np.isfinite(slope[i]) and slope[i] >= 1.0), None)
print('\nRESULT')
if stop is None:
    print('  P1 REFUTED - no station forward of the poll reaches a slope of 1.0')
else:
    muz = XS[tip_i] - XS[stop]; head = XS[tip_i] - XS[ip]
    print('  P1 stop at x %.3f (asks 1.080-1.120): %s' % (XS[stop], 'HOLDS' if 1.080 <= XS[stop] <= 1.120 else 'REFUTED'))
    print('  P2 muzzle %.1f mm of a %.1f mm poll-to-tip head = %.1f per cent (asks 120-150 mm and 36-45): %s'
          % (1000 * muz, 1000 * head, 100.0 * muz / head,
             'HOLDS' if (0.120 <= muz <= 0.150 and 0.36 <= muz / head <= 0.45) else 'REFUTED'))
    sl = slope[stop:tip_i]
    sl = sl[np.isfinite(sl)]
    print('  P3 forward of the stop: slope min %.2f median %.2f max %.2f, %d of %d stations at or above 1.2 (asks all): %s'
          % (sl.min(), np.median(sl), sl.max(), int((sl >= 1.2).sum()), sl.size,
             'HOLDS' if (sl >= 1.2).all() else 'REFUTED'))
print('  CONTROLS: poll top at x 0.900 %.1f mm | jaw underside at x 1.150 %.1f mm | tip at x %.3f (top %.1f mm)'
      % (1000 * top[ip], 1000 * bot[int(np.argmin(np.abs(XS - 1.150)))], XS[tip_i], 1000 * top[tip_i]))
