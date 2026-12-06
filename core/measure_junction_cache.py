"""The junction cache, and the control that decides whether it is safe: a STALE KEY must recompute, not serve.

A stale junction curve is worse than no cache, because it is a wrong body that still looks certified. So this measures the thing
that can go wrong rather than the thing that goes right: for each component of the key in turn - the geometry, h, the band - it
changes that component and asserts that the next call RECOMPUTES and returns a curve that actually differs. A hit that returns
the same points and a miss that returns different ones are both asserted; a run where a changed key still hits is a FAIL.

What is NOT in the key, and why it cannot matter:
  - max_pts: the cache holds the lattice hits, not the subsample, so callers asking 4,000 and 6,000 points share the scan and
    subsample from the same array with the same seed. It is a view of the work, not a different question.
  - the band tolerance: it IS in the key (the band changes which points are junction points).
  - module constants that change the SEARCH but not the ANSWER (the 0.5h lattice step, the 6e7 grid ceiling, the random seed):
    the step and the ceiling are module constants no caller sets, so two calls that differ only in them cannot both happen inside
    one process. If one is ever made per-call, it has to join the key or the cache serves a curve computed at another resolution.
"""
import sys, os, time
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import bool1 as B
import sdf1
import blend1 as BL

FAIL = []
def chk(name, ok, detail=''):
    print('%s %s %s' % ('PASS' if ok else 'FAIL', name, detail), flush=True)
    if not ok:
        FAIL.append(name)

def box(centre, size=(20., 20., 20.)):
    return B.box(center=centre, size=size)

def main():
    h = 2.0
    V1, F1 = box((0, 0, 0)); V2, F2 = box((8, 0, 0))
    A = sdf1.MeshField(V1, F1, h); Bf = sdf1.MeshField(V2, F2, h)
    BL.cache_clear(disk=True)   # a control that assumes a cold disk fails the moment a previous run leaves a valid entry behind,
    # and that is exactly what happened at 08:01: the first call was served from disk (disk_hit 1) and two assertions went red
    # because they expected miss 1. The cache was right and the control was wrong; the disk path is now tested explicitly below.
    t0 = time.time(); P1 = BL.junction_points(A, Bf, h); t1 = time.time() - t0
    t0 = time.time(); P2 = BL.junction_points(A, Bf, h); t2 = time.time() - t0
    chk('same key hits and returns the same points',
        BL.CACHE_STATS['miss'] == 1 and BL.CACHE_STATS['hit'] == 1 and len(P1) == len(P2) and np.array_equal(P1, P2),
        'miss %d hit %d, %d pts, %.3f s then %.3f s' % (BL.CACHE_STATS['miss'], BL.CACHE_STATS['hit'], len(P1), t1, t2))
    P3 = BL.junction_points(A, Bf, h, max_pts=len(P1) + 7)
    chk('a larger max_pts is served from the same scan, not a new one', BL.CACHE_STATS['miss'] == 1 and len(P3) > len(P2),
        'miss still %d, %d pts against %d' % (BL.CACHE_STATS['miss'], len(P3), len(P2)))

    # control 1: a vertex moved. The geometry is in the key, so this must recompute AND give a different curve.
    V1b = V1.copy(); V1b[0] += 1e-3
    Ab = sdf1.MeshField(V1b, F1, h)
    m0 = BL.CACHE_STATS['miss']
    Pb = BL.junction_points(Ab, Bf, h)
    chk('a moved vertex misses and the curve differs',
        BL.CACHE_STATS['miss'] == m0 + 1 and not (len(Pb) == len(P2) and np.array_equal(Pb, P2)),
        'miss %d -> %d, %d pts vs %d, max |dP| %.3e' % (m0, BL.CACHE_STATS['miss'], len(Pb), len(P2),
            float(np.abs(Pb - P2).max()) if Pb.shape == P2.shape else float('nan')))

    # control 2: h changed.
    m0 = BL.CACHE_STATS['miss']
    Ph = BL.junction_points(A, Bf, h * 0.95)
    chk('a changed h misses and the curve differs',
        BL.CACHE_STATS['miss'] == m0 + 1 and not (len(Ph) == len(P2) and np.array_equal(Ph, P2)),
        'miss %d -> %d, %d pts vs %d' % (m0, BL.CACHE_STATS['miss'], len(Ph), len(P2)))

    # control 3: the band changed.
    m0 = BL.CACHE_STATS['miss']
    Pn = BL.junction_points(A, Bf, h, band=2.2 * h)
    chk('a changed band misses and the curve differs',
        BL.CACHE_STATS['miss'] == m0 + 1 and not (len(Pn) == len(P2) and np.array_equal(Pn, P2)),
        'miss %d -> %d, %d pts vs %d' % (m0, BL.CACHE_STATS['miss'], len(Pn), len(P2)))

    # control 4: a DIFFERENT field object with the SAME geometry must HIT - the key is content, not identity.
    A2 = sdf1.MeshField(V1.copy(), F1.copy(), h)
    h0 = BL.CACHE_STATS['hit']
    _ = BL.junction_points(A2, Bf, h)
    chk('a second object with identical geometry hits (key is content, not identity)', BL.CACHE_STATS['hit'] == h0 + 1,
        'hit %d -> %d' % (h0, BL.CACHE_STATS['hit']))
    # control 5: the disk path. Memory cleared, fresh field objects, so this reads as a new process; the entry must be served
    # from disk with identical points, which is the half of the cache that makes the gate's two dozen invocations one recompute.
    BL._JUNCTION_CACHE.clear()
    d0 = BL.CACHE_STATS['disk_hit']; m0 = BL.CACHE_STATS['miss']
    A3 = sdf1.MeshField(V1.copy(), F1.copy(), h); B3 = sdf1.MeshField(V2.copy(), F2.copy(), h)
    Pd = BL.junction_points(A3, B3, h)
    chk('a new process reads the curve from disk with identical points',
        BL.CACHE_STATS['disk_hit'] == d0 + 1 and BL.CACHE_STATS['miss'] == m0 and len(Pd) == len(P2) and np.array_equal(Pd, P2),
        'disk_hit %d -> %d, miss %d -> %d, %d pts' % (d0, BL.CACHE_STATS['disk_hit'], m0, BL.CACHE_STATS['miss'], len(Pd)))
    print('CACHE_STATS %s  load %s' % (BL.CACHE_STATS, np.round(os.getloadavg(), 2)))
    print('%d PASS, %d FAIL' % (8 - len(FAIL), len(FAIL)) if False else ('ALL PASS' if not FAIL else 'FAILED: %s' % FAIL))

if __name__ == '__main__':
    main()
