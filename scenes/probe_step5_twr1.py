"""Close the terrace-step question: the step is not SETBACK, it is SETBACK minus the drum taper, and the scene's own formula
says so. This compares the measured equivalent radius with the radius the scene's formula declares at the same height, so the
shape factor between the two definitions is measured rather than assumed.

The formula, from twr1.py: r(u) = (interp(R_KEYS,u)*H - SETBACK*k + SETBACK) * (1 - DRUM_TAPER*frac), k = terraces passed.
Across a terrace that gives r_below - r_above = SETBACK - DRUM_TAPER*r_scale + small k terms, NOT SETBACK.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
E = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
za, zb = V[E[:, 0], 2], V[E[:, 1], 2]
H, FLOORS, TERRACE_EVERY, TERRACES = 120.0, 32, 8, 4
R_TERRACE = (14.5,) * 8; DRUM_TAPER = 0.05; SETBACK = 2.20
R_KEYS = tuple(sorted([(0.0, R_TERRACE[0] / H * 1.01)] + [(TERRACE_EVERY * (k + 1) / FLOORS, R_TERRACE[k] / H) for k in range(TERRACES - 1)]))
def r_scene(u):
    k = min(TERRACES, int(u * FLOORS // TERRACE_EVERY))
    frac = min(1.0, max(0.0, (u * FLOORS - k * TERRACE_EVERY) / TERRACE_EVERY))
    return (float(np.interp(u, [a for a, _ in R_KEYS], [b for _, b in R_KEYS])) * H - SETBACK * k + SETBACK) * (1.0 - DRUM_TAPER * frac)
def req(zz):
    m = (za - zz) * (zb - zz) < 0
    t = (zz - za[m]) / (zb[m] - za[m])
    P = V[E[m, 0], :2] + t[:, None] * (V[E[m, 1], :2] - V[E[m, 0], :2])
    th = np.arctan2(P[:, 1], P[:, 0]); Q = P[np.argsort(th)]
    x, y = Q[:, 0], Q[:, 1]
    A = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    return float(np.sqrt(A / np.pi))
print('[step5] z      R_eq measured   r from the scene formula   ratio')
ratios = []
for zz in (10.0, 20.0, 27.0, 45.0, 55.0, 75.0, 85.0, 105.0, 112.0):
    R = req(zz); rs = r_scene(zz / H); ratios.append(R / rs)
    print('[step5] %5.1f     %.4f           %.4f                    %.4f' % (zz, R, rs, R / rs))
ratios = np.array(ratios)
print('[step5] shape factor R_eq / r_scene: median %.4f, spread %.4f..%.4f' % (np.median(ratios), ratios.min(), ratios.max()))
for zt, zp, meas in ((30.0, 31.25, 1.5493), (60.0, 63.00, 1.6474), (90.0, 93.00, 1.7702)):
    # the scene's step is at u = zt/H, NOT at the height where the mesh shows it; evaluate either side of the scene's own
    # discontinuity, or both samples land inside the same drum and the predicted step is zero
    ub = zt / H - 1e-4; ua = zt / H + 1e-4
    pred = r_scene(ub) - r_scene(ua)
    print('[step5] terrace %.0f: the scene steps at u = %.4f (z = %.2f) by %.4f m in its own scale; x the shape factor '
          '%.4f = %.4f, against the measured %.4f (residual %+.4f). The MESH steps at z = %.2f, %.2f m above nominal.'
          % (zt, zt / H, zt, pred, np.median(ratios), np.median(ratios) * pred, meas, meas - np.median(ratios) * pred, zp, zp - zt))
