"""Defect entry 4: THE WITHERS NOTCH. Is the dip in the top line the fillet's doing or the sections'?

The defect as written: "Where the neck leaves the body there is a deep concave dip on the top line, and the neck
reads as a tube socketed into the barrel rather than as a continuation of it. Visible as a hard change of
direction in the silhouette at the shoulder."

Instrument: the TOP LINE - the outermost z where the field is inside, every 10 mm in x from 0.40 to 1.00. The
first run of this file read it at y = 0 (the mid-plane) and that was the WRONG NOUN: a side view shows the
SILHOUETTE, which is the outermost z over ALL y, and the mid-plane is a different surface. The file now takes the
maximum over nine y values from -0.100 to +0.100, so the number is the silhouette's top line. No mesh, no cell
size. (The mid-plane profile is kept in the log beside it, because it is what the first run printed.)

PREDICTION, written before the run:
 P1. The top line has a LOCAL MINIMUM between two local maxima in this range at the scene's FILLET 0.75, and its
     depth (the lower maximum minus the minimum) is at least 3 mm. A dip smaller than the cell (10 mm) could not
     be what the render shows; a dip this instrument cannot see would send the search to the render path instead.
 P2. The dip is DEEPER at FILLET 0.0 (the sections' own union with no added material), by at least 2 mm. A notch
     is missing material, so removing the operator that adds material should deepen it; if the dip instead
     disappears at 0.0, the fillet is CREATING the notch and the entry has the wrong mechanism in it.
 P3. The top-line height 100 mm forward (on the neck) and 100 mm back (on the back) from the minimum does not move
     between the two settings. If it moves, the operator's footprint reaches the whole top line and the local
     comparison is not local.
 WHAT MUST NOT MOVE: the two flanking heights in P3, and the top line outside the junction at x 0.40 and x 1.00,
 which are body and neck and are not at a joint.

USAGE  python3 core/withers1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

XS = np.arange(0.400, 1.0001, 0.010)
ZS = np.arange(0.600, 1.9001, 0.002)


def build(fillet):
    net = S.Network(HH.bones(), h=0.010, fillet=fillet, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


YS9 = np.linspace(-0.100, 0.100, 9)


def topline(f, xs):
    """the SILHOUETTE, not the mid-plane: the outermost z over ALL y at each x"""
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


def analyse(tag, t):
    """local minima between local maxima; depth = min(neighbouring maxima) - minimum"""
    ok = np.isfinite(t)
    print('\n%s  (top line, mm; x every 10 mm)' % tag)
    rows = []
    for i in range(2, t.size - 2):
        if not ok[i]:
            continue
        if t[i] < t[i - 1] and t[i] <= t[i + 1]:
            j = i - 1
            while j > 0 and ok[j] and t[j - 1] > t[j]:
                j -= 1
            k = i + 1
            while k < t.size - 1 and ok[k] and t[k + 1] > t[k]:
                k += 1
            depth = 1000 * (min(t[j], t[k]) - t[i])
            rows.append((XS[i], 1000 * t[i], 1000 * t[j], XS[j], 1000 * t[k], XS[k], depth))
    if not rows:
        print('  no local minimum in the range - the top line is monotone where it was sampled')
        return None
    rows.sort(key=lambda r: -r[4])
    for (x, zt, za, xa, zb, xb, d) in rows[:4]:
        print('  minimum at x %.3f, top line %.1f mm, between maxima %.1f (x %.3f) and %.1f (x %.3f): depth %.1f mm'
              % (x, zt, za, xa, zb, xb, d))
    return rows[0]


print('THE WITHERS NOTCH: outermost z where the field is inside, y = 0, x 0.400-1.000 every 10 mm; FILLET 0.75 vs 0.0')
n75, n00 = build(0.75), build(0.0)
t75 = topline(n75.field, XS)
t00 = topline(n00.field, XS)
print('\n   x mm | top line 0.75 | top line 0.0 | difference')
for i, x in enumerate(XS):
    print('  %5.0f | %13.1f | %12.1f | %+9.1f'
          % (1000 * x, 1000 * t75[i] if np.isfinite(t75[i]) else float('nan'),
             1000 * t00[i] if np.isfinite(t00[i]) else float('nan'),
             1000 * (t75[i] - t00[i]) if (np.isfinite(t75[i]) and np.isfinite(t00[i])) else float('nan')))
a = analyse('FILLET 0.75', t75)
b = analyse('FILLET 0.0', t00)
if a and b:
    print('\n  deepest dip: %.1f mm at x %.3f (0.75) against %.1f mm at x %.3f (0.0)'
          % (a[6], a[0], b[6], b[0]))
    i = int(np.argmin(np.abs(XS - a[0])))
    for d in (-0.100, 0.100):
        j = int(np.argmin(np.abs(XS - (a[0] + d))))
        print('  flanking top line %+.0f mm from the minimum: %.1f / %.1f at 0.75 and %.1f / %.1f at 0.0  (must not move)'
              % (1000 * d, 1000 * t75[i], 1000 * t75[j], 1000 * t00[i], 1000 * t00[j]))
print('\n  ends of the range (not a joint, must not move): x 0.400 %.1f / %.1f ; x 1.000 %.1f / %.1f'
      % (1000 * t75[0], 1000 * t00[0], 1000 * t75[-1], 1000 * t00[-1]))
