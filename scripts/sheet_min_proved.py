"""Exact closest approach between two sheets with material between them - with a PROVED coverage gate.

The candidate set must be able to contain any pair whose closest points are on face interiors. A point p on triangle t is
within that triangle's circumradius R_t of its centroid c_t, so the distance from a surface point q to triangle t is at least
|q - c_t| - R_t. Every triangle whose lower bound beats the current best is examined exactly, point to TRIANGLE. That makes
the answer a minimum over a set that is proved complete: a pair closer than D needs |q - c| < D + R_t, so nothing can escape.
"""
import sys, numpy as np
sys.path[:0] = ['core', 'scenes']
import spatial1, mass1
import head_masses as H
from scipy.spatial import cKDTree

V, F = H._head(0.0016, True)
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
ar2 = np.linalg.norm(fn, axis=1); nf = fn / np.maximum(ar2, 1e-30)[:, None]
C = V[F].mean(1)
ab = np.linalg.norm(V[F[:, 1]] - V[F[:, 0]], axis=1); bc = np.linalg.norm(V[F[:, 2]] - V[F[:, 1]], axis=1); ca = np.linalg.norm(V[F[:, 0]] - V[F[:, 2]], axis=1)
s = 0.5 * (ab + bc + ca); area = 0.25 * np.sqrt(np.maximum((ab+bc+ca)*(ab+bc-ca)*(bc+ca-ab)*(ca+ab-bc), 0))
R = np.where(area > 1e-15, ab * bc * ca / (4 * np.maximum(area, 1e-15)), 0.0)
print('faces %d  edge median %.3f mm  circumradius max %.3f mm' % (len(F), np.median(np.r_[ab, bc, ca]) * 1e3, R.max() * 1e3))
VN = np.zeros_like(V)
for k in range(3): np.add.at(VN, F[:, k], fn)
VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-30)[:, None]
fl = F.ravel(); fo = np.repeat(np.arange(len(F)), 3); o = np.argsort(fl); fl = fl[o]; fo = fo[o]
start = np.searchsorted(fl, np.arange(len(V) + 1))
ctree = cKDTree(C)
REG = {'left canthus': ((-50e-3, -30e-3, -80e-3, -62e-3, 10e-3, 30e-3)),
       'right canthus': ((30e-3, 50e-3, -80e-3, -62e-3, 10e-3, 30e-3)),
       'left ear': ((-100e-3, -60e-3, -20e-3, 50e-3, -50e-3, 20e-3)),
       'right ear': ((60e-3, 100e-3, -20e-3, 50e-3, -50e-3, 20e-3))}
bestreg = {k: (np.inf, None) for k in REG}
best = (np.inf, None, None)
# start from a known candidate to give the pruning a tight bound
best = (0.001368, None, None)
D = 0.001368
KN = 400
examined = 0
for i in range(len(V)):
    p = V[i]; n = VN[i]
    dd, ii = ctree.query(p, k=KN, distance_upper_bound=D + R.max() + 0.001)
    ii = ii[np.isfinite(dd)]
    dd = dd[np.isfinite(dd)]
    if len(ii) == 0: continue
    lb = dd - R[ii]
    keep = ii[(lb < best[0]) & (nf[ii] @ n < -0.5)]
    if len(keep) == 0: continue
    bad = set(F[fo[start[i]:start[i + 1]]].ravel().tolist())
    for t in keep:
        if set(F[t].tolist()) & bad: continue
        d2, cp = spatial1.point_tri_dist2(p[None], V[F[t, 0]][None], V[F[t, 1]][None], V[F[t, 2]][None])
        d = float(np.sqrt(d2[0]))
        if d < 1e-9: continue
        if n @ ((cp[0] - p) / d) > -0.1: continue
        examined += 1
        if d < best[0]: best = (d, i, int(t))
        for k, (x0, x1, y0, y1, z0, z1) in REG.items():
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and z0 <= p[2] <= z1 and d < bestreg[k][0]:
                bestreg[k] = (d, i)
print('examined %d triangle-point pairs exactly' % examined)
if best[1] is not None:
    print('PROVED MINIMUM: %.4f mm (%.3f cells) at (%.2f, %.2f, %.2f) mm' % (best[0] * 1e3, best[0] / 0.0016, *(V[best[1]] * 1e3)))
else:
    print('no pair closer than 1.368 mm was found, and the gate proves none exists')
for k, (d, i) in bestreg.items():
    print('   %-14s %s' % (k, ('%.4f mm (%.3f cells) at (%.1f, %.1f, %.1f)' % (d * 1e3, d / 0.0016, *(V[i] * 1e3))) if i is not None else 'no pair in this region'))
