"""Thinnest wall on a body, EXACT: closest approach between two sheets with material between them, point to TRIANGLE.

The resolution floor (formcheck1.sheet_separation) samples the surface and takes the closest pair it happened to sample, so it
can only over-report. This walks every vertex that has an opposing-normal vertex within 4 mm and measures the exact
point-to-triangle distance, with faces one ring away excluded so a corner is not read as a wall, and with material between
required (each point behind the other's outward direction). Printed with the vertex-pair brute for comparison.
usage: python3 scripts/sheet_min.py"""
import sys, numpy as np
sys.path[:0] = ['core', 'scenes']
import spatial1, mass1
import head_masses as H
from scipy.spatial import cKDTree
V, F = H._head(0.0016, True)
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); nf = fn / np.maximum(np.linalg.norm(fn, axis=1), 1e-30)[:, None]
VN = np.zeros_like(V)
for k in range(3): np.add.at(VN, F[:, k], fn)
VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-30)[:, None]
# CSR: vertex -> faces
# F.ravel() IS FACE-MAJOR (f0v0, f0v1, f0v2, f1v0, ...), so the face owning flat entry j is j // 3: np.repeat, not np.tile.
# np.tile gave [0,1,0,1,0,1] against a two-face mesh where the answer is [0,0,0,1,1,1], so EVERY entry of this vertex->face table
# named an unrelated face and every ring() below read the wrong faces. Found 2026-12-04 by main's tile/repeat sweep, the same fault
# that was fixed in scripts/sheet_min_proved.py (0.9099 mm -> 1.2223 mm on the head).
# AND THE CHECK IS MEMBERSHIP, NOT A COUNT: a count of faces per vertex agrees on all 154,152 vertices while every entry is wrong.
fl = F.ravel(); fo = np.repeat(np.arange(len(F)), 3); o = np.argsort(fl); fl = fl[o]; fo = fo[o]
assert (F[fo] == fl[:, None]).any(axis=1).all(), 'vertex->face table is wrong: some entry names a face that does not own that vertex'
start = np.searchsorted(fl, np.arange(len(V) + 1))
TG = spatial1.TriGrid(V, F, cell=0.004); tree = cKDTree(V)
cand = []
for i in range(len(V)):
    nb = np.array(tree.query_ball_point(V[i], 0.004), int); nb = nb[nb != i]
    if len(nb) == 0: continue
    nb = nb[VN[nb] @ VN[i] < -0.5]
    if len(nb) == 0: continue
    cand.append((i, int(nb[np.argmin(np.linalg.norm(V[nb] - V[i], axis=1))])))
def ring(i):
    faces = fo[start[i]:start[i + 1]]
    return set(F[faces].ravel().tolist())
def exact(i, excl):
    p = V[i]; n = VN[i]; bad = ring(i) if excl else set(); best = (np.inf, None)
    for t in np.array(TG.query_point(p, 0.003), int):
        if t < 0 or t >= len(F): continue
        if bad and (set(F[t].tolist()) & bad): continue
        if nf[t] @ n > -0.5: continue
        d2, cp = spatial1.point_tri_dist2(p[None], V[F[t, 0]][None], V[F[t, 1]][None], V[F[t, 2]][None])
        d = float(np.sqrt(d2[0]))
        if d < 1e-9: continue
        if n @ ((cp[0] - p) / d) > -0.1: continue
        if d < best[0]: best = (d, t)
    return best
print('%d candidate vertices (opposing vertex within 4 mm)' % len(cand))
for excl in (True, False):
    res = []
    for i, j in cand:
        d, t = exact(i, excl)
        if t is not None: res.append((d, i, j, t))
    res.sort()
    tag = 'one ring away EXCLUDED' if excl else 'one ring away ALLOWED (a corner reads as a wall)'
    print('\n%s: %d pairs' % (tag, len(res)))
    for d, i, j, t in res[:6]:
        print('   %6.3f mm (%.2f cells) at (%6.1f, %6.1f, %6.1f) mm   vertex-pair brute %6.3f mm' % (d*1e3, d/0.0016, *(V[i]*1e3), np.linalg.norm(V[j]-V[i])*1e3))
    for name, lo, hi in (('left ear ', [-100,-50,-20,50,-50,20], [-50,-50,50,50,20,20]),
                         ('right ear', [50,100,-20,50,-50,20], [100,100,50,50,20,20]),
                         ('left eye ', [-50,-10,-100,-55,0,45], [-10,-10,-55,-55,45,45]),
                         ('right eye', [10,50,-100,-55,0,45], [50,50,-55,-55,45,45])):
        lo = np.array([lo[0], lo[2], lo[4]])*1e-3; hi = np.array([hi[0], hi[2], hi[4]])*1e-3
        m = [r for r in res if np.all(V[r[1]] >= lo) and np.all(V[r[1]] <= hi)]
        print('   %s %d pairs, min %s' % (name, len(m), ('%.3f mm (%.2f cells) at (%.1f, %.1f, %.1f)' % (m[0][0]*1e3, m[0][0]/0.0016, *(V[m[0][1]]*1e3))) if m else 'none'))
