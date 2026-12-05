"""Defect entry 4, the half that withers1 could not measure: THE BEND, as a slope.

withers1 prints HEIGHTS and refuted the dip. The other sentence of entry 4 - "a hard change of direction in the
silhouette at the shoulder" - is a SLOPE, and a height instrument cannot say whether a slope changes hard. This
script reads the same silhouette top line (outermost z over nine y values from -0.100 to +0.100, every 10 mm in x
from 0.400 to 1.000) and differentiates it: s(x) = dh/dx by central differences, then the change in s over a 20 mm
window, |s(x+10mm) - s(x-10mm)|. That window is the smallest span this sampling can speak about, and it is stated
so the number has its width.

PREDICTION, written before the run:
 P1. At the scene's FILLET 0.75 the largest 20 mm slope change lies in x 0.460-0.560, where the top line leaves its
     flat 1588.0 mm, and it is at least 0.20 (0.20 m of height per m of x, about 11 degrees).
 P2. At FILLET 0.0 the largest 20 mm slope change is at least 1.5 times the 0.75 value. The unpinned top line has
     a 20.0 mm dip at x 0.460, so it turns down and back up inside 100 mm and its slopes change sign twice.
 P3. Beyond x 0.600 the two slope profiles agree to within 0.02 at every station, because withers1 found the two
     top lines identical to 0.0 mm from x 0.540 forward.
 WHAT MUST NOT MOVE: the plateau height 1588.0 mm over x 0.400-0.480 at the scene's setting, and the top line
 beyond x 0.540 where the two settings agreed to 0.0 mm.

USAGE  python3 core/bend1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

XS = np.arange(0.400, 1.0001, 0.010)
ZS = np.arange(0.600, 1.9001, 0.002)
YS9 = np.linspace(-0.100, 0.100, 9)


def build(fillet):
    net = S.Network(HH.bones(), h=0.010, fillet=fillet, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def topline(f, xs):
    out = np.full(xs.size, np.nan)
    for i, x in enumerate(xs):
        best = np.nan
        for y in YS9:
            G = np.c_[np.full(ZS.size, x), np.full(ZS.size, y), ZS]
            m = np.asarray(f(G)).ravel() < 0
            if m.any():
                z = ZS[m].max()
                best = z if not np.isfinite(best) else max(best, z)
        out[i] = best
    return out


def slope(h):
    s = np.full(h.size, np.nan)
    for i in range(1, h.size - 1):
        if np.isfinite(h[i - 1]) and np.isfinite(h[i + 1]):
            s[i] = (h[i + 1] - h[i - 1]) / (XS[i + 1] - XS[i - 1])
    return s


def bend(s, w=1):
    """change in slope over a window of w stations either side, per station"""
    d = np.full(s.size, np.nan)
    for i in range(w, s.size - w):
        if np.isfinite(s[i - w]) and np.isfinite(s[i + w]):
            d[i] = abs(s[i + w] - s[i - w])
    return d


print('THE BEND: slope of the silhouette top line, dh/dx, and its change over 20 mm; FILLET 0.75 vs 0.0')
n75, n00 = build(0.75), build(0.0)
h75 = topline(n75.field, XS)
h00 = topline(n00.field, XS)
s75, s00 = slope(h75), slope(h00)
d75, d00 = bend(s75), bend(s00)

print('\n   x mm | top 0.75 | top 0.0 | slope 0.75 | slope 0.0 | bend 0.75 | bend 0.0')
for i, x in enumerate(XS):
    if 0.380 <= x <= 0.660:
        print('  %5.0f | %8.1f | %7.1f | %10.3f | %9.3f | %9.3f | %8.3f'
              % (1000 * x, 1000 * h75[i], 1000 * h00[i], s75[i], s00[i], d75[i], d00[i]))

i75 = int(np.nanargmax(d75)); i00 = int(np.nanargmax(d00))
print('\n  largest 20 mm slope change at 0.75: %.3f at x %.3f  (top line there %.1f mm)'
      % (d75[i75], XS[i75], 1000 * h75[i75]))
print('  largest 20 mm slope change at 0.0 : %.3f at x %.3f  (top line there %.1f mm)'
      % (d00[i00], XS[i00], 1000 * h00[i00]))
print('  ratio 0.0 / 0.75: %.2f' % (d00[i00] / d75[i75] if d75[i75] else float('nan')))

m = XS > 0.600
print('\n  beyond x 0.600: largest |slope difference| between settings %.3f over %d stations (P3 asks for 0.02)'
      % (np.nanmax(np.abs(s75[m] - s00[m])), int(m.sum())))
print('  plateau x 0.400-0.480 at 0.75: %s (P must-not-move asks for 1588.0 flat)'
      % ', '.join('%.1f' % (1000 * v) for v in h75[XS <= 0.481]))
print('  sign changes of slope at 0.75: %d ; at 0.0: %d'
      % (int(np.nansum(np.sign(np.diff(s75[np.isfinite(s75)])) != 0)),
         int(np.nansum(np.sign(np.diff(s00[np.isfinite(s00)])) != 0))))
