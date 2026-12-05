"""Duplicate faces and folds on the 120 m tower, stated with the tolerance that produced the count.

The count is only meaningful with its tolerance beside it: the detector hashes vertices into cells of tol_factor x the
TESTED MESH'S OWN MEDIAN EDGE, so a count on the merged body is not comparable to a count per drum, and a count at 2 per
cent of the median edge is not comparable to one at 0.5 per cent. Both are printed. The hash only NOMINATES a pair; a
nominated pair counts only when one face's vertices sit on the other's within 10 per cent of the shorter face's shortest
edge, in some vertex order - the same confirmation bool1 uses, because a hash cell shared by two small slivers is not a
duplicate (14 of 14 nominated faces were false on a cylinder/prism union whose median edge was 0.11 m and whose slivers
were 1e-3 m).
"""
import sys, itertools, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
import bool1 as B
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
print('[dup] input exports/twr1_mesh_cut.npz: %d verts %d faces, %d piece(s)' % (len(V), len(F), int(z['pieces'][0])), flush=True)
tri = V[F]; el = np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2)
med = float(np.median(el.ravel()))
print('[dup] median edge of THIS mesh %.4f m; edge length p1 %.4f p99 %.4f m' % (med, np.percentile(el, 1), np.percentile(el, 99)), flush=True)
ck = B.check((V, F))
print('[dup] topology of the same mesh: closed %s manifold %s boundary edges %d non-manifold edges %d flipped edges %d volume %.2f m3'
      % (ck['closed'], ck['manifold'], ck['boundary_edges'], ck['nonmanifold_edges'], ck['flipped_edges'], ck['volume']), flush=True)


def duplicates(tol_factor):
    tol = tol_factor * med
    q = np.round(V / max(tol, 1e-12)).astype(np.int64); keys = np.sort(q[F], axis=1)
    _, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel()
    dup = np.zeros(len(F), bool)
    for g in np.nonzero(cnt > 1)[0]:
        mem = np.nonzero(inv == g)[0]
        for a, b in itertools.combinations(mem[:50], 2):
            tol_p = 0.1 * min(el[a].min(), el[b].min())
            if min(np.linalg.norm(tri[a] - tri[b][list(p)], axis=1).max() for p in itertools.permutations(range(3))) <= tol_p:
                dup[a] = dup[b] = True
    return int(dup.sum()), tol, np.nonzero(dup)[0]


for tf in (0.005, 0.02, 0.10):
    n, tol, idx = duplicates(tf)
    where = ''
    if n:
        C = tri[idx].mean(1)
        where = ' first at (%.3f, %.3f, %.3f) m, faces %s' % (C[0][0], C[0][1], C[0][2], idx[:6].tolist())
    print('[dup] tol %.1f per cent of the median edge (%.4f m): %d duplicate faces of %d (%.4f per cent)%s'
          % (100 * tf, tol, n, len(F), 100.0 * n / len(F), where), flush=True)
