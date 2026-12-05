"""A size read off an extracted mesh, with the phase that decides it printed beside it.

WHY. An extracted footprint is phase-dependent: at one h, moving the grid by fractions of a cell
moved a hoof sole's footprint by 23.5 x 30.9 mm at h=0.010 and by 7.2 x 7.0 mm at h=0.005
(LOG_skinning.md, core/phase1.py). So a single extraction is one sample of a spread, not a size.

WHAT THIS DOES. Extracts the same feature at several grid offsets, measures each, and prints ALL
the readings, the mean, the spread and the tolerance - never a mean on its own, because a mean
without its spread is a single reading wearing a better number's clothes. The tolerance IS the
measured spread at the cell in use, so the gate's own input is on the line.

IT CHANGES HOW A SIZE CHECK CALLS mesh_extract AND NOTHING ABOUT mesh_extract, so it needs no
merge inside a function other agents depend on.
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12 as C12

OFFSETS = (0.0, 0.25, 0.50, 0.75)          # fractions of one cell


def measure(field, lo, hi, h, zcut, offset_frac):
    """Footprint of the material below zcut, extracted on a grid translated by offset_frac cells."""
    off = np.array([offset_frac * h, 0.3 * offset_frac * h, 0.7 * offset_frac * h])
    V, F, _ = C12.mesh_extract(field, np.asarray(lo, float) + off, np.asarray(hi, float) + off, h=h, coarse=4)
    m = V[:, 2] < zcut
    if not m.any():
        return None
    P = V[m]
    return 1000 * (P[:, 0].max() - P[:, 0].min()), 1000 * (P[:, 1].max() - P[:, 1].min())


def size_with_phase(field, lo, hi, h, zcut, offsets=OFFSETS, label=''):
    rows = []
    for f_ in offsets:
        r = measure(field, lo, hi, h, zcut, f_)
        if r is not None:
            rows.append((f_, r[0], r[1]))
    if not rows:
        print('%s: nothing in frame at h=%.4f' % (label, h))
        return None
    a = np.array([[r[1], r[2]] for r in rows])
    mean = a.mean(0); spread = a.max(0) - a.min(0)
    print('%s at h=%.4f, %d offsets:' % (label, h, len(rows)))
    for f_, fa, ac in rows:
        print('   offset %.2f cell   fore-aft %6.1f   across %6.1f' % (f_, fa, ac))
    print("   MEAN %.1f x %.1f mm   SPREAD %.1f x %.1f mm   TOLERANCE = the spread (the gate's input)" % (mean[0], mean[1], spread[0], spread[1]))
    return dict(mean=mean, spread=spread, rows=rows)


if __name__ == '__main__':
    import skin1 as S, skin_horse as HH
    CO = np.array([0.0, 0.0, 0.110]); SO = np.array([0.020, 0.0, 0.004])
    G = (np.zeros(3), np.array([0.0, 0.0, -1.0]))
    print('the hoof sole; the field itself reads 150.0 x 133.0 mm at z = 0.5 mm')
    for h in (0.010, 0.005, 0.0035):
        net = S.Network([S.Bone('hoof', [CO, SO], HH.hoof_section, up=(0, 1, 0), cap='flat', cap_plane=G)], h=h)
        f = net.fields[0]
        size_with_phase(f, f.bmin, f.bmax, h, 0.0015, label='hoof sole')


def exact_span(field, z, lo, hi, sample=0.0005, bis_tol=1e-6):
    """The footprint's four extremes found by BISECTION on the field, not by taking the outermost sample.

    A field is exact at a point; a boundary is where the field changes sign, and if that boundary is
    found by sampling it is quantised to the sample spacing and carries that grid's phase. Here the
    coarse grid only says WHERE to look; every extreme is then bisected to bis_tol in metres.

    Returns (fore-aft mm, across mm, the sample grid's answer, the bisection tolerance in mm).
    """
    y0 = lo if y0 is None else y0
    y1 = hi if y1 is None else y1
    xs = np.arange(lo, hi, sample); ys = np.arange(y0, y1, sample)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    ins = (np.asarray(field(np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)])).ravel() < 0).reshape(X.shape)
    if not ins.any():
        return None
    ii, jj = np.nonzero(ins)
    grid = (1000 * (xs[ii.max()] - xs[ii.min()]), 1000 * (ys[jj.max()] - ys[jj.min()]))

    def bisect(axis, fixed_val, a, b):
        for _ in range(80):
            mid = 0.5 * (a + b)
            p = np.array([mid, fixed_val, z]) if axis == 0 else np.array([fixed_val, mid, z])
            v = float(np.asarray(field(p[None, :])).ravel()[0])
            if v < 0:
                a = mid
            else:
                b = mid
            if abs(b - a) < bis_tol:
                break
        return 0.5 * (a + b)

    def extreme(axis, sign, arg):
        """Walk the other coordinate over +/-2 mm about the coarse extreme and keep the furthest."""
        other = ys if axis == 0 else xs
        o0 = other[arg]
        best = None
        for o in np.arange(o0 - 0.002, o0 + 0.002 + 1e-12, 0.0001):
            inside_pt = (xs[ii.max()] if sign > 0 else xs[ii.min()]) if axis == 0 else (ys[jj.max()] if sign > 0 else ys[jj.min()])
            far = inside_pt + sign * 3 * sample
            p = np.array([far, o, z]) if axis == 0 else np.array([o, far, z])
            if float(np.asarray(field(p[None, :])).ravel()[0]) < 0:
                continue
            r = bisect(axis, o, inside_pt, far)
            if best is None or (sign > 0 and r > best) or (sign < 0 and r < best):
                best = r
        return best

    xmax = extreme(0, +1, jj[np.argmax(xs)])
    xmin = extreme(0, -1, jj[np.argmin(xs)])
    ymax = extreme(1, +1, ii[np.argmax(ys)])
    ymin = extreme(1, -1, ii[np.argmin(ys)])
    return (1000 * (xmax - xmin), 1000 * (ymax - ymin), grid, 1000 * bis_tol)


def exact_span2(field, z, lo, hi, sample=0.0005, bis_tol=1e-6, passes=3, y0=None, y1=None):
    """The footprint's extremes, with the sweep window tied to the coarse spacing and iterated.

    exact_span's perpendicular sweep was a FIXED +/-2 mm, so the second stage could not see the true
    extreme when the first stage's error was bigger than that window - five coarse spacings gave five
    answers (91.541, 91.099, 90.426, 88.690, 91.138 mm). A TWO-STAGE METHOD INHERITS THE FIRST
    STAGE'S ERROR UNLESS THE SECOND STAGE'S WINDOW COVERS IT.

    Here the window starts at the coarse spacing and the pass is repeated, re-pointing from the
    previous answer, until two successive answers agree to 0.01 mm. The last movement IS the
    residual, and it is returned so a caller can print it.
    """
    y0 = lo if y0 is None else y0
    y1 = hi if y1 is None else y1
    xs = np.arange(lo, hi, sample); ys = np.arange(y0, y1, sample)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    ins = (np.asarray(field(np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)])).ravel() < 0).reshape(X.shape)
    if not ins.any():
        return None
    ii, jj = np.nonzero(ins)
    grid = (1000 * (xs[ii.max()] - xs[ii.min()]), 1000 * (ys[jj.max()] - ys[jj.min()]))

    def inside(p):
        return float(np.asarray(field(np.asarray(p, float)[None, :])).ravel()[0]) < 0

    def bisect(axis, fixed_val, a, b):
        for _ in range(80):
            mid = 0.5 * (a + b)
            p = np.array([mid, fixed_val, z]) if axis == 0 else np.array([fixed_val, mid, z])
            if inside(p):
                a = mid
            else:
                b = mid
            if abs(b - a) < bis_tol:
                break
        return 0.5 * (a + b)

    def extreme(axis, sign, start_other, window):
        best = None
        for o in np.arange(start_other - window, start_other + window + 1e-12, max(window / 40.0, 1e-5)):
            if axis == 0:
                edge = xs[ii.max()] if sign > 0 else xs[ii.min()
                                                        ]
            else:
                edge = ys[jj.max()] if sign > 0 else ys[jj.min()]
            far = edge + sign * max(3 * sample, window)
            p = np.array([far, o, z]) if axis == 0 else np.array([o, far, z])
            if inside(p):
                continue
            r = bisect(axis, o, edge, far)
            if best is None or (sign > 0 and r > best) or (sign < 0 and r < best):
                best = r
        return best

    res = {}
    for name, axis, sign, arg in (('xmax', 0, +1, jj[np.argmax(xs)]), ('xmin', 0, -1, jj[np.argmin(xs)]),
                                  ('ymax', 1, +1, ii[np.argmax(ys)]), ('ymin', 1, -1, ii[np.argmin(ys)])):
        other = ys if axis == 0 else xs
        start = other[arg]
        prev = None
        for k in range(passes):
            window = max(sample * (4 ** k), sample)
            cur = extreme(axis, sign, start, window)
            if cur is None:
                break
            if prev is not None and abs(cur - prev) < 1e-5:
                break
            prev = cur; start = cur
        res[name] = cur
        res[name + '_move_mm'] = 0.0 if prev is None else abs(cur - prev) * 1000
    return dict(fore_aft=1000 * (res['xmax'] - res['xmin']), across=1000 * (res['ymax'] - res['ymin']),
                grid=grid, residual_mm=max(res['xmax_move_mm'], res['xmin_move_mm'], res['ymax_move_mm'], res['ymin_move_mm']))
