"""slab1 must return a CLOSED surface. This is the check core/test_slab1.py never makes.

test_slab1.py compares face SETS at non-degenerate h and never counts boundary edges - and its own comment says "not 0.013:
that puts the bar end exactly on a grid node". It was written to avoid the one case that breaks the merger, and the
avoidance reads as care. This test runs the case, and both sides of it.

slab1 owns a face by the largest cell index among its vertices, where the index is floor((V - bmin)/h) on a position whose
origin is the slab's own bmin, and merges vertices across slabs by a position key rounded to 1e-7 h. When the surface sits
exactly on grid nodes the key lands on a rounding boundary, two slabs compute different keys for the same vertex, and the
face between them is dropped by BOTH owners: an open surface, no error. Every failure is a BOUNDARY edge, never a
non-manifold one - a face dropped twice, not duplicated.

Run: python3 core/test_slab1_seam.py
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from core12 import mesh_extract
from slab1 import mesh_extract_slabs

def sphere(R):
    def f(P):
        return np.linalg.norm(P, axis=1) - R
    return f

def edges(V, F):
    E = {}
    for f in np.asarray(F, int):
        for i in range(3):
            e = tuple(sorted((f[i], f[(i + 1) % 3])))
            E[e] = E.get(e, 0) + 1
    return sum(1 for v in E.values() if v == 1), sum(1 for v in E.values() if v > 2)

def closed(V, F):
    """chi, boundary edges, edges used by more than two faces - the three numbers that must agree, never one alone."""
    E = {}
    for f in np.asarray(F, int):
        for i in range(3):
            e = tuple(sorted((f[i], f[(i + 1) % 3])))
            E[e] = E.get(e, 0) + 1
    return len(V) - len(E) + len(F), sum(1 for v in E.values() if v == 1), sum(1 for v in E.values() if v > 2)


def seam_disagreements(audit):
    """Direct check, exact by construction: at every seam, the cell set both slabs sampled in the overlap must be identical.
    Inferring seam health from a closed result is what let a non-manifold union pass as a fix."""
    bad = 0
    for a, b in zip(audit, audit[1:]):
        ax = a['axis']
        ka, kb = a['cells'], b['cells']
        m = (ka[:, ax] >= b['i0']) & (ka[:, ax] < a['i1'])
        n = (kb[:, ax] >= b['i0']) & (kb[:, ax] < a['i1'])
        bad += {tuple(t) for t in ka[m]} != {tuple(t) for t in kb[n]}
    return bad


h = 0.001
bmin, bmax = np.array([-0.17] * 3), np.array([0.17] * 3)
bad = 0
for R in (0.15000, 0.14963, 0.15037):          # R/h = 150 exactly, then 0.37 cells either side of the boundary
    f = sphere(R)
    V0, F0 = mesh_extract(f, bmin, bmax, h=h)[:2]
    c0, b0, n0 = closed(V0, F0)
    print('R %.5f  R/h %8.3f  whole  V %6d F %6d  chi %d  boundary %d  >2 %d' % (R, R / h, len(V0), len(F0), c0, b0, n0), flush=True)
    assert (c0, b0, n0) == (2, 0, 0), 'the whole-grid reference must be a closed surface'
    for axis in (0, 2):
        for s in (10, 20):
            audit = []
            V, F = mesh_extract_slabs(f, bmin, bmax, h=h, slabs=s, axis=axis, audit=audit)
            c, b, n = closed(V, F)
            # A PASS REQUIRES ALL THREE NUMBERS, not one: the first version of this fix took boundary edges 16 -> 0 and
            # created 12 edges used by more than two faces doing it, so "closed" was true and worthless.
            seams = seam_disagreements(audit)
            ok = (c, b, n) == (2, 0, 0) and seams == 0
            bad += not ok
            print('   slabs %-2d axis %d  V %6d F %6d  chi %d  boundary %d  >2 %d  seam-cell disagreements %d  %s'
                  % (s, axis, len(V), len(F), c, b, n, seams, 'OK' if ok else 'FAIL'), flush=True)
print('\n%d configurations failed. A closed surface is not optional, and chi with it.' % bad)
assert bad == 0
print('ALL OK')
