"""Defect entry 4's last open clause: does the neck read as a tube socketed into the barrel because its WIDTH steps?

The top line was refuted as a dip and measured as an 11.3 degree ramp. The other reading of "the neck reads as a
tube socketed into the barrel" is a step in WIDTH: a narrow tube meeting a wide barrel with a short transition. This
script measures the body's width where it is widest at each x - the maximum y-extent over a set of z levels from
1.00 to 1.70 m - every 10 mm in x from 0.300 to 0.950, at FILLET 0.75 against 0.0. That is the silhouette seen from
above, which is the view in which a socketed tube shows.

PREDICTION, written before the run:
 P1. The widest width falls from at least 250 mm on the barrel (x <= 0.35) to under 160 mm on the neck (x >= 0.60),
     and the fall happens over less than 100 mm of x. If the fall takes longer than that, the neck is not a socket
     and this clause of the entry is refuted too.
 P2. At FILLET 0.0 the largest 20 mm change in width is LARGER than at 0.75 - the fillet softens the step, so
     removing it should sharpen it. If the two agree, the step is the sections' and no fillet setting moves it.
 P3. Beyond x 0.750 the two width profiles agree to within 2 mm at every station: the operator's footprint does not
     reach the neck proper.
 WHAT MUST NOT MOVE: the barrel's widest width at x = 0.000 and at x = 0.300, which are body and not a joint.

USAGE  python3 core/neck1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

XS = np.arange(0.300, 0.9501, 0.010)
YS = np.arange(0.0, 0.3001, 0.005)
ZL = np.arange(1.000, 1.7001, 0.050)


def build(fillet):
    net = S.Network(HH.bones(), h=0.010, fillet=fillet, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def widths(f, xs):
    """max y-extent over the z levels, and the z where it happens, at each x"""
    w = np.full(xs.size, np.nan); zc = np.full(xs.size, np.nan)
    for i, x in enumerate(xs):
        best = np.nan; bz = np.nan
        for z in ZL:
            G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, z)]
            m = np.asarray(f(G)).ravel() < 0
            if m.any():
                v = np.ptp(YS[m])
                if not np.isfinite(best) or v > best:
                    best, bz = v, z
        w[i], zc[i] = 1000 * best, bz
    return w, zc


print('NECK WIDTH: widest y-extent over z 1.00-1.70 m, every 10 mm in x; FILLET 0.75 vs 0.0 (mm)')
n75, n00 = build(0.75), build(0.0)
w75, z75 = widths(n75.field, XS)
w00, z00 = widths(n00.field, XS)
print('\n   x mm | width 0.75 | at z | width 0.0 | at z | difference')
for i, x in enumerate(XS):
    if 0.30 <= x <= 0.78:
        print('  %5.0f | %10.1f | %4.2f | %9.1f | %4.2f | %+9.1f'
              % (1000 * x, w75[i], z75[i], w00[i], z00[i], w75[i] - w00[i]))

d75 = np.array([abs(w75[i + 2] - w75[i - 2]) if (i >= 2 and i < w75.size - 2) else np.nan for i in range(w75.size)])
d00 = np.array([abs(w00[i + 2] - w00[i - 2]) if (i >= 2 and i < w00.size - 2) else np.nan for i in range(w00.size)])
i75 = int(np.nanargmax(d75)); i00 = int(np.nanargmax(d00))
print('\n  largest 40 mm change: %.1f mm at x %.3f (0.75) ; %.1f mm at x %.3f (0.0) ; ratio %.2f'
      % (d75[i75], XS[i75], d00[i00], XS[i00], d00[i00] / d75[i75] if d75[i75] else float('nan')))
print('  barrel (x <= 0.35): widest %.1f at x %.3f (0.75), %.1f (0.0)'
      % (np.nanmax(w75[XS <= 0.351]), XS[np.nanargmax(np.where(XS <= 0.351, w75, np.nan))], np.nanmax(w00[XS <= 0.351])))
print('  neck (x >= 0.60):   widest %.1f (0.75), %.1f (0.0)' % (np.nanmax(w75[XS >= 0.599]), np.nanmax(w00[XS >= 0.599])))
m = XS >= 0.749
print('  beyond x 0.750: largest |difference| %.1f mm over %d stations (P3 asks for 2.0)'
      % (np.nanmax(np.abs(w75[m] - w00[m])), int(m.sum())))
lo = np.nanmax(w75[XS <= 0.351]); hi = np.nanmax(w75[XS >= 0.599])
band = XS[(w75 < lo - 5) & (w75 > hi + 5)]
print('  transition band (width between %.1f - 5 and %.1f + 5): %s'
      % (lo, hi, ('x %.3f to %.3f, %.1f mm wide' % (band.min(), band.max(), 1000 * (band.max() - band.min()))) if band.size else 'none'))
