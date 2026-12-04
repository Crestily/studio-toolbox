# sweep_field shape= : flat-soled D section (hoof wall style), exact polygon check, speed, meshing. python3 scenes/shape1_test.py
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, core41, bool1 as B
# D outline: round front (towards +B), flat back (x = -0.6). r(theta) for a D = circle clipped by a flat line
def D(t):
    c = np.cos(t); flat = np.where(c < -0.6, -0.6 / np.minimum(c, -1e-9), 1.0); return flat
poly = core41.section_polygon(D, 96)
sec = lambda u: (np.full_like(u, 0.05), np.full_like(u, 0.04), np.full_like(u, 2.0))
f = core41.sweep_field([(0, 0, 0), (0.3, 0, 0)], sec, ds=0.005, up=(0, 0, 1), shape=poly)
fe = core41.sweep_field([(0, 0, 0), (0.3, 0, 0)], sec, ds=0.005, up=(0, 0, 1))
# frame: tangent +x, up=z -> B=+z, N=-y. Section x is along B (z), y along N (-y). Flat side is -B = world -z (the sole).
P = np.array([[0.15, 0, -0.05 * 0.6], [0.15, 0, -0.05 * 0.6 - 0.01], [0.15, 0, -0.05 * 0.6 + 0.01], [0.15, 0, 0.05], [0.15, 0, 0.06], [0.15, 0.04, 0.0], [0.15, 0.0, -0.045]])
print('probe (x,y,z) -> distance: sole plane z=-0.03: %.4f (0), 1 cm below: %.4f (+0.01), 1 cm above: %.4f (-0.01), front tip z=.05: %.4f (0), 1 cm out front: %.4f (+0.01), side y=.04: %.4f (0), below sole z=-0.045: %.4f (+0.015)' % tuple(f(P)))
Q = np.random.default_rng(0).random((100000, 3)) * [0.4, 0.2, 0.2] - [0.05, 0.1, 0.1]
t0 = time.time(); f(Q); tp = time.time() - t0; t0 = time.time(); fe(Q); te = time.time() - t0
print('100k evals: polygon (96 pts) %.2fs vs superellipse %.2fs = %.1fx' % (tp, te, tp / te))
V, Fc = core41.fuse([f], k=0.0, h=0.003); c = B.check((V, Fc)); zmin = V[:, 2].min()
sole = np.abs(V[:, 2] - zmin) < 1e-4
print('mesh %d verts %d tris, closed %s manifold %s; sole: %d verts within 0.1 mm of the lowest plane z=%.4f (expected -0.03); volume %.3e; D area analytic %.3e' % (len(V), len(Fc), c['closed'], c['manifold'], sole.sum(), zmin, c['volume'], 0))
