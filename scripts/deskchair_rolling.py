"""deskchair_rolling: the rolling-ball two-surface fillet in physical space, tested. Operator, for distances a, b with unit
gradients ga, gb (normals pointing out of the solids), c = ga . gb (cosine of the angle between normals, phi):
   alpha = a - r, beta = b - r
   d = sqrt(alpha^2 + beta^2 - 2 alpha beta c) / sqrt(1 - c^2)        distance from P to the ball centre C (a = b = r)
   field = m                    where m = min(a, b) >= r
         = min(m, r - d)        where m < r
(the draft wrote min(a, b, d - r): the sign has to be r - d, the crevice is OUTSIDE the ball where d > r and must come out
negative; and the formula needs a cone gate, see the code.) TEST A: planes at the five control angles, zero set fitted, plus the point-by-point
curvature radius along the arc. TEST B: cost per call against skin1.fillet_union, central FD gradients."""
import sys, time, numpy as np
sys.path[:0] = ['core']
import skin1

def grad_fd(f, P, e=1e-3, central=False):
    f0 = f(P)
    if central:
        G = np.stack([(f(P + np.eye(3)[i] * e) - f(P - np.eye(3)[i] * e)) / (2 * e) for i in range(3)], -1)
    else:
        G = np.stack([(f(P + np.eye(3)[i] * e) - f0) / e for i in range(3)], -1)
    return f0, G

def rolling_union(fa, fb, r, e=1e-3):
    def f(P):
        P = np.asarray(P, float); a = fa(P); b = fb(P); m = np.minimum(a, b)
        out = m.copy(); idx = np.where(m < r)[0]
        if len(idx):
            Q = P[idx]
            _, ga = grad_fd(fa, Q, e); _, gb = grad_fd(fb, Q, e)
            ga /= np.maximum(np.linalg.norm(ga, axis=1, keepdims=True), 1e-12); gb /= np.maximum(np.linalg.norm(gb, axis=1, keepdims=True), 1e-12)
            c = np.clip((ga * gb).sum(1), -0.999999, 0.999999)
            al = a[idx] - r; be = b[idx] - r
            d = np.sqrt(np.maximum(al ** 2 + be ** 2 - 2 * al * be * c, 0)) / np.sqrt(1 - c ** 2)
            # GATE: the crevice is the cone from the ball centre through the two tangent points, v = -(s nA + t nB), s, t >= 0,
            # i.e. alpha - c beta <= 0 and beta - c alpha <= 0. Without it the band m < r goes solid along each plane beyond
            # its tangent point for every phi but 90 (found by running the ungated form: the arc was exact, the rest of the
            # field was not).
            cone = (al - c * be <= 0) & (be - c * al <= 0)
            out[idx] = np.where(cone, np.minimum(m[idx], r - d), m[idx])
        return out
    return f

def circ3(p, q, s):
    A = np.array([p, q, s]); a = np.linalg.norm(q - s); b = np.linalg.norm(p - s); c = np.linalg.norm(p - q)
    area = 0.5 * abs(((q - p)[0] * (s - p)[1] - (q - p)[1] * (s - p)[0])); return a * b * c / (4 * area) if area > 1e-12 else np.inf

if __name__ == '__main__':
    r = 10.0
    print('TEST A: two planes, rolling-ball operator, r = 10. apex radius (fit over the full arc), min / max local curvature radius along the arc, tangency check')
    for deg in (90, 75, 59.5, 45, 30):
        phi = np.radians(deg); nB = np.array([np.sin(phi), np.cos(phi), 0.0]); nA = np.array([0, 1.0, 0])
        fa = lambda P: P @ nA; fb = lambda P: P @ nB
        F = rolling_union(fa, fb, r)
        d0 = nA + nB; d0 /= np.linalg.norm(d0); pts = []
        for ang in np.linspace(-0.97 * min(phi, np.pi - phi) / 2, 0.97 * min(phi, np.pi - phi) / 2, 81):
            ca, sa = np.cos(ang), np.sin(ang); d = np.array([ca * d0[0] - sa * d0[1], sa * d0[0] + ca * d0[1], 0.0])
            lo, hi = 1e-6, 8 * r / np.sin(phi / 2)
            g = lambda t: float(F((d * t)[None])[0])
            if not (g(lo) < 0 < g(hi)): continue
            for _ in range(60):
                m = 0.5 * (lo + hi)
                if g(m) < 0: lo = m
                else: hi = m
            pts.append(d * 0.5 * (lo + hi))
        P = np.array(pts)[:, :2]
        A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]; bb = (P ** 2).sum(1)
        cc = np.linalg.lstsq(A, bb, rcond=None)[0]; R = np.sqrt(cc[2] + cc[0] ** 2 + cc[1] ** 2)
        res = np.abs(np.hypot(P[:, 0] - cc[0], P[:, 1] - cc[1]) - R).max()
        loc = np.array([circ3(P[i - 4], P[i], P[i + 4]) for i in range(4, len(P) - 4)])
        print('  phi %5.1f: %d pts, fitted R %.4f (+%.4f), fit residual %.5f, local curvature radius min %.4f max %.4f' % (deg, len(P), R, R - r, res, loc.min(), loc.max()))
    print('SANITY: field == min(a, b) outside the gate, and the added material is bounded (phi 59.5): max |field - m| over 2M random points in a 200 mm box, and the farthest added-solid point from the corner')
    phi = np.radians(59.5); nB = np.array([np.sin(phi), np.cos(phi), 0.0]); nA = np.array([0, 1.0, 0])
    fa = lambda P: P @ nA; fb = lambda P: P @ nB; F = rolling_union(fa, fb, r)
    Q = (np.random.default_rng(2).random((2_000_000, 3)) - 0.5) * 200; Q[:, 2] = 0
    fv = F(Q); m = np.minimum(fa(Q), fb(Q)); added = (fv < 0) & (m > 0)
    print('  added-material points: %d, farthest from the corner %.3f mm (tangent setback r/tan... predicted bound: r/sin(phi) = %.2f along a plane); points with field != m and m>=r: %d' % (added.sum(), np.linalg.norm(Q[added], axis=1).max() if added.any() else 0, r / np.sin(phi), int(((fv != m) & (m >= r)).sum())))
    print('TEST B: cost, 1,000,000 random points in a 40 mm box around the corner (forward-difference gradients, e = 1e-3 mm)')
    rng = np.random.default_rng(1); Q = (rng.random((1_000_000, 3)) - 0.5) * 40
    phi = np.radians(59.5); nB = np.array([np.sin(phi), np.cos(phi), 0.0]); nA = np.array([0, 1.0, 0])
    fa = lambda P: P @ nA; fb = lambda P: P @ nB
    t = time.time(); skin1.fillet_union(fa(Q), fb(Q), r); t0 = time.time() - t
    F = rolling_union(fa, fb, r); t = time.time(); F(Q); t1 = time.time() - t
    band = float((np.minimum(fa(Q), fb(Q)) < r).mean())
    print('  skin1.fillet_union %.3f s, rolling %.3f s (%.1fx), fraction of points inside the band m<r: %.2f (cost only lands there)' % (t0, t1, t1 / t0, band))

def rolling_union_C(fa, fb, r, K=6, e=1e-3):
    """HARNESS ONLY. Centre-based variant: find the ball centre C (a(C) = b(C) = r) by Newton in the span of the two gradients, starting at P, with gradients
    re-evaluated at C each step; then d = |P - C| (Euclidean, no metric) and the cone test uses the normals AT C. Exact when the operands are true distances."""
    def f(P):
        P = np.asarray(P, float); a = fa(P); b = fb(P); m = np.minimum(a, b)
        out = m.copy(); idx = np.where((m > 0) & (np.maximum(a, b) < r))[0]   # a fillet adds material only OUTSIDE both operands (m > 0); inside them the field is already negative (an unguarded solve diverged to |f| ~ 1e6 there)
        # and with c > 0 the cone needs both a, b <= r
        if len(idx):
            Q = P[idx]; C = Q.copy()
            for _ in range(K):
                ga = grad_fd(fa, C, e)[1]; gb = grad_fd(fb, C, e)[1]
                ga /= np.linalg.norm(ga, axis=1, keepdims=True); gb /= np.linalg.norm(gb, axis=1, keepdims=True)
                ra = r - fa(C); rb = r - fb(C)
                c = (ga * gb).sum(1); den = np.maximum(1 - c ** 2, 1e-9)
                # delta = x ga + y gb, with delta.ga = ra, delta.gb = rb
                x = (ra - c * rb) / den; y = (rb - c * ra) / den
                C = C + x[:, None] * ga + y[:, None] * gb
            ga = grad_fd(fa, C, e)[1]; gb = grad_fd(fb, C, e)[1]
            ga /= np.linalg.norm(ga, axis=1, keepdims=True); gb /= np.linalg.norm(gb, axis=1, keepdims=True)
            c = np.clip((ga * gb).sum(1), -0.999999, 0.999999); v = Q - C
            va = (v * ga).sum(1); vb = (v * gb).sum(1); den = 1 - c ** 2
            s = -(va - c * vb) / den; t = -(vb - c * va) / den      # v = -(s ga + t gb)  <=>  inside the cone when s, t >= 0
            d = np.linalg.norm(v, axis=1)
            out[idx] = np.where((s >= 0) & (t >= 0), np.minimum(m[idx], r - d), m[idx])
        return out
    return f
