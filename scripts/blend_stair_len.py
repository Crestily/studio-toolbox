"""The stair junction's length, traced, checked against an oracle computed without tracing:
32 arcs of radius RC over SPAN (tread top and bottom against the newel wall) plus 32 vertical lines of length TH
(the tread end faces against the wall)."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL
import blend_stair as S
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
oracle = S.N * 2 * S.RC * S.SPAN + S.N * 2 * S.TH
print('ORACLE: %d arcs x %.4f x %.4f = %.4f m + %d lines x %.4f = %.4f m -> total %.4f m'
      % (S.N * 2, S.RC, S.SPAN, S.N * 2 * S.RC * S.SPAN, S.N * 2, S.TH, S.N * 2 * S.TH, oracle), flush=True)
A, B = S.cyl, BL._union(S.treads)
P0 = BL.junction_points(A, B, h); Q, ok = BL.refine_curve(A, B, P0, h); Q = Q[ok]
Q = np.unique(np.round(Q, 6), axis=0)
rho = np.hypot(Q[:, 0], Q[:, 1])
print('traced points %d  rho %.4f..%.4f (wall %.4f)  z %.3f..%.3f' % (len(Q), rho.min(), rho.max(), S.RC, Q[:, 2].min(), Q[:, 2].max()), flush=True)
# order along each curve: nearest-neighbour chaining within a radius
from scipy.spatial import cKDTree
T = cKDTree(Q); d, nb = T.query(Q, k=3)
step = np.median(d[:, 1])
# length by chaining: walk from a point, always step to an unvisited neighbour within 3 steps
seen = np.zeros(len(Q), bool); total = 0.0; chains = 0
for s in range(len(Q)):
    if seen[s]: continue
    chains += 1; cur = s; seen[cur] = True
    while True:
        cand = [j for j in nb[cur] if not seen[j] and np.linalg.norm(Q[j] - Q[cur]) < 3 * step]
        if not cand: break
        j = min(cand, key=lambda j: np.linalg.norm(Q[j] - Q[cur]))
        total += float(np.linalg.norm(Q[j] - Q[cur])); seen[j] = True; cur = j
print('traced length %.4f m in %d chains (median point spacing %.5f m) -> traced/oracle %.3f'
      % (total, chains, step, total / oracle), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
