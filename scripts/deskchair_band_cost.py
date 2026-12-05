"""deskchair_band_cost: (1) fraction of grid evaluations of the full 7-field chair junction that need the centre solve; (2) K sensitivity and warm start of
rolling_union_C; (3) mesh path with the new operator. HARNESS ONLY."""
import sys, time, numpy as np
sys.path[:0] = ['core', 'scripts']
import deskchair_junction as J, deskchair_rolling as DR, core12
r = 10.0
fs = [J.hub_field(), J.column_field()] + [J.arm_field(np.radians(90 + 72 * k)) for k in range(5)]
lo = np.min([f.bmin for f in fs], 0) - 6; hi = np.max([f.bmax for f in fs], 0) + 6
h = 1.5
ax = [np.arange(lo[i], hi[i], h) for i in range(3)]; print('grid', [len(a) for a in ax], 'bbox', lo.round(0), hi.round(0))
tot = 0; c_m = 0; c_two = 0; c_near = 0
for x in ax[0]:
    Y, Z = np.meshgrid(ax[1], ax[2], indexing='ij'); P = np.c_[np.full(Y.size, x), Y.ravel(), Z.ravel()]
    A = np.stack([f(P) for f in fs], 1); S = np.sort(A, 1)
    tot += len(P); c_m += (S[:, 0] < r).sum(); c_two += (S[:, 1] < r).sum(); c_near += (S[:, 0] < 0).sum()
print('grid points %d: inside some operand %.1f%%, within r of a surface-or-inside (min<r) %.1f%%, second-smallest < r (both within r: the only place a c>0 cone can hold) %.1f%%' % (tot, 100 * c_near / tot, 100 * c_m / tot, 100 * c_two / tot))
# also restricted to the exterior shell the mesher needs: points with min field in (-h, h) (the zero set cells), what fraction of THOSE are in the second<r set
# (2) K sensitivity on the two-field chair operand: reference K=10
hub, arm = fs[0], fs[2]
rng = np.random.default_rng(5)
Q = np.c_[rng.uniform(-60, 60, 120000), rng.uniform(40, 110, 120000), rng.uniform(90, 140, 120000)]
Q = Q[(np.minimum(hub(Q), arm(Q)) < r) & (np.minimum(hub(Q), arm(Q)) > -1) & (np.maximum(hub(Q), arm(Q)) < r)][:20000]
print('K test points', len(Q))
ref = DR.rolling_union_C(hub, arm, r, K=10)(Q)
for K in (1, 2, 3, 4, 6):
    t0 = time.time(); v = DR.rolling_union_C(hub, arm, r, K=K)(Q); dt = time.time() - t0
    e = np.abs(v - ref); print('K=%d  vs K=10: max |df| %.4f mm, mean %.5f, sign flips %d, %.2f us/pt' % (K, e.max(), e.mean(), int(((v < 0) != (ref < 0)).sum()), dt / len(Q) * 1e6))
# planes: five angles, zero-set radius for K = 2,3,4 (same ray fit as TEST A)
def planes_R(K, deg):
    phi = np.radians(deg); nB = np.array([np.sin(phi), np.cos(phi), 0.0]); nA = np.array([0, 1.0, 0])
    F = DR.rolling_union_C(lambda P: P @ nA, lambda P: P @ nB, r, K=K)
    d0 = nA + nB; d0 /= np.linalg.norm(d0); pts = []; half = 0.97 * min(phi, np.pi - phi) / 2
    for ang in np.linspace(-half, half, 41):
        ca, sa = np.cos(ang), np.sin(ang); d = np.array([ca * d0[0] - sa * d0[1], sa * d0[0] + ca * d0[1], 0.0]); lo_, hi_ = 1e-6, 8 * r / np.sin(phi / 2)
        g = lambda t: float(F((d * t)[None])[0])
        if not (g(lo_) < 0 < g(hi_)): continue
        for _ in range(50):
            m = 0.5 * (lo_ + hi_); lo_, hi_ = (m, hi_) if g(m) < 0 else (lo_, m)
        pts.append((d * 0.5 * (lo_ + hi_))[:2])
    P = np.array(pts); A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]; b = (P ** 2).sum(1); c = np.linalg.lstsq(A, b, rcond=None)[0]
    return np.sqrt(c[2] + c[0] ** 2 + c[1] ** 2)
for K in (1, 2, 3, 4):
    print('planes K=%d: ' % K + '  '.join('%g:%.4f' % (d, planes_R(K, d)) for d in (90, 75, 59.5, 45, 30)))
# warm start: converge C per point at K=10 (reference), then start the next grid point (spacing 1.5 mm along a row) from the neighbour's C and take K steps
def cvals(Pq, C0, K, e=1e-3):
    C = C0.copy()
    for _ in range(K):
        ga = DR.grad_fd(hub, C, e)[1]; gb = DR.grad_fd(arm, C, e)[1]
        ga /= np.linalg.norm(ga, axis=1, keepdims=True); gb /= np.linalg.norm(gb, axis=1, keepdims=True)
        ra = r - hub(C); rb = r - arm(C); c = (ga * gb).sum(1); den = np.maximum(1 - c ** 2, 1e-9)
        C = C + ((ra - c * rb) / den)[:, None] * ga + ((rb - c * ra) / den)[:, None] * gb
    return C
Y = np.arange(30.0, 45.0, 1.5)   # one row along y, fixed x, z
row = np.c_[np.full(len(Y), -10.0), 58 + 0 * Y + Y * 0.5, np.full(len(Y), 112.0)]
row = np.c_[np.full(300, -22.0), np.linspace(62, 80, 300), np.full(300, 112.0)]   # a dense line through the blend band, 0.06 mm spacing
Cref = cvals(row, row, 10)
cold = [cvals(row, row, K) for K in (1, 2, 3)]
warm = {K: cvals(row[1:], Cref[:-1], K) for K in (1, 2)}
d = lambda C: np.linalg.norm(C - Cref[-len(C):], axis=1)
print('centre error vs K=10 along a 300-point line through the band (mm, max):  cold K=1 %.3e  K=2 %.3e  K=3 %.3e | warm(neighbour 0.06 mm) K=1 %.3e  K=2 %.3e' % (d(cold[0]).max(), d(cold[1]).max(), d(cold[2]).max(), d(warm[1]).max(), d(warm[2]).max()))
row2 = np.c_[np.full(30, -22.0), np.linspace(62, 80, 30), np.full(30, 112.0)]; Cref2 = cvals(row2, row2, 10)
w2 = cvals(row2[1:], Cref2[:-1], 2); print('warm K=2 at 0.62 mm spacing (a coarse grid step): centre error max %.3e mm' % np.linalg.norm(w2 - Cref2[1:], axis=1).max())
# (3) mesh path with the new operator
F2 = DR.rolling_union_C(hub, arm, r); F2.bmin = np.minimum(hub.bmin, arm.bmin); F2.bmax = np.maximum(hub.bmax, arm.bmax)
t0 = time.time(); V, Fc, _ = core12.mesh_extract(F2, F2.bmin - 6, F2.bmax + 6, h=2.0); print('mesh_extract with the centre operator: verts %d tris %d, %.1f s' % (len(V), len(Fc), time.time() - t0))
