"""geo3: geodesic distance by SUBDIVIDING each triangle and running Dijkstra on the subdivided graph.

WHY THIS AND NOT THE OTHER TWO:
  geo1 (Dijkstra on the mesh's own edges) cannot cross a triangle, so on a uniformly refined mesh it converges to the best
       broken line in the mesh's fixed edge directions - measured as a FLAT +17.8 per cent error over a 245-fold refinement.
  geo2 (fast marching) has a local solve that UNDER-estimates even when fed the exact answers (candidate 4.400 mm against an
       exact 4.472 on a flat plane), and a first-order upwind scheme cannot under-estimate.
  geo3 makes the graph itself dense enough that its edge directions span every direction: each triangle is subdivided into
       m^2 small triangles, and the subdivided edges run in many directions. The graph metric then converges to the surface
       metric as m grows, which is the property the other two lacked.

Cost is (triangles x m^2) points, so m is the accuracy knob and it must be calibrated, not guessed: the control is a flat
plane whose answer is arithmetic, then a cylinder whose answer is a helix.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra


def subdivide(V, F, m):
    """Barycentric lattice of order m on every triangle. Returns (V2, F2)."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    m = int(m)
    if m < 1:
        return V.copy(), F.copy()
    verts = list(map(tuple, V))
    edge_id = {}
    tri_id = {}

    def edge_point(a, b, pos_from_a):
        """A point on edge a-b at pos_from_a/m measured from a; shared by both triangles on that edge."""
        lo, hi = (a, b) if a < b else (b, a)
        pos = pos_from_a if a < b else m - pos_from_a
        key = (lo, hi, pos)
        if key in edge_id:
            return edge_id[key]
        t = pos / float(m)
        verts.append(tuple(V[lo] + t * (V[hi] - V[lo])))
        edge_id[key] = len(verts) - 1
        return edge_id[key]

    def tri_point(t, i, j):
        key = (t, i, j)
        if key in tri_id:
            return tri_id[key]
        a, b, c = F[t]
        k = m - i - j
        p = (i * V[a] + j * V[b] + k * V[c]) / float(m)
        verts.append(tuple(p))
        tri_id[key] = len(verts) - 1
        return tri_id[key]

    faces = []
    for t in range(len(F)):
        a, b, c = F[t]

        def pid(i, j):
            # point = (i*Va + j*Vb + k*Vc)/m with k = m - i - j. THE THREE CORNERS WERE PERMUTED IN THE FIRST VERSION:
            # (m,0) is a, (0,m) is b, (0,0) is c, and getting that wrong re-connects the lattice to the wrong vertices.
            k = m - i - j
            if i == m:
                return a
            if j == m:
                return b
            if k == m:
                return c
            if k == 0:
                return edge_point(a, b, i)
            if j == 0:
                return edge_point(a, c, i)
            if i == 0:
                return edge_point(b, c, j)
            return tri_point(t, i, j)

        for i in range(m):
            for j in range(m - i):
                faces.append((pid(i, j), pid(i + 1, j), pid(i, j + 1)))
                if i + j <= m - 2:
                    faces.append((pid(i + 1, j), pid(i + 1, j + 1), pid(i, j + 1)))
    return np.array(verts, float), np.array(faces, int)


def edge_graph(V, F):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    e = np.unique(e, axis=0)
    w = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    n = len(V)
    return coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()


def distance(V, F, source_xyz, target_xyz, m=4):
    """Geodesic distance between the nearest vertices to two points, on the mesh subdivided to order m."""
    V2, F2 = subdivide(V, F, m)
    G = edge_graph(V2, F2)
    s = int(np.argmin(np.linalg.norm(V2 - np.asarray(source_xyz, float), axis=1)))
    t = int(np.argmin(np.linalg.norm(V2 - np.asarray(target_xyz, float), axis=1)))
    d = dijkstra(G, indices=s, min_only=True) if False else dijkstra(G, indices=[s])[0]
    return float(d[t]), V2, F2
