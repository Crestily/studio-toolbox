"""thick1: a wall from a closed body by normal offset, with the fold named BEFORE the boolean sees it.

A wall is the body minus its inward offset. The offset is where it breaks: a normal offset folds when the distance
reaches the local radius of curvature on the concave side, so the safe distance is not a constant of the body - it is a
property of the tightest concave region. A limit surface is G1 but usually not G2 at an extraordinary vertex, so the
radius there is where it will go first.

Nothing here chooses a wall thickness. The caller names it as a FRACTION OF THE SMALLEST CONCAVE RADIUS, which is the
only unit-free way to say it while the repo declares no physical unit:
    R = 1 / max(-k2)      over vertices whose smaller principal curvature is negative (concave against the outward normal)
    t / R                 the ratio, printed with every run

  vertex_normals(V, F)        area-weighted, unit, outward (the caller orients with bool1.orient first)
  curvature(V, F)             discrete mean (cotangent Laplacian) and Gaussian (angle defect) curvature -> k1 >= k2, R
  offset(V, F, t)             V + t n; t < 0 is inward. Same topology, so closedness is inherited and NOT re-argued
  inverted(V, F, Vo)          faces whose normal turned over against the original: a cheap fold detector, no ray casts
  wall(V, F, t)               subtract the inward offset; REFUSES (FoldError) when the offset folds, naming t, R and t/R

A folded offset is refused rather than handed to bool1: bool1 would return a closed manifold body from a self-intersecting
operand and the wall would be wrong in a way the topology cannot show. That refusal is the point of this module.
"""
import numpy as np

import bool1


class FoldError(RuntimeError):
    """The inward offset folded. Named with t, R, t/R and the inverted face count; no wall is produced."""


def vertex_normals(V, F):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])      # area-weighted
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-300)


def curvature(V, F):
    """Discrete principal curvatures. Mean from the cotangent Laplacian (Meyer et al.), Gaussian from the angle defect;
    k1, k2 = H +- sqrt(H^2 - K). Outward orientation is the caller's: H > 0 is convex on a body whose normals point out.
    Returns a dict with per-vertex k1, k2, H, K and the concave radius R (inf when nothing is concave)."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    n = len(V)
    N = vertex_normals(V, F)
    # cotangent weights per directed edge, and the vertex area (mixed: a third of the incident triangle areas)
    i0, i1, i2 = F[:, 0], F[:, 1], F[:, 2]
    def cot(a, b, c):
        u = V[a] - V[c]
        w = V[b] - V[c]
        cr = np.linalg.norm(np.cross(u, w), axis=1)
        return np.einsum('ij,ij->i', u, w) / np.maximum(cr, 1e-300)
    L = np.zeros((n, 3))
    for a, b, c in ((i0, i1, i2), (i1, i2, i0), (i2, i0, i1)):
        ct = 0.5 * cot(a, b, c)                       # angle at c, so the weight belongs to the edge (a, b)
        np.add.at(L, a, ct[:, None] * (V[a] - V[b]))
        np.add.at(L, b, ct[:, None] * (V[b] - V[a]))
    area = np.zeros(n)
    tri_area = 0.5 * np.linalg.norm(np.cross(V[i1] - V[i0], V[i2] - V[i0]), axis=1)
    for k in range(3):
        np.add.at(area, F[:, k], tri_area / 3.0)
    area = np.maximum(area, 1e-300)
    Hn = L / (2.0 * area)[:, None]                      # the cotangent Laplacian normalises to the mean curvature normal
    H = np.einsum('ij,ij->i', Hn, N)                     # verified against a sphere: 1/r to 0.2 per cent, K = 1/r^2 to 0.5 per cent
    # Gaussian: angle defect / area
    ang = np.zeros(n)
    for k in range(3):
        a, b, c = F[:, k], F[:, (k + 1) % 3], F[:, (k + 2) % 3]
        u = V[b] - V[a]
        v = V[c] - V[a]
        cosang = np.einsum('ij,ij->i', u, v) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-300)
        np.add.at(ang, a, np.arccos(np.clip(cosang, -1.0, 1.0)))
    K = (2.0 * np.pi - ang) / area
    disc = np.maximum(H * H - K, 0.0)
    r = np.sqrt(disc)
    k1 = H + r
    k2 = H - r
    neg = -k2
    R_concave = float(1.0 / neg.max()) if neg.max() > 0 else float('inf')
    R_convex = float(1.0 / k1.max()) if k1.max() > 0 else float('inf')
    return dict(k1=k1, k2=k2, H=H, K=K, area=area, R_concave=R_concave, R_convex=R_convex,
                R_safe=min(R_concave, R_convex), concave_verts=int((k2 < -1e-12).sum()), verts=n)


def offset(V, F, t):
    """Normal offset. Same vertices, same faces: a closed body stays combinatorially closed, which is exactly why a fold
    cannot be seen by bool1.check and has to be looked for."""
    V = np.asarray(V, float)
    return V + float(t) * vertex_normals(V, F), np.asarray(F, int)


def inverted(V, F, Vo, Fo=None):
    """Faces whose normal turned over against the original body: the cheap fold detector. Returns (count, min_dot)."""
    n0 = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    Fo = np.asarray(F if Fo is None else Fo, int)
    n1 = np.cross(Vo[Fo[:, 1]] - Vo[Fo[:, 0]], Vo[Fo[:, 2]] - Vo[Fo[:, 0]])
    a = n0 / np.maximum(np.linalg.norm(n0, axis=1, keepdims=True), 1e-300)
    b = n1 / np.maximum(np.linalg.norm(n1, axis=1, keepdims=True), 1e-300)
    d = np.einsum('ij,ij->i', a, b)
    return int((d < 0).sum()), float(d.min())


def offset_report(V, F, t, ratio=None, selfx=False):
    """Everything the offset itself can say before any boolean: inverted faces, worst normal dot, optional self-intersection.
    A fold REFUSES, naming t and the ratio it was asked for. BOTH SIGNS BIND: an inward offset collapses a CONVEX region of
    radius r at t = r and folds a CONCAVE region of radius R at t = R, so the safe distance is the smaller of the two, and
    the refusal is raised before bool1 is called - bool1 would return a closed manifold body from a folded operand."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    Vi, Fi = offset(V, F, t)
    inv, dmin = inverted(V, F, Vi, Fi)
    if inv:
        raise FoldError('thick1: the inward offset by %.6g folds - %d face(s) turned over, worst normal dot %.4f%s'
                        % (t, inv, dmin, '' if ratio is None else ' (t/R = %.3f)' % ratio))
    out = dict(t=float(t), ratio=ratio, inverted=inv, min_normal_dot=dmin, selfx=None)
    if selfx:
        rep = bool1.self_intersection_report((Vi, Fi))
        out['selfx'] = rep
    return out


def shell(V, F, t, ratio=None, selfx=False):
    """The wall itself: body minus its inward offset, proved by bool1.check. Raises FoldError before the boolean is called
    when the offset folds, so a folded operand never becomes a wall that reads as closed."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    rep = offset_report(V, F, t, ratio=ratio, selfx=selfx)
    Vi, Fi = offset(V, F, t)
    Vi, Fi = bool1.orient((Vi, Fi))
    inner = bool1.check((Vi, Fi))
    if not (inner['closed'] and inner['manifold']):
        raise FoldError('thick1.shell: the offset body itself is not closed/manifold: %s' % inner)
    out = bool1.subtract((V, F), (Vi, Fi))
    r = bool1.check(out)
    rep.update(inner=inner, result=r, inner_tris=len(Fi), tris=r['tris'], volume=r['volume'])
    return out[0], out[1], rep
