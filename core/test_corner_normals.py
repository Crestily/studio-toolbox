"""Pin the smoothing-group split: per-corner normals must be ORDER-INDEPENDENT.
Two builds of the same mesh with the faces shuffled must give the same corner normals (hashed at 6 dp), or no
picture made with them can be compared with any other. Also checks that a hard edge stays hard at a 30 deg split
and blends at 120 deg."""
import sys, os, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, formcheck1 as FC
def h(a): return hashlib.sha256(np.round(a, 6).astype(np.float32).tobytes()).hexdigest()[:12]
z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'renders', 'chair',
                         'measure_moulded_p6_4e40ffd5', 'mesh_h4.0mm.npz'))
M = FC.Mesh(z['V'].astype(float), z['F'].astype(int))
A = FC.corner_normals(M, 30.0)
perm = np.random.default_rng(7).permutation(len(M.F))
B = FC.corner_normals(FC.Mesh(M.V, M.F[perm]), 30.0).reshape(-1, 3, 3)[np.argsort(perm)].reshape(-1, 3)
print('order independence: %s vs %s  %s' % (h(A), h(B), 'PASS' if h(A) == h(B) else 'FAIL'))
V = np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,1,1],[1,1,1]], float)
F = np.array([[0,1,2],[0,2,3],[3,2,5],[3,5,4]])
S = FC.Mesh(V, F)
n30 = FC.corner_normals(S, 30.0); n120 = FC.corner_normals(S, 120.0)
dot30 = float(n30[5] @ n30[6]); dot120 = float(n120[5] @ n120[6])   # both corners are vertex 3, one from each quad
print('90 deg edge at vertex 3: 30 deg split dot %.3f (want 0, hard), 120 deg split dot %.3f (want 1.0, same averaged normal)' % (dot30, dot120))
ok = h(A) == h(B) and dot30 < 0.01 and dot120 > 0.999
print('CORNER NORMALS:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
