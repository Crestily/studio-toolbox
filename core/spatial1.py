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
