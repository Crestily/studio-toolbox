# End disks on the real twisted, tapered drum: plug/plug tube_segment volume against solid minus cavity (two prisms, no boolean).
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, layout1 as L, bool1 as B
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
PLAN_STEP = 0.5; K = 0; nv = 20
def rings(P, z0, z1, n): return np.array([ring_k(P, z, K) for z in np.linspace(z0, z1, n)])
def ring_k(P, z, k):
    Vv, _ = prism(P, z, z + 1e-9, 2, k); return Vv[:len(P)]
Po = drum_plan(0); Pi = drum_plan(0, WALL)
def rs(P, n):
    Q = np.r_[P, P[:1]]; sc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; t = np.linspace(0, sc[-1], n, endpoint=False)
    return np.c_[np.interp(t, sc, Q[:, 0]), np.interp(t, sc, Q[:, 1])]
Pi = rs(Pi, len(Po))
O = rings(Po, 0, DRUM_H, nv); I = rings(Pi, WALL, DRUM_H - WALL, nv - 2)
for nm, lo, hi in (('plug/plug', 'plug', 'plug'),):
    M = L.tube_segment(O, I, lo, hi); ck = B.check(M)
    vo = B.volume(B.merge(prism(Po, 0, DRUM_H, nv, 0))); vi = B.volume(B.merge(prism(Pi, WALL, DRUM_H - WALL, nv - 2, 0)))
    print('%s: volume %.3f, outer prism %.3f - cavity prism %.3f = %.3f, closed %s manifold %s, faces %d' % (nm, ck['volume'], vo, vi, vo - vi, ck['closed'], ck['manifold'], len(M[1])))
