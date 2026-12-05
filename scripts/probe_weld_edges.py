# WHERE THE WELDED BODY'S NON-MANIFOLD EDGES ARE. Builds the sheet's own body (phase 0.00), welds it the way formcheck1 does, and reports every
# edge shared by more than two faces with its midpoint, so the defect is attributed to a drum seam or to a window reveal by coordinate.
# python3 -u scripts/probe_weld_edges.py
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, formcheck1 as FC
src = open('scenes/tower_openings.py').read()
g = {'__file__': os.path.join(ROOT, 'scenes/tower_openings.py'), '__name__': 'head4'}
exec(compile(src[:src.index("os.makedirs('scenes/renders'")], 'head4', 'exec'), g)
t0 = time.time(); body, rows = g['build'](0.50, 20, 'plumb', 0.0)
V = np.asarray(body[0], float); F = np.asarray(body[1], np.int64)
print('built in %.0f s: %d faces, %d vertices' % (time.time() - t0, len(F), len(V)), flush=True)
mm = FC.Mesh(V.copy(), F.copy()); print('formcheck1 welded non-manifold edges: %d' % mm.n_nonmanifold_edges, flush=True)
# formcheck1's own weld: 1e-5 x the mesh diagonal (core/formcheck1.py:165). The stored mesh is welded at 1e-9, so anything that appears only
# at 1e-5 is created BY the coarse weld - the same mechanism that refuses creases on this body.
diag = float(np.linalg.norm(V.max(0) - V.min(0))); tol_c = 1e-5 * diag
sc = float(np.abs(V).max()); key = np.round(V / max(tol_c, 1e-12)).astype(np.int64)
print('coarse weld tolerance 1e-5 x diag = %.6f m' % tol_c, flush=True)
_, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); Vw = V[first]; Fw = inv.ravel()[F]
E = np.sort(np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]], axis=1)
u, c = np.unique(E, axis=0, return_counts=True)
bad = u[c > 2]
print('edges with more than 2 faces: %d (histogram %s)' % (len(bad), dict(zip(*[x.tolist() for x in np.unique(c, return_counts=True)]))), flush=True)
idx = {tuple(e): i for i, e in enumerate(u.tolist())}
for e in bad.tolist():
    m = 0.5 * (Vw[e[0]] + Vw[e[1]]); L = float(np.linalg.norm(Vw[e[0]] - Vw[e[1]]))
    print('EDGE at (%.3f, %.3f, %.3f) length %.4f m, faces on it %d' % (m[0], m[1], m[2], L, int(c[idx[tuple(e)]])), flush=True)
key2 = np.round(V / (1e-9 * max(sc, 1.0))).astype(np.int64)
_, first2, inv2 = np.unique(key2, axis=0, return_index=True, return_inverse=True); Fw2 = inv2.ravel()[F]
E2 = np.sort(np.r_[Fw2[:, [0, 1]], Fw2[:, [1, 2]], Fw2[:, [2, 0]]], axis=1); u2, c2 = np.unique(E2, axis=0, return_counts=True)
print('at the 1e-9 weld: edges with more than 2 faces = %d (histogram %s)' % (int((c2 > 2).sum()), dict(zip(*[x.tolist() for x in np.unique(c2, return_counts=True)]))), flush=True)
print('drum boundaries at z %s' % [8.0 * k for k in range(1, 4)], flush=True)
