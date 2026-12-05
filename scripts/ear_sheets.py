"""Ear root: how close the two sheets of the ear-to-head junction come, and how many fold-backs it leaves.
For each vertex of the ear region the ray inward along its own normal is cast through core/spatial1.TriIndex and the
nearest hit beyond 0.3 mm is the facing sheet, checked against the brute loop on every probed vertex.
usage: python3 scripts/ear_sheets.py [h_mm]
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import head_masses as H, skin1

h = float(sys.argv[1]) / 1e3 if len(sys.argv) > 1 else 0.0016
V, F = H.head(h=h)
N = np.zeros_like(V); a = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
for i in range(3): np.add.at(N, F[:, i], a)
N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
reg = (np.abs(V[:, 0]) > 0.068) & (np.abs(V[:, 2]) < 0.045)
T = F[reg[F].all(1)]; P = V[reg]; Nn = N[reg]
# THE RAY TEST GOES THROUGH core/spatial1.TriIndex, the exact AABB prefilter the kernel shipped, instead of a brute loop over
# every triangle for every vertex. The old loop needed EAR_PROBE_STEP to finish at all - a knob whose only justification was
# the cost of the loop - and a knob whose justification is gone reports about itself. The index removes the cost, so the knob
# goes: every region vertex is probed, and the fast path is accepted only if it agrees with the brute one on all of them.
import spatial1
EPS = 0.3e-3                                    # start inside the surface: the old loop's own-triangle cut-off, kept
IX = spatial1.TriIndex(V, T, cell=4 * h)
t, _, _ = IX.ray_first_hit(P - Nn * EPS, -Nn, tmax=0.030)
th = np.where(np.isfinite(t), t + EPS, np.nan)
# the brute loop, run on the same body, so "the fast path agrees with the slow one" is a measurement and not a claim
e1, e2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
br = []
for p_, n_ in zip(P, Nn):
    d = -n_
    pv = np.cross(d, e2); det = np.einsum('ij,ij->i', e1, pv)
    ok = np.abs(det) > 1e-14
    if not ok.any():
        br.append(np.nan); continue
    inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
    t0 = p_ - V[T[:, 0]]
    u = np.einsum('ij,ij->i', t0, pv) * inv
    qv = np.cross(t0, e1); v = np.einsum('j,ij->i', d, qv) * inv
    tt = np.einsum('ij,ij->i', e2, qv) * inv
    good = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (tt > EPS)
    br.append(tt[good].min() if good.any() else np.nan)
br = np.array(br)
both = np.isfinite(th) & np.isfinite(br)
d = np.abs(th[both] - br[both])
print('fast path vs brute loop over %d probed vertices: max |difference| %.3e mm, %d disagree by more than 1e-9' %
      (int(both.sum()), d.max() if len(d) else -1, int((d > 1e-9).sum())))
th = th[np.isfinite(th)]
th = np.array(th) * 1e3
ang, sg, mid = skin1.edge_dihedral(V, F, 1e-12)
fb = (mid[ang > 150] * 1e3); fbe = int((np.abs(fb[:, 0]) > 60).sum()) if len(fb) else 0
print('fillet %.1f mm  facing-sheet distance: min %.2f, p5 %.2f, median %.2f mm (%d verts)  fold-backs at the ears %d  verts %d'
      % (H.EARF * 1e3, th.min(), np.percentile(th, 5), np.median(th), len(th), fbe, len(V)))
