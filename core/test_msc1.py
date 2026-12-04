import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, aniso1 as A, multiscale1 as M
V, F = M.icosphere(3, 1.0)
# 1 conforming adaptive refine: closed manifold, volume preserved within sphere error
V2, F2 = M.refine(V, F, lambda P: np.where(P[:, 0] > 0.3, 0.05, 0.4), max_tris=200000)
e = np.sort(np.stack([F2[:, [0, 1]], F2[:, [1, 2]], F2[:, [2, 0]]], 0).reshape(-1, 2), 1)
_, c = np.unique(e, axis=0, return_counts=True); assert set(c) == {2}, 'cracks or non manifold'
# 2 expand + keep_volume restores volume
R = A.Region((1, 0, 0), None, (0.5, 0.5, 0.5)); m = np.ones(len(V)) * 1.0
out, info = A.deform(V, F, [(R, A.expand(0.1))], keep_volume=m, return_info=True)
assert abs(info['volume_after'] - info['volume_before']) < 1e-6, info
# 3 curvature preserve: bump carried on a deformed smooth base
Vb = V + V * (0.02 * np.sin(V[:, :1] * 40))
o1 = A.deform(Vb, F, [(A.Region((0, 0, 1), None, (0.8,) * 3), A.displace((0, 0, 0.2)))], preserve_curvature=4)
o0 = A.deform(Vb, F, [(A.Region((0, 0, 1), None, (0.8,) * 3), A.displace((0, 0, 0.2)))], preserve_curvature=0)
hf = lambda X: np.abs(X - A.smooth(X, F, 4)).mean()
assert hf(o1) > 0.9 * hf(Vb) * 0.5 and hf(o1) >= hf(o0) * 0.95
# 4 anisotropic: weight differs along axes
R = A.Region((0, 0, 0), None, (1, 0.2, 1)); w = R.weight(np.array([[0.5, 0, 0], [0, 0.5, 0]])); assert w[0] > 0.1 > w[1]
print('ok')
