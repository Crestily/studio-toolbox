"""Direct-mesh construction kit: sweep, lathe, plate, rods, arrays. Numbers only, no object names.

Every tool returns (verts, faces) and takes a target vertex spacing `ds` (metres) so the splat renderer
sees a dense surface. Nothing here goes through a distance field, so a 1 mm rod is as cheap as a 1 m beam.

spline(ctrl, ds)                 smooth curve through control points, resampled evenly
sweep(ctrl, section, ...)        a cross-section moved along a curve; section(u) -> (w, h, n[, dx, dy]) arrays,
                                 any superellipse exponent n, width w, depth h, offset; optional roll and
                                 polygon shape; capped ends. Tubes, beams, bars, saddles, blades.
lathe(profile, axis, center)     a closed (r, h) outline revolved about an axis; optional teeth count per row
plate(outer, inner, thick, ...)  a flat annulus from polar grid cells with outline r(theta) and a keep-mask,
                                 so teeth and holes come from two functions
rods(A, B, ra, rb, ds)           many straight tapered members in one call
merge(*meshes)                   concatenate
place(mesh, R, t, s)             rigid move; frame(axis, up) builds R; rot(axis, deg)
array_polar(mesh, n, ...)        copies about an axis
along_path(mesh, closed_path, pitch, ...) copies riding a curve with orientation from its tangent
curve_circle / racetrack         point sets for rings and belts around two or more circles
"""
import numpy as np


def _unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def merge(*ms):
    ms = [m for m in ms if m is not None and len(m[0])]
    vs, fs, o = [], [], 0
    for v, f in ms:
        vs.append(np.asarray(v, float)); fs.append(np.asarray(f, int) + o); o += len(v)
    if not vs:
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    return np.concatenate(vs), np.concatenate(fs)


def _grid(P, wrap=True, flip=False):
    R, K = P.shape[:2]
    idx = np.arange(R * K).reshape(R, K)
    a = idx[:-1]; b = idx[1:]
    if wrap:
        a2 = np.roll(a, -1, 1); b2 = np.roll(b, -1, 1)
    else:
        a, b, a2, b2 = a[:, :-1], b[:, :-1], a[:, 1:], b[:, 1:]
    f = np.concatenate([np.stack([a, b2, b], -1).reshape(-1, 3), np.stack([a, a2, b2], -1).reshape(-1, 3)])
    if flip:
        f = f[:, ::-1]
    return P.reshape(-1, 3), f


def volume(v, f):
    return float(np.einsum('ij,ij->i', v[f[:, 0]], np.cross(v[f[:, 1]], v[f[:, 2]])).sum() / 6.0)


def _outward(v, f):
    return (v, f) if volume(v, f) >= 0 else (v, f[:, ::-1].copy())


def _resample(P, ds):
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(np.ceil(s[-1] / ds)) + 1)
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, P[:, k]) for k in range(P.shape[1])], 1), t, s[-1]


def spline(ctrl, ds=0.002, closed=False):
    C = np.asarray(ctrl, float)
    if closed:
        C = np.concatenate([C[-1:], C, C[:2]])
    else:
        C = np.concatenate([2 * C[:1] - C[1:2], C, 2 * C[-1:] - C[-2:-1]])
    out = []
    for i in range(1, len(C) - 2):
        p0, p1, p2, p3 = C[i - 1], C[i], C[i + 1], C[i + 2]
        t = np.linspace(0, 1, 40, endpoint=False)[:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    P = np.concatenate(out + [C[-2:-1]]) if not closed else np.concatenate(out)
    if closed:
        P = np.concatenate([P, P[:1]])
    return _resample(P, ds)[0]


def _frames(P, up):
    T = _unit(np.gradient(P, axis=0))
    up = _unit(np.asarray(up, float))
    B = np.zeros_like(T); N = np.zeros_like(T)
    b = up - (up @ T[0]) * T[0]
    if np.linalg.norm(b) < 1e-6:
        b = np.cross(T[0], [1.0, 0, 0]) if abs(T[0][0]) < 0.9 else np.cross(T[0], [0, 1.0, 0])
    b = _unit(b)
    for i in range(len(P)):
        b = b - (b @ T[i]) * T[i]
        nb = np.linalg.norm(b)
        if nb < 1e-6:
            b = np.cross(T[i], [1.0, 0, 0]); nb = np.linalg.norm(b)
        b = b / nb
        B[i] = b; N[i] = np.cross(T[i], b)
    return T, B, N


def _sect(section, u):
    s = section(u) if callable(section) else section
    s = [np.broadcast_to(np.asarray(x, float), u.shape) for x in s]
    while len(s) < 5:
        s.append(np.zeros_like(u) if len(s) >= 3 else np.full_like(u, 2.0))
    return s


def sweep(ctrl, section, ds=0.003, sides=None, up=(0, 1, 0), cap=True, roll=None, shape=None, closed=False,
          smooth_path=True):
    """Sweep a section along a curve. section(u): w (half width along the side axis), h (half depth in
    the path plane), n (superellipse exponent: 2 round, 4 squarish), dx, dy offsets. u runs 0..1."""
    C = np.asarray(ctrl, float)
    P = spline(C, ds, closed) if (smooth_path and len(C) > 2) else _resample(C, ds)[0]
    u = np.linspace(0, 1, len(P))
    w, h, n, dx, dy = _sect(section, u)
    wmax = float(np.max(np.maximum(w, h)))
    nm = float(np.max(n))
    tf = np.linspace(0, 2 * np.pi, 4001)
    cf, sf = np.cos(tf), np.sin(tf)
    px = float(np.max(w)) * np.sign(cf) * np.abs(cf) ** (2.0 / nm); py = float(np.max(h)) * np.sign(sf) * np.abs(sf) ** (2.0 / nm)
    cum = np.concatenate([[0], np.cumsum(np.hypot(np.diff(px), np.diff(py)))])
    K = sides or int(np.clip(np.ceil(cum[-1] / ds), 8, 200))
    if shape is None:
        th = np.interp(np.arange(K) * cum[-1] / K, cum, tf)          # equal arc length round the section
        c, s = np.cos(th), np.sin(th)
        e = 2.0 / n[:, None]
        X = np.sign(c)[None] * np.abs(c)[None] ** e
        Y = np.sign(s)[None] * np.abs(s)[None] ** e
    else:
        shp = np.asarray(shape, float); K = len(shp)
        X = np.broadcast_to(shp[:, 0][None], (len(P), K)); Y = np.broadcast_to(shp[:, 1][None], (len(P), K))
    X = X * w[:, None] + dx[:, None]; Y = Y * h[:, None] + dy[:, None]
    if roll is not None:
        r = np.broadcast_to(np.asarray(roll(u) if callable(roll) else roll, float), u.shape)
        cr, sr = np.cos(r)[:, None], np.sin(r)[:, None]
        X, Y = X * cr - Y * sr, X * sr + Y * cr
    T, B, N = _frames(P, up)
    ring = P[:, None, :] + X[:, :, None] * B[:, None, :] + Y[:, :, None] * N[:, None, :]
    rows = [ring]
    if cap and not closed:
        m = max(2, int(np.ceil(wmax / ds)))
        for end, idx in ((0, 0), (1, -1)):
            ks = np.linspace(0, 1, m + 1)[:, None, None]
            base = ring[idx][None]
            cen = P[idx][None, None] + 0 * base
            rr = cen + (base - cen) * ks
            rows.append(rr if end == 0 else rr)
        # order: start cap (centre -> edge), body, end cap (edge -> centre)
        start = rows[1]; endc = rows[2][::-1]
        G = np.concatenate([start, ring, endc])
    else:
        G = ring
    v, f = _grid(G, wrap=True)
    return _outward(v, f) if (cap and not closed) else (v, f)


def lathe(profile, axis=(0, 0, 1), center=(0, 0, 0), ds=0.003, sides=None, row_fn=None, closed_profile=True):
    """Revolve an outline given as (r, h) points about an axis. row_fn(h, r) -> multiplier on r by angle
    (callable on angle array) for teeth or flutes: row_fn(theta, row_index) -> factor array."""
    pr = np.asarray(profile, float)
    if closed_profile and not np.allclose(pr[0], pr[-1]):
        pr = np.concatenate([pr, pr[:1]])
    pr, _, _ = _resample(pr, ds)
    rmax = float(pr[:, 0].max())
    K = sides or int(np.clip(np.ceil(2 * np.pi * rmax / ds), 12, 720))
    th = np.arange(K) * 2 * np.pi / K
    rr = pr[:, 0][:, None] * np.ones((1, K))
    if row_fn is not None:
        rr = rr * row_fn(th, pr)
    G = np.stack([rr * np.cos(th)[None], rr * np.sin(th)[None], pr[:, 1][:, None] * np.ones((1, K))], -1)
    v, f = _grid(G, wrap=True)
    v, f = _outward(v, f)
    R = frame(axis)
    return place((v, f), R, np.asarray(center, float))


def plate(outer, inner=0.0, thick=0.002, ds=0.002, mask=None, sides=None, bevel=0.0, rmax=None):
    """A flat ring in the local xy plane, thickness along z. outer(theta) gives the outline radius, `mask(r, theta)`
    returns True where material stays (holes elsewhere). Faces on both sides plus a wall on the outer edge."""
    ro = float(np.max(outer(np.linspace(0, 2 * np.pi, 720))) if rmax is None else rmax)
    K = sides or int(np.clip(np.ceil(2 * np.pi * ro / ds), 24, 1440))
    nr = max(2, int(np.ceil((ro - inner) / ds)) + 1)
    th = np.arange(K) * 2 * np.pi / K
    ou = outer(th)
    s = np.linspace(0, 1, nr)[:, None]
    r = inner + (ou[None] - inner) * s
    G = np.stack([r * np.cos(th)[None], r * np.sin(th)[None]], -1)
    parts = []
    for z, flip in ((thick / 2, True), (-thick / 2, False)):
        P = np.concatenate([G, np.full(G.shape[:2] + (1,), z)], -1)
        v, f = _grid(P, wrap=True, flip=flip)
        if mask is not None:
            rc = r.reshape(-1)[f].mean(1); tc = np.tile(th, nr)[f].mean(1)
            # centre of the cell: use first vertex angle of the cell (cells wrap) for the mask
            tcell = np.tile(th, nr)[f[:, 0]] + np.pi / K
            rcell = r.reshape(-1)[f].mean(1)
            f = f[mask(rcell, tcell)]
        parts.append((v, f))
    # outer and inner walls
    for rowi in (nr - 1, 0):
        rim = G[rowi]
        P = np.stack([np.concatenate([rim, np.full((K, 1), thick / 2)], 1), np.concatenate([rim, np.full((K, 1), -thick / 2)], 1)])
        parts.append(_grid(P, wrap=True, flip=(rowi != 0)))
    return merge(*parts)


def rods(A, B, ra, rb=None, ds=0.003, sides=6):
    """Many straight tapered members, each subdivided along its length."""
    A = np.asarray(A, float).reshape(-1, 3); B = np.asarray(B, float).reshape(-1, 3)
    n = len(A)
    ra = np.broadcast_to(np.asarray(ra, float), (n,)); rb = ra if rb is None else np.broadcast_to(np.asarray(rb, float), (n,))
    L = np.linalg.norm(B - A, axis=1)
    m = max(2, int(np.ceil(L.max() / ds)) + 1)
    t = np.linspace(0, 1, m)[None, :]
    D = _unit(B - A)
    a = np.where(np.abs(D[:, 0:1]) < 0.9, 1.0, 0.0) * np.array([1.0, 0, 0]) + np.where(np.abs(D[:, 0:1]) < 0.9, 0.0, 1.0) * np.array([0, 1.0, 0])
    U = _unit(np.cross(D, a)); W = np.cross(D, U)
    th = np.arange(sides) * 2 * np.pi / sides
    rad = ra[:, None] + (rb - ra)[:, None] * t                                   # n, m
    C = A[:, None, :] + (B - A)[:, None, :] * t[:, :, None]                      # n, m, 3
    ring = C[:, :, None, :] + rad[:, :, None, None] * (np.cos(th)[None, None, :, None] * U[:, None, None, :] + np.sin(th)[None, None, :, None] * W[:, None, None, :])
    vs, fs = [], []
    for i in range(n):
        v, f = _grid(ring[i], wrap=True, flip=False)
        vs.append(v); fs.append(f + i * len(v))
    return np.concatenate(vs), np.concatenate(fs)


def rot(axis, deg):
    a = _unit(np.asarray(axis, float)); t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)


def frame(axis, up=None):
    """Matrix whose columns are local x, y, z with local z on `axis`."""
    z = _unit(axis)
    if up is None:
        up = [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0]
    x = np.asarray(up, float) - (np.asarray(up, float) @ z) * z
    x = _unit(x); y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def place(mesh, R=None, t=(0, 0, 0), s=1.0):
    v, f = mesh
    R = np.eye(3) if R is None else R
    return (np.asarray(v, float) * s) @ R.T + np.asarray(t, float), f


def array_polar(mesh, n, axis=(0, 0, 1), center=(0, 0, 0), phase=0.0, span=360.0):
    v, f = mesh
    c = np.asarray(center, float)
    vs, fs = [], []
    for i in range(n):
        R = rot(axis, phase + span * i / n)
        vs.append((v - c) @ R.T + c); fs.append(f + i * len(v))
    return np.concatenate(vs), np.concatenate(fs)


def array_copies(mesh, offsets):
    v, f = mesh
    off = np.asarray(offsets, float)
    return (v[None] + off[:, None, :]).reshape(-1, 3), (f[None] + (np.arange(len(off)) * len(v))[:, None, None]).reshape(-1, 3)


def racetrack(circles, ds=0.002):
    """Closed belt path round circles [(centre_xyz, radius), ...] in the plane normal to y: the outline of their hull. Returns an (n,3) closed polyline."""
    C = [(np.array([c[0], c[2]]), r) for c, r in circles]
    y = float(circles[0][0][1])
    allp = []
    for c, r in C:
        t = np.linspace(0, 2 * np.pi, 360, endpoint=False)
        allp.append(np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1))
    allp = np.concatenate(allp)
    hull = _hull(allp)
    hull = np.concatenate([hull, hull[:1]])
    P2, _, L = _resample(hull, ds)
    return np.stack([P2[:, 0], np.full(len(P2), y), P2[:, 1]], 1)


def _hull(p):
    p = p[np.lexsort((p[:, 1], p[:, 0]))]
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for q in p:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    up = []
    for q in p[::-1]:
        while len(up) >= 2 and cross(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return np.array(lo[:-1] + up[:-1])


def along_path(mesh, path, pitch, up=(0, 1, 0), start=0.0, flip_every=0, closed=True):
    """Copies of a mesh riding a polyline: local x on the tangent, local y on `up`, spacing `pitch`.
    flip_every=2 turns every second copy over (alternating pieces)."""
    P = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(seg)])
    total = s[-1]
    n = int(round((total - start) / pitch))
    t = start + np.arange(n) * (total - start) / n
    pos = np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1)
    ahead = np.stack([np.interp((t + 0.5 * pitch) % total, s, P[:, k]) for k in range(3)], 1)
    back = np.stack([np.interp((t - 0.5 * pitch) % total, s, P[:, k]) for k in range(3)], 1)
    T = _unit(ahead - back)
    v, f = mesh
    vs, fs = [], []
    up = _unit(np.asarray(up, float))
    for i in range(n):
        x = T[i]; y = _unit(up - (up @ x) * x); z = np.cross(x, y)
        R = np.stack([x, y, z], 1)
        vv = v.copy()
        if flip_every and i % flip_every == 1:
            vv = vv * np.array([1.0, 1.0, 1.0])
        vs.append(vv @ R.T + pos[i]); fs.append(f + i * len(v))
    return np.concatenate(vs), np.concatenate(fs)


def circle_pts(center, radius, n=64, axis='y', a0=0.0, a1=360.0):
    t = np.radians(np.linspace(a0, a1, n))
    c = np.asarray(center, float)
    if axis == 'y':
        return np.stack([c[0] + radius * np.cos(t), np.full(n, c[1]), c[2] + radius * np.sin(t)], 1)
    raise ValueError(axis)


CURVE_SMOOTH_WIDTH = 0.01    # u units between taps of the smoothing kernel: a property of the curve, never of the query


def curve1d(knots, smooth=True):
    """Piecewise value over u in 0..1 from (u, value) knots, smoothed. Feeds any section parameter.
    CONTRACT (not an implementation detail): the value at u depends only on u and the knots, NEVER on which other u values are asked for in the same call.
    The smoothing is a fixed 5-tap binomial kernel (1 4 6 4 1)/16 with taps CURVE_SMOOTH_WIDTH apart in u, applied to the knot interpolant, with odd
    reflection beyond the first and last knot so the end values are exactly the end knots. (The earlier version smoothed over whatever sample array it was
    handed: u = 0.5 gave 0.17348 with 101 samples and 0.18268 with 9, so the same section changed with how the caller batched its query.)
    Also scalar-safe: a scalar u returns a scalar."""
    k = np.asarray(knots, float); k = k[np.argsort(k[:, 0])]; x0, x1 = k[0, 0], k[-1, 0]
    def fn(u):
        u = np.asarray(u, float)
        if not smooth: return np.interp(u, k[:, 0], k[:, 1])
        d = CURVE_SMOOTH_WIDTH; out = 0.0
        for j, w in ((-2, 1), (-1, 4), (0, 6), (1, 4), (2, 1)): out = out + w * _refl_interp(u + j * d, k, x0, x1)
        return out / 16.0
    return fn


def _refl_interp(x, k, x0, x1):
    """Knot interpolant extended beyond the ends by odd reflection: g(x0 - t) = 2 f(x0) - f(x0 + t), likewise at x1 (clamped for t > the knot span)."""
    x = np.asarray(x, float); lo = x < x0; hi = x > x1
    xr = np.where(lo, 2 * x0 - x, np.where(hi, 2 * x1 - x, x)); xr = np.clip(xr, x0, x1)
    v = np.interp(xr, k[:, 0], k[:, 1])
    return np.where(lo, 2 * k[0, 1] - v, np.where(hi, 2 * k[-1, 1] - v, v))


def mirror_mesh(mesh, axis=1):
    """Reflect a mesh across the coordinate plane normal to `axis` and keep the faces facing outward."""
    v, f = mesh
    v = np.array(v, float); v[:, axis] *= -1
    return v, np.asarray(f)[:, ::-1].copy()


def belt(circles, ds=0.002):
    """Closed belt through wraps [(centre_xyz, radius, side), ...] in the plane normal to y, in travel order.
    side=+1 means the belt turns counter-clockwise round that circle (centre on its left), -1 clockwise.
    Same-side neighbours get outer tangents, opposite-side neighbours cross (inner tangents), so a belt can
    snake through a stack of pulleys. Returns an (n,3) closed polyline."""
    C = [(np.array([c[0], c[2]], float), float(r), float(s)) for c, r, s in circles]
    y = float(circles[0][0][1]); k = len(C)
    tang = []
    for i in range(k):
        c1, r1, s1 = C[i]; c2, r2, s2 = C[(i + 1) % k]
        d = c2 - c1; L = np.linalg.norm(d); al = np.arctan2(d[1], d[0])
        ph = al + np.arccos(np.clip((s2 * r2 - s1 * r1) / L, -1, 1))
        nvec = np.array([np.cos(ph), np.sin(ph)])
        tang.append((c1 - s1 * r1 * nvec, c2 - s2 * r2 * nvec))
    out = []
    for i in range(k):
        c, r, s = C[i]
        p_in = tang[i - 1][1]; p_out = tang[i][0]
        a0 = np.arctan2(*(p_in - c)[::-1]); a1 = np.arctan2(*(p_out - c)[::-1])
        dl = (a1 - a0) % (2 * np.pi) if s > 0 else -((a0 - a1) % (2 * np.pi))
        n = max(2, int(abs(dl) * r / ds) + 2)
        a = a0 + np.linspace(0, dl, n)
        out.append(np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1))
    P2 = np.concatenate(out + [out[0][:1]])
    P2, _, _ = _resample(P2, ds)
    return np.stack([P2[:, 0], np.full(len(P2), y), P2[:, 1]], 1)


def blob(center, radii, axis=(0, 0, 1), ds=0.002, power=2.0):
    """A superellipsoid of revolution: radii=(along axis, across). Fillet bulbs that swallow the seam of crossing members."""
    ta = np.linspace(-np.pi / 2, np.pi / 2, 48)
    prof = [(radii[1] * np.cos(a) ** (2.0 / power), radii[0] * np.sin(a)) for a in ta]
    return lathe(prof, axis=axis, center=center, ds=ds, closed_profile=False)


def swell(u, lo=0.12, amount=0.35, hi=None):
    """1 in the middle, rising towards both ends of a sweep: pass as a multiplier on a section."""
    hi = lo if hi is None else hi
    return 1 + amount * (np.exp(-(u / lo) ** 2) + np.exp(-((1 - u) / hi) ** 2))


def teeth_tri(T, r0, depth, sharp=1.0):
    """Outline r(theta) with T pointed teeth of the given depth."""
    def fn(t):
        ph = (T * t / (2 * np.pi)) % 1.0
        tri = 1 - np.abs(2 * ph - 1)
        return r0 + depth * (np.clip(tri * (1 + sharp), 0, 1) - 0.5)
    return fn


# ---------------- smooth union of swept volumes (general: any set of tubes, beams, ribs, branches)
def pick_up(ctrl, prefer=(0, 0, 1), fallback=(1, 0, 0), min_angle=35.0):
    """Choose the `up` hint for sweep()/sweep_field() so the section axes mean the same thing on every member.
    CONVENTION (all sweeps): B = the part of `up` perpendicular to the tangent; section w = radius along B, h = radius
    along N = T x B (the other way round the section). So with up=(0,0,1) on a horizontal member, w is the vertical
    radius and h the lateral one. A near-vertical member (leg, stem, horn) has no horizontal-in-`up` direction, so
    `prefer` degenerates: B swings with tiny tangent changes. pick_up returns `prefer` unless the mean tangent is within
    min_angle degrees of it, else `fallback` (default world x, so w = fore-aft, h = side-to-side on a standing member).
    Pass up='auto' to sweep_field to call this."""
    C = np.asarray(ctrl, float)
    t = _unit(C[-1] - C[0])
    p = _unit(np.asarray(prefer, float))
    ang = np.degrees(np.arccos(np.clip(abs(float(t @ p)), 0, 1)))
    return tuple(prefer) if ang > min_angle else tuple(fallback)


def section_axes(ctrl, up, smooth_path=True, ds=0.003):
    """The (B, N) unit vectors at the start of a sweep, i.e. what section w and h point along. For checking a convention
    before building a part: w follows B, h follows N."""
    C = np.asarray(ctrl, float)
    P = spline(C, ds) if (smooth_path and len(C) > 2) else _resample(C, ds)[0]
    if isinstance(up, str):
        up = pick_up(C)
    T, B, N = _frames(P, up)
    return B[0], N[0]


def section_polygon(radius_fn, m=48):
    """Closed unit outline from a polar radius function r(theta) (theta from +B towards +N): an egg, a teardrop, a flat-soled D,
    a lens. Returns (m, 2). Scale so its extremes are about 1 (the sweep's w, h then give the real size)."""
    t = np.linspace(0, 2 * np.pi, m, endpoint=False); r = np.asarray(radius_fn(t), float) * np.ones(m)
    return np.stack([r * np.cos(t), r * np.sin(t)], 1)


def _poly_sdf(x, y, poly, chunk=60000):
    """Signed distance (negative inside) of points (x, y) to a closed polygon, exact, vectorised in chunks."""
    a = poly; b = np.roll(poly, -1, axis=0); e = b - a; el2 = np.maximum((e * e).sum(1), 1e-18)
    out = np.empty(len(x))
    for s0 in range(0, len(x), chunk):
        px = x[s0:s0 + chunk, None]; py = y[s0:s0 + chunk, None]
        wx = px - a[None, :, 0]; wy = py - a[None, :, 1]
        t = np.clip((wx * e[None, :, 0] + wy * e[None, :, 1]) / el2[None], 0, 1)
        dx_ = wx - t * e[None, :, 0]; dy_ = wy - t * e[None, :, 1]
        d = np.sqrt((dx_ ** 2 + dy_ ** 2).min(1))
        cross = ((a[None, :, 1] <= py) != (b[None, :, 1] <= py)) & (px < (b[None, :, 0] - a[None, :, 0]) * (py - a[None, :, 1]) / np.where(e[None, :, 1] == 0, 1e-18, e[None, :, 1]) + a[None, :, 0])
        inside = (cross.sum(1) % 2) == 1
        out[s0:s0 + chunk] = np.where(inside, -d, d)
    return out


import os as _os
SWEEP_OUTLINE_CHUNK = 8192   # points per chunk when the exact-metric path builds one outline per point (bounds peak memory, not results)
SWEEP_OUTLINE_POINTS = int(_os.environ.get('SWEEP_OUTLINE_POINTS', 128))   # superellipse outline points: 128 holds 0.01 mm against a brute-force reference, 64 about 0.04 mm
SWEEP_RIM_BAND = float(_os.environ.get('SWEEP_RIM_BAND', 0.0002))   # metres: metric 3 measures EXACTLY within this band of the surface and blends to the cheap form outside it. MEASURED: 0.2 mm gives a surface within 0.046 mm of v2 (median 0.005) at 13% over v1's time, where 6 mm cost 7x v1 and bought 0.000 mm. Also capped per sample at half the section's thin dimension, so a thin vane does not sit entirely inside the band
SWEEP_CAP_LIMIT = int(_os.environ.get('SWEEP_CAP', 0))   # DEPRECATED SEED, NOT THE SWITCH. The cap's shape is decided per call by sweep_field(cap_follow=None|True|False) and that argument is authoritative; this value only seeds the default when the call leaves cap_follow None, kept so a scene that assigns it still builds. Retired as an override because one decision with two switches means half the consumers follow an env var: the RR sizing, the box margin and the cap branch now all read one resolved integer. Measured (boxy w/h 4 n 5, reference = brute-force distance to the scaled-outline surface): 2.233 mm max / 0.011 mm median rim-corner, 2.1 deg tangent jump, against the dome's 2.233 / 0.015 / 2.0 deg and flat's 29.898 / 14.069 / 85.3 deg; it also CLOSES the mesh where the dome left it open (712 -> 0 boundary edges for a caller carrying its metric in the outline), and on the freeform it is the CHEAP one: 35.7 s against 61.8 s for the dome.
SWEEP_TIP_SEARCH = _os.environ.get('SWEEP_TIP', 'full')   # HOW THE CAP'S TIP DISTANCE IS FOUND. 'full' = the shipped search (reach-cylinder gate + 24-step ternary, 48 outline evaluations per point). 'cone' = the same bracket searched by golden section (22 evaluations, one per step) behind a gate that is the CAP'S OWN CONE rather than the reach cylinder: the reach at height t is rmx * sc, not rmx, and ec <= 1.5 ca keeps out the far field. MEASURED: identical field (max |cone - full| 0.0000 mm over 100,352 points on the fat n=5 w/h 4 case and 22,344 on a thin n=2.6 w/h 5 one, 0 sign flips) and the cap overhead on a thin section falls from 0.013 s to 0.001 s, because on a thin section the reach cylinder is many cap depths wide and excludes almost nothing - which is why the cost scaled with CAP COUNT and the eagle paid 2.7x. DEFAULT IS 'full' AGAIN, and the reason 'cone' looked equivalent is gone: it looked equivalent because BOTH branches were discarding the correction. With the answer applied, the cone gate excludes points inside the cap height that are more than half a cap depth outside the SCALED outline, and past the tip beyond 1.5 cap depths, and those points keep the cheap first-order form - measured 28.37 mm (fat n=5 w/h 4, 75,395 points) and 17.11 mm (thin n=2.6 w/h 5) from 'full'. A gate keyed on the point's own height excludes points whose nearest surface is at ANOTHER height, which is the same defect the 39 mm tail came from. So 'cone' is kept as an A/B with a measured, stated error, not as the default. SWEEP_TIP=cone selects it.
SWEEP_METRIC_VERSION = int(_os.environ.get('SWEEP_METRIC', 3))   # DEFAULT IS THE CHEAP PATH: the field is built to be meshed and three agents were blocked by v2's cost. SWEEP_METRIC=2 gives the exact distance for MEASUREMENT call sites.   # 1 = first-order superellipse distance (|grad| != 1 when w != h); 2 = exact distance in metres
_announced = []
def _announce():
    if not _announced:
        _announced.append(1)
        if SWEEP_METRIC_VERSION >= 3:
            print('[core41 sweep metric v3 - cheap distance, EXACT within %.1f mm of the surface (rim error 0.01 mm median, and the rim is where creases and dihedrals measure)]' % (SWEEP_RIM_BAND * 1e3))
        elif SWEEP_METRIC_VERSION == 2:
            print('[core41 sweep metric v2 - exact distance in metres everywhere (0.01 mm median against a brute-force reference); the path to quote]')
        else:
            print('[core41 sweep metric v1 - FAST, rim error 2.3 mm median / 17 mm max at w/h 5 and |grad| down to 0, NOT valid for a quoted distance, a displacement or a normal; set SWEEP_METRIC=2 for the exact distance]')


def _superellipse_outlines(n, m=128):
    """(len(n), m, 2) unit superellipse outlines |x|^n + |y|^n = 1 for per-sample exponents n, parameterised by angle t."""
    t = np.linspace(0, 2 * np.pi, m, endpoint=False); c, sn = np.cos(t), np.sin(t); e = (2.0 / np.maximum(np.asarray(n, float), 0.3))[:, None]
    return np.stack([np.sign(c) * np.abs(c) ** e, np.sign(sn) * np.abs(sn) ** e], -1)


SWEEP_ELLIPSE_TOL = float(_os.environ.get('SWEEP_ELLIPSE_TOL', 0.01))   # fraction of min(w, h): how far a section may sit from an ellipse and still get the round cap


def _ellipse_deviation(w, h, n=None, outline=None, m=256):
    """How far a section sits from the ELLIPSE of its own half-extents: (metres, fraction of min(w, h), worst sample).

    The round cap of the default path is a half-ellipsoid of the section's bounding (w, h) - exponent 2 in both section
    directions - so it ends the sweep in the section's own shape only when that section IS an ellipse. For any other section the
    end is a shape the section is not, and the size of that error is exactly this deviation: no measurement of the finished mesh
    is needed to know it before the build. Measured on the capital's leaf: the section passes h = 30 mm on a 10 mm wall, and the
    end came out a lens 56 mm thick - 5.6 times the wall - because the cap is sized from the bounding box, not the outline.

    w, h, n may be per-path-sample arrays; outline is (len(w), m, 2) unit outlines or None. Returns 0.0 for a true ellipse.
    """
    w = np.atleast_1d(np.asarray(w, float)); h = np.atleast_1d(np.asarray(h, float))
    worst = (0.0, 0.0, 0, 0.0)
    if outline is not None:
        O = np.asarray(outline, float)
        for i in range(len(w)):
            # THE REFERENCE IS THE ELLIPSE OF THE OUTLINE'S OWN EXTENTS IN METRES, not of the (w, h) coefficients. A caller may carry
            # its metric INSIDE the outline (w = h = 1.0, a0 = the real radius); comparing that outline scaled by 1.0 against the
            # ellipse of half-extents 1.0 reports the section 980 mm - 98% - off an ellipse it IS. The deviation is a property of the
            # SHAPE, so it has to be scale-invariant: what the outline is, not what the coefficients say it is.
            ax = float(np.abs(O[i][:, 0]).max()) * w[i]
            ay = float(np.abs(O[i][:, 1]).max()) * h[i]
            p = O[i] * np.stack([w[i], h[i]])
            r = np.hypot(p[:, 0], p[:, 1])
            th = np.arctan2(p[:, 1], p[:, 0])
            r_e = 1.0 / np.sqrt((np.cos(th) / max(ax, 1e-12)) ** 2 + (np.sin(th) / max(ay, 1e-12)) ** 2)
            d = float(np.max(np.abs(r - r_e)))
            if d > worst[0]:
                worst = (d, d / max(min(ax, ay), 1e-12), i, min(ax, ay))
        return worst
    nn = np.atleast_1d(np.asarray(2.0 if n is None else n, float))
    t = np.linspace(0.0, 2.0 * np.pi, m, endpoint=False)
    c, sn = np.cos(t), np.sin(t)
    for i in range(len(w)):
        e = 2.0 / max(nn[min(i, len(nn) - 1)], 0.3)
        x = np.sign(c) * np.abs(c) ** e * w[i]
        y = np.sign(sn) * np.abs(sn) ** e * h[i]
        r = np.hypot(x, y)
        th = np.arctan2(y, x)
        r_e = 1.0 / np.sqrt((np.cos(th) / w[i]) ** 2 + (np.sin(th) / h[i]) ** 2)
        d = float(np.max(np.abs(r - r_e)))
        if d > worst[0]:
            worst = (d, d / min(w[i], h[i]), i, min(w[i], h[i]))
    return worst


SWEEP_OUTLINE_DS = float(_os.environ.get('SWEEP_OUTLINE_DS', 0.0))   # metres of ARC LENGTH between outline points, at most half the extraction cell. 0 = off (keep the outline as given) until the fast path lands


def _resample_closed(A, spacing):
    """Resample closed outlines (n, m, 2) by ARC LENGTH at `spacing` (same units as A), all rows to a common point count.

    THE RULE, for every outline in this module: an outline is sampled by arc length at a declared spacing, fine enough
    for its own fastest feature, never by a fixed angular count and never by "whatever the caller handed in".
    Correspondence between sections is then by ARC-LENGTH FRACTION: point i of one ring is the same fraction of the
    perimeter on the next, whatever their angular positions. A fixed angular count is a resolution in the wrong units:
    96 points put a 24 degree bump on 6.4 vertices and gave one ring's points 1.6 mm to 11.8 mm of spacing, coarser than
    the 6 mm cell it fed, which broke the field's zero set into open edges and crossings.
    """
    A = np.asarray(A, float)
    n, m, _ = A.shape
    if spacing <= 0:        # declared spacing off: keep the outline exactly as the caller gave it
        return A
    nxt = np.roll(A, -1, axis=1)
    cum = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(nxt - A, axis=-1), axis=1)], 1)
    per = cum[:, -1]
    m2 = int(max(8, np.ceil(per.max() / max(spacing, 1e-9)))) if per.max() > 0 else m
    if not (m * 0.9 <= m2 <= m * 1.1):      # resample only when the declared spacing differs from the input's own
        out = np.empty((n, m2, 2))
        for i in range(n):
            if per[i] <= 0:
                out[i] = A[i, 0]; continue
            s_ = np.arange(m2) / m2 * per[i]
            j = np.clip(np.searchsorted(cum[i], s_, side='right') - 1, 0, m - 1)
            fr = (s_ - cum[i, j]) / np.maximum(cum[i, j + 1] - cum[i, j], 1e-18)
            out[i] = A[i, j] * (1 - fr)[:, None] + A[i, np.minimum(j + 1, m - 1)] * fr[:, None]
        return out
    return A


def _poly_sdf_var(x, y, A, chunk=20000):
    """Like _poly_sdf, but every point has its own closed polygon A[i] (n, m, 2): the outline changes along the sweep."""
    out = np.empty(len(x)); b_ = np.roll(A, -1, axis=1); E = b_ - A; EL2 = np.maximum((E * E).sum(-1), 1e-18)
    for s0 in range(0, len(x), chunk):
        sl = slice(s0, s0 + chunk); a = A[sl]; b = b_[sl]; e = E[sl]; el2 = EL2[sl]; px = x[sl, None]; py = y[sl, None]
        wx = px - a[..., 0]; wy = py - a[..., 1]
        t = np.clip((wx * e[..., 0] + wy * e[..., 1]) / el2, 0, 1)
        d = np.sqrt(((wx - t * e[..., 0]) ** 2 + (wy - t * e[..., 1]) ** 2).min(1))
        cross = ((a[..., 1] <= py) != (b[..., 1] <= py)) & (px < (b[..., 0] - a[..., 0]) * (py - a[..., 1]) / np.where(e[..., 1] == 0, 1e-18, e[..., 1]) + a[..., 0])
        out[sl] = np.where((cross.sum(1) % 2) == 1, -d, d)
    return out


def _parse_shape_keys(shape):
    """None when `shape` is a plain (m,2) outline or None. Otherwise a list of keys (u, outline) or (u, outline, w, h): returns
    (us, outlines (K,m,2), ws or None, hs or None). Loud on a mismatch: no silent resampling, no mixing keys with and without w,h."""
    if shape is None: return None
    if not (isinstance(shape, (list, tuple)) and len(shape) > 0 and isinstance(shape[0], (list, tuple)) and len(shape[0]) in (2, 4)
            and hasattr(shape[0][1], '__len__')): return None
    us = []; outs = []; ws = []; hs = []
    for k in shape:
        if len(k) not in (2, 4): raise ValueError('shape key must be (u, outline) or (u, outline, w, h), got length %d' % len(k))
        us.append(float(k[0])); o = np.asarray(k[1], float)
        if o.ndim != 2 or o.shape[1] != 2: raise ValueError('shape key outline must be (m,2), got %s' % (o.shape,))
        outs.append(o); ws.append(k[2] if len(k) == 4 else None); hs.append(k[3] if len(k) == 4 else None)
    if len({o.shape for o in outs}) != 1: raise ValueError('shape keys must all have the same point count, got %s (resample them yourself: a silent resample would hide a mistake)' % sorted({o.shape[0] for o in outs}))
    if len({w is None for w in ws}) != 1: raise ValueError('shape keys must either all carry w,h or none of them')
    if np.any(np.diff(us) <= 0): raise ValueError('shape key u values must be strictly increasing, got %s' % us)
    if us[0] < 0 or us[-1] > 1: raise ValueError('shape key u must lie in [0, 1]')
    return np.array(us), np.stack(outs), (None if ws[0] is None else np.array(ws, float)), (None if hs[0] is None else np.array(hs, float))


def _interp_keys(keys, u):
    """Outlines (len(u), m, 2) and w, h (or None) at path positions u: monotone cubic (PCHIP) in the normalised unit space, clamped
    outside the key range. C1 at the keys, no overshoot, so a keel that fades does not also bulge or drift."""
    from scipy.interpolate import PchipInterpolator
    us, outs, ws, hs = keys; uc = np.clip(u, us[0], us[-1])
    if len(us) == 1: O = np.broadcast_to(outs[0], (len(u),) + outs[0].shape).copy()
    else: O = PchipInterpolator(us, outs.reshape(len(us), -1), axis=0)(uc).reshape((len(u),) + outs.shape[1:])
    f = lambda v: None if v is None else (np.full(len(u), v[0]) if len(us) == 1 else PchipInterpolator(us, v)(uc))
    return O, f(ws), f(hs)


def _ol_spacing(w, h):
    """Outline spacing in UNIT section space: the declared metres divided by the largest section, so every section is at least as fine."""
    return SWEEP_OUTLINE_DS / max(float(np.max(w)), float(np.max(h)), 1e-9)


def sweep_field(ctrl, section, ds=0.003, up=(0, 1, 0), smooth_path=True, pieces=1, overlap=0.06, cap='flat', cap_depth=1.0, roll=None, shape=None, smooth_lookup=True, cap_len=None, cap_fallback=True, cap_follow=None):
    """The solid a sweep() would wrap, as a signed-distance function f(P) -> (N,) (negative inside).
    Same arguments as sweep(). Ends are flat unless cap='round'. Carries .bmin/.bmax so fuse() can size its grid, and
    .coords(P) -> (u, phi): the path position (0..1) of the nearest section and the angle round that
    section (0 = +side axis), so a pattern can be a function of where on the sweep a point is.
    Distance is exact on the surface and a first-order estimate away from it.
    pieces>1: the path is cut into that many overlapping runs (overlap = fraction of the path shared at each
    cut) and the solid is their union. One nearest-point lookup cannot represent a sweep that passes close to
    itself (a coil whose turns overlap, a path that doubles back); each run has its own lookup, so it can.
    ANGLE CONVENTION for .coords / phi (verified with section_axes): phi = atan2(N-coordinate/h, B-coordinate/w), so phi = 0 on the +B
    side, +pi/2 on the +N side, +-pi on the -B side. B = the part of `up` perpendicular to the tangent T, N = T x B. Worked cases:
      tangent +x, up=(0,0,1): B=+z (top), N=-y   -> phi 0 = TOP, +pi/2 = -y side, pi = bottom, -pi/2 = +y side
      tangent +x, up=(0,1,0): B=+y,        N=+z   -> phi 0 = +y side, +pi/2 = TOP
      tangent +z, up=(1,0,0): B=+x,        N=+y   -> phi 0 = +x side, +pi/2 = +y side
      tangent -z, up=(1,0,0): B=+x,        N=-y   -> N FLIPS when the tangent reverses: the same marking is mirrored on a reversed member
    So never guess a side from the sign of phi: call section_axes(ctrl, up) and read B and N, or probe with one point on the side you want.
    cap_follow: None (default) decides the cap from the section's geometry; True builds the cap as the sweep's own section shrinking to the
    closing point, whatever the section is; False keeps the dome, for an A/B, and prints that the dome is the bounding box when the section is
    not an ellipse. This is the ONLY switch for the cap's shape (SWEEP_CAP_LIMIT is a deprecated seed for the default), because the RR sizing,
    the box margin and the cap branch must follow one decision.
    CAP SIZING: the round cap is sized from the OUTLINE's own half-extents in metres, so a caller that carries its metric inside the outline
    (w = h = 1.0, a0 = the real radius) gets a cap the size of its outline and the mesh closes. Before that fix the cap was sized from w and h,
    five times the section, and the box cut it in half: 712 boundary edges, 0 with cap_follow=True.
    cap_len: None, or the round cap's along-axis depth in METRES (additive: cap_depth keeps its meaning, times min(w, h), and is ignored when cap_len is
    given). A flat fan (h tiny) gets a knife-edge cap from cap_depth * min(w, h); cap_len gives it a real depth.
    cap: 'flat' (default, as before) or 'round': each end closes with a half-ellipsoid whose along-axis semi-axis is
    cap_depth * min(w, h) at that end, so an end needs no hand-shrunk radii to avoid a flat disc. THE ROUND CAP IS EXACT ONLY FOR
    AN ELLIPTICAL SECTION (n = 2), and that is checked rather than documented: a section more than SWEEP_ELLIPSE_TOL (1%) of
    min(w, h) from the ellipse of its own bounding box BUILDS WITH THE SECTION-FOLLOWING CAP, and the run prints the deviation in mm and
    as a fraction, the path position and the tolerance. The object always builds - a check on a derived quantity must not refuse
    the input it was derived from - and the derived choice is what degrades, in the open. cap_fallback=False is the only way to
    get a refusal, and it is for a caller who explicitly demands a round cap and supplies no fallback. Measured case: h = 30 mm on
    a 10 mm wall ended in a 56 mm lens, 5.6x the wall; the eagle's egg trunk (3.99 mm off) and its wing airfoil (46.5 mm, 238%)
    are the objects the first, refusing version stopped.
    DISTANCE WITH shape=: every shape path (plain outline, key list, callable) measures exact distance in metres to the outline scaled by (w, h). Before this change a
    plain outline used unit-space distance times min(w, h), wrong by up to 23 mm (|grad| 0.2) at w/h = 5: shape1_test now gives +0.0100 where it gave +0.0080.
    The superellipse default (shape=None) used the same flawed first-order distance until SWEEP_METRIC_VERSION 2 (set env SWEEP_METRIC=1 to get the old one back).
    RENDERS BEFORE METRIC V2 USED THE FLAWED DISTANCE AND RENDERS AFTER DO NOT; THEY ARE NOT COMPARABLE.
    shape (CALLABLE): shape(u) with u an array of path positions in [0, 1] returns outlines (len(u), m, 2) in unit section space; the kernel interpolates nothing
    except linearly between adjacent path samples (ds apart), w, h, dx, dy still come from the section.
    shape (KEYS): a list of keys, each (u, outline) or (u, outline, w, h), u strictly increasing in [0, 1], all outlines (m,2) with the same
    m (a mismatch raises ValueError). The outline, and w and h when the keys carry them, are interpolated along the path in unit section
    space (PCHIP: C1, no overshoot, clamped outside the first and last key), so one bone can carry a chest, a waist and a hindquarter,
    or a keel that fades out. When the keys carry w,h they replace the section's w,h; the section still supplies n (ignored), dx, dy.
    shape: None (superellipse w,h,n), or a closed 2D outline (m,2) in unit section coordinates (x along B, y along N, counter-clockwise,
    about 1 at the extremes); at every u it is scaled by (w, h) and moved by (dx, dy), so any asymmetric profile (flat sole, teardrop, egg,
    cupped blade) follows the same per-u curves. n is ignored. Distance is the exact 2D polygon distance in unit space times min(w, h): exact on
    the surface, first-order away from it. Cost about 5-10x per evaluation for a 48-point outline (see section_polygon for building one).
    roll: None, or roll(u) (radians) twisting the section about the path (B -> N sense), for blade twist and curl. No cost when None.
    up: a vector, or 'auto' (see pick_up; the B/N section-axes convention is documented there).
    KNOWN LIMIT of 'auto': pick_up judges a member by its END-TO-END tangent (first to last control point), so a member that
    bends from near-horizontal to near-vertical (a neck, a tail near the rump) can pick the wrong frame side; pass up explicitly there.
    smooth_lookup (default True): the nearest path sample is refined to a FRACTIONAL path position (Newton step along the
    tangent, then P, T, B, N, w, h, n, dx, dy interpolated there). With the old integer lookup the section, frame and
    centre jumped by one path step where the nearest sample switched, so the field had a small step across every switch and
    its finite-difference gradient was wrong there (|grad| 0.2 to 3 instead of 1, wrong normals and offsets). False restores
    the old integer lookup (bit-compatible with earlier results)."""
    from scipy.spatial import cKDTree
    C = np.asarray(ctrl, float)
    if isinstance(up, str):
        up = pick_up(C)
    P = spline(C, ds) if (smooth_path and len(C) > 2) else _resample(C, ds)[0]
    n_all = len(P)
    u = np.linspace(0, 1, n_all)
    w, h, n, dx, dy = _sect(section, u)
    SHT = None
    if callable(shape):     # shape(u) -> (len(u), m, 2): the caller owns the blending between sections (phase-aware modes, anything)
        SHT = _resample_closed(np.asarray(shape(u), float), _ol_spacing(w, h)); KEYS = 'callable'
        if SHT.ndim != 3 or SHT.shape[0] != len(u) or SHT.shape[2] != 2: raise ValueError('shape(u) must return (len(u), m, 2), got %s for %d path samples' % (SHT.shape, len(u)))
    else:
        KEYS = _parse_shape_keys(shape)
        _announce()
        if shape is None and SWEEP_METRIC_VERSION >= 2:    # the superellipse default measured exactly: densely sampled outline per path sample, same distance code as shape=
            SHT = _resample_closed(_superellipse_outlines(n, SWEEP_OUTLINE_POINTS), _ol_spacing(w, h))
            KEYS = 'superellipse' if SWEEP_METRIC_VERSION == 2 else None   # metric 3 keeps the cheap branch and uses SHT only near the surface
        if KEYS is None and shape is not None:   # a plain (m,2) outline = one key: same exact-metric distance as keys (the old unit-space * min(w,h) form had |grad| != 1 when w != h)
            o_ = _resample_closed(np.asarray(shape, float)[None], _ol_spacing(w, h))[0]; KEYS = (np.array([0.0]), o_[None], None, None)
    if isinstance(KEYS, tuple) and SHT is None:
        KEYS = (KEYS[0], _resample_closed(KEYS[1], _ol_spacing(w, h)), KEYS[2], KEYS[3])   # keys: resample each key's outline by arc length first
        SHT, kw_, kh_ = _interp_keys(KEYS, u)
        if kw_ is not None: w, h = kw_, kh_
    w = np.maximum(w, 1e-5); h = np.maximum(h, 1e-5)
    # ONE DECISION, ONE SWITCH. The cap's shape is decided HERE and everything downstream reads this one integer: the RR sizing, the
    # box margin and the cap branch all follow it, so no consumer can follow half a decision. cap_follow is the per-call switch and it
    # is authoritative: None = decide from the section's geometry, True = the section-following cap whatever the section is, False =
    # the dome (an A/B, and it says so out loud on a section that is not an ellipse). SWEEP_CAP_LIMIT is a DEPRECATED SEED, kept only
    # so a scene that assigns it still builds; it is not an override, and a per-call cap_follow wins over it.
    _cf = None if cap_follow is None else bool(cap_follow)
    cap_limit = int(bool(SWEEP_CAP_LIMIT) if _cf is None else _cf)
    if cap == 'round' and (not cap_limit or _cf is False):
        # A CHECK ON A DERIVED QUANTITY MUST NOT REFUSE THE INPUT IT WAS DERIVED FROM. The cap is derived from the section; the
        # section is the caller's object. So a section outside the tolerance does not fail the build - the CAP degrades to flat
        # and the run SAYS SO with the measured deviation. The object always builds; the derived choice is what changes, and it
        # changes in the open. A refusal here stopped the eagle's egg trunk (3.99 mm off, 5.4%) and its wing airfoil (46.5 mm,
        # 238%) - two objects that build perfectly well with a flat end - which is how this was found.
        _dv, _fr, _di, _ext = _ellipse_deviation(w, h, n, SHT)
        if _fr > SWEEP_ELLIPSE_TOL:
            # Name the way out the caller is already nearest, so the refusal is a next step and not a wall.
            _h = []
            _n_i = float(np.atleast_1d(n)[_di])
            if shape is None and abs(_n_i - 2.0) <= 0.5:
                _h.append('the section is nearly an ellipse (n = %.2f; at n = 2 it passes)' % _n_i)
            if cap_len is not None or float(cap_depth) != 1.0:
                _h.append("cap_len/cap_depth are already set, and they change the cap's DEPTH, not its shape, so neither fixes this")
            if _fr <= 5.0 * SWEEP_ELLIPSE_TOL:
                _h.append('the deviation is %.1fx the tolerance, so a section a little closer to an ellipse passes'
                          % (_fr / SWEEP_ELLIPSE_TOL))
            _near = (' Nearest: ' + '; '.join(_h) + '.') if _h else ''
            if shape is None:
                _what = 'a superellipse with n = %.2f' % float(np.atleast_1d(n)[_di])
            elif callable(shape):
                _what = 'a callable section'
            elif isinstance(shape, (list, tuple)):
                _what = 'a keyed section'
            else:
                _what = 'an outline of %d points' % np.asarray(shape).reshape(-1, 2).shape[0]
            _msg = ("the section is %s and sits %.2f mm from the ellipse of its bounding (w, h) - %.1f%% of min(w,h) = %.2f mm "
                    "- at path position %.3f, against a tolerance of %.1f%% (%.3f mm). The round cap is a half-ellipsoid of that "
                    "bounding box, so it would end the sweep in a shape the section is not (measured: h 30 mm on a 10 mm wall "
                    "ended in a 56 mm lens, 5.6x the wall).%s"
                    % (_what, 1000.0 * _dv, 100.0 * _fr, 1000.0 * _ext, float(u[_di]),
                       100.0 * SWEEP_ELLIPSE_TOL, 1000.0 * SWEEP_ELLIPSE_TOL * _ext, _near))
            if _cf is False:      # an explicit A/B on a section that is not an ellipse: the dome, named as the bounding box it is
                print('sweep_field: cap ROUND -> THE DOME AT THE CALLER\'S REQUEST (cap_follow=False). ' + _msg +
                      ' The dome is the bounding box of this section, so here it ends the sweep in a shape the section is not; '
                      'cap_follow=True (or leaving it None) gives the cap that follows the outline.')
                cap_limit = 0
            elif not cap_fallback:
                raise ValueError("cap='round' was demanded with cap_fallback=False and " + _msg +
                                 " A refusal belongs on the input, a fallback belongs on the derived choice: leave "
                                 "cap_fallback=True (the default) and the object builds with a flat cap and this message.")
            else:
              # THE RIGHT FALLBACK IS THE SECTION-FOLLOWING CAP, not flat. Measured by the surface kernel on the same section:
              #   cap                 max error   median    tangent jump   boundary
              #   the dome            2.233 mm    0.015     2.0 deg        WRONG (the bounding ellipse)
              #   flat               29.898 mm   14.069     85.3 deg       right, but NO SURFACE
              #   section-following   2.233 mm    0.011     2.1 deg        BOTH, and the only one that closes the caller's mesh
              # So the fallback is not a compromise between a smooth wrong cap and a right-edged wrong one: it is the only one of
              # the three that is right on both measures, and the shape correctness costs nothing at the rim (2.1 against 2.0).
              # A DISTANCE MEASURE CANNOT SEE A DISCONTINUITY AT THE RIM - a point can be close to the surface across a crease - so
              # flat's 85.3 degrees is a wall rather than a cap and no rim-corner distance would have caught it. That is why both
              # numbers are here. MEASURED COST, 16:44: the freeform scene is 35.7 s on the section-following cap and 61.8 s on the dome, so this
              # fallback is CHEAPER than what it replaces, not a tax on it. (An earlier note here said the opposite; it was
              # written against the first version of the cap's tip search, which gated on |G| and paid 17 evaluations per
              # point. It now gates on geometry and pays 9 plus a local ternary.)
              cap_limit = 1
              print('sweep_field: cap ROUND -> SECTION-FOLLOWING (the cap built as the sweep\'s own limit). ' + _msg +
              ' The object builds with a cap that follows the section\'s outline; this line says which cap it got.')
    T, B, N = _frames(P, up)
    if roll is not None:     # twist the section about the path: roll(u) in radians (array or scalar), same sense as B -> N
        rr_ = np.broadcast_to(np.asarray(roll(u) if callable(roll) else roll, float), (n_all,))
        cr_, sr_ = np.cos(rr_)[:, None], np.sin(rr_)[:, None]
        B, N = B * cr_ + N * sr_, -B * sr_ + N * cr_
    SH = None if (shape is None or KEYS is not None) else np.asarray(shape, float)
    # The cap's size must come from the OUTLINE's own half-extents in metres, not from the w, h that were passed in. A caller
    # that carries its metric inside the outline (w = h = 1.0, a0 = the real radius) got a cap as big as w and h, i.e. five
    # times the section it caps, and the box below then cut it in half: the mesh did not close. Symmetric with the bbox rule:
    # size every derived thing from what the outline actually is. For a superellipse outline this is min(w, h) exactly, so
    # nothing that already worked moves.
    if SHT is not None and cap_limit:
        _OLX = np.abs(SHT[..., 0]).max(1); _OLY = np.abs(SHT[..., 1]).max(1)
        RR = np.minimum(_OLX * w, _OLY * h)
        RMX = np.maximum(_OLX * w, _OLY * h)
    else:
        RR = None; RMX = None
    pieces = max(1, int(pieces))
    ov = int(round(overlap * n_all)) if pieces > 1 else 0
    edges = np.linspace(0, n_all, pieces + 1).astype(int)
    runs = []
    for k in range(pieces):
        i0 = max(0, edges[k] - ov); i1 = min(n_all, edges[k + 1] + ov)
        sl = slice(i0, i1)
        runs.append(dict(i0=i0, P=P[sl], T=T[sl], B=B[sl], N=N[sl], w=w[sl], h=h[sl], n=n[sl], dx=dx[sl], dy=dy[sl],
                         tree=cKDTree(P[sl]), last=i1 - i0 - 1))

    def _exact_sd(pb, pc, g_, wi, hi):
        """Exact distance to the per-point outline, chunked so a (n, m, 2) array for the whole query set never exists."""
        j0 = np.floor(g_).astype(int); j1 = np.minimum(j0 + 1, n_all - 1); fr = (g_ - j0)[:, None, None]
        out = np.empty(len(pb))
        for s0 in range(0, len(pb), SWEEP_OUTLINE_CHUNK):
            sl = slice(s0, s0 + SWEEP_OUTLINE_CHUNK)
            A = (SHT[j0[sl]] * (1 - fr[sl]) + SHT[j1[sl]] * fr[sl]) * np.stack([wi[sl], hi[sl]], 1)[:, None, :]
            out[sl] = _poly_sdf_var(pb[sl], pc[sl], A)
        return out

    def _frac(R, Q):
        """Nearest path sample refined to a fractional index; returns the interpolated centre, frame and section."""
        _, i0 = R['tree'].query(Q)
        last = R['last']
        if not smooth_lookup or last < 1:
            i = i0
            return (R['P'][i], R['T'][i], R['B'][i], R['N'][i], R['w'][i], R['h'][i], R['n'][i], R['dx'][i], R['dy'][i],
                    i.astype(float), np.zeros(len(Q)), i)
        stp = np.maximum(np.linalg.norm(np.diff(R['P'], axis=0), axis=1), 1e-12)
        s_ = i0.astype(float)
        for _ in range(3):
            j = np.clip(np.floor(s_).astype(int), 0, last - 1); fr = np.clip(s_ - j, 0.0, 1.0)[:, None]
            Pc = R['P'][j] * (1 - fr) + R['P'][j + 1] * fr
            Tc = R['T'][j] * (1 - fr) + R['T'][j + 1] * fr
            Tc /= np.maximum(np.linalg.norm(Tc, axis=1, keepdims=True), 1e-12)
            s_ = s_ + ((Q - Pc) * Tc).sum(1) / stp[j]
            s_ = np.clip(s_, i0 - 1.0, i0 + 1.0)       # stay in the cell the nearest sample owns
        s_raw = s_
        s_ = np.clip(s_, 0.0, float(last))
        j = np.clip(np.floor(s_).astype(int), 0, last - 1); fr = np.clip(s_ - j, 0.0, 1.0)
        f2 = fr[:, None]
        L = lambda A: A[j] * (1 - f2) + A[j + 1] * f2
        L1 = lambda A: A[j] * (1 - fr) + A[j + 1] * fr
        Pc = L(R['P']); Tc = L(R['T']); Bc = L(R['B']); Nc = L(R['N'])
        Tc /= np.maximum(np.linalg.norm(Tc, axis=1, keepdims=True), 1e-12)
        return Pc, Tc, Bc, Nc, L1(R['w']), L1(R['h']), L1(R['n']), L1(R['dx']), L1(R['dy']), s_, s_raw - s_, i0

    def one(R, Q):
        Pc, Tc, Bc, Nc, wi, hi, ni, dxi, dyi, s_, over, i = _frac(R, Q)
        r = Q - Pc
        a = (r * Tc).sum(1)
        pb = (r * Bc).sum(1) - dxi; pc = (r * Nc).sum(1) - dyi
        b = np.abs(pb); c = np.abs(pc)
        xb = b / wi; xc = c / hi
        if KEYS is not None:
            # exact metric distance: scale each point's outline by its own (w, h) and measure in metres. (Plain outlines, keys, callables and, from metric v2, the superellipse all use this.)
            ds_ = _exact_sd(pb, pc, np.clip(s_ + R['i0'], 0, n_all - 1), wi, hi)
        if shape is None:      # first-order superellipse terms: the whole distance in metric v1, and the cap's seam reference in v2
            qn = xb ** ni + xc ** ni
            q = np.maximum(qn, 1e-9) ** (1.0 / ni)
            gb = xb ** (ni - 1) / wi; gc = xc ** (ni - 1) / hi
            g = np.sqrt(gb ** 2 + gc ** 2) / np.maximum(q ** (ni - 1), 1e-9)
            ds1 = (q - 1.0) / np.maximum(g, 1e-9)
            if KEYS is None:
                if SWEEP_METRIC_VERSION >= 3 and SWEEP_RIM_BAND > 0:
                    # METRIC 3, the default: cheap everywhere, EXACT within the rim band, blended across it so the field
                    # stays continuous. The rim is where every consumer measures (creases, dihedral, fold-backs) and the
                    # only place the cheap form's error is larger than a fraction of a cell.
                    ds_ = ds1.copy()
                    bnd = np.minimum(SWEEP_RIM_BAND, 0.5 * np.minimum(wi, hi))   # per sample: a thin feature must not sit entirely inside the band
                    near = np.abs(ds1) <= 2.0 * bnd
                    if near.any():
                        k = np.nonzero(near)[0]
                        ex = _exact_sd(pb[k], pc[k], np.clip(s_[k] + R['i0'], 0, n_all - 1), wi[k], hi[k])
                        t_ = np.clip((np.abs(ds1[k]) - bnd[k]) / np.maximum(bnd[k], 1e-9), 0.0, 1.0)
                        ds_[k] = ex + t_ * (ds1[k] - ex)
                else:
                    ds_ = ds1
        elif KEYS is None:
            ds_ = _poly_sdf(pb / wi, pc / hi, SH) * np.minimum(wi, hi)
        ds_ = np.maximum(ds_, -np.minimum(wi, hi))
        e = np.where(s_ <= 0.0, -a, np.where(s_ >= R['last'], a, -1e9)) if smooth_lookup else np.where(i == 0, -a, np.where(i == R['last'], a, -1e9))
        def _sec_at(sc, sel=None):
            """2D distance to the section's outline scaled by sc, i.e. dist(p, sc * O), in metres.
            The cap is the sweep's OWN section shrinking to the closing point, so its corner and its tangent at the rim are
            the section's own instead of a separate dome's: that is why one construction replaces three corrections."""
            if sel is not None:
                sc = sc[sel]
                _wi, _hi, _ni = wi[sel], hi[sel], ni[sel]
                _pb, _pc, _b, _c, _s = pb[sel], pc[sel], b[sel], c[sel], s_[sel]
            else:
                _wi, _hi, _ni = wi, hi, ni
                _pb, _pc, _b, _c, _s = pb, pc, b, c, s_
            wi2, hi2 = _wi * sc, _hi * sc
            if KEYS is not None or SH is not None:
                return _exact_sd(_pb, _pc, np.clip(_s + R['i0'], 0, n_all - 1), wi2, hi2)
            xb2 = _b / np.maximum(wi2, 1e-12); xc2 = _c / np.maximum(hi2, 1e-12)
            q2 = np.maximum(xb2 ** _ni + xc2 ** _ni, 1e-9) ** (1.0 / _ni)
            g2 = np.sqrt((xb2 ** (_ni - 1) / np.maximum(wi2, 1e-12)) ** 2 + (xc2 ** (_ni - 1) / np.maximum(hi2, 1e-12)) ** 2) / np.maximum(q2 ** (_ni - 1), 1e-9)
            d2 = (q2 - 1.0) / np.maximum(g2, 1e-9)
            # ON THE AXIS THE GRADIENT VANISHES AND THE QUOTIENT ABOVE IS 0/1e-9, NOT A DISTANCE: at r = 0 the point is the
            # section's centre, g2 is exactly 0, and d2 came out at -1e9 - which the cap then floored to -min(w, h) inside and
            # reported as 1e9 m outside, both wrong, the second catastrophically. The limit is the distance from the centre to the
            # scaled outline, which for a superellipse is its smaller half-extent. Measured on a 10 x 40 mm section: the axis read
            # 9.842e11 mm past the apex and exactly min(w, h) at every height inside, while one micron off it the field was right.
            _deg = (np.abs(_b) < 1e-12) & (np.abs(_c) < 1e-12)
            if np.any(_deg):
                d2 = np.where(_deg, -np.minimum(wi2, hi2), d2)
            if SWEEP_METRIC_VERSION >= 3 and SWEEP_RIM_BAND > 0 and SHT is not None:   # same rim band as the body
                bnd2 = np.minimum(SWEEP_RIM_BAND, 0.5 * np.minimum(_wi, _hi))
                near2 = np.abs(d2) <= 2.0 * bnd2
                if near2.any():
                    kk = np.nonzero(near2)[0]
                    ex2 = _exact_sd(_pb[kk], _pc[kk], np.clip(_s[kk] + R['i0'], 0, n_all - 1), wi2[kk], hi2[kk])
                    t2 = np.clip((np.abs(d2[kk]) - bnd2[kk]) / np.maximum(bnd2[kk], 1e-9), 0.0, 1.0)
                    d2 = d2.copy(); d2[kk] = ex2 + t2 * (d2[kk] - ex2)
            return d2

        if cap == 'round':
            rr = np.minimum(wi, hi) if RR is None else np.where(s_ <= 0.0, RR[0], RR[-1])
            ca = np.maximum(cap_depth * rr if cap_len is None else cap_len, 1e-6); ec = np.maximum(e, 0.0)
            if cap_limit:
                tt = np.clip(ec / ca, 0.0, 1.0)
                sc = np.sqrt(np.maximum(1.0 - tt ** 2, 0.0))
                G = _sec_at(np.maximum(sc, 1e-4))
                slope = np.zeros_like(G)          # only the points that could be near the cap surface pay for the slope sample
                nz = np.nonzero(np.abs(G) <= 0.5 * ca)[0]
                if len(nz):
                    tt2 = np.minimum(tt + 0.02, 1.0)
                    G2 = _sec_at(np.maximum(np.sqrt(np.maximum(1.0 - tt2 ** 2, 0.0)), 1e-4), sel=nz)
                    slope[nz] = (G2 - G[nz]) / np.maximum((tt2[nz] - tt[nz]) * ca[nz], 1e-9)
                capd = G / np.sqrt(1.0 + slope ** 2)
                capd = np.where(tt >= 1.0, np.hypot(G, ec - ca), capd)    # beyond the tip: the nearest surface is the closing point
                # Near the tip the first-order normalisation is not good enough (measured 39 mm error at w/h 4, n 5 in the last
                # fifth of the cap, against 1.7 mm elsewhere). There the surface is steep, so take the exact distance instead:
                # the cap is the union of the scaled outlines at their own heights, so the distance is the minimum over t of
                # hypot(dist2d(p, s(t) O), e - ca t). Five heights, and only where the cheap form is unreliable.
                # EXACT near the cap: the cap is the union of the scaled outlines at their own heights, so the distance is
                # min over t of hypot(dist2d(p, s(t) O), e - ca t), a smooth one-minimum function of t. A ternary search per
                # point solves it to (2/3)**24 of the cap depth (0.03 mm on a 30 mm cap), with no approximation at the tip,
                # where the five-height sampling and the first-order form above were 25 mm wrong. Only points within half a
                # cap depth of the surface pay for it; the far field keeps the cheap form.
                # The gate is the tip region, not |G|: near the apex the nearest surface point is at a DIFFERENT height, so
                # a point can be 2 mm from the cap while its own-height distance G is 50 mm. Gating on G excluded exactly
                # those points, which is why a residual 39 mm population survived the first version of this search.
                # GEOMETRY, not a distance: the cap's surface lies inside the cylinder of the section's own reach, so a point
                # more than half a cap depth outside that cylinder cannot be near it. A gate keyed on a distance is fooled
                # exactly where the distance is wrong - that is what produced the 39 mm tail in the first place.
                rmx = np.maximum(wi, hi) if RMX is None else np.where(s_ <= 0.0, RMX[0], RMX[-1])
                _TIP = SWEEP_TIP_SEARCH
                if _TIP == 'off':
                    nz2 = np.zeros(0, int)
                elif _TIP == 'full':      # the old gate and the old ternary search, kept for the A/B
                    nz2 = np.nonzero((tt > 0.0) & (np.hypot(pb, pc) - rmx <= 0.5 * ca))[0]
                else:
                    # THE GATE IS THE CAP'S OWN CONE, not the reach cylinder: at height t the cap's outline is scaled by sc, so its
                    # reach is rmx * sc, not rmx. On a THIN section rmx is many cap depths wide, so the cylinder admitted almost every
                    # point in the box margin beyond the end - a fixed slab per cap, which is why the cost scaled with the number of
                    # caps rather than with the points (measured: 0.014 s of search per field at both L = 0.10 and L = 0.20 m). The
                    # cone admits only points that could be within half a cap depth of the surface: the reach shrinks with the
                    # section, and ec <= 1.5 ca keeps out the far field where the nearest surface point is the tip by construction.
                    _r = np.hypot(pb, pc)
                    # WITHIN the cap's own height the reach shrinks with the section (rmx * sc), so the cone is tight. PAST THE TIP it
                    # does not: at ec > ca the point's own height is beyond the last outline, so sc is 0 there and a cone keyed on it
                    # would admit only the axis - yet the nearest surface can be at a LOWER t where the outline is still wide. That
                    # exclusion was a real defect, found by a brute-force minimum over t: a point at r = 41.9 mm, ec = 12 mm on the
                    # fat n=5 w/h 4 section was given 41.9 mm by the cheap form while its nearest cap surface was 9.6 mm away, at
                    # t = 0.385 - the 39 mm tail the kernel reported, reproduced and explained. So past the tip the gate uses the
                    # full reach, bounded to ec <= 1.5 ca so the far field still does not pay for the search.
                    nz2 = np.nonzero((tt > 0.0) & (((ec <= ca) & (_r - rmx * sc <= 0.5 * ca)) |
                                                   ((ec > ca) & (ec <= 1.5 * ca) & (_r - rmx <= 0.5 * ca))))[0]
                if len(nz2):
                    e2 = ec[nz2]; ca2 = ca[nz2]
                    tlo = np.zeros(len(nz2)); thi = np.ones(len(nz2))

                    def _d_at(tv):
                        tfull = tt.copy(); tfull[nz2] = tv
                        return _sec_at(np.maximum(np.sqrt(np.maximum(1.0 - tfull ** 2, 0.0)), 1e-4), sel=nz2)
                    if _TIP == 'full':
                        for _ in range(24):
                            m1 = tlo + (thi - tlo) / 3.0; m2 = thi - (thi - tlo) / 3.0
                            d1 = np.hypot(_d_at(m1), e2 - ca2 * m1); d2 = np.hypot(_d_at(m2), e2 - ca2 * m2)
                            take = d1 <= d2
                            thi = np.where(take, m2, thi); tlo = np.where(take, tlo, m1)
                        tm = 0.5 * (tlo + thi); gm = _d_at(tm)
                    else:
                        # GOLDEN SECTION, one new evaluation per step instead of two: the function is smooth with one minimum, so
                        # the bracket shrinks by 0.618 a step for half the evaluations. 20 steps is 0.618**20 = 7e-5 of the cap depth
                        # (2 um on a 30 mm cap) for 22 outline evaluations against the ternary's 48.
                        _g = (np.sqrt(5.0) - 1.0) / 2.0      # names here must not collide with b, c (|pb|, |pc|) that _sec_at reads
                        t1 = thi - _g * (thi - tlo); t2 = tlo + _g * (thi - tlo)
                        f1 = np.hypot(_d_at(t1), e2 - ca2 * t1); f2 = np.hypot(_d_at(t2), e2 - ca2 * t2)
                        for _ in range(12):      # 14 evaluations: 0.618**12 = 0.0032 of the cap depth (0.03 mm on a 10 mm cap), a tenth of a cell
                            take = f1 <= f2
                            thi = np.where(take, t2, thi); tlo = np.where(take, tlo, t1)
                            n1 = thi - _g * (thi - tlo); n2 = tlo + _g * (thi - tlo)
                            t1, t2 = np.where(take, n1, t2), np.where(take, t1, n2)
                            f2 = np.where(take, f1, np.hypot(_d_at(t2), e2 - ca2 * t2))
                            f1 = np.where(take, np.hypot(_d_at(t1), e2 - ca2 * t1), f2)
                        tm = 0.5 * (tlo + thi); gm = _d_at(tm)
                    # THE SEARCH IS ONLY WORTH ITS COST IF ITS ANSWER IS USED. This assignment was introduced with the search and
                    # then dropped when the two branches were split, so for three commits the gate and the search both ran and the
                    # result was discarded: near the tip the field was the cheap first-order form, 39 mm wrong in the tail and
                    # micrometres wrong at the surface. A search whose result is thrown away is indistinguishable from no search
                    # except in the clock, and the pin that compared 'cone' against 'full' passed because BOTH discarded it.
                    # THE SIGN COMES FROM THE POINT'S OWN HEIGHT, NOT FROM THE HEIGHT THE MINIMUM WAS FOUND AT. Inside the cap the
                    # boundary at height e is the outline scaled by sc(e); a point above the apex is outside the solid even though it
                    # sits inside every smaller outline on the way up, so a sign taken from gm reports it INSIDE. Measured: without
                    # this, a point 0.5 mm past the apex on the axis reads -8.9 mm (inside) and the cap appears to close 9 mm late.
                    _sc_e = np.sqrt(np.maximum(1.0 - np.minimum(tt, 1.0) ** 2, 0.0))
                    _in = (_sec_at(np.maximum(_sc_e, 1e-4)) < 0.0) & (tt < 1.0)
                    capd[nz2] = np.where(_in[nz2], -1.0, 1.0) * np.hypot(gm, e2 - ca2 * tm)
                capd = np.maximum(capd, -rr)
            elif smooth_lookup and shape is None:
                # q3 = sqrt(q^2 + t^2) closes the section with the same exponent; distance = (q3 - 1) / |grad q3|. At e = 0 this
                # is exactly the section distance (value AND gradient), so the cap meets the body with no seam. The older
                # form (|(xb, xc, t)| - 1) * min(w, h) had |grad| = min/w, not 1, when w != h, so every cap had a gradient jump.
                tt = ec / ca; q3 = np.sqrt(q ** 2 + tt ** 2)
                capd = (q3 - 1.0) / np.maximum(np.sqrt(q ** 2 * g ** 2 + (tt / ca) ** 2) / np.maximum(q3, 1e-9), 1e-9)
                if KEYS is not None or (shape is None and SWEEP_METRIC_VERSION >= 3):   # v2/v3: the cap's increment on top of the EXACT section distance, equal to it at e = 0 (no seam).
                    # ds1 is the first-order section distance and blows up (to -1e9) where its gradient vanishes: on the section's axis.
                    # Floor it at the same -min(w, h) the exact distance is floored at, so the correction stays bounded there.
                    capd = capd + (ds_ - np.maximum(ds1, -np.minimum(wi, hi)))
                capd = np.maximum(capd, -np.minimum(wi, hi))
            else:
                capd = (np.sqrt(xb ** 2 + xc ** 2 + (ec / ca) ** 2) - 1.0) * rr
            d = np.where(e > 0, capd, ds_)
            f._local = (wi, hi, locals().get('SH', None), pb / wi, pc / hi)   # the section THIS point was measured on
            return d, s_ + R['i0'], np.arctan2(pc / hi, pb / wi)
        out = (ds_ > 0) & (e > 0)
        d = np.where(out, np.hypot(ds_, e), np.maximum(ds_, e))
        f._local = (wi, hi, locals().get('SH', None), pb / wi, pc / hi)   # the section THIS point was measured on
        return d, s_ + R['i0'], np.arctan2(pc / hi, pb / wi)

    def ev(Q):
        Q = np.asarray(Q, float)
        best = None
        for R in runs:
            d, i, ph = one(R, Q)
            if best is None:
                best = [d, i, ph]
            else:
                m = d < best[0]
                best = [np.where(m, d, best[0]), np.where(m, i, best[1]), np.where(m, ph, best[2])]
        return best

    f = lambda Q: ev(Q)[0]
    def coords(Q):
        _, i, ph = ev(Q)
        return i / max(n_all - 1, 1), ph
    f.coords = coords
    def evaluate(Q):
        d, i, ph = ev(Q)
        return d, i / max(n_all - 1, 1), ph
    f.eval = evaluate                       # distance, u and phi from one lookup
    f.length = float(np.sum(np.linalg.norm(np.diff(P, axis=0), axis=1)))
    if SHT is not None:    # the box must cover the OUTLINE's reach, not max(w, h): a bump of 2.1x the section half-extent left the real surface outside the box
        m = float(np.max(np.maximum(np.abs(SHT[..., 0]).max(1) * w + np.abs(dx), np.abs(SHT[..., 1]).max(1) * h + np.abs(dy))))
    else:
        m = float(np.max(np.maximum(w, h) + np.hypot(np.abs(dx), np.abs(dy))))
    if cap == 'round' and cap_limit:      # the cap sticks out along the axis by its own depth, which nothing above accounted for
        _rr = RR if RR is not None else np.minimum(w, h)
        m = max(m, float(np.max(cap_depth * np.asarray(_rr))) if cap_len is None else float(cap_len))
    f.bmin = P.min(0) - m; f.bmax = P.max(0) + m
    f.min_feature = float(np.min(RR)) if RR is not None else float(np.min(np.minimum(w, h)))
    # READ-ONLY ACCESSOR: THE SECTION THE SWEEP ACTUALLY USED, PER STATION, AND THE OUTLINES IT ACTUALLY RESAMPLED.
    # Added because a probe that rebuilds (w, h) from the caller's own law cannot settle whether a surface point is on
    # its outline: it reported a surface point at |N/h| = 1.00 with B/w = 0 when the outline's own chord extent is +0.6
    # to -1.4, which no surface point can be, and the reconstruction could not say whether the frame, the (w, h) or the
    # point was wrong. This exposes the arrays the field itself divided by. It changes no geometry and no distance: it
    # only stops the next probe from guessing. Station i is path sample i, u = i / (n_all - 1).
    f.station_u = np.asarray(u, float)
    f.station_w = np.asarray(w, float)
    f.station_h = np.asarray(h, float)
    f.station_outline = SHT                 # (n_all, m, 2) in unit section space, or None on the cheap branch
    f.station_path = P
    f.station_ds = float(ds)
    f.station_ctrl = C
    f.station_up = up
    f.station_frames = _frames(P, up)
    def local(Q):
        """The section a query was measured on, at the FRACTIONAL u the lookup refined to:
        (w, h, outline, unit x, unit y). The station arrays are the values at the path SAMPLE and the field
        interpolates between samples, so a probe dividing by the station's (w, h) is not dividing by the ones
        the point was measured with. Read-only; no geometry and no distance changes."""
        Q = np.atleast_2d(np.asarray(Q, float))
        out = []
        for q in Q:
            ev(q[None, :])
            wi, hi, SH, ux, uy = f._local
            out.append((float(np.atleast_1d(wi)[0]), float(np.atleast_1d(hi)[0]), SH,
                        float(np.atleast_1d(ux)[0]), float(np.atleast_1d(uy)[0])))
        return out
    f.local = local          # (T, B, N) per station, the same frames the field divides by
    return f


def modulate(field, fn):
    """Raise (fn>0) or cut (fn<0) the surface of a sweep_field by fn(u, phi) metres: ribs, growth lines, flutes,
    any relief that depends on where along the sweep and where round the section. Keeps .bmin/.bmax/.coords
    (bounds widen by the largest displacement sampled). Displacement shifts the level set; it is exact for
    small fn relative to the section size."""
    def g(Q):
        u, ph = field.coords(Q)
        return field(Q) - np.asarray(fn(u, ph), float)
    g.coords = field.coords
    def ev(Q):
        d, u, ph = field.eval(Q)
        return d - np.asarray(fn(u, ph), float), u, ph
    g.eval = ev
    g.length = field.length
    uu = np.linspace(0, 1, 200); pp = np.linspace(-np.pi, np.pi, 64)
    m = float(np.max(np.abs(fn(*[x.ravel() for x in np.meshgrid(uu, pp)]))))
    g.bmin = field.bmin - m; g.bmax = field.bmax + m
    return g


def film_tint(normals, view, base=(0.9, 0.88, 0.85), depth=1.0, gain=0.22, phase=(0.0, 0.33, 0.67)):
    """Angle-dependent interference colour (thin-film look): the tint cycles with 1-|n.view| through the three
    channels at the given phases. normals (N,3), view: unit vector from surface to eye, or (N,3) per point.
    Returns (N,3) albedo. Baked for one view: a renderer with no view-dependent material needs this."""
    nrm = np.asarray(normals, float); v = np.asarray(view, float)
    v = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
    c = 1.0 - np.abs((nrm * v).sum(-1))
    ph = np.asarray(phase, float)
    tint = 0.5 + 0.5 * np.cos(2 * np.pi * (depth * c[:, None] + ph[None]))
    return np.clip(np.asarray(base, float)[None] * (1 - gain) + gain * tint * 1.2 * np.asarray(base, float)[None] + gain * 0.1, 0, 1)


def _smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    t = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * t - k * t * (1 - t)


def _runion(a, b, k):
    """Rounded union (iq's opUnionRound): a fillet arc of radius k tangent to both surfaces inside the
    crease. Away from the crease (either field deeper than k from the join) the zero set is exactly the
    plain union's; the flat surfaces are not lifted."""
    if k <= 0:
        return np.minimum(a, b)
    return np.maximum(k, np.minimum(a, b)) - np.hypot(np.maximum(k - a, 0), np.maximum(k - b, 0))


def fuse(fields, k=0.01, h=0.002, coarse=4, return_owner=False, full_weights=False, carve=None, pinch=True, op='smin'):
    """Blend solids into one with a fillet of radius ~k where they meet (polynomial smooth min), then
    mesh it. fields: sweep_field()s or any f(P) with .bmin/.bmax. k: one radius, or one per field
    (the radius used when that field joins the others). carve=[(field, k), ...] subtracts those solids from the fused result with a
    k-rounded rim (eye sockets, nostrils, cheek hollows, ear cups). Carving does not change owner: a vertex on a carved surface keeps the
    part it was cut from (own1.channels reports geo_gap there). Returns (verts, faces).
    return_owner=True: returns (verts, faces, owner, blend, W) from own1 (owner index per vertex, its weight, optional
    full weights with full_weights=True, else W is None). Costs nothing when False.
    pinch=True repairs the rare surface-nets checkerboard pinch (one 4-triangle edge) via fix_pinch
    before returning; set False for the raw extractor output.
    op: 'smin' (default) the polynomial smooth min, which lifts both surfaces by up to k/4 near the join;
    'round' the rounded union (_runion), a tangent-arc fillet that leaves both surfaces where they were
    and adds material only inside the crease. See core/test_fuse_join.py for the measured difference."""
    import sys, os
    if return_owner:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import own1
        return own1.fuse_owned(fields, k, h, coarse, full=full_weights, fuse_fn=lambda *a, **kw: fuse(*a, carve=carve, pinch=pinch, **kw))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from core12 import mesh_extract
    ks = list(k) if isinstance(k, (list, tuple)) else [k] * len(fields)
    kmax = max(ks)

    join = _smin if op == 'smin' else _runion

    def d(Q):
        out = fields[0](Q)
        for f, kk in zip(fields[1:], ks[1:]):
            out = join(out, f(Q), kk)
        if carve:   # smooth subtraction: remove each carve field from the union, rim rounded by its radius (smax = -smin of negatives)
            for cf, ck in carve:
                out = -_smin(-out, cf(Q), ck)
        return out
    bmin = np.min([f.bmin for f in fields], 0) - kmax
    bmax = np.max([f.bmax for f in fields], 0) + kmax
    mf = min([getattr(f, 'min_feature', 1e9) for f in fields])
    if mf < 2.0 * h:      # say it rather than silently under-resolving it: a 1.2 mm vane at a 6 mm cell is a slab, not a vane
        print('[fuse] section thickness %.2f mm under a %.2f mm cell - UNDER-RESOLVED: this cell cannot resolve it, so the surface and any crease or fold count from it are the cell\'s, not the shape\'s' % (mf * 1e3, h * 1e3))
    r = mesh_extract(d, bmin, bmax, h=h, coarse=coarse)
    V, F = np.asarray(r[0], float), np.asarray(r[1], int)
    if len(V) == 0:
        # EMPTY PROPAGATES: downstream this reads as "no geometry here", not "the cell could not see it". Refuse instead,
        # with both numbers, and name the cell that would work. Same precondition as the warning above, so the union, the
        # sweep and the extractor all fail in the same place with the same words.
        raise ValueError('nothing extracted: the thinnest feature is %.2f mm and the cell is %.2f mm (%.2f cells across, '
                         'needs two). This is under-resolution, not an empty scene - use a cell under %.2f mm, or a thicker '
                         'feature. Mesh extent %.3f x %.3f x %.3f m.'
                         % (mf * 1e3, h * 1e3, mf / h, mf * 1e3 / 2.0, bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]))
    if pinch:
        V, F, _ = fix_pinch(V, F, field=d)
    return V, F


def _vol(V, F):
    return float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)


def fix_pinch(V, F, field=None, max_rounds=8):
    """Repair the surface-nets ambiguity pinch: a grid face whose corners alternate inside/outside
    (checkerboard) makes a naive surface-nets extractor put 4 quads on one dual edge, so that edge
    ends up with 4 triangles (2 wound each way): 1 non-manifold edge + 2 flipped. Rare and
    grid-phase dependent (a small change in h or bounds moves it), most likely where the surface is
    near-tangent to the grid, e.g. a flat cap. The repair re-pairs the 4 triangles into two sheets
    joined by the other diagonal (the dual edge disappears); the pairing is chosen by the field
    value at the candidate diagonal midpoints (asymptotic decider), or by shortest diagonals when no
    field is given. An edge that is not exactly this pattern is left alone. The result is kept only
    if the non-manifold and flipped counts did not grow and the volume moved by less than 0.1%;
    otherwise the input is returned unchanged with info['kept']=False. Returns (verts, faces, info).
    fuse runs this as a belt-and-braces pass (pinch=True); the same decider lives in
    core12.mesh_extract itself (core12._resolve_pinch does the work)."""
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from core12 import _resolve_pinch
    V, F = np.asarray(V, float), np.asarray(F, int)
    V1, F1, repaired = _resolve_pinch(V, F, field)
    kept = repaired > 0 or (len(F1) == len(F) and np.array_equal(F1, F))
    info = dict(kept=bool(kept), repaired=repaired)
    return (V1, F1, info) if kept else (V, F, info)
