# sample1 test: cliff height field (grid sampling vs area sampling), million points, field sphere, curvature boost. python3 scenes/sample1_test.py
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, sample1 as S
from scipy.spatial import cKDTree
# height field: meadow, cliff (slope ~ 75 deg), plateau
n = 401; x = np.linspace(0, 20, n); X, Y = np.meshgrid(x, x)
Z = 0.0 + 12.0 * (0.5 + 0.5 * np.tanh((X - 10) / 0.9)) + 0.15 * np.sin(1.3 * Y) * np.sin(0.7 * X)
dxy = x[1] - x[0]; gx = np.gradient(Z, dxy, axis=1); gy = np.gradient(Z, dxy, axis=0); slope = np.degrees(np.arctan(np.hypot(gx, gy)))
# grid method: one point per 0.25 m cell (jittered), cell-centred
cell = 0.25; cx = np.arange(0, 20 - 1e-9, cell) + cell / 2; CX, CY = np.meshgrid(cx, cx); rng = np.random.default_rng(1)
CXj = CX + (rng.random(CX.shape) - .5) * cell; CYj = CY + (rng.random(CY.shape) - .5) * cell
import scipy.interpolate as si
zi = si.RegularGridInterpolator((x, x), Z, bounds_error=False, fill_value=None)(np.stack([CYj.ravel(), CXj.ravel()], 1))
grid_pts = np.stack([CXj.ravel(), CYj.ravel(), zi], 1)
ng = len(grid_pts); area = None
t0 = time.time(); r = S.sample_heightfield(Z, 0, 0, dxy, dxy, 1.0, ) ; V, F = r['V'], r['F']
p, fn, ar = S._tri_geom(V, F); A_total = ar.sum()
rho = ng / A_total                                            # same total point count as the grid method
t0 = time.time(); r = S.sample_heightfield(Z, 0, 0, dxy, dxy, rho); t_s = time.time() - t0
# true surface density per slope bin: points / true area of triangles in that bin
tslope = np.degrees(np.arccos(np.clip(np.abs(fn[:, 2]), 0, 1)))
def per_bin(tri_of_pts, label):
    # assign each point the slope of its triangle (grid points: nearest triangle centroid in xy)
    bins = [0, 10, 30, 50, 65, 90]; out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (tslope >= lo) & (tslope < hi); a = ar[m].sum(); k = np.isin(tri_of_pts, np.nonzero(m)[0]).sum()
        out.append((lo, hi, a, k / max(a, 1e-9)))
    return out
tg = cKDTree(np.stack([p.mean(1)[:, 0], p.mean(1)[:, 1]], 1)).query(grid_pts[:, :2])[1]
rg = per_bin(tg, 'grid'); rs = per_bin(r['tri'], 'area')
print('height field %d x %d, total surface %.1f m2 (plan 400 m2), %d points both methods (target %.2f /m2)' % (n, n, A_total, ng, rho))
print('slope bin   area m2 | grid pts/m2 | area-sampler pts/m2')
for a, b in zip(rg, rs): print('%2d-%2d deg  %7.1f | %9.2f   | %9.2f' % (a[0], a[1], a[2], a[3], b[3]))
dens_g = np.array([x_[3] for x_ in rg if x_[2] > 1]); dens_s = np.array([x_[3] for x_ in rs if x_[2] > 1])
print('density spread across slope bins (max/min): grid %.2f, area sampler %.2f; steepest bin relative to flat: grid %.2f, sampler %.2f' % (dens_g.max() / dens_g.min(), dens_s.max() / dens_s.min(), dens_g[-1] / dens_g[0], dens_s[-1] / dens_s[0]))
# nearest-neighbour quality vs uniform random (Poisson NN mean = 0.5/sqrt(rho))
def nn_ratio(P, rho):
    d = cKDTree(P).query(P, 2)[0][:, 1]; return d.mean() * np.sqrt(rho), d.min() * np.sqrt(rho)
print('NN distance * sqrt(rho): area sampler mean %.3f min %.3f (random 0.500 / ~0; perfect lattice 0.537-1.07)' % nn_ratio(r['P'], rho), '| grid jitter %.3f min %.3f' % nn_ratio(grid_pts, rho))
# a million points
t0 = time.time(); big = S.sample_heightfield(Z, 0, 0, dxy, dxy, 1_000_000 / A_total); tb = time.time() - t0
print('million-point sample: %d points in %.2fs (%.2f us/point)' % (len(big['P']), tb, 1e6 * tb / len(big['P'])))
# field sphere
R = 1.0; sph = lambda Q: np.linalg.norm(Q, axis=1) - R
t0 = time.time(); rf = S.sample_field(sph, (-1.2,) * 3, (1.2,) * 3, 3000.0); tf = time.time() - t0
Pn = rf['P']; rad = np.linalg.norm(Pn, axis=1); expect = 4 * np.pi * 3000
octs = np.bincount(((Pn[:, 0] > 0) * 4 + (Pn[:, 1] > 0) * 2 + (Pn[:, 2] > 0)).astype(int), minlength=8)
print('field sphere: %d points (target %d) in %.2fs; radius err max %.1e; octant counts min/max %.3f; normal err max %.1e' % (len(Pn), expect, tf, np.abs(rad - R).max(), octs.min() / octs.max(), np.abs(rf['N'] - Pn / rad[:, None]).max()))
# curvature boost: slab with a thin rod; density near rod vs flat
import core41
slab = lambda Q: np.maximum(np.abs(Q[:, 2]) - 0.05, np.maximum(np.abs(Q[:, 0]) - 1, np.abs(Q[:, 1]) - 1))
rod = lambda Q: np.hypot(Q[:, 0], Q[:, 2] - 0.3) - 0.03
fz = lambda Q: core41._smin(slab(Q), rod(Q), 0.02)
for g in (0.0, 4.0):
    rc = S.sample_field(fz, (-1.1, -1.1, -0.15), (1.1, 1.1, 0.6), 8000.0, curvature_gain=g); P2 = rc['P']
    near = (np.hypot(P2[:, 0], P2[:, 2] - 0.3) < 0.06) & (P2[:, 2] > 0.06)
    flat = (np.abs(P2[:, 2] - 0.05) < 0.003) & (np.hypot(P2[:, 0], P2[:, 1]) > 0.5)
    # area: rod surface within |y|<=1, z>0.06 ~ 2 pi r L ; flat top area within mask
    a_rod = 2 * np.pi * 0.03 * 2.0 * 0.85; a_flat = (2.0 * 2.0 - np.pi * 0.5 ** 2) * 0.95
    print('curvature_gain %.0f: rod pts/m2 %.0f, flat pts/m2 %.0f (target 8000), ratio %.2f, total %d' % (g, near.sum() / a_rod, flat.sum() / a_flat, near.sum() / a_rod / (flat.sum() / a_flat), len(P2)))
