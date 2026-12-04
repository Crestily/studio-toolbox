"""Self-clearance of the calla spathe by band, with layers told apart by a row-comparable surface separation.
nest1.self_clearance measures the across-row arclength from each row's own v=-1 edge, so on a sheet whose width changes with u two grid
neighbours in adjacent rows look far apart and are counted as different layers. Here the across coordinate is normalised by each row's
total arclength before comparing rows. Run from scenes/: python3 calla_check.py [clearance] [nu] [nv]"""
import sys; sys.path[:0] = ['../core']
import numpy as np, calla as F
from scipy.spatial import cKDTree
clr = float(sys.argv[1]) if len(sys.argv) > 1 else 0.008; nu_, nv_ = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (180, 140)
sh = F.make_sheet(nu=nu_, nv=nv_); P, T = sh.P, sh.T; nu, nv = sh.U.shape; X = P.reshape(-1, 3); Tt = T.reshape(-1)
su = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))]
sv = np.concatenate([np.zeros((nu, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), axis=1)], 1); tot = sv[:, -1]
sep = 3 * T.max() + clr; R = 2 * (T.max() + clr) + 0.03
pairs = cKDTree(X).query_pairs(R, output_type='ndarray'); a, b = pairs[:, 0], pairs[:, 1]; ia, ja, ib, jb = a // nv, a % nv, b // nv, b % nv
across = np.abs(sv[ia, ja] / tot[ia] - sv[ib, jb] / tot[ib]) * 0.5 * (tot[ia] + tot[ib])
m = np.maximum(np.abs(su[ia] - su[ib]), across) > sep; a, b = a[m], b[m]
gap = np.linalg.norm(X[a] - X[b], axis=1) - 0.5 * (Tt[a] + Tt[b]); mg = np.full(nu * nv, np.inf); np.minimum.at(mg, a, gap); np.minimum.at(mg, b, gap)
close = np.zeros(nu * nv, bool); close[a[gap < clr]] = True; close[b[gap < clr]] = True
rows = 25; e = np.linspace(0, nu, rows + 1).astype(int); bad = 0
for r in range(rows):
    s = slice(e[r] * nv, e[r + 1] * nv); g = mg[s].min(); n = int(close[s].sum()); bad += n > 0
    print('u %.2f-%.2f  min face gap %s  inside needed gap %d  %s' % (sh.U[e[r], 0], sh.U[e[r + 1] - 1, 0], '%.4f' % g if np.isfinite(g) else 'none', n, 'ok' if n == 0 else 'BAD'))
print('clearance %.4f, %d bad bands of %d, grid %dx%d' % (clr, bad, rows, nu, nv))
Vs, _ = F.spadix_mesh(); d = cKDTree(P.reshape(-1, 3)).query(Vs)[0]; print('spadix to sheet mid-surface min %.4f (needs spadix radius + T/2)' % d.min())
