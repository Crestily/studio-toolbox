"""geo1: the geodesic chord between two sets of surface points - a property of the geometry, not a direction we chose.

THE GAP ACROSS A GROOVE IS THE GEODESIC CHORD BETWEEN THE TWO LIPS. The perpendicular walk used before this measured a
direction we picked, and on a curved groove the perpendicular is an UPPER BOUND on the chord, never the chord. Measured
on the form's longitudinal seam: the perpendicular ladder fell 33.75 -> 33.75 -> 33.00 -> 32.25 -> 31.50 mm as the search
window widened, and fell again to 32.25 at half the step, so it had NO MINIMUM in the family being searched. A
measurement that depends on a direction must be defined by a property of the geometry.

A general tool on purpose: any two sets of vertices on one mesh, shortest path along the surface. It is not about panels -
it serves seams, junctions, layout and anything that has to know how far apart two edges of one surface are.

Method: Dijkstra on the mesh's own edge graph. Exact along the edges, an upper bound between them, and it converges as the
mesh refines - so the same convergence test that failed on the perpendicular walk is the one that validates this.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra


def edge_graph(V, F):
    """Undirected vertex graph of a triangle mesh, weighted by edge length in metres."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    e = np.unique(e, axis=0)
    w = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    n = len(V)
    return coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()


def loop_gap(V, F, A, B, G=None):
    """Shortest path along the surface from any vertex in A to any vertex in B.

    Returns (distance_m, path_vertices). distance is inf when the two sets are not connected on the mesh - which is a
    closure question, not a gap, and the caller must not read it as a number.
    """
    V = np.asarray(V, float)
    G = edge_graph(V, F) if G is None else G
    A = np.asarray(A, int)
    B = np.asarray(B, int)
    d, pred = dijkstra(G, indices=A, return_predecessors=True)
    d = np.atleast_2d(d)
    pred = np.atleast_2d(pred)
    best, ai, bi = np.inf, -1, -1
    for k in range(d.shape[0]):
        row = d[k, B]
        if not np.isfinite(row).any():
            continue
        j = int(np.argmin(row))
        if row[j] < best:
            best, ai, bi = float(row[j]), k, int(B[j])
    if not np.isfinite(best):
        return np.inf, np.array([], int)
    path = [bi]
    cur = bi
    while cur != int(A[ai]):
        nxt = int(pred[ai, cur])
        if nxt == -9999 or len(path) > len(V):
            break
        cur = nxt
        path.append(cur)
    return best, np.array(path[::-1], int)


def chord_between_lips(V, F, lipA, lipB, G=None):
    """The gap across a groove: geodesic chord between two lip vertex sets, with the straight-line chord beside it.

    The straight-line distance is printed beside the surface chord because the pair is the diagnosis: on a straight groove
    they agree, and where the surface bends the surface chord is the longer of the two and the only one that is a width.
    """
    V = np.asarray(V, float)
    d, path = loop_gap(V, F, lipA, lipB, G=G)
    if not np.isfinite(d) or len(path) == 0:
        return d, np.nan, path
    straight = float(np.linalg.norm(V[path[0]] - V[path[-1]]))
    return d, straight, path
