"""The stop instrument, fixed and VALIDATED before it is used on a changed body.

head7's detector fired at x 0.935 on the poll's own fall and reported a 300 mm muzzle - a detector that can fire before
the feature it is looking for reports the wrong feature. This script replaces it with a definition of a stop that says
what a stop IS, and then proves the detector fires when it must and stays quiet when it must, on synthetic profiles
whose answers are known by construction, before it is pointed at the body.

THE DEFINITION, which is the thing being tested as much as the code: a STOP is where a steep forehead meets a FLATTER
muzzle plane. The stop is the first station forward of the profile's steepest station where the slope falls to at or
below the forehead's own slope MINUS 0.3 - the muzzle must be FLATTER than the forehead, which is what a stop means -
AND stays there for at least 40 mm. A profile whose forward slope settles ABOVE the
forehead's has no stop, however sharp its knee: the muzzle is then steeper than the forehead, which is a wedge, not a
stop. The forehead's slope is passed in explicitly, because on the body the profile starts on the NECK
and the first 60 mm of it are the poll's rise, not a forehead - a window that travels with the data reports the data's
first feature, which is the same mistake in a new place.

PREDICTION, written before the run:
 P1. On a synthetic profile built WITH a stop (forehead 0.8, knee at x 0.200, muzzle 0.3) the detector fires AT THE
     KNEE, within 10 mm of x 0.200 - not at the forehead's own steepest station.
 P2. On a synthetic profile built WITHOUT a stop (same knee, muzzle at 1.2, steeper than the forehead) it does not
     fire: the case that fooled head7.
 P3. On the body as built (skin_horse, h = 0.010, FILLET 0.75, HCOLLAR_D 0.040) it does not fire, with the forehead
     taken as x 1.000-1.060, and the numbers behind that printed: the forehead's mean slope, the steepest station, and
     the forward plateau's mean slope.
 WHAT MUST NOT MOVE: the profile must reproduce head7's top line at the stations it prints (x 1.000 1740.0,
     x 1.100 1666.0, x 1.200 1488.0, tip x 1.235 top 1442.0 mm at the 2 mm grid).

USAGE  python3 core/head8.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S


def slope_of(xs, top, k=2):
    s = np.full(xs.size, np.nan)
    for i in range(k, xs.size - k):
        if np.isfinite(top[i + k]) and np.isfinite(top[i - k]):
            s[i] = (top[i - k] - top[i + k]) / (xs[i + k] - xs[i - k])
    return s


def detect(xs, top, fore, fwd_min=0.040, tol=0.3):
    """A stop is where the slope falls to the forehead's own level and STAYS. Returns a dict of everything it used."""
    s = slope_of(xs, top)
    ok = np.isfinite(s)
    fm = ok & (xs >= fore[0]) & (xs <= fore[1])
    s_fore = float(np.mean(s[fm])) if fm.any() else float('nan')
    if not ok.any():
        return dict(fired=False, stop_x=None, s_fore=s_fore, s_max=float('nan'), x_max=float('nan'), s_plateau=float('nan'))
    i_max = int(np.nanargmax(np.where(ok, s, -np.inf)))
    s_max, x_max = float(s[i_max]), float(xs[i_max])
    fwd = ok & (xs >= x_max + fwd_min)
    s_plateau = float(np.mean(s[fwd])) if fwd.any() else float('nan')
    thr = s_fore - tol
    stop_x = None
    for i in range(i_max, xs.size):                      # the first crossing AFTER the steepest station
        if not ok[i] or s[i] > thr:
            continue
        run = ok[i:] & (xs[i:] <= xs[i] + fwd_min)
        if np.all(s[i:][run] <= thr):
            stop_x = float(xs[i]); break
    return dict(fired=stop_x is not None, stop_x=stop_x, s_fore=s_fore, s_max=s_max, x_max=x_max, s_plateau=s_plateau)


def report(tag, r):
    print('  %-22s forehead %.2f | steepest %.2f at x %.3f | forward plateau %.2f | STOP %s'
          % (tag, r['s_fore'], r['s_max'], r['x_max'], r['s_plateau'],
             ('at x %.3f' % r['stop_x']) if r['fired'] else 'not detected'))


print('PART A - the detector validated on profiles whose answer is known by construction')
xs = np.arange(0.000, 0.4001, 0.005)
top_stop = np.where(xs < 0.200, 1.800 - 0.8 * xs, 1.800 - 0.8 * 0.200 - 0.3 * (xs - 0.200))
top_wedge = np.where(xs < 0.200, 1.800 - 0.8 * xs, 1.800 - 0.8 * 0.200 - 1.2 * (xs - 0.200))
r1 = detect(xs, top_stop, fore=(0.000, 0.060))
r2 = detect(xs, top_wedge, fore=(0.000, 0.060))
report('synthetic WITH stop', r1)
report('synthetic WEDGE', r2)
print('  P1 %s' % ('HOLDS' if (r1['fired'] and abs(r1['stop_x'] - 0.200) <= 0.010) else 'REFUTED'))
print('  P2 %s' % ('HOLDS' if not r2['fired'] else 'REFUTED'))

print('\nPART B - the body as built')
XS = np.arange(0.850, 1.2501, 0.005); ZS = np.arange(1.150, 1.8001, 0.002)
X, Z = np.meshgrid(XS, ZS, indexing='ij'); G = np.c_[X.ravel(), np.zeros(X.size), Z.ravel()]
net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
r3 = detect(XS, top, fore=(1.000, 1.060))
report('body as built', r3)
at = lambda x: 1000 * top[int(np.argmin(np.abs(XS - x)))]
print('  control stations: x 1.000 %.1f | x 1.100 %.1f | x 1.200 %.1f | tip top %.1f mm (head7: 1740.0 / 1666.0 / 1488.0 / 1442.0)'
      % (at(1.000), at(1.100), at(1.200), at(1.235)))
print('  P3 %s' % ('HOLDS' if not r3['fired'] else 'REFUTED'))
