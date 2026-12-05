"""Regression pin: topology counters must not depend on the integer width of the face array.
Fault (core 54c7b59): blend1.mesh_report keyed edges as a*len(V)+b in the dtype of F. mesh_extract and bool1.weld return int32,
so above 46340 vertices the keys wrapped and collided: a closed manifold mesh reported non-manifold edges (4, 27, 271 on the
stair union), which looked like a lattice-phase dependence of mesh_extract. Run: python core/test_meshcount_int32.py
LIMIT: checks the counters on a synthetic closed torus; the seven-phase exam is scripts/lattice_phase.py."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, blend1 as BL, formcheck1 as FC
def torus(n=400):
    u, v = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    t, p = 2 * np.pi * u / n, 2 * np.pi * v / n
    V = np.stack([(2 + .5 * np.cos(p)) * np.cos(t), (2 + .5 * np.cos(p)) * np.sin(t), .5 * np.sin(p)], -1).reshape(-1, 3)
    i = lambda a, b: (a % n) * n + (b % n)
    a, b = np.meshgrid(np.arange(n), np.arange(n), indexing='ij'); a, b = a.ravel(), b.ravel()
    F = np.concatenate([np.stack([i(a, b), i(a + 1, b), i(a + 1, b + 1)], 1), np.stack([i(a, b), i(a + 1, b + 1), i(a, b + 1)], 1)])
    return V, F
V, F = torus()
assert len(V) > 46341
for dt in (np.int32, np.int64):
    r = BL.mesh_report(V, F.astype(dt))
    assert r['nonmanifold_edges'] == 0 and r['boundary_edges'] == 0, (dt, r)
    cnt = FC.edge_table(F.astype(dt))['cnt']
    assert (cnt == 2).all(), (dt, np.unique(cnt, return_counts=True))
# constructed collision: with N = 100000, 42950*N wraps to 32704 in int32, so edge (42950,42951) and edge (0,75655) share a key.
# Two disjoint triangles must report 6 boundary edges; a wrapped key reports 4.
N = 100000; Vc = np.zeros((N, 3)); Fc = np.array([[0, 75655, 75656], [42950, 42951, 42952]], np.int32)
for fn in (BL.mesh_report,):
    r = fn(Vc, Fc); assert r['boundary_edges'] == 6 and r['nonmanifold_edges'] == 0, r
ct = FC.edge_table(Fc)['cnt']; assert (ct == 1).all() and len(ct) == 6, ct
print('ok: counters agree for int32 and int64 faces on %d vertices' % len(V))
