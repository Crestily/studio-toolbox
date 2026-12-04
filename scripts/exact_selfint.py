"""Exact self-intersection count for a closed mesh: uniform-grid broad phase + vectorised segment-triangle narrow phase.

Why this exists: formcheck1.self_intersections flags any two non-adjacent triangles that mutually straddle each
other's PLANE. That is necessary but not sufficient - on a mesh whose triangles are large (a box face, a fan-capped
plate) two triangles a third of the object apart are flagged, and its centroid-KDTree broad phase allocates a
candidate list per triangle from the largest triangle's bounding radius, which on a fan-capped plate is OOM.

Here: candidates come from a uniform grid of the triangle AABBs; a candidate pair must straddle each other's plane
(vectorised) before the exact test, and the exact test is 6 segment-triangle intersections (vectorised).
Controls in __main__: two crossing triangles count 1, two triangles sharing an edge count 0.
"""
import numpy as np


def _grid_pairs(lo, hi, cell):
    c0 = np.floor(lo / cell).astype(np.int64)
    c1 = np.floor(hi / cell).astype(np.int64)
    n = c1 - c0 + 1
    cnt = n[:, 0] * n[:, 1] * n[:, 2]
    tri = np.repeat(np.arange(len(lo)), cnt)
    off = np.arange(int(cnt.sum())) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    nx = n[tri, 0]; ny = n[tri, 1]
    ox = off % nx; oy = (off // nx) % ny; oz = off // (nx * ny)
    cx = c0[tri, 0] + ox; cy = c0[tri, 1] + oy; cz = c0[tri, 2] + oz
    key = cx * 73856093 ^ cy * 19349663 ^ cz * 83492791
    o = np.argsort(key, kind='stable')
    key = key[o]; tri = tri[o]
    start = np.r_[0, np.nonzero(np.diff(key))[0] + 1]
    counts = np.diff(np.r_[start, len(key)])
    A, Bb = [], []
    for k in np.unique(counts):
        if k < 2: continue
        rows = np.nonzero(counts == k)[0]
        ii, jj = np.triu_indices(int(k), 1)
        A.append((start[rows][:, None] + ii[None, :]).ravel())
        Bb.append((start[rows][:, None] + jj[None, :]).ravel())
    if not A:
        return np.zeros((0, 2), np.int64)
    P = np.stack([np.concatenate(A), np.concatenate(Bb)], 1)
    P = np.stack([tri[P[:, 0]], tri[P[:, 1]]], 1)
    kk = np.unique(P[:, 0] * (len(lo) + 1) + P[:, 1])
    P = np.stack([kk // (len(lo) + 1), kk % (len(lo) + 1)], 1)
    return P


def _seg_tri(P0, P1, A, B, C):
    """Vectorised segment (P0->P1) against triangle (A,B,C). Returns bool array."""
    d = P1 - P0; e1 = B - A; e2 = C - A
    h = np.cross(d, e2); det = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(det) > 1e-14
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = P0 - A
    u = inv * np.einsum('ij,ij->i', s, h)
    q = np.cross(s, e1)
    v = inv * np.einsum('ij,ij->i', d, q)
    t = inv * np.einsum('ij,ij->i', e2, q)
    return ok & (u >= -1e-9) & (u <= 1 + 1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-9) & (t < 1 - 1e-9)


def exact_pairs(V, F, cell=None, chunk=400000):
    V = np.asarray(V, float); F = np.asarray(F, np.int64)
    T = V[F]
    lo = T.min(1); hi = T.max(1)
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    if cell is None:
        cell = max(diag / 90.0, np.median(np.linalg.norm(hi - lo, axis=1)) * 0.5)
    P = _grid_pairs(lo, hi, cell)
    if not len(P):
        return np.zeros((0, 2), np.int64), 0, 0
    a, b = P[:, 0], P[:, 1]
    # drop pairs that share a vertex index, and pairs whose AABBs do not overlap (hash collisions)
    share = ((F[a][:, :, None] == F[b][:, None, :]).any(2)).any(1)
    aabb = np.all(hi[a] >= lo[b], 1) & np.all(hi[b] >= lo[a], 1)
    P = P[(~share) & aabb]
    a, b = P[:, 0], P[:, 1]
    n_aabb = int(len(P))
    if not len(P):
        return np.zeros((0, 2), np.int64), 0, 0
    # plane-straddle prefilter (necessary for any non-coplanar crossing)
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-300)
    tol = 1e-9 * diag
    da = np.einsum('ij,ij->i', N[a], T[b][:, 0] - T[a][:, 0])
    db = np.stack([np.einsum('ij,ij->i', N[a], T[b][:, k] - T[a][:, 0]) for k in range(3)], 1)
    ea = np.stack([np.einsum('ij,ij->i', N[b], T[a][:, k] - T[b][:, 0]) for k in range(3)], 1)
    keep = (db.max(1) > tol) & (db.min(1) < -tol) & (ea.max(1) > tol) & (ea.min(1) < -tol)
    n_straddle = int(keep.sum())
    P = P[keep]
    if not len(P):
        return np.zeros((0, 2), np.int64), n_aabb, 0
    hits = []
    for s in range(0, len(P), chunk):
        a, b = P[s:s + chunk, 0], P[s:s + chunk, 1]
        found = np.zeros(len(a), bool)
        for (x, y) in ((a, b), (b, a)):
            for e in range(3):
                found |= _seg_tri(T[x, e], T[x, (e + 1) % 3], T[y, 0], T[y, 1], T[y, 2])
        hits.append(P[s:s + chunk][found])
    H = np.concatenate(hits, 0) if hits else np.zeros((0, 2), np.int64)
    return H, n_aabb, n_straddle


def duplicates(V, F, tol):
    q = np.round(np.asarray(V, float) / max(tol, 1e-12)).astype(np.int64)
    keys = np.sort(q[np.asarray(F)], axis=1)
    _, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    return int(cnt[cnt > 1].sum()) if (cnt > 1).any() else 0


if __name__ == '__main__':
    import sys, time
    # controls
    V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0.2, 0.2, -1], [0.2, 0.2, 1], [1.2, 0.2, 0.5]], float)
    F = np.array([[0, 1, 2], [3, 4, 5]])
    print('crossing control:', len(exact_pairs(V, F, cell=1.0)[0]), '(expect 1)')
    V2 = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float); F2 = np.array([[0, 1, 2], [0, 1, 3]])
    print('shared-edge control:', len(exact_pairs(V2, F2, cell=1.0)[0]), '(expect 0)')
    if len(sys.argv) > 1:
        d = np.load(sys.argv[1]); V, F = d['V'], d['F']
        t = time.time(); P, na, ns = exact_pairs(V, F)
        print('mesh: %d tris, %d AABB pairs, %d straddling, %d exact intersections, %.1f s' % (len(F), na, ns, len(P), time.time() - t))
