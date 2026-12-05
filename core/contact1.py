"""contact1: what the two operands of a boolean have in common at the contact, counted rather than judged.

The engine's known unrecorded surface loss is NOT a density effect - a density probe on one smooth sphere found zero loss
at 528 / 2208 / 9024 faces, perpendicular and grazing - it tracks the CONTACT SET: faces that are coplanar, duplicated, or
grazing. So a boolean result needs the contact set beside its topology and its volume balance, or "closed and manifold"
says nothing about the input that produced it.

  coplanar(A, B)   pairs of faces, one from each body, whose planes coincide within an angle and an offset
  duplicates(A,B)  the subset that also faces the same way (a surface laid on a surface, not a fold)
  near(A, B, band) faces of A whose distance to B's surface is under `band` - the band the weld and the repair act inside

All three are counted, never thresholded into a verdict: this module makes no claim about how much contact is too much.
"""
import numpy as np
from scipy.spatial import cKDTree


def _faces(V, F):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    p = V[F]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    nn = np.linalg.norm(n, axis=1)
    c = p.mean(1)
    rad = np.linalg.norm(p - c[:, None], axis=2).max(1)
    return c, n / np.maximum(nn[:, None], 1e-300), rad, nn * 0.5


def coplanar(A, B, tol_plane, tol_deg=1.0, max_pairs=200000):
    """Face pairs whose planes coincide: |n_a . n_b| >= cos(tol_deg), |n_a . (c_b - c_a)| <= tol_plane, and centroids
    within the sum of the two face radii (a coincidence that cannot overlap is not a contact)."""
    (Va, Fa), (Vb, Fb) = A, B
    ca, na, ra, aa = _faces(Va, Fa)
    cb, nb, rb, ab = _faces(Vb, Fb)
    cos_t = np.cos(np.radians(tol_deg))
    tree = cKDTree(cb)
    pairs = []
    for i in range(len(ca)):
        j = tree.query_ball_point(ca[i], ra[i] + rb.max())
        if not j:
            continue
        j = np.asarray(j, int)
        d = np.abs(na[i] @ nb[j].T)
        off = np.abs((cb[j] - ca[i]) @ na[i])
        span = np.linalg.norm(cb[j] - ca[i], axis=1)
        keep = (d >= cos_t) & (off <= tol_plane) & (span <= ra[i] + rb[j])
        for k in j[keep]:
            pairs.append((i, int(k)))
            if len(pairs) >= max_pairs:
                return dict(pairs=len(pairs), truncated=True, area_a=0.0, same_side=-1, opposite=-1, faces_a=-1, faces_b=-1)
    if not pairs:
        return dict(pairs=0, truncated=False, area_a=0.0, same_side=0, opposite=0, faces_a=0, faces_b=0)
    ia = np.array([p[0] for p in pairs]); ib = np.array([p[1] for p in pairs])
    same_side = (na[ia] * nb[ib]).sum(1) > 0
    return dict(pairs=len(pairs), truncated=False, same_side=int(same_side.sum()),
                opposite=int((~same_side).sum()), faces_a=int(len(np.unique(ia))), faces_b=int(len(np.unique(ib))),
                area_a=float(aa[ia].sum()))


def near(A, B, band):
    """Faces of A within `band` of B's surface. The candidate set is the triangles incident to the nearest B vertices,
    which always contains a point at the distance to the nearest vertex, so the count never overstates the band."""
    (Va, Fa), (Vb, Fb) = A, B
    ca = Va[Fa].mean(1)
    tree = cKDTree(Vb)
    inc = [[] for _ in range(len(Vb))]
    for ti, t in enumerate(Fb):
        for v in t:
            inc[v].append(ti)
    flat = np.array([t for lst in inc for t in lst], int)
    cnt = np.array([len(lst) for lst in inc])
    start = np.r_[0, np.cumsum(cnt)[:-1]]
    k = min(8, len(Vb))
    _, idx = tree.query(ca, k=k)
    idx = np.atleast_2d(idx)
    vlist = idx.reshape(-1)
    rep = np.repeat(np.arange(len(vlist)), cnt[vlist])
    off = np.arange(len(rep)) - np.repeat(np.cumsum(cnt[vlist]) - cnt[vlist], cnt[vlist])
    tri = flat[start[vlist][rep] + off]
    q = rep // k
    p = ca[q]
    a, b, c = Vb[Fb[tri, 0]], Vb[Fb[tri, 1]], Vb[Fb[tri, 2]]
    # point-triangle distance (Ericson 5.1.5), vectorised over the candidate pairs
    AB = b - a; AC = c - a; AP = p - a
    d1 = (AB * AP).sum(1); d2 = (AC * AP).sum(1)
    cp = np.empty_like(a); done = np.zeros(len(a), bool)
    def reg(mask, val):
        cp[mask] = val[mask]; done[mask] = True
    m = (d1 <= 0) & (d2 <= 0); reg(m, a)
    BP = p - b; d3 = (AB * BP).sum(1); d4 = (AC * BP).sum(1)
    m = ~done & (d3 >= 0) & (d4 <= d3); reg(m, b)
    vc = d1 * d4 - d3 * d2
    m = ~done & (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    v = np.zeros(len(a)); v[m] = d1[m] / np.maximum(d1[m] - d3[m], 1e-300); reg(m, a + AB * v[:, None])
    CP = p - c; d5 = (AB * CP).sum(1); d6 = (AC * CP).sum(1)
    m = ~done & (d6 >= 0) & (d5 <= d6); reg(m, c)
    vb = d5 * d2 - d1 * d6
    m = ~done & (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    w = np.zeros(len(a)); w[m] = d2[m] / np.maximum(d2[m] - d6[m], 1e-300); reg(m, a + AC * w[:, None])
    va = d3 * d6 - d5 * d4
    m = ~done & (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    w2 = np.zeros(len(a)); w2[m] = (d4[m] - d3[m]) / np.maximum((d4[m] - d3[m]) + (d5[m] - d6[m]), 1e-300)
    reg(m, b + (c - b) * w2[:, None])
    m = ~done
    if m.any():
        nrm = np.cross(AB, AC); nn = np.linalg.norm(nrm, axis=1)
        t = ((p - a) * nrm).sum(1) / np.maximum(nn, 1e-300)
        cp[m] = p[m] - nrm[m] * (t[m] / np.maximum(nn[m], 1e-300))[:, None]
    d = np.sqrt(((p - cp) ** 2).sum(1))
    best = np.full(len(ca), np.inf)
    np.fmin.at(best, q, d)
    return dict(band=band, faces=int((best <= band).sum()), faces_total=int(len(ca)), min=float(best.min()))
