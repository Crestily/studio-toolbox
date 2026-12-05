"""deskchair_project: closest-point projection for the chair operands, residual and cost. Test harness, not an operator.
Hub (core.cylinder, rounded flat cylinder): closed-form SDF, closest point = p - f grad f. Arm (tapered rounded box): no closed form (taper makes zc, w, h functions of x);
iterative: x <- x - f g/|g|^2 (back to the zero set), then slide along the surface toward p (tangential part of p - x), K iterations, FD gradient e=1e-3.
Truth: nearest vertex of a fine mesh of the zero set + point-to-triangle refinement is skipped; truth is nearest mesh vertex at h=0.4 mm (bias <= ~0.04 mm)."""
import sys, time, numpy as np
sys.path[:0] = ['core', 'scripts']
import core, core12, deskchair_junction as dj
from scipy.spatial import cKDTree

def grad(f, P, e=1e-3):
    return np.stack([(f(P + np.eye(3)[i] * e) - f(P - np.eye(3)[i] * e)) / (2 * e) for i in range(3)], -1)

def project(f, P, K=6, e=1e-3):
    X = P.copy()
    for _ in range(K):
        v = f(X); g = grad(f, X, e); gg = (g * g).sum(1, keepdims=True)
        X = X - v[:, None] * g / gg                       # onto the zero set
        g = grad(f, X, e); n = g / np.linalg.norm(g, axis=1, keepdims=True)
        t = (P - X) - ((P - X) * n).sum(1, keepdims=True) * n   # tangential offset toward p
        X = X + 0.7 * t
    v = f(X); g = grad(f, X, e); gg = (g * g).sum(1, keepdims=True); X = X - v[:, None] * g / gg
    n = g / np.linalg.norm(g, axis=1, keepdims=True)
    tang = np.linalg.norm((P - X) - ((P - X) * n).sum(1, keepdims=True) * n, axis=1)   # 0 at a true closest point
    return X, np.abs(f(X)), tang

if __name__ == '__main__':
    rng = np.random.default_rng(3)
    arm = dj.arm_field(0.0); hub = dj.hub_field()
    # truth: fine mesh of the arm surface
    V, F, _ = core12.mesh_extract(arm, arm.bmin - 6, arm.bmax + 6, h=0.5)
    V = np.asarray(V, float); T = cKDTree(V); print('arm truth mesh verts', len(V))
    # test points: 0..10 mm outside the arm, x 50..125 (the span where the fillet sits and beyond), random around the section
    S = np.c_[rng.uniform(50, 125, 3000), rng.uniform(-45, 45, 3000), rng.uniform(85, 150, 3000)]
    S = S[arm(S) > 0.3]; S = S[arm(S) < 10][:1500]
    dt, _ = T.query(S)
    print('points %d, f range %.2f..%.2f' % (len(S), arm(S).min(), arm(S).max()))
    for K in (1, 2, 3, 4, 6, 10):
        t0 = time.time(); X, rf, tang = project(arm, S, K); dtm = time.time() - t0
        dist = np.linalg.norm(S - X, axis=1)
        print('arm K=%2d  |f(x)| max %.2e  tangential residual max %.3f mean %.4f mm | dist vs truth: max err %.3f mean %.4f | f itself vs truth: max |f-d| %.3f mean %.3f' % (K, rf.max(), tang.max(), tang.mean(), np.abs(dist - dt).max(), np.abs(dist - dt).mean(), np.abs(arm(S) - dt).max(), np.abs(arm(S) - dt).mean()))
    # hub: closed form
    Q = np.c_[rng.uniform(-100, 100, 20000), rng.uniform(-100, 100, 20000), rng.uniform(70, 165, 20000)]; Q = Q[(hub(Q) > 0) & (hub(Q) < 12)]
    g = grad(hub, Q); print('hub |grad| outside, 0..12 mm: min %.5f max %.5f (n=%d)' % (np.linalg.norm(g, axis=1).min(), np.linalg.norm(g, axis=1).max(), len(Q)))
    X = Q - hub(Q)[:, None] * g / (g * g).sum(1, keepdims=True); print('hub closed-form projection |f(x)| max %.2e' % np.abs(hub(X)).max())
    # cost: 1M points, band m<r only (all points here are in the band); per-call time for f vs projection with K=3 (+ the 2 projections the operator needs)
    P = np.c_[rng.uniform(40, 130, 200000), rng.uniform(-40, 40, 200000), rng.uniform(80, 150, 200000)]
    t0 = time.time(); arm(P); tf = time.time() - t0
    for K in (3, 4):
        t0 = time.time(); project(arm, P, K); tp = time.time() - t0
        print('cost per point: field eval %.2f us, arm projection K=%d %.2f us = %.0fx one field eval' % (tf / len(P) * 1e6, K, tp / len(P) * 1e6, tp / tf))
