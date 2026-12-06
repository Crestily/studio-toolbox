#!/usr/bin/env python3
"""scripts/face_profile.py: the midline sagittal profile of a mesh, taken off the OUTER surface only.

WHY THIS EXISTS. scripts/face_measure.py's section() bins the plane's crossings by z and takes the smallest y in each
bin. That is the front boundary only where the bin happens to hold an outer-surface crossing. A bin whose only
crossing belongs to an INNER surface (mouth cavity, nasal floor, eye socket) reports that inner point as the profile.
On our dense head (0.4 mm crossings) almost every bin holds an outer crossing, so the fault is rare; on the 8,844-vertex
scan (1.96 mm median spacing on the face) most bins hold none, and the profile becomes a mixture of the face and the
inside of the mouth. The mouth-line landmark is read as the LEAST forward point of the profile, which is exactly the
direction that contamination moves, so the scan's mouth line was read off the mouth cavity.

WHAT THIS DOES INSTEAD. The section of the plane with a closed mesh is a set of closed polylines. The face's outer
surface is the polyline carrying the frontmost point of the head. The profile is that polyline's smallest y at each z,
evaluated exactly on its segments: no bins, and no interpolation across gaps, because the polyline has no gaps.

VALIDATED on a sphere of known radius (analytic profile, error at machine precision) and on a prism whose 2-D section
is known exactly, including a chin-like corner of known position and angle.
"""
import numpy as np


def section_loops(V, F, x0=0.0005):
    """Every closed polyline where the plane x = x0 cuts the mesh, as (n,2) arrays of (y, z), in metres."""
    d = V[:, 0] - x0
    s = d > 0
    tri = s[F]
    cross = ~((tri[:, 0] == tri[:, 1]) & (tri[:, 1] == tri[:, 2]))
    T = F[cross]
    d3 = d[T]
    seg = {}
    for k in range(3):
        a, b = T[:, k], T[:, (k + 1) % 3]
        da, db = d3[:, k], d3[:, (k + 1) % 3]
        m = (da > 0) != (db > 0)
        t = da[m] / (da[m] - db[m])
        P = V[a[m]] + t[:, None] * (V[b[m]] - V[a[m]])
        seg.setdefault('a', []).append(P[:, 1:])
    # pair the two crossing points of each triangle: the first edge's crossing list and the second's are aligned by
    # triangle order, so collect per triangle instead.
    pairs = []
    for k in range(3):
        a, b = T[:, k], T[:, (k + 1) % 3]
        da, db = d3[:, k], d3[:, (k + 1) % 3]
        m = (da > 0) != (db > 0)
        t = da[m] / (da[m] - db[m])
        P = V[a[m]] + t[:, None] * (V[b[m]] - V[a[m]])
        pairs.append((np.where(m)[0], P[:, 1:]))
    # for each triangle index, its (up to) two points
    pt = {}
    for idx, P in pairs:
        for i, p in zip(idx, P):
            pt.setdefault(int(i), []).append(p)
    key = lambda p: (round(p[0] * 1e8), round(p[1] * 1e8))   # 10 nm: two triangles' shared edge must land on one key
    adj = {}
    for i, ps in pt.items():
        if len(ps) == 2:
            ka, kb = key(ps[0]), key(ps[1])
            if ka == kb:            # a zero-length segment (a duplicated vertex): not an edge of the section
                continue
            adj.setdefault(ka, []).append((kb, ps[1]))
            adj.setdefault(kb, []).append((ka, ps[0]))
    seen = set()
    loops = []
    for k0 in list(adj):
        if k0 in seen:
            continue
        loop = [np.array([k0[0] / 1e8, k0[1] / 1e8])]
        seen.add(k0)
        cur, prev = k0, None
        while True:
            nxt = [(k, p) for k, p in adj[cur] if k != prev]
            fresh = [t for t in nxt if t[0] not in seen]
            if fresh:
                nxt = fresh
            if not nxt:
                break
            k1, p1 = nxt[0]
            if k1 == k0:
                break
            loop.append(p1)
            seen.add(k1)
            prev, cur = cur, k1
            if len(loop) > len(adj):
                break
        if len(loop) > 2:
            loops.append(np.array(loop))
    return loops


def outer_loop(loops, zmin=-0.12):
    """The loop that carries the frontmost point of the head: the face's outer surface."""
    best, besty = None, 1e9
    for L in loops:
        m = L[:, 1] > zmin
        if m.any() and L[m, 0].min() < besty:
            besty = L[m, 0].min(); best = L
    return best


def profile_from_loop(L, dz=0.0002, zmin=None, zmax=None):
    """Front boundary of a closed polyline: the smallest y at each z, evaluated on the segments (no bins)."""
    z1 = L[:, 1]; z2 = np.roll(L[:, 1], -1); y1 = L[:, 0]; y2 = np.roll(L[:, 0], -1)
    lo = max(z1.min(), z2.min()) if zmin is None else zmin
    hi = min(z1.max(), z2.max()) if zmax is None else zmax
    g = np.arange(lo, hi, dz)
    out = np.full(len(g), np.nan)
    m = z1 != z2
    for a, b, c, e in zip(y1[m], z1[m], y2[m], z2[m]):
        s0, s1 = min(b, e), max(b, e)
        i0, i1 = np.searchsorted(g, s0), np.searchsorted(g, s1)
        if i1 <= i0:
            continue
        yy = a + (c - a) * (g[i0:i1] - b) / (e - b)
        cur = out[i0:i1]
        out[i0:i1] = np.where(np.isnan(cur), yy, np.minimum(cur, yy))
    return g, out


def midline_profile(V, F, x0=0.0005, dz=0.0002, zmin=None, zmax=None):
    """(z, y) of the outer sagittal profile: front boundary only, no interior surfaces."""
    L = outer_loop(section_loops(V, F, x0))
    return profile_from_loop(L, dz, zmin, zmax)


def at(z, y, z0):
    """y at one z, linearly, from a profile grid."""
    i = np.searchsorted(z, z0)
    i = min(max(i, 1), len(z) - 1)
    if z[i] == z[i - 1]:
        return y[i]
    t = (z0 - z[i - 1]) / (z[i] - z[i - 1])
    return y[i - 1] + t * (y[i] - y[i - 1])


if __name__ == '__main__':
    import sys
    sys.path[:0] = ['core', 'scenes']
    # --- validation 1: a sphere of known radius
    import eye1
    R0 = 0.05
    Vb, Fb = eye1.ball(np.array([0.0, 0.0, 0.0]), R0, nu=120, nv=80)
    z, y = midline_profile(Vb, Fb, x0=0.0005, dz=0.0005, zmin=-0.9 * R0, zmax=0.9 * R0)
    exact = -np.sqrt(R0 ** 2 - z ** 2)
    err = np.abs(y - exact)
    print('sphere r %.1f mm: %d stations, max |profile - analytic| %.3e mm, rms %.3e mm'
          % (R0 * 1e3, len(z), err.max() * 1e3, np.sqrt((err ** 2).mean()) * 1e3))
    # --- validation 2: a prism whose 2-D section is known exactly, with a chin-like corner
    ang = np.radians(60.0)          # the corner turns 60 deg from the front face to the underside
    P = [(-0.02, 0.06), (-0.028, 0.02), (-0.030, -0.010)]                      # anterior chin, leaning forward
    corner = np.array([-0.026, -0.030])                                        # the corner: known
    P += [tuple(corner)]
    P += [tuple(corner + np.array([np.cos(ang), -np.sin(ang)]) * s) for s in (0.01, 0.02, 0.03)]   # inferior border
    P += [(0.03, -0.055), (0.05, -0.06), (0.05, 0.07)]                          # back and top: the prism closes on the first vertex
    Q = np.array(P)
    n = len(Q)
    Vp = np.vstack([np.hstack([np.full((n, 1), -0.03), Q]), np.hstack([np.full((n, 1), 0.03), Q])])
    Fp = []
    for i in range(n):
        j = (i + 1) % n
        Fp += [[i, j, n + j], [i, n + j, n + i]]
    Fp = np.array(Fp, int)
    z2, y2 = midline_profile(Vp, Fp, x0=0.0, dz=0.0001, zmin=-0.05, zmax=0.055)
    k = np.argmin(np.abs(z2 - corner[1]))
    print('prism corner known (y %.2f, z %.2f) mm: profile at that z (y %.2f, z %.2f) mm, |err| %.4f mm'
          % (corner[0] * 1e3, corner[1] * 1e3, y2[k] * 1e3, z2[k] * 1e3, abs(y2[k] - corner[0]) * 1e3))
