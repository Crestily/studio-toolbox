"""core23: the general tools the universality exam said were missing. No object names, parameters only.

  array_along(P, axis, count, period, jitter, seed)   a documented repeat: count copies, this far apart
  array_between(P, a, b, count, jitter, seed)         the same, laid along a straight run from a to b
  frame(origin, axis, up)                             a rigid transform as a function of a point
  orient(fn, origin, axis, up, scale)                 place a field in a frame: attach and aim it
  place_along(fn, path, count, scale, spin, up)       copies of a field along a curve, each aimed along it
  noise_disp(d, P, scale, amp, seed)                  push a surface in and out by fractal noise: no mask
  scatter(fn, points, scale, jitter, seed)            copies of a field at a set of points
  points_near_surface(field, n, lo, hi, seed, band)   sample points on a surface, for scattering
  joint(origin, length, angle, plane)                a point defined as a length and an angle from another
  struts(P, pts, pairs, r, r2, blend)                members between named joints
  arc_path(center, radius, a0, a1, n, plane)         points along a circular arc
  tube_path(P, pts, r, r2, blend)                    one continuous tube through those points
"""
import numpy as np
from core import fbm, hash3, vnorm, smin


def array_along(P, axis='x', count=1, period=0.1, jitter=0.0, seed=0):
    """Fold P so that one shape becomes `count` copies, `period` apart along `axis` (0 x, 1 y, 2 z).
    jitter (metres, 0..) scatters the copies so an array does not look stamped. Returns a new point set
    the same length as P; feed it to any field. This is the array every facade and every row of leaves
    needs, with the semantics written down: copy k sits at k*period + jitter*hash(k)."""
    Q = np.array(P, float, copy=True)
    i = {'x': 0, 'y': 1, 'z': 2}[axis] if isinstance(axis, str) else int(axis)
    t = (Q[:, i] + period * 0.5) / period
    k = np.floor(t)
    k = np.clip(k, -0.5, count - 0.5)
    off = np.zeros_like(k)
    if jitter:
        h = hash3(np.stack([k, np.zeros_like(k), np.full_like(k, float(seed))], 1))
        off = (h - 0.5) * 2.0 * jitter
    Q[:, i] = Q[:, i] - (k * period + off)
    return Q


def array_between(P, a, b, count=1, jitter=0.0, seed=0):
    """`count` copies evenly spaced from a to b (a point and a point), scattered by jitter."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = b - a; L = float(np.linalg.norm(d))
    if count <= 1 or L <= 1e-9:
        return np.asarray(P, float)
    u = d / L
    axis = int(np.argmax(np.abs(u)))
    Q = array_along(P, axis, count, L / (count - 1.0), jitter, seed)
    return Q


def frame(origin, axis, up=(0.0, 0.0, 1.0)):
    """A rigid frame: local +z points along `axis`, local +x is `up` crossed in. Returns (R, o) with R the
    3x3 whose columns are the local axes in world space, and o the world origin."""
    z = vnorm(np.asarray(axis, float))
    up = np.asarray(up, float)
    if abs(float(np.dot(z, vnorm(up)))) > 0.98:
        up = np.array([1.0, 0.0, 0.0])
    x = vnorm(np.cross(vnorm(up), z))
    y = np.cross(z, x)
    R = np.stack([x, y, z], 1)
    return R, np.asarray(origin, float)


def orient(fn, origin, axis, up=(0.0, 0.0, 1.0), scale=1.0):
    """Put a field `fn` (defined around the origin, its own +z forward) at `origin`, aimed along `axis`,
    scaled by `scale`. This is the attach step: a part stops being a set of hand-written world numbers."""
    R, o = frame(origin, axis, up)
    def g(P):
        Q = (np.asarray(P, float) - o) @ R / max(scale, 1e-9)     # world -> local
        return fn(Q) * max(scale, 1e-9)
    return g


def _catmull(path, t):
    """Point and tangent on a Catmull-Rom curve through the points in `path`, at parameter t in 0..1."""
    p = np.asarray(path, float); n = len(p)
    if n == 1:
        return p[0], np.array([1.0, 0.0, 0.0])
    s = np.clip(t, 0.0, 1.0) * (n - 1)
    i = int(min(np.floor(s), n - 2)); u = s - i
    p0 = p[max(i - 1, 0)]; p1 = p[i]; p2 = p[i + 1]; p3 = p[min(i + 2, n - 1)]
    a = 2 * p1; b = p2 - p0; c = 2 * p0 - 5 * p1 + 4 * p2 - p3; d = -p0 + 3 * p1 - 3 * p2 + p3
    pos = 0.5 * (a + b * u + c * u * u + d * u ** 3)
    tan = 0.5 * (b + 2 * c * u + 3 * d * u * u)
    return pos, vnorm(tan)


def place_along(fn, path, count=1, scale=1.0, spin=0.0, up=(0.0, 0.0, 1.0), taper=1.0):
    """`count` copies of a field along a curve, each aimed along the curve's tangent there, optionally
    shrinking towards the end (taper < 1) and spun about its own axis. One tool for branches on a limb,
    mullions on a bent facade, leaves on a stem."""
    def g(P):
        d = None
        for k in range(count):
            t = 0.5 / count + k / float(count)
            pos, tan = _catmull(path, t)
            s = scale * (1.0 + (taper - 1.0) * t)
            f = orient(fn, pos, tan, up, s)
            v = f(P)
            d = v if d is None else np.minimum(d, v)
        return d
    return g


def noise_disp(d, P, scale=0.05, amp=0.004, seed=0.0):
    """Push a surface in and out by fractal noise of a given size (scale, metres) and amount (amp,
    metres). Works on any field: bark, stone, ground, cloth. No mask, no hand-written region."""
    if amp == 0.0:
        return d
    P = np.asarray(P, float)
    n = fbm(P / max(scale, 1e-6) + np.asarray(seed, float))
    return d - (n - 0.5) * 2.0 * amp


def scatter(fn, points, scale=1.0, jitter=0.0, seed=0, aim=None):
    """Copies of a field at a set of points, each optionally aimed along the matching `aim` vector.
    One tool for leaves on a crown, rivets on a plate, stones on ground."""
    pts = np.asarray(points, float)
    def g(P):
        d = None
        for i, p in enumerate(pts):
            s = scale[i] if np.ndim(scale) else scale
            if aim is not None:
                f = orient(fn, p, aim[i], (0.0, 0.0, 1.0), s)
            else:
                f = orient(fn, p, (0.0, 0.0, 1.0), (0.0, 0.0, 1.0), s)
            v = f(P)
            d = v if d is None else np.minimum(d, v)
        return d
    return g


def points_near_surface(field, n=200, lo=None, hi=None, seed=3, band=0.02):
    """Sample points that sit on a surface, by rejection against the field, so a scatter has somewhere to
    land. Returns points and an approximate outward direction for each."""
    rng = np.random.default_rng(seed)
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    out = []
    while len(out) < n:
        P = lo + (hi - lo) * rng.random((max(n * 20, 2000), 3))
        d = field(P)
        keep = P[np.abs(d) < band]
        out.extend(keep.tolist())
    pts = np.asarray(out[:n], float)
    e = 1e-3
    grad = np.stack([field(pts + np.array([e, 0, 0])) - field(pts - np.array([e, 0, 0])),
                     field(pts + np.array([0, e, 0])) - field(pts - np.array([0, e, 0])),
                     field(pts + np.array([0, 0, e])) - field(pts - np.array([0, 0, e]))], 1)
    return pts, grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-9)

def joint(origin, length, angle_deg, plane='xz'):
    """A point `length` away from `origin` at `angle_deg` inside a plane (0 deg = +x, 90 deg = +z for
    'xz'). Joints defined as a length and an angle from another joint, so a structure is relationships
    rather than typed coordinates: change one length and everything downstream moves with it."""
    o = np.asarray(origin, float)
    a = np.radians(float(angle_deg))
    c, s2 = np.cos(a) * length, np.sin(a) * length
    if plane == 'xz':
        return o + np.array([c, 0.0, s2])
    if plane == 'xy':
        return o + np.array([c, s2, 0.0])
    return o + np.array([0.0, c, s2])


def struts(P, pts, pairs, r, r2=None, blend=0.0):
    """Members between named joints: `pairs` is a list of (i, j) into `pts`, `r` one radius or one per pair.
    Returns a field, so the result unions into the rest of the object like any other shape."""
    from core import capsule, smin
    d = None
    for k, (i, j) in enumerate(pairs):
        ri = float(r[k]) if np.ndim(r) else float(r)
        rj = float(r2[k]) if (r2 is not None and np.ndim(r2)) else (float(r2) if r2 is not None else ri)
        c = capsule(P, np.asarray(pts[i], float), np.asarray(pts[j], float), max(ri, rj))
        if d is None:
            d = c
        elif blend:
            d = smin(d, c, blend)
        else:
            d = np.minimum(d, c)
    return d


def arc_path(center, radius, a0, a1, n=9, plane='xz', lift=0.0):
    """Points along a circular arc, for feeding `tube_path` or `place_along`: a curved bar, a cable, a rail.
    Angles in degrees. `lift` offsets the arc along the plane's third axis."""
    c = np.asarray(center, float)
    out = []
    for t in np.linspace(np.radians(a0), np.radians(a1), int(n)):
        if plane == 'xz':
            out.append(c + np.array([np.cos(t) * radius, lift, np.sin(t) * radius]))
        elif plane == 'yz':
            out.append(c + np.array([lift, np.cos(t) * radius, np.sin(t) * radius]))
        else:
            out.append(c + np.array([np.cos(t) * radius, np.sin(t) * radius, lift]))
    return np.array(out)


def tube_path(P, pts, r, r2=None, blend=0.0):
    """One continuous tube through a list of points, radius `r` at the start and `r2` at the end, tapering
    along the run. This is the curved member: a handlebar, a cable, a pipe."""
    from core import capsule
    pts = [np.asarray(q, float) for q in pts]
    L = [float(np.linalg.norm(pts[i + 1] - pts[i])) for i in range(len(pts) - 1)]
    tot = max(sum(L), 1e-9)
    acc = 0.0
    d = None
    for i in range(len(pts) - 1):
        t = acc / tot
        rr = float(r) if r2 is None else float(r) + (float(r2) - float(r)) * t
        c = capsule(P, pts[i], pts[i + 1], rr)
        if d is None:
            d = c
        elif blend:
            from core import smin
            d = smin(d, c, blend)
        else:
            d = np.minimum(d, c)
        acc += L[i]
    return d
