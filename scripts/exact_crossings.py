"""Exact triangle-triangle crossing count for any closed mesh: a general check, not object-specific.

formcheck1.self_intersections flags pairs whose vertices lie strictly on both sides of EACH OTHER'S PLANE. That is necessary for two
triangles to cross, not sufficient: two non-touching triangles on a surface that bends within a few cells satisfy it without touching.
This script takes the candidate pairs from that same test and keeps only those where an edge of one triangle really pierces the other
(segment-triangle, Moller-Trumbore, both directions). Usage: python3 scripts/exact_crossings.py MESH.npz  -> prints candidates and exact crossings.
"""
import sys, os
import numpy as np, inspect
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core')]
import formcheck1 as FC


def candidates(M):
    src = inspect.getsource(FC.self_intersections).replace("    return out\n", "    out['H']=H\n    return out\n")
    ns = dict(FC.__dict__); exec(src, ns)
    return ns['self_intersections'](M)['H']


def _pierce(tA, tB, eps=1e-12):
    """edges of tA (n,3,3) against the interior of tB (n,3,3): count of edges that pass through tB between their end points."""
    hit = np.zeros(len(tA), int)
    e1 = tB[:, 1] - tB[:, 0]; e2 = tB[:, 2] - tB[:, 0]
    for k in range(3):
        p0 = tA[:, k]; p1 = tA[:, (k + 1) % 3]; d = p1 - p0
        h = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, h)
        ok = np.abs(a) > eps
        f = np.where(ok, 1.0 / np.where(ok, a, 1), 0.0)
        s = p0 - tB[:, 0]
        u = f * np.einsum('ij,ij->i', s, h)
        q = np.cross(s, e1)
        v = f * np.einsum('ij,ij->i', d, q)
        t = f * np.einsum('ij,ij->i', e2, q)
        hit += (ok & (u > 1e-9) & (v > 1e-9) & (u + v < 1 - 1e-9) & (t > 1e-9) & (t < 1 - 1e-9)).astype(int)
    return hit


def exact_crossings(V, F, H):
    tri = V[F]
    A, B = tri[H[:, 0]], tri[H[:, 1]]
    real = (_pierce(A, B) + _pierce(B, A)) > 0
    return H[real]


if __name__ == '__main__':
    d = np.load(sys.argv[1]); V = np.asarray(d['V'], float); F = np.asarray(d['F'], int)
    M = FC.Mesh(V, F)
    H = candidates(M)
    R = exact_crossings(V, F, H)
    print('plane-straddle candidates %d, exact crossings %d (median edge %.3g mm)' % (len(H), len(R), 1000 * M.edge_median))
    if len(R):
        P = V[F[R[:, 0]]].mean(1)
        print('exact crossings centroid min %s max %s; first at %s' % (np.round(P.min(0), 3), np.round(P.max(0), 3), np.round(P[0], 3)))
