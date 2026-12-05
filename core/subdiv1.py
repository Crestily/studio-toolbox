"""subdiv1: a closed quad cage evaluated to a subdivision limit mesh, at a chord error you name.

The interface the surface-kernel research closed on Dec 5: the engine's solid is a closed manifold TRIANGLE mesh, so a
subdivision limit surface does not need a NURBS conversion to become a body. It needs to be evaluated to a mesh and
handed to bool1. This module is that producer and nothing else. It knows no object: a cage is vertices and quad faces,
a limit mesh is triangles, and every length is in model units (the repo declares no physical unit; nothing here invents one).

  cage_check(V, Q)             closed / manifold / flipped / boundary edges, euler, valence histogram, extraordinary count
  orient_quads(V, Q)           consistent winding across a closed cage (BFS), so the cage can be checked before it is used
  cage_from_patches(surfaces)  the cage a freeform authoring layer produces: stitch freeform1.NurbsSurface control nets
  subdivide(V, Q, levels)      Catmull-Clark (surf1.catmull_clark), quads in, quads out, no creases
  limit_positions(V, Q)        the limit point of every vertex in one stencil (no further subdivision)
  chord_error(Vc, Qc, Vf, Qf)  how far the limit surface leaves the coarse polyhedron: the LIMIT point of every refined
                               vertex measured against the coarse mesh. Sampled at the refined vertices - it is a measured
                               sampling of the deviation, not a proven maximum.
  target_rel(V, Q, rel)        a chord-error target named as a fraction of the cage's own bbox diagonal (unit-free)
  to_target(V, Q, target)      the LOWEST subdivision level whose chord error is at or under the target, with the history
  mesh_at(V, Q, level)         the whole link: subdivide, triangulate, orient outward, prove by bool1.check alone; raises
                               NotASolid rather than returning a body that failed the proof

Why the limit stencil instead of "subdivide a lot": a limit point is exact and costs one pass over the one-ring, so the
chord error is a property of the level, not of how patient the caller was. The stencil is the standard Catmull-Clark
limit position for a smooth vertex of valence n,
    P_inf = (n^2 P + 4 sum(E_i) + sum(F_i)) / (n (n + 5)),
with E_i the edge-neighbours and F_i the vertex diagonally opposite P in each incident quad. core/test_subdiv1.py
verifies it against actual subdivision rather than against the formula it was written from.
"""
import numpy as np
from scipy.spatial import cKDTree

import surf1
import bool1


class NotASolid(RuntimeError):
    """Raised when a limit mesh does not pass bool1.check as a closed manifold body. A partial body is never returned."""


class NotACage(ValueError):
    """Raised when a cage cannot be a closed quad cage: wrong face width, boundary edge, or no consistent winding."""


def _as_quads(V, Q):
    V = np.asarray(V, float)
    Q = np.asarray(Q, int)
    if Q.ndim != 2 or Q.shape[1] != 4:
        raise NotACage('subdiv1: a cage is quads; got faces of width %s'
                       % (Q.shape[1] if Q.ndim == 2 else Q.shape,))
    return V, Q


# ------------------------------------------------------------------ the cage
def _edge_faces(Q):
    em = {}
    for fi in range(len(Q)):
        for k in range(4):
            a, b = int(Q[fi, k]), int(Q[fi, (k + 1) % 4])
            em.setdefault((a, b) if a < b else (b, a), []).append(fi)
    return em


def _dir(Q, fi, a, b):
    """True when face fi traverses the directed edge a->b."""
    for k in range(4):
        if int(Q[fi, k]) == a and int(Q[fi, (k + 1) % 4]) == b:
            return True
    return False


def orient_quads(V, Q):
    """Consistent winding over a closed cage: neighbouring quads traverse their shared edge in OPPOSITE directions.
    Returns (V, Q, flips). Raises NotACage when the cage is not orientable or an edge has more than two faces.
    The OUTWARD sign is not decided here - bool1.orient decides that on the triangles, by nesting parity."""
    V, Q = _as_quads(V, Q)
    Q = Q.copy()
    em = _edge_faces(Q)
    multi = [e for e, fs in em.items() if len(fs) > 2]
    if multi:
        raise NotACage('subdiv1: %d edge(s) carry more than two quads, e.g. %s' % (len(multi), multi[0]))
    seen = np.zeros(len(Q), bool)
    flips = 0
    for s in range(len(Q)):
        if seen[s]:
            continue
        seen[s] = True
        stack = [s]
        while stack:
            f = int(stack.pop())
            for k in range(4):
                a, b = int(Q[f, k]), int(Q[f, (k + 1) % 4])
                kk = (a, b) if a < b else (b, a)
                for g in em[kk]:
                    if g == f:
                        continue
                    fw_g = _dir(Q, g, a, b)
                    if fw_g:                      # same direction as f on a shared edge: g is turned over
                        Q[g] = Q[g][::-1]
                        flips += 1
                    if not seen[g]:
                        seen[g] = True
                        stack.append(g)
    return V, Q, flips


def cage_check(V, Q, tol=1e-12):
    """Everything a cage can be wrong about, counted rather than judged. `closed` means every edge is shared by exactly
    two quads; `manifold` adds consistent winding and no edge with more than two faces; `extraordinary` counts vertices
    whose valence is not 4 (a regular quad grid has none, and that is a limitation to state, not a quality claim)."""
    V, Q = _as_quads(V, Q)
    e = np.vstack([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
    key = np.sort(e, axis=1)
    uniq, cnt = np.unique(key, axis=0, return_counts=True)
    b = int((cnt == 1).sum())
    nm = int((cnt > 2).sum())
    _, dc = np.unique(e[:, 0] * len(V) + e[:, 1], return_counts=True)
    flip = int((dc > 1).sum())
    val = np.bincount(Q.reshape(-1), minlength=len(V))
    used = val > 0
    q = V[Q]
    area = 0.5 * (np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
                  + np.linalg.norm(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 0]), axis=1))
    return dict(closed=b == 0, manifold=(nm == 0 and flip == 0), boundary_edges=b, nonmanifold_edges=nm,
                flipped_edges=flip, verts=int(used.sum()), unused_verts=int((~used).sum()), quads=len(Q),
                edges=int(len(uniq)), euler=int(used.sum() - len(uniq) + len(Q)),
                extraordinary=int(((val != 4) & used).sum()), valence=val[used],
                degenerate_quads=int((area <= tol).sum()), area=float(area.sum()),
                bbox_diag=float(np.linalg.norm(V[used].max(0) - V[used].min(0))))


def cage_from_patches(surfaces, m=4, tol=1e-9):
    """The cage a freeform authoring layer hands over: each patch SAMPLED on an m x m grid of its own domain, the six
    grids stitched into one closed quad cage. The vertices lie on the freeform surface, so the cage is the freeform
    authoring at cage resolution and not a separate hand-built mesh.

    THE STITCH IS EXACT, NOT A WELD, and the reason is a property of the authoring step: patches that share a boundary
    row share the same boundary data points, and when they are interpolated on UNIFORM parameters they share the same
    knot vector too, so both patches evaluate that boundary at the same parameter to the same point. The report MEASURES
    the residual anyway (max_shared_gap, the distance between points that were merged) instead of trusting the argument.

    Returns (V, Q, report): patches, m, vertices merged, max_shared_gap, dedup tolerance, quads flipped by orient_quads."""
    V = []
    Q = []
    index = {}
    merged = 0
    gap = 0.0
    scale = 1.0 / float(tol)
    for S in surfaces:
        _, _, X = S.grid_fast(int(m), int(m))          # uniform parameter sampling over the patch's own domain
        ids = np.empty((m, m), int)
        for i in range(m):
            for j in range(m):
                p = X[i, j]
                k = (int(round(p[0] * scale)), int(round(p[1] * scale)), int(round(p[2] * scale)))
                if k in index:
                    ids[i, j] = index[k]
                    merged += 1
                    gap = max(gap, float(np.linalg.norm(p - V[index[k]])))
                else:
                    ids[i, j] = len(V)
                    index[k] = len(V)
                    V.append(p)
        for i in range(m - 1):
            for j in range(m - 1):
                Q.append([ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]])
    V = np.asarray(V, float)
    Q = np.asarray(Q, int)
    V, Q, flips = orient_quads(V, Q)
    return V, Q, dict(patches=len(surfaces), m=int(m), merged_vertices=merged, max_shared_gap=gap,
                      dedup_tol=tol, flipped_by_orient=flips)


# ------------------------------------------------------------------ the limit surface
def subdivide(V, Q, levels=1):
    """Catmull-Clark, quads in, quads out. No creases and no corners: a cage is smooth, and a crease is a different
    authoring decision that this link does not make for the caller."""
    V, Q = _as_quads(V, Q)
    Vc, Qc = surf1.catmull_clark(V, Q.tolist(), {}, levels=int(levels))
    return np.asarray(Vc, float), np.asarray(Qc, int)


def limit_positions(V, Q):
    """The Catmull-Clark limit point of every vertex, one stencil over the one-ring. Raises NotACage on a cage with a
    boundary edge, because the smooth limit stencil is not defined there (a border needs its own rule and this module
    does not pretend to have one)."""
    V, Q = _as_quads(V, Q)
    r = cage_check(V, Q)
    if r['boundary_edges']:
        raise NotACage('subdiv1.limit_positions: %d boundary edge(s); the smooth limit stencil is undefined on a border'
                       % r['boundary_edges'])
    n = len(V)
    nb = np.zeros((n, 3))
    dg = np.zeros((n, 3))
    cnt = np.zeros(n)
    for k in range(4):
        v = Q[:, k]
        np.add.at(nb, v, V[Q[:, (k + 1) % 4]] + V[Q[:, (k + 3) % 4]])
        np.add.at(dg, v, V[Q[:, (k + 2) % 4]])
        np.add.at(cnt, v, 1)
    val = cnt
    return (val[:, None] ** 2 * V + 2.0 * nb + dg) / (val * (val + 5.0))[:, None]


def _incident(V, T):
    """CSR vertex -> triangle incidence."""
    flat = T.reshape(-1)
    order = np.argsort(flat, kind='stable')
    tri_of = (order // 3)
    counts = np.bincount(flat, minlength=len(V))
    start = np.r_[0, np.cumsum(counts)[:-1]]
    return counts, start, tri_of


def chord_error(Vc, Qc, Vf, Qf, k=8):
    """Distance from the LIMIT surface to the coarse polyhedron, sampled at the refined mesh's vertices.

    For every vertex of the refined cage: its exact limit point (limit_positions on the refined cage), then the exact
    distance from that point to the coarse TRIANGLE mesh. The candidate triangles are the ones incident to the k nearest
    coarse vertices, which always contains a point at the distance to the nearest vertex, so the answer is never an
    overestimate; with k = 8 on a quad mesh of comparable cell size the closest triangle is in that set. Reported as
    max / mean / p99 with the sample count, so the sampling is visible where the number is used."""
    Vc, Qc = _as_quads(Vc, Qc)
    Vf, Qf = _as_quads(Vf, Qf)
    P = limit_positions(Vf, Qf)
    Tc = surf1.tri(Qc)
    counts, start, tri_of = _incident(Vc, Tc)
    tree = cKDTree(Vc)
    k = int(min(k, len(Vc)))
    _, idx = tree.query(P, k=k)
    idx = np.atleast_2d(idx if k > 1 else idx[:, None])
    vlist = idx.reshape(-1)
    g_cnt = counts[vlist]
    rep = np.repeat(np.arange(len(vlist)), g_cnt)
    off = np.arange(len(rep)) - np.repeat(np.cumsum(g_cnt) - g_cnt, g_cnt)
    tri_ids = tri_of[start[vlist][rep] + off]
    q_ids = rep // k
    A, B, C = Vc[Tc[tri_ids, 0]], Vc[Tc[tri_ids, 1]], Vc[Tc[tri_ids, 2]]
    d2, _ = _point_tri_dist2(P[q_ids], A, B, C)
    best = np.full(len(P), np.inf)
    np.fmin.at(best, q_ids, d2)
    d = np.sqrt(best)
    return dict(max=float(d.max()), mean=float(d.mean()), p99=float(np.percentile(d, 99)),
                samples=int(len(P)), k=k, coarse_tris=int(len(Tc)))


def _point_tri_dist2(P, A, B, C):
    from spatial1 import point_tri_dist2
    return point_tri_dist2(P, A, B, C)


def target_rel(V, Q, rel):
    """A chord-error target as a fraction of the cage's own bbox diagonal, so the target carries no unit."""
    r = cage_check(V, Q)
    return float(rel) * r['bbox_diag']


def to_target(V, Q, target, max_levels=7, min_level=1):
    """The LOWEST level whose chord error is at or under `target`. The error at level L is measured between level L and
    level L+1, so a level is never credited with an error it does not have. Returns the mesh at that level plus the whole
    history, including the levels it rejected - a target that no level reached raises instead of returning the last one."""
    V, Q = _as_quads(V, Q)
    Vc, Qc = V, Q
    hist = []
    for lev in range(1, int(max_levels) + 1):
        Vn, Qn = subdivide(Vc, Qc, 1)
        err = chord_error(Vc, Qc, Vn, Qn)
        hist.append(dict(level=lev, quads=len(Qc), error=err['max']))
        if lev >= min_level and err['max'] <= target:
            return dict(level=lev, V=Vc, Q=Qc, error=err, history=hist, target=float(target))
        Vc, Qc = Vn, Qn
    raise ValueError('subdiv1.to_target: chord error %.6g still above target %.6g at level %d (last %.6g)'
                     % (hist[-1]['error'], target, hist[-1]['level'], hist[-1]['error']))


def triangles(V, Q, orient=True):
    """Quads -> triangles, outward by nesting parity (bool1.orient). The sign is decided by the boolean's own rule so a
    limit mesh enters bool1 with the same convention as every other body in the engine."""
    V, Q = _as_quads(V, Q)
    T = surf1.tri(Q)
    if not orient:
        return V, T
    return bool1.orient((V, T))


def mesh_at(V, Q, level, orient=True):
    """The whole link: subdivide to `level`, triangulate, orient outward, prove by bool1.check ALONE. Returns
    (V, F, verdict). Raises NotASolid, naming the check fields, if the body is not closed and manifold."""
    Vc, Qc = subdivide(V, Q, level)
    Vt, Ft = triangles(Vc, Qc, orient=orient)
    r = bool1.check((Vt, Ft))
    if not (r['closed'] and r['manifold']):
        raise NotASolid('subdiv1.mesh_at: level %d limit mesh is not a solid: closed %s manifold %s boundary %d '
                        'nonmanifold %d flipped %d tris %d'
                        % (level, r['closed'], r['manifold'], r['boundary_edges'], r['nonmanifold_edges'],
                           r['flipped_edges'], r['tris']))
    return Vt, Ft, r
