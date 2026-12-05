"""slab1 must return a CLOSED surface. This is the check core/test_slab1.py never makes.

test_slab1.py compares face SETS at non-degenerate h and never counts boundary edges - and its own comment says "not 0.013:
that puts the bar end exactly on a grid node". It was written to avoid the one case that breaks the merger, and the
avoidance reads as care. This test runs the case, and both sides of it.

slab1 owns a face by the largest cell index among its vertices, where the index is floor((V - bmin)/h) on a position whose
origin is the slab's own bmin, and merges vertices across slabs by a position key rounded to 1e-7 h. When the surface sits
exactly on grid nodes the key lands on a rounding boundary, two slabs compute different keys for the same vertex, and the
face between them is dropped by BOTH owners: an open surface, no error. Every failure is a BOUNDARY edge, never a
non-manifold one - a face dropped twice, not duplicated.

Run: python3 core/test_slab1_seam.py            (all phases, the default and what a person runs)

PHASES. This file costs 73-105 s on the gate box (nproc 1, shared), which is too close to the 118 s call window for a bound to
report a verdict: it was killed at its 100 s bound and the run was UNOBSERVED. So the work is split by WHAT IT EXAMINES, not by a
timeout guess, and each phase selects a subset of the same assertions:
  a  the degenerate case, R/h exactly 150, both slab axes and both slab counts  (the expensive one)
  b  the two R values either side of the boundary, one axis, both slab counts
  c  the two off-node centres, where the slabbed mesh must equal the whole grid exactly
STUDIO_SEAM_PHASE=a|b|c runs one phase; unset runs all three in the original order. The ASSERTION SITES are unchanged - two
`assert` statements, same text, same order - and the phase only decides which configurations reach them. The pin is green only when
every phase has run green on the same tree (scripts/pins.py SEAM_PHASES), because a phase that did not run is not a pass.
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
    """chi, boundary edges, edges used by more than two faces - the three numbers that must agree, never one alone.

    VECTORISED, SAME THREE NUMBERS. The per-face loop built a dict of `tuple(sorted(...))` keys to count distinct edges: 11.7 s
    of phase b's 47 s, 17 million dict lookups and 15 million sorts, for a set that is arithmetic on the face array. Each corner
    pair becomes one integer key (lo * n + hi, unique per edge), np.unique counts them, and the three numbers follow. The loop
    is kept below as closed_loop, and every phase's printed chi / boundary / >2 lines were diffed against its output: identical."""
    Fa = np.asarray(F, int)
    Vn = int(len(V))
    if len(Fa) == 0:
        return Vn, 0, 0
    a = Fa[:, [0, 1, 2]].ravel()
    b = Fa[:, [1, 2, 0]].ravel()
    lo = np.minimum(a, b).astype(np.int64)
    hi = np.maximum(a, b).astype(np.int64)
    key = lo * np.int64(max(Vn, int(hi.max()) + 1)) + hi
    _, counts = np.unique(key, return_counts=True)
    return Vn - len(counts) + len(Fa), int((counts == 1).sum()), int((counts > 2).sum())


def closed_loop(V, F):
    """The per-face reference implementation, kept so the vectorised one can be checked against it on any mesh."""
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


PHASE = os.environ.get('STUDIO_SEAM_PHASE', 'all').strip().lower() or 'all'
if PHASE not in ('all', 'a', 'b', 'c'):
    raise SystemExit('STUDIO_SEAM_PHASE must be a, b, c or unset (all), not %r' % PHASE)


def want(ph):
    return PHASE == 'all' or PHASE == ph


h = 0.001
bmin, bmax = np.array([-0.17] * 3), np.array([0.17] * 3)
bad = 0
print('SEAM PHASE %s' % PHASE, flush=True)
for R in (0.15000, 0.14963, 0.15037):          # R/h = 150 exactly, then 0.37 cells either side of the boundary
    if not want('a' if R == 0.15000 else 'b'):
        continue
    f = sphere(R)
    V0, F0 = mesh_extract(f, bmin, bmax, h=h)[:2]
    c0, b0, n0 = closed(V0, F0)
    print('R %.5f  R/h %8.3f  whole  V %6d F %6d  chi %d  boundary %d  >2 %d' % (R, R / h, len(V0), len(F0), c0, b0, n0), flush=True)
    assert (c0, b0, n0) == (2, 0, 0), 'the whole-grid reference must be a closed surface'
    # THE SLAB AXIS IS THINNED WHERE IT IS LEAST LIKELY TO FIND THE FAULT, NOT WHERE IT IS CHEAPEST. R/h exactly 150 is the
    # degenerate case - the sphere's surface sits on grid planes and a slab boundary can coincide with it - so it keeps BOTH axes
    # and both slab counts. The two R values either side keep one axis (x, which cuts the pole) and both slab counts. The off-node
    # cases below drop the slab axis entirely: their subject is where the CENTRE sits relative to the grid, not how the slabs are cut.
    # 16 slabbed extractions become 10; measured 41 s -> 26 s on the toolbox clone FOR THIS LOOP ONLY. That number is not the file's
    # cost and was read as if it were: the whole file measures 105 s on the gate box (phases a 38 s, b 44 s, c 27 s), which is why the
    # pin is phased at all. A header number that describes a part and reads as the whole is how the guard came to size a 105 s unit as
    # if it were 73 s.
    for axis in ((0, 2) if R == 0.15000 else (0,)):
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
# OFF THE DEGENERATE CONFIGURATION THE SLABBED MESH MUST BE THE WHOLE GRID'S MESH, EXACTLY - vertices, faces, chi, boundary,
# non-manifold. A tolerance calibrated on a degenerate test case is a description of the degeneracy, not a tolerance: on a node
# the field is exactly zero and the discrete sign is arbitrary, so both paths make a choice and the 12-vertex difference there
# is the coincidence, not a residual disagreement. Move the centre off the grid by fractions of a cell and it goes to zero -
# measured: half a cell 424 130 / 848 256 both paths; 0.3 / 0.7 / 0.1 cells 424 134 / 848 264 both; 0.25 cell in x only
# 424 012 / 848 020 both; centre on a node 423 992 / 847 980 against 423 980 / 847 956.
_offnode = (([0.5, 0.5, 0.5], 'half a cell'), ([0.3, 0.7, 0.1], '0.3/0.7/0.1 cells')) if want('c') else ()
for off, tag in _offnode:
    c = np.array(off) * h
    f = lambda P, c=c: np.linalg.norm(P - c, axis=1) - 0.15
    V0, F0 = mesh_extract(f, bmin, bmax, h=h)[:2]
    c0, b0, n0 = closed(V0, F0)
    for s in (10,):                             # the slab axis is not this case's subject (see above): one slab count, not two
        V, F = mesh_extract_slabs(f, bmin, bmax, h=h, slabs=s, axis=0)
        c, b, n = closed(V, F)
        exact = len(V) == len(V0) and len(F) == len(F0) and (c, b, n) == (c0, b0, n0)
        bad += not exact
        print('   off-node %-14s slabs %-2d  V %6d/%6d F %6d/%6d  chi %d/%d  %s'
              % (tag, s, len(V), len(V0), len(F), len(F0), c, c0, 'EXACT' if exact else 'DIFFERS'), flush=True)

print('\nPHASE %s: %d configurations failed. A closed surface is not optional, and chi with it.' % (PHASE, bad))
assert bad == 0
print('ALL OK')
