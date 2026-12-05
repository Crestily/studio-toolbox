"""ISOSURFACE: a closed triangle mesh of {field = level}, in numpy only.

Why this exists: core/test_formcheck1.py could not run at all, because it imported skimage.measure.marching_cubes. A pin that
cannot run is worse than no pin - it is counted as coverage and it is not - and a test that depends on an optional package stops
running silently the moment the environment changes. scripts/meshpath.py and scripts/meshtool.py had the same import.

This is marching TETRAHEDRA, not marching cubes: every grid cell is split into six tetrahedra by one fixed diagonal, so two
neighbouring cells triangulate their shared face identically and the surface cannot crack. Each tetrahedron has 16 sign cases
with an unambiguous answer, so there are no ambiguous-case tables and no asymptotic decider.

    import iso1
    V, F = iso1.isosurface(g, lo=(0, 0, 0), h=0.02, level=0.0)     # g is the field sampled on the grid, shape (nx, ny, nz)

`g` must be sampled at lo + (i, j, k) * h with i fastest, i.e. np.meshgrid(..., indexing='ij').

LIMIT: the surface is a linear interpolation of the field, so its area and volume converge as h shrinks and are low by roughly
the curvature times h; measure at two spacings before quoting a tolerance. A feature thinner than one cell is missed entirely,
the same sampling limit precond1 states elsewhere.
"""
import numpy as np

# cell corners: bit 0 = +x, bit 1 = +y, bit 2 = +z
_CORNERS = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
                     [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]])
# Kuhn split along the 0-6 diagonal: the same six tets in every cell, which is what keeps shared faces consistent
_TETS = np.array([[0, 1, 2, 6], [0, 2, 3, 6], [0, 3, 7, 6], [0, 7, 4, 6], [0, 4, 5, 6], [0, 5, 1, 6]])
_EDGES = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]      # the six edges of a tetrahedron, by local vertex


def _ring_table():
    """For each of the 16 sign cases: the crossing edges, in the order that forms a ring around the tet."""
    table = {}
    for code in range(16):
        inside = [(code >> i) & 1 for i in range(4)]
        cross = [e for e in _EDGES if inside[e[0]] != inside[e[1]]]
        if len(cross) == 0:
            continue
        # order the crossing edges so that consecutive edges share a tet vertex: they then form the cut polygon
        ring = [cross[0]]
        left = cross[1:]
        while left:
            last = ring[-1]
            nxt = next((e for e in left if set(e) & set(last)), None)
            if nxt is None:
                break
            ring.append(nxt)
            left.remove(nxt)
        table[code] = ring
    return table


_RING = _ring_table()


def isosurface(g, lo=(0.0, 0.0, 0.0), h=1.0, level=0.0, chunk=1_500_000, decimals=None):
    """Triangulate {g = level}. Returns (V, F): a closed, welded triangle mesh with outward winding."""
    g = np.asarray(g, float)
    if g.ndim != 3:
        raise ValueError('field must be 3-D (nx, ny, nz), got shape %r' % (g.shape,))
    if min(g.shape) < 2:
        raise ValueError('field needs at least 2 samples on every axis, got shape %r' % (g.shape,))
    lo = np.asarray(lo, float)
    h = float(h)
    nx, ny, nz = g.shape
    if (g.min() > level) or (g.max() < level):
        raise ValueError('level %r is outside the field range [%r, %r]: there is no surface to extract'
                         % (level, g.min(), g.max()))
    # cell corner indices into the flattened field
    idx = np.arange((nx - 1) * (ny - 1) * (nz - 1))
    cz = idx // ((nx - 1) * (ny - 1))
    cy = (idx // (nx - 1)) % (ny - 1)
    cx = idx % (nx - 1)
    # g.ravel() is C-order, so the flat index is i*(ny*nz) + j*nz + k. Getting this wrong is silent: a symmetric field still
    # looks right (a sphere came out at 0.0003 of its radius) while an asymmetric one had 70318 of 82470 vertices off the
    # surface, at the domain corner. The torus is what caught it.
    stride = (ny * nz, nz, 1)
    base = cx * stride[0] + cy * stride[1] + cz
    cell_v = np.empty((len(idx), 8))
    cell_p = np.empty((len(idx), 8, 3))
    for c in range(8):
        off = _CORNERS[c][0] * stride[0] + _CORNERS[c][1] * stride[1] + _CORNERS[c][2]
        cell_v[:, c] = g.ravel()[base + off]
        cell_p[:, c] = lo + h * (np.stack([cx, cy, cz], 1) + _CORNERS[c])

    pts, tris = [], []
    step = max(1, chunk // 6)
    for s0 in range(0, len(idx), step):
        sl = slice(s0, min(s0 + step, len(idx)))
        tv = cell_v[sl][:, _TETS].reshape(-1, 4)        # one row per TETRAHEDRON, not per cell
        tp = cell_p[sl][:, _TETS].reshape(-1, 4, 3)
        inside = tv < level
        code = (inside[:, 0].astype(int) + 2 * inside[:, 1] + 4 * inside[:, 2] + 8 * inside[:, 3])
        for c, ring in _RING.items():
            sel = np.nonzero(code == c)[0]
            if not len(sel):
                continue
            P = tp[sel]                                 # (k, 4, 3)
            Vv = tv[sel]                                # (k, 4)
            q = []
            for (a, b) in ring:
                fa, fb = Vv[:, a], Vv[:, b]
                t = (level - fa) / np.where(fb == fa, 1e-30, fb - fa)
                q.append(P[:, a] + t[:, None] * (P[:, b] - P[:, a]))
            ii = [i for i in range(4) if (c >> i) & 1]
            oi = [i for i in range(4) if not (c >> i) & 1]
            if len(q) == 3:
                pts.append(_orient(np.stack(q, 1), P, ii, oi))
            else:                                        # a quad: two triangles across the ring
                pts.append(_orient(np.stack([q[0], q[1], q[2]], 1), P, ii, oi))
                pts.append(_orient(np.stack([q[0], q[2], q[3]], 1), P, ii, oi))
    if not pts:
        raise ValueError('no tetrahedron straddles level %r: the surface is empty' % level)
    T = np.concatenate(pts, 0)
    flat = T.reshape(-1, 3)
    dec = 6 if decimals is None else int(decimals)
    key = np.round(flat, dec)
    V, inv = np.unique(key, axis=0, return_inverse=True)
    F = inv.reshape(-1, 3).astype(np.int64)
    # drop degenerate triangles produced where the level passes exactly through a grid point
    keep = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])
    F = F[keep]
    V, F = _compact(V, F)
    # outward winding: the closed surface's signed volume must be positive
    if _volume(V, F) < 0:
        F = F[:, [0, 2, 1]]
    return V, F


def _orient(tris, P, inside_idx, outside_idx):
    """Point every triangle from the inside of its tetrahedron to the outside.

    Without this each tet's winding is arbitrary, so a closed surface came out with faces pointing both ways: the area was right
    (3.1403 for a sphere of radius 0.5) and the volume was 0.0257 instead of 0.5236, because the tetrahedra cancelled each other.
    An area that is right while the volume is wrong is the "number going the right way while the picture goes wrong" class.
    """
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    d = P[:, outside_idx].mean(1) - P[:, inside_idx].mean(1)
    flip = np.einsum('ij,ij->i', n, d) < 0
    tris[flip] = tris[flip][:, [0, 2, 1]]
    return tris


def _compact(V, F):
    used = np.unique(F)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    return V[used], remap[F]


def _volume(V, F):
    tri = V[F]
    return float(np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)


def edges_closed(F):
    """Boundary and non-manifold edge counts. A marching-tets surface of a closed field has neither."""
    from collections import Counter
    c = Counter()
    for a, b, cc in F:
        for e in ((a, b), (b, cc), (cc, a)):
            c[(e[0], e[1]) if e[0] < e[1] else (e[1], e[0])] += 1
    return dict(boundary=sum(1 for v in c.values() if v == 1), nonmanifold=sum(1 for v in c.values() if v > 2))
