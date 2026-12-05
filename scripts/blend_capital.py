import sys, os, json; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL
import capital as CP
from core12 import mesh_extract
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0045
leaf = CP.leaf('lower', fold=False)          # one leaf, no 8-fold, so the count is one leaf's own scallops
print('leaf box', np.round(leaf.bmin, 3).tolist(), np.round(leaf.bmax, 3).tolist(), flush=True)
V, F = mesh_extract(leaf, leaf.bmin - h, leaf.bmax + h, h=h)[:2]
V, F = np.asarray(V, float), np.asarray(F, int)
m = BL.mesh_report(V, F)
print('mesh', m, 'nv', len(V), 'nf', len(F), flush=True)
# thickness measured, not declared: from each vertex march inward along the vertex normal to the far surface
n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
N = np.zeros_like(V)
for k in range(3):
    np.add.at(N, F[:, k], n)
N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-30)
idx = np.random.default_rng(5).choice(len(V), min(3000, len(V)), replace=False)
ts = np.arange(0.0, 0.06, h / 4)
P = V[idx, None, :] - N[idx, None, :] * ts[None, :, None]
f = np.asarray(leaf(P.reshape(-1, 3)), float).reshape(len(idx), len(ts))
inside = f < 0
thick = inside.sum(1) * (h / 4)
ok = thick > 0
print('measured sheet thickness: min %.5f  p10 %.5f  median %.5f  (n %d of %d)'
      % (thick[ok].min(), np.percentile(thick[ok], 10), np.median(thick[ok]), ok.sum(), len(idx)), flush=True)
# concave creases on the leaf's own rim, whole leaf and the scallop band (vertices whose thickness is under 1.6x the sheet)
ang, mid = BL.edge_dihedrals(V, F)
c, nw = BL.crease_pop(V, F, 25, lambda M: np.ones(len(M), bool), 'concave')
ca, _ = BL.crease_pop(V, F, 25, lambda M: np.ones(len(M), bool), 'any')
lfs = float(np.percentile(thick[ok], 10))
print('concave >25 deg on the leaf: %d of %d edges (any %d); lfs_p10 %.5f lfs_min %.5f' % (c, nw, ca, lfs, thick[ok].min()), flush=True)
print('cap 0.5 x lfs_p10 = %.5f m = %.2f cells; 0.5 x lfs_min = %.5f m = %.2f cells; 3.5-cell floor = %.5f m'
      % (0.5 * lfs, 0.5 * lfs / h, 0.5 * thick[ok].min(), 0.5 * thick[ok].min() / h, 3.5 * h), flush=True)
try:
    BL.blend(leaf, leaf, 0.5 * lfs, h)
except Exception as e:
    print('blend call (same field twice, a control):', type(e).__name__, str(e)[:200], flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), 'h', h, flush=True)
