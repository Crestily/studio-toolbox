"""control for deskchair_radius: two PLANES at a stated turning angle phi between their normals, skin1.fillet_union at r = 10.
The zero set is fitted with the same circle fit. Prediction (stated before the run): setback along each plane = r / sin(phi),
equivalent rolling-ball radius rho = setback / tan(phi/2) = r / (1 - cos(phi)); phi = 90 deg gives r exactly."""
import sys, numpy as np
sys.path[:0] = ['core']
import skin1
def fit(P):
    A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]; b = (P ** 2).sum(1)
    c = np.linalg.lstsq(A, b, rcond=None)[0]; r = np.sqrt(c[2] + c[0] ** 2 + c[1] ** 2)
    return r, np.abs(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) - r).max()
r = 10.0
for deg in (90, 75, 59.5, 45, 30):
    phi = np.radians(deg)
    # solids: half-plane A: y < 0 (normal (0,1)); half-plane B through the origin with outward normal n at angle phi from A's
    nB = np.array([np.sin(phi), np.cos(phi)])
    def f(p):
        a = p[..., 1]; b = p[..., 0] * nB[0] + p[..., 1] * nB[1]
        return skin1.fillet_union(a, b, r)
    # points on the zero set inside the fillet: scan rays from the origin's bisector side
    pts = []
    c = np.array([0.0, 0.0])
    s = r / np.sin(phi); 
    # the corner pocket opens along the direction between the two outward normals: direction d0 = nA + nB normalised
    d0 = np.array([0, 1.0]) + nB; d0 /= np.linalg.norm(d0)
    for ang in np.linspace(-0.9 * phi / 2, 0.9 * phi / 2, 60):
        ca, sa = np.cos(ang), np.sin(ang); d = np.array([ca * d0[0] - sa * d0[1], sa * d0[0] + ca * d0[1]])
        lo, hi = 1e-6, 6 * r / (1 - np.cos(phi)) if phi < np.pi / 2 else 6 * r
        if not (f(d * lo) < 0 < f(d * hi)): continue
        for _ in range(60):
            m = 0.5 * (lo + hi)
            if f(d * m) < 0: lo = m
            else: hi = m
        pts.append(d * 0.5 * (lo + hi))
    P = np.array(pts); rr, res = fit(P)
    print('phi %5.1f deg: %d pts, fitted radius %.3f mm, predicted r/(1-cos phi) = %.3f, fit residual max %.4f' % (deg, len(P), rr, r / (1 - np.cos(phi)), res))
