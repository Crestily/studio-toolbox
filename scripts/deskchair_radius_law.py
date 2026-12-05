"""deskchair_radius_law: the derived law for skin1.fillet_union (two surfaces), tested.
DERIVATION. Two planes with normals at angle phi. Let u = r - a, v = r - b (a, b the distances). The zero set of the operator,
inside the corner, is u^2 + v^2 = r^2 with u, v >= 0 (a quarter circle in (u, v)). Position is an affine function of (u, v):
x = (u cos phi - v + r (1 - cos phi)) / sin phi, y = r - u, whose two columns both have length 1/sin phi and meet at angle
180 - phi. So the zero set is the image of the quarter circle under that linear map: an ELLIPSE ARC, not a circle, with semi axes
r / sqrt(1 - cos phi) and r / sqrt(1 + cos phi). Its curvature radius at the apex (the point a = b, nearest the bisector) is
    rho_apex = a^2 / b = r sqrt(1 + cos phi) / (1 - cos phi)         (phi = 90 deg gives r).
TEST 1: the five plane control points. TEST 2: hub (cylinder r 64) against the arm wall, apex found numerically, local phi there."""
import sys, numpy as np
sys.path[:0] = ['core']
import skin1
r = 10.0
def law(phi, r=r): return r * np.sqrt(1 + np.cos(phi)) / (1 - np.cos(phi))
meas = {90: 10.000, 75: 15.069, 59.5: 24.878, 45: 44.576, 30: 101.947}
print('TEST 1: planes, measured fitted radius (scripts/deskchair_radius_control.py) vs the derived apex law')
for deg, m in meas.items():
    L = law(np.radians(deg)); print('  phi %5.1f: measured %.3f  law %.3f  diff %+.3f mm (%+.2f per cent)' % (deg, m, L, m - L, 100 * (m / L - 1)))
print('  corollary: the arc is an ellipse; its curvature radius runs from the apex value toward the tangent points. Quarter-arc min curvature radius at 59.5 deg: 13.9 mm (numeric), apex 24.9.')
# TEST 2: cylinder r=64 (solid inside) against the arm wall solid y < w (x > 0) at x ~ 55
w = 32.5
a = lambda p: p[..., 1] - w
b = lambda p: np.hypot(p[..., 0], p[..., 1]) - 64.0
f = lambda p: skin1.fillet_union(a(p), b(p), r)
# the apex: a = b on the zero set; scan x, bisect y
best = None
for x in np.linspace(40, 75, 3501):
    lo, hi = w + 1e-6, w + 40
    g = lambda y: f(np.array([x, y]))
    if not (g(lo) < 0 < g(hi)): continue
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if g(m) < 0: lo = m
        else: hi = m
    y = 0.5 * (lo + hi); p = np.array([x, y]); d = abs(a(p) - b(p))
    if best is None or d < best[0]: best = (d, p)
d, P = best
nB = P / np.hypot(*P); phi = np.arccos(np.clip(nB @ np.array([0, 1.0]), -1, 1))
print('TEST 2: hub cylinder r 64 against arm wall y=%.1f, r %.1f: apex at (%.2f, %.2f), a=%.3f b=%.3f, normals %.2f deg apart' % (w, r, P[0], P[1], a(P), b(P), np.degrees(phi)))
print('  plane law at that local angle: %.2f mm   measured hub+arm 0 (two fields): field 35.38, mesh 37.60 / 37.02' % law(phi))
