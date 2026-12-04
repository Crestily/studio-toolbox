"""groove1: a network of grooves that close into plates (cellular / Voronoi bark-like cracking), as a position-only displacement.

General and numbers only. It knows an axis, a radius profile and a spacing; it does not know a tree.
Cells live in the surface's own coordinates: a = angle around the axis in cells (n_around cells per turn, periodic) and
b = arc length along the axis in cells, where the cell height is `stretch` x the local cell width. Cell width = 2 pi r(z) / n_around,
so plate size follows the local circumference and the NUMBER of plates around stays n_around on a thick trunk and a thin branch.
Plate size varies: additively weighted seeds (weight 0..wmax cells) make cells 2 to 3 x bigger or smaller than their neighbours.
Groove = cosine trough on the distance to the cell boundary. wg is the full BASE width of the trough; the visible width (FWHM) is about half of wg. wg = max(gw x cell width, min_period x spacing) (band limit rule 2),
depth = k x width. Plates bulge: +conv x depth, rising from the groove edge to the plate centre.
gate(): returns enabled=False and the reason when the groove cannot be resolved (width < min_period x spacing at the smallest
allowed groove) or the part is too thin to hold n_around plates of at least `min_cell` metres.
"""
import numpy as np


def _hash(ix, iy, seed, k):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 2147483647 + k * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF) / float(0x1000000)


def gate(radius, spacing, n_around=16, gw=0.08, min_period=3.0, min_cell=None):
    cell = 2 * np.pi * radius / n_around; wg = gw * cell
    min_cell = min_cell if min_cell is not None else 8 * min_period * spacing   # a plate must be at least ~8 groove widths across
    if cell < min_cell: return dict(enabled=False, reason='cell %.4f m < min_cell %.4f m: part too thin for %d plates at spacing %.4f' % (cell, min_cell, n_around, spacing), cell=cell)
    return dict(enabled=True, cell=cell, groove_width=max(wg, min_period * spacing))


class Frame:
    """axis frame + radius profile r(z) (z = coordinate along the axis through `centre`)."""
    def __init__(self, axis, centre, z_samples, r_samples):
        a = np.asarray(axis, float); a /= np.linalg.norm(a); t = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
        u = np.cross(a, t); u /= np.linalg.norm(u); v = np.cross(a, u)
        self.a, self.u, self.v, self.c = a, u, v, np.asarray(centre, float)
        o = np.argsort(z_samples); self.zs = np.asarray(z_samples, float)[o]; self.rs = np.asarray(r_samples, float)[o]
    def coords(self, P):
        Q = np.asarray(P, float) - self.c; z = Q @ self.a; th = np.arctan2(Q @ self.v, Q @ self.u); return z, th
    def r(self, z): return np.interp(z, self.zs, self.rs)


def groove_field(P, frame, spacing, n_around=16, stretch=1.8, gw=0.08, k=0.5, conv=0.5, wmax=0.45, jitter=0.9, min_period=3.0, seed=0):
    """returns (d, info): displacement in metres along the normal (negative in grooves, positive on plate crowns)."""
    P = np.asarray(P, float); z, th = frame.coords(P)
    g = gate(float(np.median(frame.r(z))), spacing, n_around, gw, min_period)
    if not g['enabled']: return np.zeros(len(P)), g
    # b: arc length along the axis in cell heights, from integrating dz / (stretch * cell width(z))
    zg = np.linspace(z.min() - 1e-6, z.max() + 1e-6, 2048); cw = 2 * np.pi * frame.r(zg) / n_around
    bg = np.concatenate([[0], np.cumsum(0.5 * (1 / (stretch * cw[1:]) + 1 / (stretch * cw[:-1])) * np.diff(zg))])
    b = np.interp(z, zg, bg); a = (th + np.pi) / (2 * np.pi) * n_around
    ia, ib = np.floor(a).astype(int), np.floor(b).astype(int); fa, fb = a - ia, b - ib
    F1 = np.full(len(P), 9.0); F2 = np.full(len(P), 9.0)
    for da in (-1, 0, 1):
        for db in (-1, 0, 1):
            ja, jb = ia + da, ib + db; jm = np.mod(ja, n_around)   # periodic around the axis
            sx = da + 0.5 + (_hash(jm, jb, seed, 1) - 0.5) * jitter; sy = db + 0.5 + (_hash(jm, jb, seed, 2) - 0.5) * jitter
            w = wmax * _hash(jm, jb, seed, 3) ** 2
            d = np.hypot(fa - sx, fb - sy) - w
            m1 = d < F1; F2 = np.where(m1, F1, np.minimum(F2, d)); F1 = np.where(m1, d, F1)
    e = F2 - F1; cellw = 2 * np.pi * frame.r(z) / n_around
    ew = 0.5 * e * cellw                              # approx. distance (m) to the nearest cell boundary
    wg = np.maximum(gw * cellw, min_period * spacing); depth = k * wg
    t = np.clip(ew / (0.5 * wg), 0, 1); groove = 0.5 * (1 + np.cos(np.pi * t))
    s = np.clip((ew - 0.5 * wg) / np.maximum(0.25 * cellw, 1e-9), 0, 1); crown = s * s * (3 - 2 * s)
    d = depth * (-groove + conv * crown)
    g.update(groove_width_param=float(np.median(wg)), depth_param=float(np.median(depth)), cell_median=float(np.median(cellw)), n_around=n_around, k=k, conv=conv)
    return d, g


def groove(P, N, frame, spacing, mask=None, **kw):
    d, info = groove_field(P, frame, spacing, **kw)
    m = np.ones(len(P)) if mask is None else np.asarray(mask(P), float); d = d * m
    info.update(rms=float(np.sqrt(np.mean(d ** 2))), min=float(d.min()), max=float(d.max()))
    return np.asarray(P, float) + np.asarray(N, float) * d[:, None], d, info
