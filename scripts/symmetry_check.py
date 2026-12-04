"""Symmetry of a mesh under chosen operations, measured on vertices: distance from each transformed vertex to the nearest original vertex,
in metres and in cells (median edge). A symmetric mesh built on a symmetric grid maps vertices onto vertices (up to grid effects of about one cell).
python3 scripts/symmetry_check.py MESH.npz   (z axis, D4 operations: mirror x, mirror y, mirror x=y, mirror x=-y, rot90, rot180)"""
import sys, numpy as np
from scipy.spatial import cKDTree
d = np.load(sys.argv[1]); V = np.asarray(d['V'], float); F = np.asarray(d['F'], int)
e = np.linalg.norm(V[F[:, 0]] - V[F[:, 1]], axis=1); cell = float(np.median(e))
T = cKDTree(V)
ops = {'mirror x': lambda p: p * [-1, 1, 1], 'mirror y': lambda p: p * [1, -1, 1], 'mirror x=y': lambda p: p[:, [1, 0, 2]],
       'mirror x=-y': lambda p: np.stack([-p[:, 1], -p[:, 0], p[:, 2]], 1), 'rot 90': lambda p: np.stack([-p[:, 1], p[:, 0], p[:, 2]], 1), 'rot 180': lambda p: p * [-1, -1, 1]}
print('median edge %.3f mm, %d vertices' % (1e3 * cell, len(V)))
for k, f in ops.items():
    dd, _ = T.query(f(V))
    i = int(np.argmax(dd))
    print('%-12s median %.2f mm (%.2f cells)  p99 %.2f mm  max %.2f mm (%.2f cells) at %s' % (k, 1e3 * np.median(dd), np.median(dd) / cell, 1e3 * np.percentile(dd, 99), 1e3 * dd.max(), dd.max() / cell, np.round(V[i], 3).tolist()))
