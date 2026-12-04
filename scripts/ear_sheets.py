"""Ear root: how close the two sheets of the ear-to-head junction come, and how many fold-backs it leaves.
For each vertex of the ear region the ray inward along its own normal is cast against the ear region's triangles and
the nearest hit beyond 0.3 mm is the facing sheet. usage: python3 scripts/ear_sheets.py [h_mm]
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
STEP = int(os.environ.get('EAR_PROBE_STEP', '1'))   # probe every Nth region vertex; the ray test is O(verts x triangles)
T = F[reg[F].all(1)]; P = V[reg][::STEP]; Nn = N[reg][::STEP]
e1, e2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
th = []
for p, n in zip(P, Nn):
    d = -n
    pv = np.cross(d, e2); det = np.einsum('ij,ij->i', e1, pv)
    ok = np.abs(det) > 1e-14
    if not ok.any(): continue
    inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
    t0 = p - V[T[:, 0]]
    u = np.einsum('ij,ij->i', t0, pv) * inv
    qv = np.cross(t0, e1); v = np.einsum('j,ij->i', d, qv) * inv
    t = np.einsum('ij,ij->i', e2, qv) * inv
    good = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 3e-4)
    if good.any(): th.append(t[good].min())
th = np.array(th) * 1e3
ang, sg, mid = skin1.edge_dihedral(V, F, 1e-12)
fb = (mid[ang > 150] * 1e3); fbe = int((np.abs(fb[:, 0]) > 60).sum()) if len(fb) else 0
print('fillet %.1f mm  facing-sheet distance: min %.2f, p5 %.2f, median %.2f mm (%d verts)  fold-backs at the ears %d  verts %d'
      % (H.EARF * 1e3, th.min(), np.percentile(th, 5), np.median(th), len(th), fbe, len(V)))
