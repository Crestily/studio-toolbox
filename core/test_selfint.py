"""Controls for formcheck1.self_intersections. Must PASS: sphere, rounded box, a fold sharing an edge, two triangles sharing only a vertex.
Must FAIL: two overlapping sphere meshes, a triangle pierced by another. Run: python3 core/test_selfint.py"""
import sys, os, numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import core as K, formcheck1 as FC
from core12 import mesh_extract
A = lambda *v: np.array(v, float)
def run(V, F, **kw): return FC.self_intersections(FC.Mesh(np.asarray(V, float), np.asarray(F)), **kw)
ok = True
def chk(name, r, want):
    global ok
    good = r['verdict'] == want; ok &= good
    print('%-46s %s (want %s) pairs=%d plane-only=%d' % (name, r['verdict'], want, r['n_crossing_pairs'], r.get('n_plane_straddle_pairs', -1)), '' if good else '  <-- WRONG')
for h in (0.002, 0.001):
    V, F, _ = mesh_extract(lambda Q: K.sphere(Q, A(0, 0, 0), 0.02), A(-.03, -.03, -.03), A(.03, .03, .03), h=h)
    chk('sphere r=20 mm h=%g' % h, run(V, F), 'PASS')
V, F, _ = mesh_extract(lambda Q: K.box(Q, A(0, 0, 0), A(.01, .01, .01), 0.002), A(-.03, -.03, -.03), A(.03, .03, .03), h=0.001)
chk('rounded box', run(V, F), 'PASS')
# adjacent: two triangles sharing an edge, folded 90 deg (a roof), plus a closed tetra so the mesh is a solid
T = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]; Ft = [[0, 2, 1], [0, 1, 3], [1, 2, 3], [0, 3, 2]]
chk('tetra: faces share edges at 90 deg', run(T, Ft), 'PASS')
# two tetrahedra touching at one vertex only (faces share a vertex, do not cross)
T2 = np.array(T) ; T2b = T2 * np.array([-1, -1, -1]) 
Vv = np.vstack([T2, T2b]); Fv = np.vstack([Ft, np.array(Ft)[:, ::-1] + 4])
chk('two solids touching at one vertex', run(Vv, Fv), 'PASS')
# FAIL controls
V1, F1, _ = mesh_extract(lambda Q: K.sphere(Q, A(0, 0, 0), 0.02), A(-.03, -.03, -.03), A(.03, .03, .03), h=0.002)
V = np.vstack([V1, V1 + np.array([0.0137, 0.0031, 0])]); F = np.vstack([F1, F1 + len(V1)])
chk('two overlapping spheres', run(V, F), 'FAIL')
Tp = np.array(T, float); Tq = Tp + np.array([0.2, 0.2, -0.3])   # second tetra pierces the first
chk('two tetrahedra interpenetrating', run(np.vstack([Tp, Tq]), np.vstack([Ft, np.array(Ft) + 4])), 'FAIL')
print('ALL AS EXPECTED' if ok else 'SOME CONTROL WRONG'); sys.exit(0 if ok else 1)
