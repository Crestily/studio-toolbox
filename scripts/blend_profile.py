"""Is the blend a circular arc? A 90 deg box pair, isolated: measure the fillet's cross-section off the mesh against an
arc of radius r, and compare three areas: the arc formula, the blend field's own added area (quadrature), the mesh."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.insert(0, '..')
import numpy as np, blend1 as BL, core41 as C
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
r = float(sys.argv[2]) if len(sys.argv) > 2 else 0.02
def box(lo, hi):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    def f(P):
        q = np.stack([lo[i] - P[:, i] for i in range(3)] + [P[:, i] - hi[i] for i in range(3)], 1)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
    f.bmin = lo; f.bmax = hi; return f
A = box((-0.3, -0.06, -0.3), (0.3, 0.06, 0.0))       # material z<0, face at z=0; every other face is > r from B's
B = box((-0.2, -0.03, -0.25), (0.0, 0.03, 0.3))      # material x<0, face at x=0; y extent 0.03 from A's 0.06
# junction: the line x=0, z=0. A occupies z<0, B occupies x<0 -> a concave corner of the union at (x=0, z=0), void in x>0,z>0.
V0, F0 = BL.plain_union(A, B, h)
V1, F1, info = BL.blend(A, B, r, h)
v0 = BL.mesh_report(V0, F0)['volume']; v1 = BL.mesh_report(V1, F1)['volume']
L = 0.06                                              # y extent of the junction
print('mesh added volume %.6e  per unit length %.6e  (arc 0.2146 r^2 = %.6e, ratio %.4f)'
      % (v1 - v0, (v1 - v0) / L, (1 - np.pi / 4) * r * r, (v1 - v0) / L / ((1 - np.pi / 4) * r * r)), flush=True)
# the blend field's own added area per unit length, by quadrature in (x, z) at 1e-4 m
g = np.arange(-0.05, 0.05, 1e-4); X, Z = np.meshgrid(g, g, indexing='ij')
P = np.stack([X.ravel(), np.zeros(X.size), Z.ravel()], 1)
a, b = np.asarray(A(P), float), np.asarray(B(P), float)
hard = np.minimum(a, b); sm = np.asarray(C._runion(a, b, r), float)
added = ((sm < 0) & (hard > 0)).sum() * 1e-8
print('field added area per unit length %.6e  (arc %.6e, ratio %.4f)' % (added, (1 - np.pi / 4) * r * r, added / ((1 - np.pi / 4) * r * r)), flush=True)
# the profile: vertices in a slice near the corner, radial distance from the arc centre (r, -r)
m = (np.abs(V1[:, 1]) < 0.02) & (V1[:, 0] > -0.2 * r) & (V1[:, 0] < 1.2 * r) & (V1[:, 2] > -0.2 * r) & (V1[:, 2] < 1.2 * r)
Q = V1[m]
d = np.linalg.norm(Q[:, [0, 2]] - np.array([r, r]), axis=1) - r
print('profile points %d  max |dev| %.5f m = %.2f cells  mean |dev| %.5f m = %.2f cells  (r %.4f = %.1f cells)'
      % (len(Q), np.abs(d).max(), np.abs(d).max() / h, np.abs(d).mean(), np.abs(d).mean() / h, r, r / h), flush=True)
print('signed dev p10/p50/p90 mm', np.round(np.percentile(d, [10, 50, 90]) * 1e3, 3).tolist(), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), 'h', h, flush=True)
