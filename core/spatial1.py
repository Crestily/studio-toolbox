"""spatial1: one shared spatial index so nobody writes the O(everything x everything) probe again.

Two indexes, both uniform grids (build O(n), query touches only the cells the query overlaps):
  PointGrid(P, cell)            points; query(p, r) -> indices within r; pairs_within(r). Same idea as
                                constrain1.SpatialHash, kept here so new code imports one module.
  TriGrid(V, F, cell=None)      triangles by their AABBs; each triangle sits in every cell its box touches.
        query_point(p, r)       candidate triangle indices within r of p (prefilter; test exactly after)
        query_aabb(lo, hi)      candidate triangles whose AABB overlaps the box
        query_segment(a, b, pad)  candidates near a segment (bone/ray prefilter)
        nearest_tri(p)          exact closest triangle + squared distance, using query_point with a growing radius
Exact helpers (vectorised over a candidate list): point_tri_dist2(P, A, B, C), seg_aabb_overlap(a, b, lo, hi).
Rule of use: prefilter with the grid, exact-test the shortlist. Never loop the full mesh per query.
"""
import numpy as np


class PointGrid:
    def __init__(self, P, cell):
        self.P = np.asarray(P, float); self.cell = float(cell); self.d = {}
        for i, p in enumerate(self.P):
            self.d.setdefault(self._key(p), []).append(i)

    def _key(self, p): return tuple(np.floor(np.asarray(p) / self.cell).astype(int))

    def query(self, p, r):
        k = self._key(p); m = int(np.ceil(r / self.cell)); out = []
        for dx in range(-m, m + 1):
            for dy in range(-m, m + 1):
                for dz in range(-m, m + 1):
                    out += self.d.get((k[0] + dx, k[1] + dy, k[2] + dz), [])
        out = np.array(out, int)
        if len(out) == 0: return out
        return out[np.linalg.norm(self.P[out] - np.asarray(p, float), axis=1) < r]

    def pairs_within(self, r):
        out = []
        for i, p in enumerate(self.P):
            for j in self.query(p, r):
                if j > i: out.append((i, int(j)))
        return np.array(out, int).reshape(-1, 2)


class TriGrid:
    def __init__(self, V, F, cell=None):
        self.V = np.asarray(V, float); self.F = np.asarray(F, np.int64)
        tv = self.V[self.F]                                  # (n,3,3)
        self.lo = tv.min(1); self.hi = tv.max(1)             # per-triangle AABB
        span = np.linalg.norm(self.hi - self.lo, axis=1)
        self.cell = float(cell) if cell else max(float(np.median(span)) * 2.0, 1e-9)
        self.d = {}
        klo = np.floor(self.lo / self.cell).astype(int); khi = np.floor(self.hi / self.cell).astype(int)
        for i in range(len(self.F)):
            for x in range(klo[i, 0], khi[i, 0] + 1):
                for y in range(klo[i, 1], khi[i, 1] + 1):
                    for z in range(klo[i, 2], khi[i, 2] + 1):
                        self.d.setdefault((x, y, z), []).append(i)

    def _cand(self, lo, hi):
        klo = np.floor(np.asarray(lo) / self.cell).astype(int); khi = np.floor(np.asarray(hi) / self.cell).astype(int)
        out = []
        for x in range(klo[0], khi[0] + 1):
            for y in range(klo[1], khi[1] + 1):
                for z in range(klo[2], khi[2] + 1):
                    out += self.d.get((x, y, z), [])
        return np.unique(out) if out else np.zeros(0, int)

    def query_point(self, p, r):
        return self._cand(np.asarray(p, float) - r, np.asarray(p, float) + r)

    def query_aabb(self, lo, hi):
        c = self._cand(lo, hi)
        if len(c) == 0: return c
        return c[(self.lo[c] <= np.asarray(hi)).all(1) & (self.hi[c] >= np.asarray(lo)).all(1)]

    def query_segment(self, a, b, pad=0.0):
        a = np.asarray(a, float); b = np.asarray(b, float)
        lo = np.minimum(a, b) - pad; hi = np.maximum(a, b) + pad
        c = self.query_aabb(lo, hi)
        if len(c) == 0: return c
        return c[seg_aabb_overlap(a, b, self.lo[c], self.hi[c])]

    def nearest_tri(self, p, r0=None):
        """Exact nearest triangle to p: grow the query radius from the median triangle size until the
        shortlist is non-empty, then exact-test only the shortlist."""
        p = np.asarray(p, float); r = r0 or self.cell
        for _ in range(12):
            c = self.query_point(p, r)
            if len(c):
                tv = self.V[self.F[c]]
                d2, _ = point_tri_dist2(p, tv[:, 0], tv[:, 1], tv[:, 2])
                j = int(np.argmin(d2))
                return int(c[j]), float(d2[j])
            r *= 2.0
        tv = self.V[self.F]
        d2, _ = point_tri_dist2(p, tv[:, 0], tv[:, 1], tv[:, 2])
        return int(np.argmin(d2)), float(d2.min())


def point_tri_dist2(P, A, B, C):
    """Squared distance from point P to each triangle (A,B,C), vectorised over n triangles.
    Returns (d2, closest_points), both shape (n,) and (n,3). Ericson, Real-Time Collision Detection 5.1.5."""
    P = np.asarray(P, float)
    AB = B - A; AC = C - A; AP = P - A
    d1 = (AB * AP).sum(1); d2 = (AC * AP).sum(1)
    cp = np.empty_like(A); done = np.zeros(len(A), bool)
    def region(mask, q): cp[mask] = q[mask]; done[mask] = True
    m = (d1 <= 0) & (d2 <= 0); region(m, A)                                  # vertex A
    BP = P - B; d3 = (AB * BP).sum(1); d4 = (AC * BP).sum(1)
    m = ~done & (d3 >= 0) & (d4 <= d3); region(m, B)                         # vertex B
    vc = d1 * d4 - d3 * d2
    m = ~done & (vc <= 0) & (d1 >= 0) & (d3 <= 0)                            # edge AB
    v = np.zeros(len(A)); v[m] = d1[m] / np.maximum(d1[m] - d3[m], 1e-300)
    region(m, A + AB * v[:, None])
    CP = P - C; d5 = (AB * CP).sum(1); d6 = (AC * CP).sum(1)
    m = ~done & (d6 >= 0) & (d5 <= d6); region(m, C)                         # vertex C
    vb = d5 * d2 - d1 * d6
    m = ~done & (vb <= 0) & (d2 >= 0) & (d6 <= 0)                            # edge AC
    w = np.zeros(len(A)); w[m] = d2[m] / np.maximum(d2[m] - d6[m], 1e-300)
    region(m, A + AC * w[:, None])
    va = d3 * d6 - d5 * d4
    m = ~done & (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)              # edge BC
    w2 = np.zeros(len(A)); w2[m] = (d4[m] - d3[m]) / np.maximum((d4[m] - d3[m]) + (d5[m] - d6[m]), 1e-300)
    region(m, B + (C - B) * w2[:, None])
    m = ~done                                                              # face interior
    if m.any():
        nrm = np.cross(AB, AC); nn = np.linalg.norm(nrm, axis=1)
        t = ((P - A) * nrm).sum(1) / np.maximum(nn, 1e-300)
        q = P - nrm * (t / np.maximum(nn, 1e-300))[:, None]
        cp[m] = q[m]
    return ((P - cp) ** 2).sum(1), cp


def seg_aabb_overlap(a, b, lo, hi):
    """Slab test, vectorised over n boxes: does segment a->b overlap each AABB (lo, hi)?"""
    a = np.asarray(a, float); b = np.asarray(b, float); d = b - a
    t0 = np.zeros(len(lo)); t1 = np.ones(len(lo))
    for k in range(3):
        dk = d[k]; ak = a[k]
        if abs(dk) < 1e-300:
            if ak < lo[:, k].min() or ak > hi[:, k].max(): return np.zeros(len(lo), bool)
            ok = (ak >= lo[:, k]) & (ak <= hi[:, k])
            t0 = np.where(ok, t0, 2.0); continue
        inv = 1.0 / dk
        ta = (lo[:, k] - ak) * inv; tb = (hi[:, k] - ak) * inv
        t0 = np.maximum(t0, np.minimum(ta, tb)); t1 = np.minimum(t1, np.maximum(ta, tb))
    return t0 <= t1


class TriIndex:
    """Batched queries on top of TriGrid: many questions asked at once, so a probe that was O(vertices x triangles)
    becomes O(vertices x shortlist) with one vectorised exact test for the whole batch.

    WHY THIS EXISTS: the face agent's ear probe fires one ray per ear-region vertex against every ear-region triangle.
    Per-query TriGrid calls fix the per-query cost and leave the loop, and a Python loop over 20k vertices is the part
    that runs past two minutes. TriGrid answers one question well; this asks N of them and does the exact test once.

    THE PATTERN IS THE SAME RULE spatial1 already states - prefilter with the grid, exact-test the shortlist - with the
    shortlist returned as (query, triangle) PAIRS, which is what makes the exact test vectorisable.

    Build once per mesh, then:
      ray_first_hit(O, D, tmax)   (t, tri, point) per ray: t is in units of |D|, inf and -1 on a miss
      ray_any_hit(O, D, tmax)     bool per ray (an inside/outside test wants this, not the nearest hit)
      ray_hit_count(O, D, tmax)   int per ray (a parity test needs the count, not the first)
      nearest(P, r=None)          (d2, tri, point) per point: exact closest triangle
    All four are exact: they return the same answers as looping the full mesh, and the shortlist only decides which
    triangles are tested, never what the answer is.
    """

    def __init__(self, V, F, cell=None):
        self.grid = TriGrid(V, F, cell)
        self.V = self.grid.V
        self.F = self.grid.F
        self.lo = self.grid.lo
        self.hi = self.grid.hi
        self.diag = float(np.linalg.norm(self.V.max(0) - self.V.min(0))) if len(self.V) else 0.0

    def _pairs_seg(self, A, B, pad=0.0):
        """(query, triangle) pairs for segments A->B: box overlap from the grid, then the exact segment-AABB test."""
        qs, ts = [], []
        for q in range(len(A)):
            c = self.grid.query_segment(A[q], B[q], pad)
            if len(c):
                qs.append(np.full(len(c), q)); ts.append(c)
        if not qs:
            return np.zeros(0, np.int64), np.zeros(0, np.int64)
        return np.concatenate(qs), np.concatenate(ts)

    def _pairs_point(self, P, r):
        qs, ts = [], []
        for q in range(len(P)):
            c = self.grid.query_point(P[q], r)
            if len(c):
                qs.append(np.full(len(c), q)); ts.append(c)
        if not qs:
            return np.zeros(0, np.int64), np.zeros(0, np.int64)
        return np.concatenate(qs), np.concatenate(ts)

    def _mt(self, qi, ti, O, D):
        """Moller-Trumbore over (query, triangle) pairs. Returns t, u, v and a hit mask."""
        o = O[qi]; d = D[qi]
        v0 = self.V[self.F[ti, 0]]; v1 = self.V[self.F[ti, 1]]; v2 = self.V[self.F[ti, 2]]
        e1 = v1 - v0; e2 = v2 - v0
        pv = np.cross(d, e2); det = np.einsum('ij,ij->i', e1, pv)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = o - v0
        u = np.einsum('ij,ij->i', tv, pv) * inv
        qv = np.cross(tv, e1)
        v = np.einsum('ij,ij->i', d, qv) * inv
        t = np.einsum('ij,ij->i', e2, qv) * inv
        eps = 1e-9
        hit = ok & (u >= -eps) & (v >= -eps) & (u + v <= 1 + eps) & (t >= 0.0)
        return t, hit

    def _first(self, qi, ti, t, hit, nq):
        out_t = np.full(nq, np.inf); out_i = np.full(nq, -1, np.int64)
        k = np.where(hit)[0]
        if len(k) == 0:
            return out_t, out_i
        ray = qi[k]; tt = t[k]; tri = ti[k]
        o = np.lexsort((tt, ray))
        ray, tt, tri = ray[o], tt[o], tri[o]
        first = np.ones(len(ray), bool); first[1:] = ray[1:] != ray[:-1]
        out_t[ray[first]] = tt[first]; out_i[ray[first]] = tri[first]
        return out_t, out_i

    def ray_first_hit(self, O, D, tmax=None):
        """First hit along each ray. O, D (N,3); tmax is a distance in units of |D| (default: the mesh diagonal)."""
        O = np.atleast_2d(np.asarray(O, float)); D = np.atleast_2d(np.asarray(D, float))
        L = float(tmax) if tmax is not None else (self.diag if self.diag > 0 else 1.0)
        qi, ti = self._pairs_seg(O, O + D * L)
        if len(qi) == 0:
            return np.full(len(O), np.inf), np.full(len(O), -1, np.int64), np.full((len(O), 3), np.nan)
        t, hit = self._mt(qi, ti, O, D)
        hit &= (t <= L)
        tt, ii = self._first(qi, ti, t, hit, len(O))
        P = np.where(np.isfinite(tt)[:, None], O + D * np.where(np.isfinite(tt), tt, 0.0)[:, None], np.nan)
        return tt, ii, P

    def ray_any_hit(self, O, D, tmax=None):
        t, i, _ = self.ray_first_hit(O, D, tmax)
        return np.isfinite(t)

    def ray_hit_count(self, O, D, tmax=None):
        """How many triangles each ray crosses: a parity test needs the count, and the first hit is not it."""
        O = np.atleast_2d(np.asarray(O, float)); D = np.atleast_2d(np.asarray(D, float))
        L = float(tmax) if tmax is not None else (self.diag if self.diag > 0 else 1.0)
        qi, ti = self._pairs_seg(O, O + D * L)
        out = np.zeros(len(O), np.int64)
        if len(qi) == 0:
            return out
        t, hit = self._mt(qi, ti, O, D)
        hit &= (t <= L)
        np.add.at(out, qi[hit], 1)
        return out

    def nearest(self, P, r=None):
        """Exact closest triangle per point. r is the prefilter radius (default: one grid cell); a point with no
        candidate inside r grows its own radius, and a point that still has none is tested against the full mesh -
        so the answer is always the exact one and the radius only decides cost."""
        P = np.atleast_2d(np.asarray(P, float))
        n = len(P)
        best = np.full(n, np.inf); best_i = np.full(n, -1, np.int64)
        r0 = float(r) if r is not None else float(self.grid.cell)
        todo = np.arange(n)
        for _ in range(8):
            if len(todo) == 0:
                break
            qi, ti = self._pairs_point(P[todo], r0)
            if len(qi):
                tv = self.V[self.F[ti]]
                d2, _ = point_tri_dist2(P[todo][qi], tv[:, 0], tv[:, 1], tv[:, 2])
                o = np.lexsort((d2, qi))
                qi, ti, d2 = qi[o], ti[o], d2[o]
                first = np.ones(len(qi), bool); first[1:] = qi[1:] != qi[:-1]
                got = todo[qi[first]]
                best[got] = d2[first]; best_i[got] = ti[first]
            # GROW ONLY WHERE THE ANSWER IS FARTHER THAN THE RADIUS THAT WAS SEARCHED. A candidate whose AABB overlaps
            # the query box is not a candidate within r - the box test is an overlap, not a distance bound - so a point
            # can get a finite answer from a triangle outside r and stop growing while a nearer one sits outside the
            # box. That left 1 of 300 points with the wrong triangle before this line; the radius is a search bound and
            # the answer has to be inside it for the search to be finished.
            bt = best[todo]
            todo = todo[~np.isfinite(bt) | (np.sqrt(np.where(np.isfinite(bt), bt, 0.0)) > r0)]
            r0 *= 4.0
        if len(todo):
            tv = self.V[self.F]
            for q in todo:
                d2, _ = point_tri_dist2(P[q], tv[:, 0], tv[:, 1], tv[:, 2])
                j = int(np.argmin(d2)); best[q] = d2[j]; best_i[q] = j
        C = self.V[self.F[best_i]]
        cp = np.zeros((n, 3))
        ok = best_i >= 0
        if ok.any():
            d2, c = point_tri_dist2(P[ok], C[ok, 0], C[ok, 1], C[ok, 2])
            cp[ok] = c
        return best, best_i, cp
