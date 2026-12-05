"""Pinned tests for the doubled-sheet detector (coincident_face_report / drop_doubled_sheets).

Anchors: tests/data/tower_merged_V.npy + _F.npy (70600 faces, the pinned tower mesh). The tower carries ONE FOLD
(faces 42097/42098, 0.0156 m2 each, opposite normals, one shared edge, third vertices differ, centroids 3.7e-5 m apart) and 63 centroid nominations that are slivers, not
coincidence. Dropping the pair is REFUSED because the two faces are not the same triangle: measured, it opens 4 boundary edges and
moves the volume by 1.09e-05.
"""
import sys, os, itertools, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tests', 'data')
FAIL = []


def ck(name, cond, detail=''):
    print('%-58s %s %s' % (name, 'OK' if cond else 'FAIL', detail))
    if not cond: FAIL.append(name)


def reversed_pair():
    V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 0]], float)
    F = np.array([[0, 1, 2], [0, 2, 1], [0, 1, 3], [1, 4, 2]], int)
    return V, F


def tower():
    return np.load(os.path.join(DATA, 'tower_merged_V.npy')), np.load(os.path.join(DATA, 'tower_merged_F.npy'))


# 1. the one safe case: the same triangle with opposite winding is dropped, volume unchanged, nothing else touched
V, F = reversed_pair(); v0 = B.volume((V, F)); r = B.coincident_face_report((V, F))
ck('exact reversed pair: found as a doubled sheet', len(r['sheet']) == 1, r['sheet'])
V2, F2, n, ref = B.drop_doubled_sheets((V, F), r['sheet'])
ck('exact reversed pair: both faces dropped', n == 1 and len(F2) == len(F) - 2 and not ref)
ck('exact reversed pair: volume unchanged', abs(B.volume((V2, F2)) - v0) < 1e-15, 'delta %.2e' % (B.volume((V2, F2)) - v0))

# 2. coincident but NOT the same triangle: opposite normals, equal area, one vertex moved 1e-4. Must be found and REFUSED.
V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1 + 1e-4, 1e-4], [0, 0, 1]], float)
F = np.array([[0, 1, 2], [1, 0, 3], [0, 2, 4]], int)
r = B.coincident_face_report((V, F))
ck('coincident-not-identical pair is a FOLD, not a sheet', len(r['fold']) == 1 and not r['sheet'], r['fold'])
V2, F2, n, ref = B.drop_doubled_sheets((V, F), r['fold'])
ck('a fold is never dropped', n == 0 and len(F2) == len(F))

# 3. bucket boundary: main's fault in the cheap path. A pair 1e-12 apart must be found wherever it lands in the grid, including
#    straddling two cells. The grid origin is the minimum centroid, so an anchor triangle far below puts face A at a chosen
#    fractional cell coordinate; 0.999 and 1.001 of a cell is the straddle.
found_all = True; straddle_seen = False
for frac in (0.001, 0.5, 0.999, 1.001):
    tol = None
    base = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    med = 1.0
    tol = B.DOUBLED_TOL_FACTOR * med
    x = -1000.0 + 100.0 * tol + frac * tol
    V = np.vstack([base + [x, 0, 0], base + [x + 1e-12, 0, 0], base + [-1000.0, 0, 0]])
    F = np.array([[0, 1, 2], [3, 5, 4], [6, 7, 8]], int)
    r = B.coincident_face_report((V, F))
    got = len(r['sheet']) + len(r['fold']) + len(r['stacked']) + len(r['duplicate']) + len(r['partial'])
    found_all &= got >= 1
    if abs(frac - 0.999) < 1e-9 or abs(frac - 1.001) < 1e-9: straddle_seen = True
ck('pair 1e-12 apart found at every cell fraction incl. the boundary', found_all, 'straddle cases exercised: %s' % straddle_seen)

# 4. the tower pin: one cancelling pair, refused, volume untouched, and the sliver nominations rejected rather than reported
V, F = tower(); v0 = B.volume((V, F)); r = B.coincident_face_report((V, F))
ck('tower: no doubled sheet', not r['sheet'], r['sheet'])
ck('tower: exactly one FOLD', len(r['fold']) == 1, r['fold'])
ck('tower: that fold is 42097/42098 at 0.0156 m2', r['fold'][0][:2] == (42097, 42098) and abs(r['fold'][0][2] - 0.0156) < 1e-4, r['fold'][0])
ck('tower: sliver nominations rejected, not reported as coincidence', r['rejected'] >= 50, 'rejected %d' % r['rejected'])
V2, F2, n, ref = B.drop_doubled_sheets((V, F))
ck('tower: fold never dropped, mesh untouched', n == 0 and len(F2) == len(F))
ck('tower: volume unchanged by the refusal', abs(B.volume((V2, F2)) - v0) < 1e-12, 'volume %.6f' % v0)
# and what the refusal is protecting against, measured:
V3, F3 = B._asmesh((V, F)); drop = np.zeros(len(F3), bool)
for i, j, _a in r['fold']: drop[i] = drop[j] = True
c = B.check((V3, F3[~drop]))
ck('tower: dropping the fold anyway opens boundary edges (the reason it is never dropped)', c['boundary_edges'] == 4, 'boundary %d, volume delta %.2e' % (c['boundary_edges'], c['volume'] - v0))

print('\n%s' % ('ALL OK' if not FAIL else 'FAILURES: %s' % FAIL))
sys.exit(1 if FAIL else 0)
