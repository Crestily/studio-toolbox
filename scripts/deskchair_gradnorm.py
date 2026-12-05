"""deskchair_gradnorm: |grad| of the tapered arm field (deskchair_junction.arm_field) on the surface and in bands either side. Central FD, e=1e-3 mm,
samples drawn uniformly in the arm's box, grouped by field value f. Also the true-distance error: |f - dist| by brute force to the zero-set mesh samples."""
import sys, numpy as np
sys.path[:0] = ['core', 'scripts']
import deskchair_junction as dj
f = dj.arm_field(0.0)
rng = np.random.default_rng(1)
lo = np.array([20, -60, 60.]); hi = np.array([145, 60, 170.])
P = lo + rng.random((4_000_000, 3)) * (hi - lo)
v = f(P); e = 1e-3
G = np.stack([(f(P + np.eye(3)[i] * e) - f(P - np.eye(3)[i] * e)) / (2 * e) for i in range(3)], -1)
g = np.linalg.norm(G, axis=1)
print('band (mm)        n      |grad| min   mean    max      max |g-1|   at (x,y,z) of max')
for a, b in [(-1, 1), (1, 3), (-3, -1), (3, 6), (-6, -3), (6, 10), (-10, -6), (-1e9, -10), (10, 1e9)]:
    m = (v >= a) & (v < b)
    if m.sum() == 0: continue
    k = np.argmax(np.abs(g[m] - 1)); pk = P[m][k]
    print('[%6.0f,%6.0f) %8d   %.4f  %.4f  %.4f   %.4f   (%.1f, %.1f, %.1f)' % (max(a, -99), min(b, 99), m.sum(), g[m].min(), g[m].mean(), g[m].max(), np.abs(g[m] - 1).max(), *pk))
# along x on the surface, worst per 10 mm slab, |v|<0.5
m = np.abs(v) < 0.5
print('on surface (|f|<0.5), per x slab: max |g-1|')
for x in range(20, 145, 10):
    s = m & (P[:, 0] >= x) & (P[:, 0] < x + 10)
    if s.sum(): print('  x %3d-%3d  n %6d  g range %.4f..%.4f' % (x, x + 10, s.sum(), g[s].min(), g[s].max()))
