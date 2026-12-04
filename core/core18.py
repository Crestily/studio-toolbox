"""Sculpt: general carving and adding on a finished mesh. Every op is numbers only.

All ops move points along the mesh normals (or toward a direction) with a falloff, so they work on
any surface: a head, a shoe, a car panel. No object code.

  brush(V, N, centre, radius, depth, falloff='smooth', axis=None)   push or pull a round patch (depth<0 carves)
  brush_path(V, N, path, radius, depth, falloff, width=None)        push or pull along a curve (a crease, a ridge, a lip)
  crease(V, N, path, radius, depth, width)                          a V groove along a curve: two lips raised, the line carved
  ridge(V, N, path, radius, depth, width)                           a rounded raised line along a curve
  pinch(V, centre, radius, amount, axis=None)                       pull points toward a centre (sharpen a corner)
  smooth_region(V, F, centre, radius, iters)                        relax a patch only
  plane_press(V, N, plane_pt, plane_n, radius, depth, hard)         flatten a patch onto a plane (a facet)
  measure(V, queries)                                               width/depth/angle numbers to iterate against
"""
import numpy as np


def _unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-12)


def _falloff(d, r, kind='smooth'):
    u = np.clip(1.0 - d / max(r, 1e-9), 0.0, 1.0)
    if kind == 'smooth':
        return u * u * (3 - 2 * u)
    if kind == 'linear':
        return u
    if kind == 'hard':
        return (u > 0).astype(float)
    if kind == 'tight':                       # narrower core, for crease lines
        return u ** 3 * (u * (u * 6 - 15) + 10)
    return u * u * (3 - 2 * u)


def _seg_dist(P, a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    ab = b - a; L2 = float(ab @ ab) + 1e-12
    t = np.clip(((P - a) @ ab) / L2, 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1), t


def _path_dist(P, path):
    d = np.full(len(P), 1e9)
    for i in range(len(path) - 1):
        di, _ = _seg_dist(P, path[i], path[i + 1])
        d = np.minimum(d, di)
    return d


def brush(V, N, centre, radius, depth, falloff='smooth', axis=None, mask=None):
    """Push (depth>0) or carve (depth<0) a round patch. axis: move along this instead of the normal."""
    P = np.asarray(V, float); V = P.copy()
    c = np.asarray(centre, float)
    w = _falloff(np.linalg.norm(P - c, axis=1), radius, falloff)
    if mask is not None:
        w = w * mask
    dirn = np.asarray(axis, float) if axis is not None else np.asarray(N, float)
    return V + dirn * (w * depth)[:, None]


def brush_path(V, N, path, radius, depth, falloff='smooth', width=None):
    """Push or pull along a curve: a ridge, a groove, a lip. width tapers the depth tip to tip (0..1 per end)."""
    P = np.asarray(V, float); V = P.copy()
    d = _path_dist(P, path)
    w = _falloff(d, radius, falloff)
    if width is not None:
        _, t = _seg_dist(P, path[0], path[-1])
        w = w * (0.35 + 0.65 * np.sin(np.pi * np.clip(t, 0, 1)) ** float(width))
    return V + np.asarray(N, float) * (w * depth)[:, None]


def crease(V, N, path, radius, depth, width=None, lip=0.35):
    """A groove along a curve with a raised lip each side. depth>0 means the groove goes in."""
    P = np.asarray(V, float)
    d = _path_dist(P, path)
    core = _falloff(d, radius * 0.45, 'tight')
    side = _falloff(np.abs(d - radius * 0.55), radius * 0.45, 'smooth')
    w = -core * depth + side * depth * lip
    if width is not None:
        _, t = _seg_dist(P, path[0], path[-1])
        w = w * (0.4 + 0.6 * np.sin(np.pi * np.clip(t, 0, 1)) ** float(width))
    return P + np.asarray(N, float) * w[:, None]


def ridge(V, N, path, radius, depth, width=None):
    """A rounded raised line along a curve."""
    return brush_path(V, N, path, radius, depth, 'smooth', width)


def pinch(V, centre, radius, amount, axis=None):
    """Pull points toward a centre, optionally only in the plane across `axis` (sharpens a corner)."""
    P = np.asarray(V, float); V = P.copy()
    c = np.asarray(centre, float)
    w = _falloff(np.linalg.norm(P - c, axis=1), radius)
    if axis is None:
        return V + (c - V) * (w * amount)[:, None]
    a = _unit(axis)
    dv = V - c
    flat = dv - np.outer(dv @ a, a)
    return V - flat * (w * amount)[:, None]


def smooth_region(V, F, centre, radius, iters=2, lam=0.5):
    """Relax only a patch: neighbour average, weighted by the falloff."""
    P = np.asarray(V, float); V = P.copy(); F = np.asarray(F)
    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    n = len(V); deg = np.bincount(np.r_[e[:, 0], e[:, 1]], minlength=n).astype(float)
    w = _falloff(np.linalg.norm(P - np.asarray(centre, float), axis=1), radius)
    for _ in range(iters):
        nb = np.stack([np.bincount(e[:, 0], V[e[:, 1], k], minlength=n) + np.bincount(e[:, 1], V[e[:, 0], k], minlength=n) for k in range(3)], 1) / np.maximum(deg, 1)[:, None]
        V = V + (nb - V) * (lam * w)[:, None]
    return V


def plane_press(V, N, plane_pt, plane_n, radius, depth=1.0, hard=0.0):
    """Flatten a patch onto a plane: a facet with a soft or a hard edge. depth 1 = all the way to the plane."""
    P = np.asarray(V, float); V = P.copy()
    pn = _unit(plane_n); c = np.asarray(plane_pt, float)
    d = (P - c) @ pn
    w = _falloff(np.linalg.norm(P - c, axis=1), radius, 'hard' if hard else 'smooth')
    return V - np.outer(w * np.clip(d, 0, None) * depth, pn)


def measure(V, queries):
    """Numbers to iterate against. queries: list of dicts
       kind='extent': axis, mask(centre,radius) -> min/max/size along axis
       kind='width':  two centres, radius -> distance between the two surface extremes
       kind='angle':  three points -> degrees at the middle point
       kind='depth':  centre, axis -> how far the surface sits behind the max along axis"""
    P = np.asarray(V, float); out = []
    for q in queries:
        k = q['kind']
        if k == 'extent':
            a = _unit(q['axis']); m = np.ones(len(P), bool)
            if q.get('centre') is not None:
                m = np.linalg.norm(P - np.asarray(q['centre'], float), axis=1) < q.get('radius', 1e9)
            t = P[m] @ a if m.any() else np.array([0.0])
            out.append(dict(name=q.get('name', ''), min=float(t.min()), max=float(t.max()), size=float(t.max() - t.min())))
        elif k == 'width':
            a, b = np.asarray(q['centres'][0], float), np.asarray(q['centres'][1], float)
            r = q.get('radius', 0.05)
            ma = np.linalg.norm(P - a, axis=1) < r; mb = np.linalg.norm(P - b, axis=1) < r
            if not (ma.any() and mb.any()):
                out.append(dict(name=q.get('name', ''), width=None)); continue
            va = P[ma]; vb = P[mb]
            dd = np.linalg.norm(va[:, None, :] - vb[None, :, :], axis=2)
            i, j = np.unravel_index(np.argmax(dd), dd.shape)
            out.append(dict(name=q.get('name', ''), width=float(dd[i, j])))
        elif k == 'angle':
            a, b, c = [np.asarray(p, float) for p in q['points']]
            u, v = _unit(a - b), _unit(c - b)
            out.append(dict(name=q.get('name', ''), deg=float(np.degrees(np.arccos(np.clip(u @ v, -1, 1))))))
        elif k == 'depth':
            a = _unit(q['axis']); m = np.linalg.norm(P - np.asarray(q['centre'], float), axis=1) < q.get('radius', 0.05)
            t = P[m] @ a if m.any() else np.array([0.0])
            out.append(dict(name=q.get('name', ''), behind=float(t.max() - t.min())))
    return out


def apply_sculpt(V, F, N, ops):
    """Run a list of sculpt ops (data) on one mesh. Each op names its kind plus numbers."""
    v = np.asarray(V, float).copy(); f = np.asarray(F); n = np.asarray(N, float)
    for o in ops:
        k = o.get('kind', 'brush')
        if k == 'brush':
            v = brush(v, n, o['centre'], o['radius'], o['depth'], o.get('falloff', 'smooth'), o.get('axis'))
        elif k in ('path', 'brush_path'):
            v = brush_path(v, n, o['path'], o['radius'], o['depth'], o.get('falloff', 'smooth'), o.get('width'))
        elif k == 'crease':
            v = crease(v, n, o['path'], o['radius'], o['depth'], o.get('width'), o.get('lip', 0.35))
        elif k == 'ridge':
            v = ridge(v, n, o['path'], o['radius'], o['depth'], o.get('width'))
        elif k == 'pinch':
            v = pinch(v, o['centre'], o['radius'], o['amount'], o.get('axis'))
        elif k == 'smooth':
            v = smooth_region(v, f, o['centre'], o['radius'], o.get('iters', 2), o.get('lam', 0.5))
        elif k == 'press':
            v = plane_press(v, n, o['pt'], o['n'], o['radius'], o.get('depth', 1.0), o.get('hard', 0.0))
        else:
            raise ValueError('unknown sculpt kind %r' % k)
        # A stroke moves vertices closer together; relax only the patch it touched, so slivers do not ink as dots.
        c = o.get('centre') or (o.get('path') or [None])[len(o.get('path') or [1]) // 2]
        if c is not None and o.get('relax', 1):
            v = smooth_region(v, f, c, float(o.get('radius', 0.02)) * 1.5, int(o.get('relax', 1)), 0.25)
        from core12 import mesh_normals
        n = mesh_normals(v, f)
    return v, n
