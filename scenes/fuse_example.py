# Worked example for core41.fuse, no bike: a branching trunk and a small building shell.
import os, sys
import numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core')]
from core41 import sweep_field, fuse, merge
V = lambda *a: np.array(a, float)
# tree: trunk flaring at the root, three branches, each one a sweep_field; one fuse call, fillet 0.06 m.
trunk = sweep_field([V(0, 0, 0), V(0, 0, 1.2), V(0.05, 0, 2.4)], lambda u: (0.22 - 0.12 * u + 0.18 * np.exp(-(u / 0.1) ** 2), 0.22 - 0.12 * u + 0.18 * np.exp(-(u / 0.1) ** 2), 2.0), ds=0.05, up=(0, 1, 0))
br = [sweep_field([V(0, 0, z0), V(dx * 0.5, dy * 0.5, z0 + 0.4), V(dx, dy, z0 + 0.9)], lambda u: (0.08 * (1 - 0.7 * u), 0.08 * (1 - 0.7 * u), 2.0), ds=0.04)
      for z0, dx, dy in [(1.3, 1.0, 0.2), (1.7, -0.8, 0.6), (2.0, 0.1, -0.9)]]
TREE = fuse([trunk] + br, k=[0.0, 0.06, 0.06, 0.06], h=0.02)
# building: box walls as flat sweeps (superellipse exponent 8 = near-square), a roof slab and a chimney, fillet 0.05 m.
wall = lambda a, b, w, h: sweep_field([a, b], (w, h, 8.0), ds=0.1, up=(0, 0, 1))
parts = [wall(V(0, 0, 1.5), V(8, 0, 1.5), 1.5, 0.15), wall(V(0, 5, 1.5), V(8, 5, 1.5), 1.5, 0.15),
         wall(V(0, 0, 1.5), V(0, 5, 1.5), 1.5, 0.15), wall(V(8, 0, 1.5), V(8, 5, 1.5), 1.5, 0.15),
         sweep_field([V(-0.3, 2.5, 3.2), V(8.3, 2.5, 3.2)], (2.9, 0.15, 6.0), ds=0.1, up=(0, 0, 1)),
         sweep_field([V(6.5, 3.8, 3.0), V(6.5, 3.8, 4.6)], (0.35, 0.35, 8.0), ds=0.1)]
BUILDING = fuse(parts, k=0.05, h=0.04)
if __name__ == '__main__':
    for n, m in (('tree', TREE), ('building', BUILDING)):
        print(n, len(m[0]), 'verts', len(m[1]), 'faces')
