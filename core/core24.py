"""core24: structure and repetition at real scale. General, parameters only, no object names.

The gap this closes: a shape made of thousands of small copies, and a shape whose layout is a branching
skeleton rather than a list of coordinates.

  branch_segments(origin, direction, length, radius, depth, children, spread, twist, shrink, ...)
        a recursive skeleton. Every parameter is a number: how long, how thick, how many children, how far
        they splay, how they twist round the parent, how much each generation shrinks. Returns a list of
        segments, each (a, b, ra, rb, depth).
  segments_field(P, segs, blend)
        the tubes along a skeleton, as one field, so it unions into the rest of an object.
  points_on_segments(segs, per_metre, seed, jitter, tip_only, band)
        attach points on a skeleton with an outward direction each, for scattering detail onto it.
  instances(v, f, at, aim, scale, seed, spin, jitter, tilt)
        many copies of one finished mesh, returned as one mesh. This is the render-time repetition path:
        the base shape is meshed once at the size that matters, then repeated as often as needed.
  count_instances(...)  / instance_transforms(...)
        the transform list on its own, so a caller can inspect or reuse it.
"""
import numpy as np
from core import vnorm, hash3, capsule, smin


# ---------------------------------------------------------------- branching skeleton

def _perpendicular(d):
    """A unit vector square to d, chosen deterministically."""
    d = vnorm(np.asarray(d, float))
    a = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    return vnorm(np.cross(d, a))


def _rot_axis(v, axis, ang):
    """Rodrigues rotation of v about axis by ang radians."""
    v = np.asarray(v, float); k = vnorm(np.asarray(axis, float))
    return v * np.cos(ang) + np.cross(k, v) * np.sin(ang) + k * np.dot(k, v) * (1.0 - np.cos(ang))


def branch_segments(origin=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), length=1.0, radius=0.05,
                    depth=4, children=2, spread=38.0, twist=137.5, shrink=0.72, radius_shrink=0.62,
                    seed=0.0, bend=0.0, bend_dir=(0.0, 0.0, 1.0), wobble=0.0, pieces=5,
                    r_min=0.0015, length_jitter=0.18, spread_jitter=0.25, tip_children=0):
    """Recursive branching skeleton. A branch is `pieces` short segments so it can bend; at its end it
    splits into `children` branches, each splayed `spread` degrees from the parent direction and rotated
    `twist` degrees further round the parent from the one before. Every generation shrinks by `shrink` in
    length and `radius_shrink` in radius. `bend` curves the branch towards `bend_dir`, `wobble` jitters it.
    `length_jitter` and `spread_jitter` are fractions, so no two branches are identical.

    Returns [(a, b, ra, rb, depth), ...] in world space, parents before children."""
    rng = np.random.default_rng(int(abs(seed) * 1000) % (2 ** 32))
    segs = []
    o = np.asarray(origin, float)
    d0 = vnorm(np.asarray(direction, float))
    stack = [(o, d0, float(length), float(radius), 0, 0.0)]
    guard = 0
    while stack and guard < 20000:
        guard += 1
        o, d, L, r, lvl, phase = stack.pop()
        if lvl > depth or L <= 1e-4:
            continue
        # a branch as `pieces` short segments, each nudged, so the run curves instead of being a rod
        p = np.asarray(o, float); dd = vnorm(np.asarray(d, float))
        r_end = r * (radius_shrink ** 1.0 if lvl < depth else 0.75)
        for k in range(max(1, int(pieces))):
            u = (k + 1) / float(max(1, int(pieces)))
            step = L / float(max(1, int(pieces)))
            dir_k = vnorm(dd + np.asarray(bend_dir, float) * float(bend) * u * 0.35
                          + rng.normal(0.0, float(wobble), 3) * (1.0 if wobble else 0.0))
            q = p + dir_k * step
            ra = r + (r_end - r) * (k / float(max(1, int(pieces))))
            rb = r + (r_end - r) * u
            segs.append((p.copy(), q.copy(), float(max(ra, r_min)), float(max(rb, r_min)), lvl))
            p = q; dd = dir_k
        if lvl >= depth:
            nkids = int(tip_children)
        else:
            nkids = int(children)
        if nkids <= 0:
            continue
        base = _perpendicular(dd)
        for c in range(nkids):
            ang = np.radians(float(spread) * (1.0 + rng.normal(0.0, float(spread_jitter))))
            ax = _rot_axis(base, dd, np.radians(float(twist) * c + phase * 57.0 + rng.normal(0.0, 25.0)))
            nd = _rot_axis(dd, ax, ang)
            nl = L * float(shrink) * (1.0 + rng.normal(0.0, float(length_jitter)))
            nr = r_end * float(radius_shrink)
            stack.append((p.copy(), vnorm(nd), max(nl, 1e-4), max(nr, r_min), lvl + 1, phase + 1.0))
    return segs


def segments_field(P, segs, blend=0.0, r_scale=1.0):
    """The tubes along a skeleton as one field. `blend` smooths the joints, `r_scale` thickens or thins
    every member at once."""
    from core11 import taper_capsule
    d = None
    for a, b, ra, rb, _l in segs:
        c = taper_capsule(P, np.asarray(a, float), np.asarray(b, float), ra * r_scale, rb * r_scale)
        if d is None:
            d = c
        elif blend:
            d = smin(d, c, blend)
        else:
            d = np.minimum(d, c)
    return d


def points_on_segments(segs, per_metre=60.0, seed=0.0, jitter=0.0, tip_only=False, band=0.25,
                       max_points=None, min_level=0):
    """Attach points along a skeleton, each with an outward direction, for scattering detail onto it.
    `per_metre` sets the density along the members, `tip_only` keeps only the last `band` fraction of each
    branch, `min_level` skips the trunk. Deterministic for a given seed."""
    rng = np.random.default_rng(int(abs(seed) * 977) % (2 ** 32))
    pts, aims = [], []
    for a, b, ra, rb, lvl in segs:
        if lvl < int(min_level):
            continue
        a = np.asarray(a, float); b = np.asarray(b, float)
        v = b - a; L = float(np.linalg.norm(v))
        if L < 1e-9:
            continue
        d = v / L
        n = int(max(1, round(L * float(per_metre))))
        for k in range(n):
            u = (k + 0.5) / n
            if tip_only and u < 1.0 - float(band):
                continue
            p = a + v * u
            out = _perpendicular(d)
            if jitter:
                p = p + out * rng.normal(0.0, float(jitter))
            aims.append(vnorm(out + d * rng.normal(0.0, 0.6) + rng.normal(0.0, 0.35, 3)))
            pts.append(p)
            if max_points and len(pts) >= int(max_points):
                return np.array(pts), np.array(aims)
    if not pts:
        return np.zeros((0, 3)), np.zeros((0, 3))
    return np.array(pts), np.array(aims)


# ---------------------------------------------------------------- instancing

def instance_transforms(at, aim=None, scale=1.0, seed=0.0, spin=True, jitter=0.0, tilt=0.0,
                        up=(0.0, 0.0, 1.0)):
    """A rotation, scale and origin for every copy. Local +z of the base shape is aimed along `aim`.
    `spin` turns each copy about its own axis, `tilt` leans it, `jitter` moves it, `scale` may be a pair
    (low, high) for a random size in that range. Deterministic for a given seed."""
    at = np.asarray(at, float)
    n = len(at)
    rng = np.random.default_rng(int(abs(seed) * 7919) % (2 ** 32))
    if aim is None:
        aim = np.tile(np.array([0.0, 0.0, 1.0]), (n, 1))
    aim = np.asarray(aim, float)
    if np.ndim(scale) == 0:
        sc = np.full(n, float(scale))
    else:
        lo, hi = float(scale[0]), float(scale[1])
        sc = lo + (hi - lo) * rng.random(n)
    if jitter:
        at = at + rng.normal(0.0, float(jitter), (n, 3))
    if np.ndim(tilt) == 0:
        tl = np.full(n, float(tilt))
    else:
        tl = rng.uniform(float(tilt[0]), float(tilt[1]), n)
    out = []
    upv = np.asarray(up, float)
    for i in range(n):
        z = vnorm(aim[i])
        u = upv if abs(float(np.dot(z, vnorm(upv)))) < 0.98 else np.array([1.0, 0.0, 0.0])
        x = vnorm(np.cross(vnorm(u), z))
        y = np.cross(z, x)
        R = np.stack([x, y, z], 1)
        if spin:
            ang = rng.uniform(0.0, 2.0 * np.pi)
            R = R @ np.array([[np.cos(ang), -np.sin(ang), 0.0], [np.sin(ang), np.cos(ang), 0.0], [0.0, 0.0, 1.0]])
        if tl[i]:
            ang = rng.uniform(-tl[i], tl[i])
            R = R @ np.array([[np.cos(ang), -np.sin(ang), 0.0], [np.sin(ang), np.cos(ang), 0.0], [0.0, 0.0, 1.0]])
        out.append((at[i], R, float(sc[i])))
    return out


def instances(v, f, at, aim=None, scale=1.0, seed=0.0, spin=True, jitter=0.0, tilt=0.0, up=(0.0, 0.0, 1.0),
              transforms=None):
    """Many copies of one finished mesh as a single mesh: (V, F). The base shape is meshed once, at the
    size that matters for it, and repeated here; the cell size of the repetition never has to be small
    enough for the whole cloud, only for one copy. Faces are re-indexed per copy."""
    v = np.asarray(v, float); f = np.asarray(f, np.int64)
    tr = transforms if transforms is not None else instance_transforms(at, aim, scale, seed, spin, jitter, tilt, up)
    V = np.empty((len(tr) * len(v), 3), float)
    F = np.empty((len(tr) * len(f), 3), np.int64)
    off = 0
    for i, (o, R, s) in enumerate(tr):
        V[off:off + len(v)] = (v @ R.T) * s + o
        F[off:off + len(f)] = f + i * len(v)
        off += len(v)
    return V, F
