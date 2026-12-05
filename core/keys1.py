"""keys1: the one key blend, named by its continuity order, with the jumps it cannot remove printed.

Three agents were hand-rolling a blend along u. core41 already has exactly one (PCHIP, in _interp_keys), and this module
exists so that a caller picks a mode by NAME and gets the number that mode costs, rather than writing a fourth.

THE MODES, and the trade is between continuity and overshoot - there is no free one:
  'linear'  C0  value continuous, the SLOPE steps at every key. The cheapest and the one that shows a kink.
  'pchip'   C1  value and slope continuous, the CURVATURE steps at every key. This is what core41.sweep_field's
                shape=keys already does. Monotone: it cannot overshoot the keys.
  'cubic2'  C2  value, slope and curvature continuous. NOT monotone: it can overshoot the key envelope, and the
                overshoot is reported in metres rather than left to be discovered in a render.

WHY A DENSE-KEY RATHER THAN A KERNEL CHANGE: sweep_field interpolates keys with PCHIP and that is a decision, not an
oversight. Handing it a DENSE resampling of the mode's curve makes its own C1 kinks negligible (measured, not assumed -
`residual_jump` reports what is left) and gives the caller the continuity it asked for without a second interpolation
inside the kernel. The cost is that the kernel then holds more keys, not a different blend.

USE
  K = keys1.section_keys(us, ws, hs, mode='cubic2')     -> pass straight to core41.sweep_field(shape=K)
  keys1.jumps(us, ws, mode='pchip')                     -> (value, slope, curvature) jump at every key
  keys1.residual_jump(us, ws, mode, dense)              -> what the kernel's PCHIP still kinks by after densification
  keys1.overshoot(us, ws, mode)                         -> metres beyond the key envelope (positive = outside)
  keys1.report(us, ws)                                  -> the table, all three modes

WHAT IT DOES NOT COVER: an outline whose POINT COUNT differs between keys (resample first - a silent resample hides a
mistake), a closed path (u wraps, so the end keys are not free), and any guarantee of monotonicity in 'cubic2'. The
second derivative is continuous; that is not the same as the shape being the one the caller drew.
"""
import numpy as np

MODES = ('linear', 'pchip', 'cubic2')
ORDER = {'linear': 0, 'pchip': 1, 'cubic2': 2}


def _interp(us, vals, u, mode):
    us = np.asarray(us, float); vals = np.asarray(vals, float); u = np.asarray(u, float)
    if mode not in MODES:
        raise ValueError('mode must be one of %s, got %r' % (list(MODES), mode))
    if mode == 'linear':
        return np.stack([np.interp(u, us, vals[:, j]) for j in range(vals.shape[1])], 1)
    from scipy.interpolate import PchipInterpolator
    if mode == 'pchip':
        return PchipInterpolator(us, vals, axis=0, extrapolate=True)(u)
    from scipy.interpolate import CubicSpline
    if len(us) < 3:
        return PchipInterpolator(us, vals, axis=0, extrapolate=True)(u)      # 2 keys: a line is already C2
    return CubicSpline(us, vals, axis=0, bc_type='natural', extrapolate=True)(u)


def _derivs(us, vals, mode, u, order):
    """The order-th derivative of the mode's curve at u, analytic where the interpolant offers it."""
    from scipy.interpolate import PchipInterpolator, CubicSpline
    us = np.asarray(us, float); vals = np.asarray(vals, float)
    if mode == 'linear':
        if order == 0:
            return _interp(us, vals, u, 'linear')
        if order == 1:                                                   # piecewise-constant slope
            d = np.diff(vals, axis=0) / np.diff(us)[:, None]
            i = np.clip(np.searchsorted(us, u, side='right') - 1, 0, len(d) - 1)
            return d[i]
        return np.zeros((len(np.atleast_1d(u)), vals.shape[1]))
    if mode == 'cubic2' and len(us) >= 3:
        f = CubicSpline(us, vals, axis=0, bc_type='natural', extrapolate=True)
    else:
        f = PchipInterpolator(us, vals, axis=0, extrapolate=True)
    for _ in range(order):
        f = f.derivative()
    return f(u)


def jumps(us, ws, mode='pchip', eps=1e-7):
    """The jump in value, slope and curvature ACROSS each interior key: f(k+eps) - f(k-eps) for each order.
    A mode's continuity order is the first order whose jump is not ~0, so this prints the mode's own definition."""
    us = np.asarray(us, float); ws = np.asarray(ws, float).reshape(len(us), -1)
    ks = us[1:-1]
    out = []
    for k in ks:
        row = []
        for order in (0, 1, 2):
            hi = _derivs(us, ws, mode, np.array([k + eps]), order)[0]
            lo = _derivs(us, ws, mode, np.array([k - eps]), order)[0]
            row.append(hi - lo)
        out.append(row)
    return ks, out


def overshoot(us, ws, mode='pchip', dense=2001):
    """Metres by which the curve leaves the key envelope: positive means it went above the largest key or below the
    smallest. 'pchip' and 'linear' are 0 by construction; 'cubic2' is not, and this is the number that pays for C2."""
    us = np.asarray(us, float); ws = np.asarray(ws, float).reshape(len(us), -1)
    u = np.linspace(us[0], us[-1], dense)
    f = _interp(us, ws, u, mode)
    return float(max(0.0, f.max() - ws.max()) + max(0.0, ws.min() - f.min()))


def section_keys(us, ws, hs=None, mode='pchip', outline=None, dense=201):
    """A key list for core41.sweep_field(shape=...): the mode's curve resampled at `dense` positions, so the kernel's
    own PCHIP has almost nothing left to bend. ws (and hs) are half-extents in metres; outline is the unit-space loop
    (default: a 96-point circle), the same at every key."""
    us = np.asarray(us, float); ws = np.asarray(ws, float).ravel()
    hs = ws.copy() if hs is None else np.asarray(hs, float).ravel()
    if outline is None:
        th = np.linspace(0, 2 * np.pi, 96, endpoint=False)
        outline = np.stack([np.cos(th), np.sin(th)], 1)
    outline = np.asarray(outline, float)
    if outline.shape != (len(outline), 2):
        raise ValueError('outline must be (m,2), got %s' % (outline.shape,))
    u = np.linspace(us[0], us[-1], int(dense))
    w = _interp(us, ws[:, None], u, mode)[:, 0]
    h = _interp(us, hs[:, None], u, mode)[:, 0]
    return [(float(u[i]), outline, float(w[i]), float(h[i])) for i in range(len(u))]


def residual_jump(us, ws, mode='cubic2', dense=201):
    """What the KERNEL's PCHIP still kinks by after densification: the largest slope jump of the dense key list.
    This is the honest limit of the dense-key route - it makes the kink small, it does not remove it."""
    K = section_keys(us, ws, mode=mode, dense=dense)
    uu = np.array([k[0] for k in K]); ww = np.array([[k[2], k[3]] for k in K])
    _, j = jumps(uu, ww, 'pchip')
    return float(max(abs(r[1]).max() for r in j)) if j else 0.0


def report(us, ws):
    """The table, so a caller picks a mode from numbers rather than from a name."""
    us = np.asarray(us, float); ws = np.asarray(ws, float).ravel()
    print('keys at u = %s   w = %s mm' % (' '.join('%.3f' % k for k in us), ' '.join('%.1f' % (1e3 * v) for v in ws)))
    print('%-8s %-4s %-34s %-14s %s' % ('mode', 'ord', 'jumps across each key (value m / slope / curvature)', 'overshoot mm', 'residual slope kink after dense keys'))
    for m in MODES:
        ks, j = jumps(us, ws, m)
        cell = '  '.join('%.0e/%.1e/%.2f' % (r[0][0], r[1][0], r[2][0]) for r in j)
        print('%-8s C%-3d %-34s %-14.4f %.2e' % (m, ORDER[m], cell, 1e3 * overshoot(us, ws, m), residual_jump(us, ws, m)))
