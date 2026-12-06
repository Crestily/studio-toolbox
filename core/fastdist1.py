"""fastdist1: the SAME exact mesh distance as kinem1.mesh_distance, with the candidate pairs enumerated under an AABB
prefilter instead of over every triangle pair.

Why: kinem1.mesh_distance computes a bounding-box gap for all len(F1) x len(F2) triangle pairs before it culls any of them.
For the lamp's base (968 triangles) against the shade (23,146) that is 22 million pairs and about 1.4 s a pose, whether the
bodies are touching or far apart. A sweep spends thousands of those poses.

The prefilter: a triangle of body 1 can only hold a pair whose box gap is <= ub if its own box is within ub of body 2's
WHOLE box; the same for body 2. Both tests are O(len(F)) and vectorised. Near contact ub is small, so almost every triangle
of both bodies is dropped before the broadcast, and the pose costs milliseconds. Far apart, ub is large and nothing is
dropped: the far case is unchanged, deliberately. Nothing else changes - the surviving pairs go through the same
`g <= best` cull and the same _exact_pairs call, so the number returned is the number kinem1 returns.

This is not an approximation and not a new distance: it is the same minimum, computed from the same pair tests. The one
claim it makes is that the prefilter cannot discard the pair holding the minimum, and that claim is checked against
kinem1.mesh_distance on real poses (core/test_fastdist1.py), not asserted here.

cull_scale is a TEST HOOK: it multiplies ub inside the prefilter only. cull_scale < 1 makes the prefilter too tight, which
is how the test shows the comparison can see a cull that drops the wrong pair. Production callers leave it at 1.0.
"""
import numpy as np
from scipy.spatial import cKDTree
import kinem1 as K


def mesh_distance_culled(M1, M2, upper=None, cull_scale=1.0):
    with np.errstate(all='ignore'):
        return _culled(M1, M2, upper, cull_scale)


def _culled(M1, M2, upper, cull_scale):
    V1, F1 = M1
    V2, F2 = M2
    ub = cKDTree(V2).query(V1)[0].min()
    ub = min(ub, cKDTree(V1).query(V2)[0].min())
    if upper is not None:
        ub = min(ub, upper)
    ub = ub * (1 + 1e-9) + 1e-12
    T1, T2 = V1[F1], V2[F2]
    lo1, hi1 = T1.min(1), T1.max(1)
    lo2, hi2 = T2.min(1), T2.max(1)
    # ---- prefilter: keep only triangles within ub of the other body's whole box
    m = ub * cull_scale
    blo1, bhi1 = lo1.min(0), hi1.max(0)
    blo2, bhi2 = lo2.min(0), hi2.max(0)
    g1 = np.linalg.norm(np.maximum(np.maximum(blo2 - hi1, lo1 - bhi2), 0.0), axis=1)
    g2 = np.linalg.norm(np.maximum(np.maximum(blo1 - hi2, lo2 - bhi1), 0.0), axis=1)
    i1 = np.nonzero(g1 <= m)[0]
    i2 = np.nonzero(g2 <= m)[0]
    if len(i1) == 0 or len(i2) == 0:
        return float(ub)   # no pair can beat ub; ub is itself a vertex-pair distance, so this is still an upper bound
    lo1s, hi1s = lo1[i1], hi1[i1]
    lo2s, hi2s = lo2[i2], hi2[i2]
    best = ub
    # ---- second level: a KD-tree on triangle centres. When the cull radius is small against the bodies (which is the
    # near-contact case, the case a finder spends its poses in) the centre query returns a handful of candidates instead
    # of every pair. The query is a SUPERSET (a box gap <= best implies |centre distance| <= best + r1 + r2), so the exact
    # box-gap cull below still decides, and the minimum cannot be lost. Far apart the radius swallows the bodies and the
    # broadcast path is cheaper than a 20-million-pair list, so it is used there.
    rad = m + float(np.linalg.norm((hi1 - lo1) / 2, axis=1).max()) + float(np.linalg.norm((hi2 - lo2) / 2, axis=1).max())
    diag = max(float(np.linalg.norm(hi1.max(0) - lo1.min(0))), float(np.linalg.norm(hi2.max(0) - lo2.min(0))))
    if rad < 0.5 * diag:
        c1 = (lo1s + hi1s) / 2
        c2 = (lo2s + hi2s) / 2
        r2max = float(np.linalg.norm((hi2s - lo2s) / 2, axis=1).max())
        r1 = np.linalg.norm((hi1s - lo1s) / 2, axis=1)
        lists = cKDTree(c2).query_ball_point(c1, m + r1 + r2max)
        cnt = np.fromiter((len(x) for x in lists), int, len(lists))
        if cnt.sum():
            ii = np.repeat(np.arange(len(c1)), cnt)
            jj = np.concatenate([np.asarray(x, dtype=int) for x in lists if len(x)])
            gap = np.maximum(np.maximum(lo2s[jj] - hi1s[ii], lo1s[ii] - hi2s[jj]), 0.0)
            keep = np.linalg.norm(gap, axis=1) <= best
            ii, jj = ii[keep], jj[keep]
            for s0 in range(0, len(ii), 20000):
                crossed, best = K._exact_pairs(T1[i1[ii[s0:s0 + 20000]]], T2[i2[jj[s0:s0 + 20000]]], best)
                if crossed:
                    return 0.0
                gap = np.maximum(np.maximum(lo2s[jj[s0 + 20000:]] - hi1s[ii[s0 + 20000:]],
                                            lo1s[ii[s0 + 20000:]] - hi2s[jj[s0 + 20000:]]), 0.0)
                keep = np.linalg.norm(gap, axis=1) <= best
                ii, jj = ii[s0 + 20000:][keep], jj[s0 + 20000:][keep]
                if not len(ii):
                    break
        return float(best)
    step = max(1, int(2_000_000 // max(len(i2), 1)))
    for s in range(0, len(i1), step):
        sl = slice(s, s + step)
        gap = np.maximum(np.maximum(lo2s[None] - hi1s[sl][:, None], lo1s[sl][:, None] - hi2s[None]), 0.0)
        g = np.linalg.norm(gap, axis=2)
        ii, jj = np.nonzero(g <= best)
        if len(ii) == 0:
            continue
        crossed, best = K._exact_pairs(T1[i1[sl][ii]], T2[i2[jj]], best)
        if crossed:
            return 0.0
    return float(best)
