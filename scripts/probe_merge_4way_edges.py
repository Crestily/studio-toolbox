# For each non-manifold (4-face) edge of a mesh: do the four faces pair up as coincident partners? python3 scripts/probe_merge_4way_edges.py V.npy F.npy
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(ROOT, 'core')]
import numpy as np, bool1 as B, formcheck1 as FC
V = np.load(sys.argv[1]); F = np.load(sys.argv[2]); M = (V, F)
si = B.self_intersection_report(M)
print('self_intersection_report:', {k: si[k] for k in si if k.startswith('n_') or k in ('verdict',)})
print('coincident_triangles:', B.coincident_triangles(M))
fm = FC.Mesh(V, F); ed = fm.edges; V, F = fm.V, fm.F   # the checker welds; its edge ids index its own arrays
T = V[F]; C = T.mean(1); N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); A = np.linalg.norm(N, axis=1); N = N / A[:, None]
el = np.linalg.norm(T - T[:, [1, 2, 0]], axis=2).ravel(); tol = 0.02 * np.median(el)
print('median edge %.4f m, tol %.4f m' % (np.median(el), tol))
for e in np.nonzero(ed['cnt'] > 2)[0]:
    rows = np.nonzero(ed['inv'] == e)[0]                 # ed['E'] is one row per half-edge; the unique-edge id e indexes ed['cnt'] and ed['inv'] only
    a, b = ed['E'][rows[0]]; fs = ed['face_of'][rows]
    print('edge (%.3f %.3f %.3f)-(%.3f %.3f %.3f): faces %s' % (*V[a], *V[b], fs.tolist()))
    for f in fs:
        others = [g for g in fs if g != f]
        # partner among the other three: centroid within tol and normal parallel (either sign)
        pr = [g for g in others if np.linalg.norm(C[f] - C[g]) < tol and abs(N[f] @ N[g]) > 0.999]
        # looser: same plane (normal parallel, centroid of one within tol of the other's plane)
        cop = [g for g in others if abs(N[f] @ N[g]) > 0.999 and abs(N[f] @ (C[g] - C[f])) < tol]
        print('   face %d: area %.4f m2 normal (%.3f %.3f %.3f) centroid (%.3f %.3f %.3f) coincident partners %s, coplanar faces %s (dot %s)'
              % (f, 0.5 * A[f], *N[f], *C[f], pr, cop, [round(float(N[f] @ N[g]), 3) for g in others]))
