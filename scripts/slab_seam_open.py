"""slab1 can return an OPEN surface, with no error, on a node-exact field. Reproducer. Run: python3 scripts/slab_seam_open.py

slab1 owns a face by the largest cell index among its vertices, where the cell index is floor((V - bmin)/h) on a POSITION whose
origin is the slab's own bmin; vertices are merged across slabs by a position key rounded to 1e-7 h. When the surface sits
exactly on grid nodes (R/h an exact integer) the key lands on a rounding boundary, two slabs compute different keys for the
same vertex, and the face between them is dropped by BOTH owners. The result is a boundary edge in a surface that should be
closed - a hole that nothing reports.

Measured (sphere R 0.45 m, h 0.003 m, box 1 m, whole grid = 424 166 V / 848 328 F, 0 boundary edges):
    slabs 10 pad  8 axis 0:   8 boundary edges
    slabs 20 pad  8 axis 0:  24 boundary edges
    slabs 20 pad  8 axis 2:  32 boundary edges
    slabs 40 pad 16 axis 2:  16 boundary edges
10 of 24 (slabs, pad, axis) configurations open the surface. Every failure is a boundary edge, never a non-manifold one: a face
dropped by both owners, not duplicated. core/test_slab1.py passes because it compares face sets at non-degenerate h and never
counts boundary edges; its own comment avoids "the bar end exactly on a grid node", which is the case that breaks this.

DESIGNED FIX, NOT WRITTEN (two changes, in this order):
  1. mesh_extract returns the cell index of each vertex (it already computes ci), so the merge key is an exact integer instead of
     a rounded position. 48 call sites unpack three values; a fourth return value has to be introduced carefully.
  2. slab1 owns a face by OVERLAP (keep it in every slab its cell span overlaps) and dedupes faces by sorted vertex ids, so a face
     can be emitted twice and removed but can no longer be dropped twice.
Ownership alone is measured insufficient: with the position key still ulp-fragile it turns 24 boundary edges into 24 boundary
plus 6 non-manifold, because half the duplicates merge and half do not.
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core')]
from core12 import mesh_extract
import slab1

def sphere(R):
    return lambda P: np.linalg.norm(P, axis=1) - R

def edges(V, F):
    E = {}
    for f in np.asarray(F, int):
        for i in range(3):
            e = tuple(sorted((f[i], f[(i + 1) % 3])))
            E[e] = E.get(e, 0) + 1
    return sum(1 for v in E.values() if v == 1), sum(1 for v in E.values() if v > 2)

R, h = 0.45, 0.003                      # R/h = 150.000 cells exactly: the node-exact case
bmin, bmax = np.array([-0.5] * 3), np.array([0.5] * 3)
f = sphere(R)
V, F = mesh_extract(f, bmin, bmax, h=h)[:2]
b0, n0 = edges(V, F)
print('whole grid          V %7d F %7d  boundary %d  nonmanifold %d' % (len(V), len(F), b0, n0), flush=True)
bad = 0
for axis, s, pad in ((0, 10, 8), (0, 20, 8), (2, 20, 8), (2, 40, 16)):
    V2, F2 = slab1.mesh_extract_slabs(f, bmin, bmax, h=h, slabs=s, axis=axis, pad=pad)
    b, n = edges(V2, F2)
    bad += bool(b or n)
    print('slabs %-3d pad %-3d axis %d  V %7d F %7d  boundary %d  nonmanifold %d  %s'
          % (s, pad, axis, len(V2), len(F2), b, n, 'OPEN SURFACE' if (b or n) else 'ok'), flush=True)
print('\n%d of 4 configurations returned an open surface; the whole grid is closed. That is the defect.' % bad)
