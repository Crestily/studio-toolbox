"""bool1: mesh booleans for closed triangle meshes. numpy + scipy.spatial only. General tools, numbers in, meshes out.

Meshes are (V, F): V (n,3) float, F (m,3) int (polygon lists are fanned), outward normals (CCW seen from outside).
    union(A, B) / subtract(A, B) / intersect(A, B)           B may be a list (cutters)
    union_many([...]), subtract(A, [cutters...]), intersect_many([...])
    cut_plane(M, point, normal, keep='below', cap=True)      half-space cut, flat cap (holes in the section are kept)
    drill(M, centers, axis, radius, depth=None, n=24)        array of holes, through (depth None) or blind from each centre
    grid_points(origin, u, v, nu, nv)                        helper for hole arrays
    box / cylinder / sphere / prism                          primitives, same conventions
    check(M) -> dict(closed, manifold, boundary_edges, nonmanifold_edges, volume, tris)
Method: broad phase on a uniform grid; every triangle is split along the chords where the other mesh's triangles cross it
(coplanar overlaps are split along the other triangle's edges); each piece is classified by a signed ray cast (or tagged
coplanar same/opposite); kept pieces are welded and T-junctions are repaired so the result has no cracks.
Limits: inputs must be closed and outward oriented per shell (orient() fixes sign per shell); cutters in a list should
not overlap each other unless union_many is used first (done automatically when their boxes overlap).
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

LAST = {}
TOL_REL = 1e-9; WTOL_REL = 3e-6  # timing / counts of the most recent operation


# ----------------------------------------------------------------------------- basics
def _tri(F):
    out = []
    for f in F:
        f = list(f)
        for k in range(1, len(f) - 1): out.append((f[0], f[k], f[k + 1]))
    return np.array(out, dtype=np.int64).reshape(-1, 3)


def _asmesh(M):
    V, F = M
    V = np.asarray(V, float)
    F = np.asarray(F)
    if F.dtype == object or F.ndim != 2 or F.shape[1] != 3: F = _tri(F)
    return V, F.astype(np.int64)


def volume(M):
    V, F = _asmesh(M)
    p = V[F]
    return float(np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


def area(M):
    V, F = _asmesh(M); p = V[F]
    return float(np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2)


def _scale(*Ms):
    lo = np.min([m[0].min(0) for m in Ms], 0); hi = np.max([m[0].max(0) for m in Ms], 0)
    return float(np.linalg.norm(hi - lo)) or 1.0


def weld(M, tol):
    V, F = _asmesh(M)
    n = len(V)
    if n == 0: return V, F
    pairs = cKDTree(V).query_pairs(tol, output_type='ndarray')
    if len(pairs):
        g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
        nc, lab = connected_components(g, directed=False)
    else:
        nc, lab = n, np.arange(n)
    cnt = np.bincount(lab, minlength=nc)
    Vn = np.stack([np.bincount(lab, V[:, k], nc) / cnt for k in range(3)], 1)
    F = lab[F]
    keep = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    return Vn, F[keep]


def _compact(V, F):
    used = np.unique(F)
    m = -np.ones(len(V), np.int64); m[used] = np.arange(len(used))
    return V[used], m[F]


def orient(M):
    """Flip every shell whose signed volume is negative (shells = vertex-connected components)."""
    V, F = _asmesh(M)
    n = len(V)
    g = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n))
    nc, lab = connected_components(g, directed=False)
    comp = lab[F[:, 0]]
    p = V[F]
    vol = np.bincount(comp, np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])) / 6, nc)
    flip = vol[comp] < 0
    F = F.copy(); F[flip] = F[flip][:, [0, 2, 1]]
    return V, F


def check(M):
    V, F = _asmesh(M)
    e = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    key = e[:, 0] * len(V) + e[:, 1]
    _, cnt = np.unique(key, return_counts=True)
    # an edge used twice in the same direction also breaks orientation
    d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    dk = d[:, 0] * len(V) + d[:, 1]
    _, dc = np.unique(dk, return_counts=True)
    b = int((cnt == 1).sum()); nm = int((cnt > 2).sum()); badorient = int((dc > 1).sum())
    return dict(closed=b == 0, manifold=(nm == 0 and badorient == 0), boundary_edges=b, nonmanifold_edges=nm,
                flipped_edges=badorient, volume=volume((V, F)), tris=len(F), verts=len(V))


# ----------------------------------------------------------------------------- primitives
def _grid_face(o, u, v, nu, nv):
    """quad face with nu x nv cells, CCW seen from +(u x v)."""
    s = np.linspace(0, 1, nu + 1); t = np.linspace(0, 1, nv + 1)
    S, Tt = np.meshgrid(s, t, indexing='ij')
    V = (np.asarray(o, float) + S[..., None] * np.asarray(u, float) + Tt[..., None] * np.asarray(v, float)).reshape(-1, 3)
    idx = lambda i, j: i * (nv + 1) + j
    F = []
    for i in range(nu):
        for j in range(nv):
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            if (i + j) % 2 == 0: F += [(a, b, c), (a, c, d)]
            else: F += [(a, b, d), (b, c, d)]
    return V, np.array(F, np.int64)


def box(center=(0, 0, 0), size=(1, 1, 1), div=(1, 1, 1)):
    c = np.asarray(center, float); h = np.asarray(size, float) / 2
    nx, ny, nz = div
    lo = c - h; X, Y, Z = (2 * h[0], 0, 0), (0, 2 * h[1], 0), (0, 0, 2 * h[2])
    faces = [(lo, Y, X, ny, nx),                                    # -z  (normal -z)
             (lo + Z, X, Y, nx, ny),                                # +z
             (lo, X, Z, nx, nz),                                    # -y
             (lo + Y, Z, X, nz, nx),                                # +y
             (lo, Z, Y, nz, ny),                                    # -x
             (lo + X, Y, Z, ny, nz)]                                # +x
    Vs, Fs, off = [], [], 0
    for o, u, v, a, b in faces:
        V, F = _grid_face(o, u, v, a, b); Vs.append(V); Fs.append(F + off); off += len(V)
    V, F = weld((np.vstack(Vs), np.vstack(Fs)), 1e-9 * float(h.max() or 1))
    return orient((V, F))


def _frame(axis):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a)
    h = np.array([1, 0, 0.]) if abs(a[0]) < 0.9 else np.array([0, 1, 0.])
    u = np.cross(a, h); u /= np.linalg.norm(u); v = np.cross(a, u)
    return a, u, v


def prism(poly2d, p0, p1, up=None):
    """Closed prism: a convex or star-shaped 2D polygon (x,y) swept from p0 to p1 (any 3D points). Caps are fans from the centroid."""
    poly = np.asarray(poly2d, float); p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    a, u, v = _frame(p1 - p0)
    if up is not None:
        u = np.asarray(up, float); u = u - a * (u @ a); u /= np.linalg.norm(u); v = np.cross(a, u)
    n = len(poly)
    ring = poly[:, 0:1] * u + poly[:, 1:2] * v
    c = poly.mean(0); cc = c[0] * u + c[1] * v
    V = np.vstack([p0 + ring, p1 + ring, p0 + cc, p1 + cc])
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [(i, j, n + j), (i, n + j, n + i), (2 * n, j, i), (2 * n + 1, n + i, n + j)]
    return orient((V, np.array(F, np.int64)))


def cylinder(p0, p1, r, n=24):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return prism(np.stack([r * np.cos(t), r * np.sin(t)], 1), p0, p1)


def sphere(center=(0, 0, 0), r=1.0, nu=24, nv=12):
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False); ph = np.linspace(0, np.pi, nv + 1)[1:-1]
    V = [(0, 0, r), (0, 0, -r)]
    for p in ph:
        for t in th: V.append((r * np.sin(p) * np.cos(t), r * np.sin(p) * np.sin(t), r * np.cos(p)))
    V = np.array(V) + np.asarray(center, float)
    F = []
    for i in range(nu):
        j = (i + 1) % nu
        F.append((0, 2 + i, 2 + j)); F.append((1, 2 + (nv - 2) * nu + j, 2 + (nv - 2) * nu + i))
        for k in range(nv - 2):
            a, b, c, d = 2 + k * nu + i, 2 + k * nu + j, 2 + (k + 1) * nu + j, 2 + (k + 1) * nu + i
            F += [(a, d, c), (a, c, b)]
    return orient((V, np.array(F, np.int64)))


def grid_points(origin, u, v, nu, nv):
    o = np.asarray(origin, float)
    return np.array([o + i * np.asarray(u, float) + j * np.asarray(v, float) for i in range(nu) for j in range(nv)])


def merge(*Ms):
    Vs, Fs, off = [], [], 0
    for M in Ms:
        V, F = _asmesh(M); Vs.append(V); Fs.append(F + off); off += len(V)
    return np.vstack(Vs), np.vstack(Fs)


# ----------------------------------------------------------------------------- broad phase
def _pairs(PA, PB, tol):
    """Candidate (a, b) triangle pairs whose boxes overlap and that pass the two plane straddle tests."""
    nA, nB = len(PA), len(PB)
    if nA == 0 or nB == 0: return np.zeros(0, np.int64), np.zeros(0, np.int64)
    loA, hiA = PA.min(1) - tol, PA.max(1) + tol; loB, hiB = PB.min(1) - tol, PB.max(1) + tol
    ext = np.concatenate([(hiA - loA).max(1), (hiB - loB).max(1)])
    h = max(float(np.median(ext)) * 1.5, tol * 10)
    lo0 = np.minimum(loA.min(0), loB.min(0))
    def cells(lo, hi):
        i0 = np.floor((lo - lo0) / h).astype(np.int64); i1 = np.floor((hi - lo0) / h).astype(np.int64)
        return i0, i1, (i1 - i0 + 1).max(1)
    a0, a1, sa = cells(loA, hiA); b0, b1, sb = cells(loB, hiB)
    G = int(max(a1.max(), b1.max())) + 4
    def entries(i0, i1, span):
        small = span <= 3
        ks, ids = [], []
        for dx in range(3):
            for dy in range(3):
                for dz in range(3):
                    m = small & (i0[:, 0] + dx <= i1[:, 0]) & (i0[:, 1] + dy <= i1[:, 1]) & (i0[:, 2] + dz <= i1[:, 2])
                    w = np.nonzero(m)[0]
                    ks.append((i0[w, 0] + dx) + G * ((i0[w, 1] + dy) + G * (i0[w, 2] + dz))); ids.append(w)
        return np.concatenate(ks), np.concatenate(ids), np.nonzero(~small)[0]
    kA, iA, bigA = entries(a0, a1, sa); kB, iB, bigB = entries(b0, b1, sb)
    o = np.argsort(kA, kind='stable'); kA, iA = kA[o], iA[o]
    s = np.searchsorted(kA, kB, 'left'); e = np.searchsorted(kA, kB, 'right'); cnt = e - s
    tot = int(cnt.sum())
    qb = np.repeat(iB, cnt); off = np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    pa = iA[np.repeat(s, cnt) + off]
    ia, ib = [pa], [qb]
    for big, other_n, isA in ((bigA, nB, True), (bigB, nA, False)):
        for g in big:
            if isA: w = np.nonzero((loB <= hiA[g]).all(1) & (hiB >= loA[g]).all(1))[0]; ia.append(np.full(len(w), g)); ib.append(w)
            else: w = np.nonzero((loA <= hiB[g]).all(1) & (hiA >= loB[g]).all(1))[0]; ia.append(w); ib.append(np.full(len(w), g))
    ia = np.concatenate(ia); ib = np.concatenate(ib)
    key = np.unique(ia * nB + ib); ia, ib = key // nB, key % nB
    ok = (loA[ia] <= hiB[ib]).all(1) & (hiA[ia] >= loB[ib]).all(1)
    ia, ib = ia[ok], ib[ok]
    # plane straddle tests both ways
    nAv = np.cross(PA[:, 1] - PA[:, 0], PA[:, 2] - PA[:, 0]); nAv /= np.maximum(np.linalg.norm(nAv, axis=1, keepdims=True), 1e-300)
    nBv = np.cross(PB[:, 1] - PB[:, 0], PB[:, 2] - PB[:, 0]); nBv /= np.maximum(np.linalg.norm(nBv, axis=1, keepdims=True), 1e-300)
    d1 = np.einsum('kij,kj->ki', PA[ia] - PB[ib][:, :1], nBv[ib]); d2 = np.einsum('kij,kj->ki', PB[ib] - PA[ia][:, :1], nAv[ia])
    ok = ~((d1 > tol).all(1) | (d1 < -tol).all(1) | (d2 > tol).all(1) | (d2 < -tol).all(1))
    return ia[ok], ib[ok]


# ----------------------------------------------------------------------------- inside test (signed ray cast)
_R = None
def _rot():
    global _R
    if _R is None:
        ax = np.array([0.5773502, 0.3141592, 0.7547096]); ax /= np.linalg.norm(ax); ang = 1.1234567
        K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
        _R = np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K
    return _R


def inside(M, Q, chunk=3_000_000):
    """Winding-style test: True where Q (k,3) lies inside the closed outward-oriented mesh M (several shells = union)."""
    V, F = _asmesh(M); Q = np.asarray(Q, float)
    nq = len(Q)
    if len(F) == 0 or nq == 0: return np.zeros(nq, bool)
    R = _rot(); Vr = V @ R.T; Qr = Q @ R.T
    P = Vr[F]; x, y, z = P[..., 0], P[..., 1], P[..., 2]
    d = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    good = np.abs(d) > 1e-14 * max(1.0, float(np.abs(Vr).max()) ** 2)
    lox, hix, loy, hiy = x.min(1), x.max(1), y.min(1), y.max(1)
    ext = np.maximum(hix - lox, hiy - loy)
    h = max(float(np.median(ext[good])) if good.any() else 1.0, 1e-9)
    ox, oy = lox.min(), loy.min()
    i0 = np.floor((lox - ox) / h).astype(np.int64); i1 = np.floor((hix - ox) / h).astype(np.int64)
    j0 = np.floor((loy - oy) / h).astype(np.int64); j1 = np.floor((hiy - oy) / h).astype(np.int64)
    nx = int(i1.max()) + 4
    small = good & ((i1 - i0 + 1) <= 3) & ((j1 - j0 + 1) <= 3); big = np.nonzero(good & ~small)[0]
    ks, ids = [], []
    for dx in range(3):
        for dy in range(3):
            m = small & (i0 + dx <= i1) & (j0 + dy <= j1); w = np.nonzero(m)[0]
            ks.append((i0[w] + dx) + nx * (j0[w] + dy)); ids.append(w)
    ks = np.concatenate(ks); ids = np.concatenate(ids); o = np.argsort(ks, kind='stable'); ks, ids = ks[o], ids[o]
    qi = np.floor((Qr[:, 0] - ox) / h).astype(np.int64); qj = np.floor((Qr[:, 1] - oy) / h).astype(np.int64)
    qk = np.where((qi >= 0) & (qj >= 0) & (qi < nx) & (qj < 10 ** 6), qi + nx * qj, -1)
    acc = np.zeros(nq)

    def hits(q, t):
        x0, x1, x2 = x[t, 0], x[t, 1], x[t, 2]; y0, y1, y2 = y[t, 0], y[t, 1], y[t, 2]
        qx, qy, qz = Qr[q, 0], Qr[q, 1], Qr[q, 2]; dd = d[t]
        l1 = ((qx - x0) * (y2 - y0) - (x2 - x0) * (qy - y0)) / dd
        l2 = ((x1 - x0) * (qy - y0) - (qx - x0) * (y1 - y0)) / dd
        l0 = 1 - l1 - l2
        zh = l0 * z[t, 0] + l1 * z[t, 1] + l2 * z[t, 2]
        hit = (l0 > 0) & (l1 > 0) & (l2 > 0) & (zh > qz)
        np.add.at(acc, q[hit], np.sign(dd[hit]))
    s = np.searchsorted(ks, qk, 'left'); e = np.searchsorted(ks, qk, 'right'); cnt = np.where(qk >= 0, e - s, 0)
    c = np.cumsum(cnt); start = 0
    while start < nq:
        end = int(np.searchsorted(c, (c[start - 1] if start else 0) + chunk, 'right')); end = max(end, start + 1); end = min(end, nq)
        cc = cnt[start:end]; tot = int(cc.sum())
        if tot:
            q = np.repeat(np.arange(start, end), cc); off = np.arange(tot) - np.repeat(np.cumsum(cc) - cc, cc)
            hits(q, ids[np.repeat(s[start:end], cc) + off])
        start = end
    if len(big):
        step = max(1, int(chunk // len(big)))
        for a in range(0, nq, step):
            qs = np.arange(a, min(a + step, nq)); q = np.repeat(qs, len(big)); t = np.tile(big, len(qs)); hits(q, t)
    return acc > 0.5


# ----------------------------------------------------------------------------- splitting
def _clip(poly, n, p0, tol):
    d = (poly - p0) @ n
    fr, bk = [], []
    m = len(poly)
    for i in range(m):
        a = poly[i]; b = poly[(i + 1) % m]; da = d[i]; db = d[(i + 1) % m]
        sa = 1 if da > tol else (-1 if da < -tol else 0); sb = 1 if db > tol else (-1 if db < -tol else 0)
        if sa == 0: fr.append(a); bk.append(a)
        elif sa > 0: fr.append(a)
        else: bk.append(a)
        if sa * sb < 0:
            p = a + (b - a) * (da / (da - db)); fr.append(p); bk.append(p)
    return (np.array(fr) if len(fr) >= 3 else None), (np.array(bk) if len(bk) >= 3 else None)


def _poly_area2(p):
    c = np.cross(p[1:-1] - p[0], p[2:] - p[0]); return float(np.linalg.norm(c, axis=1).sum())


def _split_pieces(PA, PB, ia, ib, tol):
    """Split every A triangle by the B triangles paired with it. Returns pieces (k,3,3), parent, tag (0 plain, +1/-1 coplanar same/opposite)."""
    nA = len(PA)
    nAv = np.cross(PA[:, 1] - PA[:, 0], PA[:, 2] - PA[:, 0]); nAv /= np.maximum(np.linalg.norm(nAv, axis=1, keepdims=True), 1e-300)
    nBv = np.cross(PB[:, 1] - PB[:, 0], PB[:, 2] - PB[:, 0]); nBv /= np.maximum(np.linalg.norm(nBv, axis=1, keepdims=True), 1e-300)
    E = np.roll(PB, -1, axis=1) - PB                                   # edges of B tris
    MB = np.cross(nBv[:, None, :], E); MB /= np.maximum(np.linalg.norm(MB, axis=2, keepdims=True), 1e-300)  # inward in-plane normals
    touched = np.zeros(nA, bool); touched[ia] = True
    plain = np.nonzero(~touched)[0]
    out_t = [PA[plain]]; out_p = [plain]; out_g = [np.zeros(len(plain), np.int8)]
    order = np.argsort(ia, kind='stable'); ia_s, ib_s = ia[order], ib[order]
    ua, st = np.unique(ia_s, return_index=True); en = np.r_[st[1:], len(ia_s)]
    ot, op, og = [], [], []
    for a, s0, e0 in zip(ua, st, en):
        tri = PA[a]; polys = [tri]; co = []
        for t in ib_s[s0:e0]:
            n = nBv[t]; p0 = PB[t, 0]
            if (np.abs((tri - p0) @ n) <= tol).all():
                co.append(t)
                for i in range(3):
                    np_ = []
                    for poly in polys:
                        fr, bk = _clip(poly, MB[t, i], PB[t, i], tol)
                        if fr is not None and bk is not None and _poly_area2(fr) > tol * tol and _poly_area2(bk) > tol * tol: np_ += [fr, bk]
                        else: np_.append(poly)
                    polys = np_
                continue
            np_ = []
            for poly in polys:
                dd = (poly - p0) @ n
                if dd.min() >= -tol or dd.max() <= tol: np_.append(poly); continue
                pts = []; m = len(poly)
                for i in range(m):
                    j = (i + 1) % m
                    if abs(dd[i]) <= tol: pts.append(poly[i])
                    elif dd[i] * dd[j] < 0 and abs(dd[j]) > tol: pts.append(poly[i] + (poly[j] - poly[i]) * (dd[i] / (dd[i] - dd[j])))
                if len(pts) < 2: np_.append(poly); continue
                P = pts[0]; Q = max(pts, key=lambda q: float(((q - P) ** 2).sum()))
                L = float(np.linalg.norm(Q - P))
                if L <= tol: np_.append(poly); continue
                lo, hi = 0.0, 1.0; empty = False
                for i in range(3):
                    f0 = float((P - PB[t, i]) @ MB[t, i]); f1 = float((Q - PB[t, i]) @ MB[t, i]); df = f1 - f0
                    if abs(df) < 1e-15:
                        if f0 < -tol: empty = True; break
                    elif df > 0: lo = max(lo, (-tol - f0) / df)
                    else: hi = min(hi, (-tol - f0) / df)
                if empty or (hi - lo) * L <= tol: np_.append(poly); continue
                fr, bk = _clip(poly, n, p0, tol)
                if fr is not None and bk is not None and _poly_area2(fr) > tol * tol and _poly_area2(bk) > tol * tol: np_ += [fr, bk]
                else: np_.append(poly)
            polys = np_
        for poly in polys:
            tag = 0
            c = poly.mean(0)
            for t in co:
                if abs((c - PB[t, 0]) @ nBv[t]) <= tol and all(float((c - PB[t, i]) @ MB[t, i]) >= -tol for i in range(3)):
                    tag = 1 if nAv[a] @ nBv[t] > 0 else -1; break
            for k in range(1, len(poly) - 1):
                tr = poly[[0, k, k + 1]]
                if np.linalg.norm(np.cross(tr[1] - tr[0], tr[2] - tr[0])) > tol * tol: ot.append(tr); op.append(a); og.append(tag)
    if ot:
        out_t.append(np.array(ot)); out_p.append(np.array(op)); out_g.append(np.array(og, np.int8))
    return np.concatenate(out_t), np.concatenate(out_p), np.concatenate(out_g)


def _classify(PA, PB_mesh, tris, tag):
    """in/out for untagged pieces by ray cast against B."""
    c = tris.mean(1)
    ins = np.zeros(len(tris), bool)
    w = np.nonzero(tag == 0)[0]
    if len(w): ins[w] = inside(PB_mesh, c[w])
    return ins


# ----------------------------------------------------------------------------- cleanup
def _fix_tjunctions(V, F, tol, rounds=6):
    F = F.copy()
    for _ in range(rounds):
        d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); u = np.sort(d, axis=1)
        key = u[:, 0].astype(np.int64) * len(V) + u[:, 1]
        uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
        bnd = np.nonzero(cnt[inv] == 1)[0]                           # half-edge slots on boundary edges
        if len(bnd) == 0: break
        bv = np.unique(d[bnd]); tree = cKDTree(V[bv])
        ea, eb = d[bnd, 0], d[bnd, 1]
        mid = (V[ea] + V[eb]) / 2; rad = np.linalg.norm(V[eb] - V[ea], axis=1) / 2 + tol
        splits = {}                                                  # face -> list of (edge local idx, vertex)
        found = 0
        for k in range(len(bnd)):
            cand = tree.query_ball_point(mid[k], rad[k])
            if not cand: continue
            a, b = V[ea[k]], V[eb[k]]; ab = b - a; L2 = float(ab @ ab)
            for ci in cand:
                v = bv[ci]
                if v == ea[k] or v == eb[k]: continue
                t = float((V[v] - a) @ ab) / L2
                if t <= 1e-9 or t >= 1 - 1e-9: continue
                if np.linalg.norm(V[v] - (a + t * ab)) <= tol:
                    splits.setdefault(int(bnd[k] // 3), []).append((int(bnd[k] % 3), int(v), t)); found += 1
        if not found: break
        keep = np.ones(len(F), bool); new = []
        for f, lst in splits.items():
            keep[f] = False
            tris = [tuple(F[f])]
            for _e, v, _t in lst:
                for ti, tr in enumerate(tris):
                    done = False
                    for i in range(3):
                        a, b, c = tr[i], tr[(i + 1) % 3], tr[(i + 2) % 3]
                        pa, pb = V[a], V[b]; ab = pb - pa; t = float((V[v] - pa) @ ab) / float(ab @ ab)
                        if 1e-9 < t < 1 - 1e-9 and np.linalg.norm(V[v] - (pa + t * ab)) <= tol and v not in tr:
                            tris[ti] = (a, v, c); tris.append((v, b, c)); done = True; break
                    if done: break
            new += tris
        F = np.vstack([F[keep], np.array(new, np.int64).reshape(-1, 3)])
    return V, F


def _repair(V, F, wtol, max_loop=24, rounds=6):
    """Drop the smallest faces on over-used / double-direction edges, then close small boundary loops with fans.
    Only touches defect spots (slivers where a seam passed within ~1e-5 of a vertex)."""
    F = F.copy()
    for _ in range(rounds):
        changed = False
        for _inner in range(6):
            d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
            dk = d[:, 0].astype(np.int64) * len(V) + d[:, 1]
            u = np.sort(d, axis=1); uk = u[:, 0].astype(np.int64) * len(V) + u[:, 1]
            _, uinv, ucnt = np.unique(uk, return_inverse=True, return_counts=True)
            _, dinv, dcnt = np.unique(dk, return_inverse=True, return_counts=True)
            badslot = (ucnt[uinv] > 2) | (dcnt[dinv] > 1)
            if not badslot.any(): break
            fs = np.unique(np.nonzero(badslot)[0] // 3)
            p = V[F[fs]]; ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
            drop = fs[ar <= np.sort(ar)[max(0, len(ar) // 2 - 1)] + 1e-300] if len(fs) > 1 else fs
            keepm = np.ones(len(F), bool); keepm[drop] = False; F = F[keepm]; changed = True
        d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        dk = d[:, 0].astype(np.int64) * len(V) + d[:, 1]; rk = d[:, 1].astype(np.int64) * len(V) + d[:, 0]
        bset = ~np.isin(dk, rk)                                          # half-edges with no partner
        if not bset.any(): break
        bs = d[bset]; nxt = {}
        multi = False
        for a, b in bs.tolist():
            if a in nxt: multi = True
            nxt.setdefault(a, []).append(b)
        used = set(); new = []
        from collections import deque
        for a0, b0 in bs.tolist():
            if (a0, b0) in used: continue
            prev = {b0: None}; dq = deque([b0]); found = False
            while dq and not found:
                cur = dq.popleft()
                if len(prev) > 400: break
                for nx in nxt.get(cur, []):
                    if (cur, nx) in used or nx in prev and nx != a0: continue
                    if nx == a0: prev[('end',)] = cur; found = True; break
                    prev[nx] = cur; dq.append(nx)
            if not found: continue
            ring = []; cur = prev[('end',)]
            while cur is not None: ring.append(cur); cur = prev[cur]
            ring = [a0] + ring[::-1]                                   # a0 -> b0 -> ... -> last
            if not (3 <= len(ring) <= max_loop): continue
            for i in range(len(ring)): used.add((ring[i], ring[(i + 1) % len(ring)]))
            r = ring[::-1]
            for i in range(1, len(r) - 1): new.append((r[0], r[i], r[i + 1]))
        if not new and not changed: break
        if new: F = np.vstack([F, np.array(new, np.int64)]); changed = True
        if not changed: break
    return F


def _cleanup(V, F, tol):
    V, F = weld((V, F), tol)
    p = V[F]; ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    F = F[ar > tol * tol]
    V, F = _fix_tjunctions(V, F, tol)
    p = V[F]; ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    F = F[ar > tol * tol * 0.01]
    # internal faces: identical triple appearing more than once (cancelled or duplicated) is dropped
    s = np.sort(F, axis=1); k = (s[:, 0] * len(V) + s[:, 1]) * len(V) + s[:, 2]
    _, inv, cnt = np.unique(k, return_inverse=True, return_counts=True)
    F = F[cnt[inv] == 1]
    c = check((V, F))
    if not (c['closed'] and c['manifold']): F = _repair(V, F, tol)
    return _compact(V, F)


# ----------------------------------------------------------------------------- booleans
def _bool_once(A, B, op, tol=None):
    import time
    t0 = time.time()
    A = orient(weld(_asmesh(A), 1e-12 + 0)); B = orient(weld(_asmesh(B), 1e-12 + 0))
    scale = _scale(A, B); tol = tol or TOL_REL * scale; wtol = max(WTOL_REL * scale, 2 * tol)   # tol: side tests, wtol: weld / T-junction merge
    A = weld(A, tol); B = weld(B, tol)
    PA, PB = A[0][A[1]], B[0][B[1]]
    ia, ib = _pairs(PA, PB, tol)
    t1 = time.time()
    trA, paA, tgA = _split_pieces(PA, PB, ia, ib, tol)
    trB, paB, tgB = _split_pieces(PB, PA, ib, ia, tol)
    t2 = time.time()
    inA = _classify(PA, B, trA, tgA); inB = _classify(PB, A, trB, tgB)
    t3 = time.time()
    if op == 'union':
        kA = ((tgA == 0) & ~inA) | (tgA == 1); kB = (tgB == 0) & ~inB; flipB = False
    elif op == 'subtract':
        kA = ((tgA == 0) & ~inA) | (tgA == -1); kB = (tgB == 0) & inB; flipB = True
    elif op == 'intersect':
        kA = ((tgA == 0) & inA) | (tgA == 1); kB = (tgB == 0) & inB; flipB = False
    else: raise ValueError(op)
    tb = trB[kB]
    if flipB: tb = tb[:, [0, 2, 1]]
    T = np.concatenate([trA[kA], tb]).reshape(-1, 3)
    n = len(T)
    if n == 0:
        LAST.update(op=op, pairs=len(ia), tris=0, t_broad=t1 - t0, t_split=t2 - t1, t_classify=t3 - t2, t_total=time.time() - t0)
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    Vall = T.reshape(-1, 3); Fall = np.arange(len(Vall)).reshape(-1, 3)
    V, F = _cleanup(Vall, Fall, wtol)
    LAST.update(op=op, pairs=len(ia), pieces=len(trA) + len(trB), tris=len(F), t_broad=t1 - t0, t_split=t2 - t1, t_classify=t3 - t2,
                t_total=time.time() - t0)
    return V, F


def _defects(M):
    c = check(M); return c['boundary_edges'] + c['nonmanifold_edges'] + c['flipped_edges']


def _bool2(A, B, op, tol=None, retries=4):
    """Run the boolean; if the result is not closed and manifold, retry with the second operand nudged by ~1e-5 of the scene
    size (moves a seam off a near-degenerate vertex) and keep the cleanest result."""
    best = _bool_once(A, B, op, tol); bd = _defects(best) if len(best[1]) else 0
    if bd == 0: LAST['retries'] = 0; return best
    Bm = _asmesh(B); rng = np.random.default_rng(7); sc = _scale(_asmesh(A), Bm)
    for k in range(retries):
        off = rng.normal(size=3); off = off / np.linalg.norm(off) * 1e-5 * sc * (k + 1)
        r = _bool_once(A, (Bm[0] + off, Bm[1]), op, tol); d = _defects(r) if len(r[1]) else 0
        if d < bd: best, bd = r, d
        if bd == 0: break
    LAST['retries'] = k + 1; LAST['defects'] = bd
    return best


def _bboxes_overlap(a, b):
    return bool((a[0].min(0) <= b[0].max(0)).all() and (a[0].max(0) >= b[0].min(0)).all())


def union(A, B, tol=None):
    return _bool2(A, B, 'union', tol)


def intersect(A, B, tol=None):
    return _bool2(A, B, 'intersect', tol)


def union_many(Ms, tol=None):
    Ms = [_asmesh(m) for m in Ms]
    while len(Ms) > 1:
        Ms = [union(Ms[i], Ms[i + 1], tol) if i + 1 < len(Ms) else Ms[i] for i in range(0, len(Ms), 2)]
    return Ms[0]


def intersect_many(Ms, tol=None):
    r = _asmesh(Ms[0])
    for m in Ms[1:]: r = intersect(r, m, tol)
    return r


def subtract(A, B, tol=None):
    """A minus B. B may be a mesh or a list of cutter meshes (disjoint cutters are merged without extra work)."""
    if isinstance(B, (list, tuple)) and len(B) and isinstance(B[0], (list, tuple)) and len(B[0]) == 2 and not np.isscalar(B[0][0]):
        Bs = [_asmesh(b) for b in B]
        # merge cutters whose boxes overlap first, so cutter shells never overlap each other
        groups = []
        for b in Bs:
            hit = [g for g in groups if _bboxes_overlap(g, b)]
            if hit:
                m = b
                for g in hit: m = union(g, m, tol); groups.remove(g)
                groups.append(m)
            else: groups.append(b)
        B = merge(*groups)
    return _bool2(A, B, 'subtract', tol)


def cut_plane(M, point, normal, keep='below', cap=True, tol=None):
    """Keep the half-space on one side of a plane ('below' = opposite the normal). cap=True closes the cut with flat faces
    (sections with holes stay correct); cap=False only clips (use for open meshes)."""
    V, F = _asmesh(M); p = np.asarray(point, float); n = np.asarray(normal, float); n = n / np.linalg.norm(n)
    if keep == 'above': n = -n                                      # remove what lies on +n
    if not cap:
        d = (V - p) @ n
        out_t = []
        for tri in V[F]:
            dd = (tri - p) @ n
            if dd.max() <= 0: out_t.append(tri); continue
            if dd.min() >= 0: continue
            fr, bk = _clip(tri, n, p, 0.0)
            if bk is not None and len(bk) >= 3:
                for k in range(1, len(bk) - 1): out_t.append(bk[[0, k, k + 1]])
        if not out_t: return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
        T = np.array(out_t); Vn, Fn = weld((T.reshape(-1, 3), np.arange(3 * len(T)).reshape(-1, 3)), 1e-9 * _scale(_asmesh(M)))
        return _compact(Vn, Fn)
    a, u, v = _frame(n)
    c = (V.min(0) + V.max(0)) / 2; r = float(np.linalg.norm(V.max(0) - V.min(0))) * 1.2 + 1e-6
    base = c - ((c - p) @ a) * a                                  # centre of the cutter's face lying on the plane
    tool = prism([(-r, -r), (r, -r), (r, r), (-r, r)], base, base + a * 2 * r, up=u)
    return subtract((V, F), tool, tol)


def drill(M, centers, axis, radius, depth=None, n=24, start_offset=0.0, tol=None):
    """Array of holes. centers (k,3) are points on the entry face; holes run along `axis` (unit direction into the part).
    depth=None means through (long enough to leave the part); otherwise blind with that depth. radius may be an array."""
    V, F = _asmesh(M); C = np.atleast_2d(np.asarray(centers, float)); a = np.asarray(axis, float); a /= np.linalg.norm(a)
    rad = np.broadcast_to(np.asarray(radius, float), (len(C),))
    cut = []
    for c, r in zip(C, rad):
        s_ = (V - c) @ a; margin = 0.05 * (s_.max() - s_.min()) + 1e-6 + start_offset
        if depth is None: p0 = c + a * (s_.min() - margin); p1 = c + a * (s_.max() + margin)
        else: p0 = c - a * margin; p1 = c + a * depth
        cut.append(cylinder(p0, p1, r, n))
    return subtract((V, F), cut, tol)
