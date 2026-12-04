# blue noise vs random: NN distance distribution, clumps, gaps, cost. python3 scenes/sample1_blue_test.py
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, sample1 as S
from scipy.spatial import cKDTree
n = 201; x = np.linspace(0, 20, n); X, Y = np.meshgrid(x, x)
Z = 12.0 * (0.5 + 0.5 * np.tanh((X - 10) / 0.9)) + 0.15 * np.sin(1.3 * Y) * np.sin(0.7 * X); d = x[1] - x[0]
ii = np.arange(n * n).reshape(n, n); V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
a = ii[:-1, :-1].ravel(); b = ii[:-1, 1:].ravel(); c = ii[1:, 1:].ravel(); dd = ii[1:, :-1].ravel(); F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, dd], 1)])
p, fn, ar = S._tri_geom(V, F); A = ar.sum()
def stats(P, rho, label, t):
    dist = cKDTree(P).query(P, 2)[0][:, 1] * np.sqrt(rho)
    print('%-12s %7d pts (%.3f of target) | NN/spacing: mean %.3f min %.3f p1 %.3f p50 %.3f p99 %.3f max %.3f | clumps (<0.5): %.2f%% | gaps (>1.3): %.2f%% | %.2fs = %.2f us/pt' % (label, len(P), len(P) / (rho * A), dist.mean(), dist.min(), np.percentile(dist, 1), np.percentile(dist, 50), np.percentile(dist, 99), dist.max(), 100 * (dist < .5).mean(), 100 * (dist > 1.3).mean(), t, 1e6 * t / len(P)))
for npts in (100_000, 1_000_000):
    rho = npts / A
    t0 = time.time(); r0 = S.sample_mesh(V, F, rho); t_r = time.time() - t0; stats(r0['P'], rho, 'random', t_r)
    t0 = time.time(); r1 = S.sample_mesh_blue(V, F, rho); t_b = time.time() - t0; stats(r1['P'], rho, 'blue noise', t_b)
    # density by slope bin for blue noise
    ts = np.degrees(np.arccos(np.clip(np.abs(fn[:, 2]), 0, 1))); st = []
    for lo, hi in ((0, 10), (65, 90)):
        m = (ts >= lo) & (ts < hi); st.append(np.isin(r1['tri'], np.nonzero(m)[0]).sum() / ar[m].sum() / rho)
    print('   blue-noise density relative to target: meadow %.3f, cliff %.3f' % tuple(st))
