"""core24: structure and repetition at real scale. General, parameters only, no object names.

The gap this closes: a shape made of thousands of small copies, and a shape whose layout is a branching
skeleton rather than a list of coordinates.

  branch_segments(origin, direction, length, radius, depth, children, spread, twist, shrink, ...)
        a recursive skeleton. Every parameter is a number: how long, how thick, how many children, how far
        they splay, how they twist round the parent, how much each generation shrinks. Returns a list of
        segments, each (a, b, ra, rb, depth).
  stem_with_laterals(...)                            a stem with side branches along its length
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


def _caps_dist(P, A_, B_, ra, rb):
    """Distance to many tapered capsules at once. P is (n,1,3); A_, B_, ra, rb are (n,k,...)."""
    AB = B_ - A_
    L2 = np.maximum((AB * AB).sum(-1), 1e-12)
    t = np.clip(((P - A_) * AB).sum(-1) / L2, 0.0, 1.0)
    proj = A_ + AB * t[..., None]
    return np.sqrt(((P - proj) ** 2).sum(-1)) - (ra + (rb - ra) * t)


def segments_field(P, segs, blend=0.0, r_scale=1.0, cell=None):
    """The tubes along a skeleton as one field. `blend` smooths the joints, `r_scale` thickens or thins
    every member at once.

    A skeleton can hold a thousand members, so this never tests every point against every member. The
    points are bucketed into cells once; each member then looks up only the cells its own box covers, so
    the work is proportional to what is actually near each other. Points no member reaches take their
    distance from the nearest member's midpoint, evaluated once per empty cell: that over-estimates by at
    most half a member's length and is only used well outside the structure, so the extracted surface does
    not move. `cell` sets the bucket size; by default it is the structure's own span over 48."""
    from core11 import taper_capsule
    P = np.asarray(P, float)
    if not segs:
        return np.full(len(P), 1e6)
    A = np.array([np.asarray(s[0], float) for s in segs])
    B = np.array([np.asarray(s[1], float) for s in segs])
    R = np.array([max(float(s[2]), float(s[3])) for s in segs]) * float(r_scale)
    if len(segs) <= 48:
        d = None
        for i in range(len(segs)):
            c = taper_capsule(P, A[i], B[i], segs[i][2] * r_scale, segs[i][3] * r_scale)
            if d is None:
                d = c
            elif blend:
                d = smin(d, c, blend)
            else:
                d = np.minimum(d, c)
        return d
    lo = np.minimum(A, B) - R[:, None]
    hi = np.maximum(A, B) + R[:, None]
    try:
        from scipy.spatial import cKDTree
    except Exception:
        cKDTree = None
    if cKDTree is not None:
        # nearest members first, then the exact distance to those few: every point gets a real member
        # distance, so nothing is approximated. Three samples per member (both ends and the middle) keep a
        # long member from being missed by its own midpoint.
        ra0 = np.array([float(s_[2]) for s_ in segs]) * float(r_scale)
        rb0 = np.array([float(s_[3]) for s_ in segs]) * float(r_scale)
        samp = np.concatenate([A, B, (A + B) * 0.5], 0)
        sid = np.tile(np.arange(len(segs)), 3)
        tree = cKDTree(samp)
        k = int(min(len(samp), 24))
        out = np.empty(len(P))
        CH = 60000
        for s0 in range(0, len(P), CH):
            ch = P[s0:s0 + CH]
            _d, idx = tree.query(ch, k=k, workers=-1)
            ii = sid[idx]
            dd = _caps_dist(ch[:, None, :], A[ii], B[ii], ra0[ii], rb0[ii])
            out[s0:s0 + CH] = dd.min(1)
        return out
    span = float(np.max(hi - lo))
    h = float(cell) if cell else max(span / 48.0, 1e-4)

    def key_of(x, y, z):
        return (x + 100000) * np.int64(10000000000) + (y + 100000) * np.int64(100000) + (z + 100000)

    pk = np.floor(P / h).astype(np.int64)
    pkey = key_of(pk[:, 0], pk[:, 1], pk[:, 2])
    order = np.argsort(pkey, kind='stable')
    ks = pkey[order]
    uniq, first = np.unique(ks, return_index=True)
    last = np.r_[first[1:], len(ks)]
    cellmap = {int(u): (int(f0), int(l0)) for u, f0, l0 in zip(uniq, first, last)}

    out = np.full(len(P), np.inf)
    k0 = np.floor(lo / h).astype(np.int64); k1 = np.floor(hi / h).astype(np.int64)
    for i in range(len(segs)):
        idxs = []
        for x in range(int(k0[i, 0]), int(k1[i, 0]) + 1):
            for y in range(int(k0[i, 1]), int(k1[i, 1]) + 1):
                for z in range(int(k0[i, 2]), int(k1[i, 2]) + 1):
                    sl = cellmap.get(int(key_of(x, y, z)))
                    if sl:
                        idxs.append(order[sl[0]:sl[1]])
        if not idxs:
            continue
        ii = np.concatenate(idxs)
        d = taper_capsule(P[ii], A[i], B[i], segs[i][2] * r_scale, segs[i][3] * r_scale)
        out[ii] = np.minimum(out[ii], d)

    miss = ~np.isfinite(out)
    if miss.any():
        M = (A + B) * 0.5
        miss_cells = np.unique(np.floor(P[miss] / h).astype(np.int64), axis=0)
        table = {}
        for s0 in range(0, len(miss_cells), 256):
            ch = miss_cells[s0:s0 + 256].astype(float) * h
            dd = np.sqrt(((ch[:, None, None, :] - M[None, None, :, :]) ** 2).sum(3))
            for i in range(len(ch)):
                table[(int(miss_cells[s0 + i, 0]), int(miss_cells[s0 + i, 1]), int(miss_cells[s0 + i, 2]))] = float(dd[i].min())
        mc = np.floor(P[miss] / h).astype(np.int64)
        out[miss] = np.array([table[(int(x), int(y), int(z))] for x, y, z in mc]) + 1e-4
    return out


def points_on_segments(segs, per_metre=60.0, seed=0.0, jitter=0.0, tip_only=False, band=0.25,
                       max_points=None, min_level=0, radius_weight=0.0):
    """Attach points along a skeleton, each with an outward direction, for scattering detail onto it.
    `per_metre` sets the density along the members, `tip_only` keeps only the last `band` fraction of each
    branch, `min_level` skips the trunk. Deterministic for a given seed. `radius_weight` shares the points
    by member girth instead of by length alone: 0 gives every metre the same count, 1 gives a thick member
    proportionally more than a thin one, so a coarse limb carries as much cover as the fine twigs it holds.
    Without it the many thin twigs take nearly every point and the inside of a grown form stays bare."""
    rng = np.random.default_rng(int(abs(seed) * 977) % (2 ** 32))
    rmax = max([float(s_[2]) for s_ in segs] + [1e-9]) if radius_weight else 1.0
    pts, aims = [], []
    for a, b, ra, rb, lvl in segs:
        if lvl < int(min_level):
            continue
        a = np.asarray(a, float); b = np.asarray(b, float)
        v = b - a; L = float(np.linalg.norm(v))
        if L < 1e-9:
            continue
        d = v / L
        w = (float(ra) / rmax) ** float(radius_weight) if radius_weight else 1.0
        n = int(max(1, round(L * float(per_metre) * w)))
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
    # face indices stay 32 bit whenever the copy count allows it: a hundred thousand copies of a small
    # shape is tens of millions of faces, and the wider dtype alone is hundreds of megabytes
    _idx_t = np.int64 if len(tr) * len(v) > 2 ** 31 - 1 else np.int32
    F = np.empty((len(tr) * len(f), 3), _idx_t)
    ov = of = 0
    for i, (o, R, s) in enumerate(tr):
        V[ov:ov + len(v)] = (v @ R.T) * s + o
        F[of:of + len(f)] = f.astype(_idx_t) + _idx_t(i * len(v))
        ov += len(v); of += len(f)
    return V, F

def stem_with_laterals(origin=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), height=3.0, radius=0.20,
                       levels=6, laterals=3, spread=58.0, twist=137.5, lateral_length=1.5, shrink=0.80,
                       depth=3, children=2, seed=0.0, pieces=5, bend=0.25, start_frac=0.30,
                       radius_shrink=0.55, lateral_radius=0.62, taper=0.55, spread_jitter=0.18,
                       length_jitter=0.20, wobble=0.03, spread_profile=None, length_profile=None,
                       child_shrink=0.70):
    """A main stem with side branches coming off it along its length: the shape a trunk with laterals has.
    The stem is one tapering run in `levels` pieces; at every level above `start_frac` of the height,
    `laterals` branches leave it, splayed `spread` degrees from the stem and turned `twist` degrees round
    it from one level to the next. Each lateral is a full recursive skeleton from `branch_segments`.
    Every parameter is a number; nothing here knows what the object is. `child_shrink` is how much of its
    own length each generation of a lateral keeps, and it is what bounds the whole reach: the laterals add
    up to about lateral_length / (1 - child_shrink) from where they leave the stem, so a high value grows
    a skeleton far wider than the stem is tall."""
    o = np.asarray(origin, float); d = vnorm(np.asarray(direction, float))
    segs = []
    for k in range(int(levels)):
        u0 = k / float(levels); u1 = (k + 1) / float(levels)
        a = o + d * height * u0; b = o + d * height * u1
        ra = radius * (1.0 - taper * u0); rb = radius * (1.0 - taper * u1)
        segs.append((a.copy(), b.copy(), float(ra), float(rb), 0))
        if u0 + 1e-9 >= float(start_frac):
            sp_k = float(spread) * (float(spread_profile[k]) if spread_profile else 1.0)
            for j in range(int(laterals)):
                ang = np.radians(float(twist) * j + 360.0 * k / float(levels) + 19.0 * j * k)
                perp = _rot_axis(_perpendicular(d), d, ang)
                nd = vnorm(d * np.cos(np.radians(sp_k)) + perp * np.sin(np.radians(sp_k)))
                lm = float(length_profile[k]) if length_profile else (float(shrink) ** k)
                L = float(lateral_length) * lm * (1.0 + np.random.default_rng(int(seed * 31 + k * 7 + j)).normal(0.0, length_jitter))
                segs += branch_segments(origin=b, direction=nd, length=L, radius=rb * float(lateral_radius),
                                        depth=depth, children=children, spread=float(spread) * 0.85,
                                        twist=float(twist), shrink=float(child_shrink), radius_shrink=float(radius_shrink),
                                        seed=float(seed) + 13.0 * k + j, bend=float(bend),
                                        bend_dir=tuple(np.asarray(d, float)), wobble=float(wobble),
                                        pieces=pieces, length_jitter=length_jitter,
                                        spread_jitter=spread_jitter, tip_children=1)
    return segs


def instance_tint(n, spread=0.22, hue=0.06, seed=0.0):
    """Per-copy colour variation for a repeated shape: (n, 3) multipliers around 1.
    `spread` is the brightness range between copies and `hue` lets the three channels drift apart, so a
    field of repeated copies is not one flat colour. Deterministic for a given seed."""
    rng = np.random.default_rng(int(abs(seed) * 7919) % (2 ** 32))
    v = 1.0 + rng.normal(0.0, float(spread), int(n))
    h = rng.normal(0.0, float(hue), (int(n), 3))
    return np.clip(v[:, None] + h, 0.05, 2.0)
