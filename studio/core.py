# General studio tools. Nothing in this file knows about cars or any other subject.
import numpy as np, time, sys
TOOLS = {}
def tool(cat):
    def deco(f): TOOLS[f.__name__] = (cat, f); return f
    return deco
def V3(*a):
    """Vector helper: scalars -> (3,) array; arrays -> broadcast (N,3) array."""
    if len(a) == 1:
        return np.array(a[0], float)
    arrs = np.broadcast_arrays(*[np.asarray(x, float) for x in a])
    if all(np.ndim(x) == 0 for x in arrs):
        return np.array([float(x) for x in arrs])
    return np.stack(arrs, -1)

# ---------- math ----------
@tool('math')
def clamp(x, a=0.0, b=1.0): return np.minimum(np.maximum(x, a), b)
@tool('math')
def mix(a, b, t): return a * (1 - t) + b * t
@tool('math')
def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t)
@tool('math')
def vlen(v): return np.sqrt((v * v).sum(-1))
@tool('math')
def vnorm(v): return v / np.maximum(vlen(v), 1e-9)[..., None]
@tool('math')
def vdot(a, b): return (a * b).sum(-1)
@tool('math')
def reflect(i, n): return i - 2 * vdot(i, n)[..., None] * n
@tool('math')
def smin(a, b, k):
    h = clamp(0.5 + 0.5 * (b - a) / k); return mix(b, a, h) - k * h * (1 - h)
@tool('math')
def smax(a, b, k): return -smin(-a, -b, k)
@tool('math')
def schlick(cos, f0): return f0 + (1 - f0) * (1 - clamp(cos)) ** 5
@tool('noise')
def hash3(p): return np.modf(np.sin(p[..., 0] * 12.9898 + p[..., 1] * 78.233 + p[..., 2] * 37.719) * 43758.5453)[0] % 1.0
@tool('noise')
def vnoise(p):
    i = np.floor(p); f = p - i; f = f * f * (3 - 2 * f)
    h = lambda o: hash3(i + np.array(o, float)); c = lambda a, b, t: a * (1 - t) + b * t
    x00 = c(h((0, 0, 0)), h((1, 0, 0)), f[..., 0]); x10 = c(h((0, 1, 0)), h((1, 1, 0)), f[..., 0])
    x01 = c(h((0, 0, 1)), h((1, 0, 1)), f[..., 0]); x11 = c(h((0, 1, 1)), h((1, 1, 1)), f[..., 0])
    return c(c(x00, x10, f[..., 1]), c(x01, x11, f[..., 1]), f[..., 2])
@tool('noise')
def fbm(p, o=3):
    s = 0; a = 0.5
    for _ in range(o): s = s + a * vnoise(p); p = p * 2.03; a *= 0.5
    return s

# ---------- curves ----------
@tool('curve')
def curve(ctrl, lo=-3.0, hi=3.0, n=3001):
    """Smooth Catmull-Rom curve through control points; returns a function x -> value."""
    pts = np.array(ctrl, float); q = np.vstack([pts[:1], pts, pts[-1:]]); out = []
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = q[i - 1], q[i], q[i + 1], q[i + 2]
        for t in np.linspace(0, 1, 40, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1]); o = np.array(out); xs = np.linspace(lo, hi, n)
    ys = np.interp(xs, o[:, 0], o[:, 1])
    return lambda x: np.interp(x, xs, ys)

# ---------- 3D primitives (each returns signed distance) ----------
def _ax(P, axis): return {'x': (P[:, 1], P[:, 2], P[:, 0]), 'y': (P[:, 0], P[:, 2], P[:, 1]), 'z': (P[:, 0], P[:, 1], P[:, 2])}[axis]
@tool('shape')
def sphere(P, c, r): return vlen(P - c) - r
@tool('shape')
def ellipsoid(P, c, radii): 
    q = (P - c) / radii; return (vlen(q) - 1) * radii.min()
@tool('shape')
def box(P, c, h, r=0.0):
    q = np.abs(P - c) - h + r
    return vlen(np.maximum(q, 0)) + np.minimum(q.max(1), 0) - r
@tool('shape')
def cylinder(P, axis, c, radius, half=None, r=0.0):
    a, b, t = _ax(P - c, axis)
    q1 = np.sqrt(a * a + b * b) - radius + r
    if half is None: return q1 - r
    q2 = np.abs(t) - half + r
    return np.sqrt(np.maximum(q1, 0) ** 2 + np.maximum(q2, 0) ** 2) + np.minimum(np.maximum(q1, q2), 0) - r
@tool('shape')
def capsule(P, a, b, r):
    pa = P - a; ba = b - a; h = clamp(vdot(pa, ba[None]) / vdot(ba, ba))
    return vlen(pa - ba[None] * h[:, None]) - r
@tool('shape')
def torus(P, axis, c, R, r):
    a, b, t = _ax(P - c, axis); return np.sqrt((np.sqrt(a * a + b * b) - R) ** 2 + t * t) - r
@tool('shape')
def halfspace(P, n, offset):
    return vdot(P, vnorm(np.array(n, float))[None]) - offset
@tool('shape')
def superellipse_prism(P, axis, u0, v0, hu, hv, n=3.0):
    """Rounded-square-to-ellipse prism along an axis. u,v are the other two axes in order. hu may be an array."""
    a, b, t = _ax(P, axis)
    u, v = a - u0, b - v0
    return (np.abs(u / hu) ** n + np.abs(v / hv) ** n - 1.0) * min(np.min(hu), hv) * 0.9

# ---------- operations ----------
@tool('op')
def union(*ds):
    o = ds[0]
    for d in ds[1:]: o = np.minimum(o, d)
    return o
@tool('op')
def smooth_union(a, b, k): return smin(a, b, k)
@tool('op')
def subtract(a, b): return np.maximum(a, -b)
@tool('op')
def smooth_subtract(a, b, k): return smax(a, -b, k)
@tool('op')
def intersect(a, b): return np.maximum(a, b)
@tool('op')
def shell(d, t): return np.abs(d) - t
@tool('op')
def mirror(P, axis, plane=0.0):
    Q = P.copy(); i = 'xyz'.index(axis); Q[:, i] = np.abs(Q[:, i] - plane) + plane; return Q
@tool('op')
def translate(P, off): return P - np.array(off, float)
@tool('op')
def rotate(P, axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a); Q = P.copy()
    i, j = {'x': (1, 2), 'y': (2, 0), 'z': (0, 1)}[axis]
    Q[:, i] = c * P[:, i] + s * P[:, j]; Q[:, j] = -s * P[:, i] + c * P[:, j]; return Q
@tool('op')
def instances(fn, P, offsets):
    """Evaluate a shape at several translated copies and take the union."""
    d = None
    for o in offsets:
        di = fn(P - np.array(o, float)); d = di if d is None else np.minimum(d, di)
    return d
@tool('op')
def nearest_offset(P, offsets):
    offs = np.array(offsets, float); dd = np.stack([vlen(P - o) for o in offs]); return offs[dd.argmin(0)]
@tool('op')
def polar_fold(P, axis, n, phase=0.0):
    """Fold space into one sector of an n-fold rotational pattern around an axis (spokes, bolts, fans)."""
    a, b, t = _ax(P, axis); th = np.arctan2(b, a) + phase; sec = 2 * np.pi / n
    th = np.mod(th + sec / 2, sec) - sec / 2; r = np.sqrt(a * a + b * b)
    na, nb = r * np.cos(th), r * np.sin(th); Q = P.copy()
    ia, ib, it = {'x': (1, 2, 0), 'y': (0, 2, 1), 'z': (0, 1, 2)}[axis]
    Q[:, ia], Q[:, ib] = na, nb; return Q
@tool('op')
def repeat_linear(P, axis, period, count=None):
    Q = P.copy(); i = 'xyz'.index(axis); Q[:, i] = np.mod(P[:, i] + period / 2, period) - period / 2; return Q
@tool('op')
def displace_gauss(d, P, c, sigma, amount):
    q = (P - np.array(c, float)) / np.array(sigma, float); return d + amount * np.exp(-(q * q).sum(1))
@tool('op')
def crease_plane(d, P, n, offset, width, depth, gate=None):
    """A groove (depth>0) or ridge (depth<0) following a plane. gate is an optional boolean mask."""
    dist = vdot(P, vnorm(np.array(n, float))[None]) - offset
    g = depth * np.exp(-(dist / width) ** 2)
    return d + (g * gate if gate is not None else g)
@tool('op')
def crease_ring(d, P, axis, c, radius, width, depth, gate=None):
    a, b, t = _ax(P - c, axis); g = depth * np.exp(-((np.sqrt(a * a + b * b) - radius) / width) ** 2)
    return d + (g * gate if gate is not None else g)
@tool('op')
def lathe(P, axis, c, shape2d):
    """Revolve a 2D shape f(rho, h) around an axis."""
    a, b, t = _ax(P - c, axis); return shape2d(np.sqrt(a * a + b * b), t)
@tool('shape')
def rect2d(rho, h, r0, r1, hh, rad=0.0):
    """2D rounded rectangle in (rho,h): rho in [r0,r1], |h|<hh."""
    q1 = np.abs(rho - (r0 + r1) / 2) - (r1 - r0) / 2 + rad; q2 = np.abs(h) - hh + rad
    return np.sqrt(np.maximum(q1, 0) ** 2 + np.maximum(q2, 0) ** 2) + np.minimum(np.maximum(q1, q2), 0) - rad
@tool('shape')
def loft(P, axis, lo, hi, top, bottom, half_width, radius, inset_above=None, inset_below=None, bulge=None, section_exp=None):
    """Sweep a rounded rectangular cross-section along an axis. top/bottom/half_width are curves of the axis position.
    inset_above=(start, span, amount, power) narrows the section as height grows. inset_below=(start, span, amount) narrows near the bottom."""
    s = {'x': P[:, 0], 'y': P[:, 1], 'z': P[:, 2]}[axis]
    if axis != 'x': raise ValueError('axis x only')
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    zt = top(x); zb = bottom(x); w = half_width(x)
    if inset_above: st, sp, am, pw = inset_above; w = w - am * clamp((z - st) / sp) ** pw
    if inset_below: st, sp, am = inset_below; w = w - am * clamp((st - z) / sp)
    half_len = (hi - lo) / 2; mid = (hi + lo) / 2
    if section_exp is not None:
        n = section_exp(x); zc = (zt + zb) / 2; hh = np.maximum((zt - zb) / 2, 0.02); ww = np.maximum(w, 0.02)
        q = (np.abs(y) / ww) ** n + (np.abs(z - zc) / hh) ** n
        dsec = (q ** (1.0 / n) - 1.0) * np.minimum(ww, hh) * 0.9
        qx = np.abs(x - mid) - (half_len - radius); a = np.maximum(qx, 0); b = np.maximum(dsec + radius, 0)
        return np.sqrt(a * a + b * b) + np.minimum(np.maximum(qx, dsec + radius), 0) - radius
    qx = np.abs(x - mid) - (half_len - radius); qy = np.abs(y) - (w - radius); qz = np.maximum((zb + radius) - z, z - (zt - radius))
    m = np.maximum(np.maximum(qx, qy), qz)
    return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2) + np.minimum(m, 0) - radius

# ---------- regions (masks over the surface, used to assign materials and decals) ----------
@tool('region')
def region_box(c, h, sym_y=False):
    c = np.array(c, float); h = np.array(h, float)
    def f(P, N):
        Q = P.copy()
        if sym_y: Q[:, 1] = np.abs(Q[:, 1])
        return (np.abs(Q - c) <= h).all(1)
    return f
@tool('region')
def region_halfspace(n, offset):
    n = vnorm(np.array(n, float)); return lambda P, N: vdot(P, n[None]) > offset
@tool('region')
def region_normal(n, min_dot=0.5, max_dot=1.01):
    n = vnorm(np.array(n, float)); return lambda P, N: (vdot(N, n[None]) > min_dot) & (vdot(N, n[None]) < max_dot)
@tool('region')
def region_abs_normal(axis, min_abs):
    i = 'xyz'.index(axis); return lambda P, N: np.abs(N[:, i]) > min_abs
@tool('region')
def region_radial(centers, axis, r0, r1, half=None):
    centers = [np.array(c, float) for c in centers]
    def f(P, N):
        m = np.zeros(len(P), bool)
        for c in centers:
            a, b, t = _ax(P - c, axis); r = np.sqrt(a * a + b * b)
            m |= (r >= r0) & (r < r1) & (True if half is None else np.abs(t) < half)
        return m
    return f
@tool('region')
def region_shape(sdf_fn, tol=0.0): return lambda P, N: sdf_fn(P) < tol
@tool('region')
def region_below_curve(axis, up, curve_fn, offset=0.0):
    ia, iu = 'xyz'.index(axis), 'xyz'.index(up); return lambda P, N: P[:, iu] < curve_fn(P[:, ia]) + offset
@tool('region')
def region_and(*fs): return lambda P, N: np.logical_and.reduce([f(P, N) for f in fs])
@tool('region')
def region_or(*fs): return lambda P, N: np.logical_or.reduce([f(P, N) for f in fs])
@tool('region')
def region_not(f): return lambda P, N: ~f(P, N)
@tool('region')
def region_abs_slab(axis, lo, hi):
    i = 'xyz'.index(axis); return lambda P, N: (np.abs(P[:, i]) >= lo) & (np.abs(P[:, i]) < hi)

# ---------- patterns (scalar 0..1 over the surface) ----------
@tool('pattern')
def pattern_stripes(axis, period, duty=0.5, phase=0.0):
    i = 'xyz'.index(axis); return lambda P, N, **k: (np.mod(P[:, i] / period + phase, 1.0) < duty).astype(float)
@tool('pattern')
def pattern_grid(period, duty=0.5, axes='yz'):
    ia, ib = 'xyz'.index(axes[0]), 'xyz'.index(axes[1])
    return lambda P, N, **k: ((np.mod(P[:, ia] / period, 1) < duty) & (np.mod(P[:, ib] / period, 1) < duty)).astype(float)
@tool('pattern')
def pattern_weave(scale):
    return lambda P, N, **k: 0.5 + 0.5 * np.sign(np.sin((P[:, 0] + P[:, 1]) * scale)) * np.sign(np.sin((P[:, 0] - P[:, 1]) * scale))
@tool('pattern')
def pattern_sectors(centers, axis, n):
    centers = [np.array(c, float) for c in centers]
    def f(P, N, **k):
        c = np.array(centers)[np.argmin(np.stack([vlen(P - c) for c in centers]), 0)]
        a, b, t = _ax(P - c, axis); return (np.sin(np.arctan2(b, a) * n / 2) > 0).astype(float)
    return f
@tool('pattern')
def pattern_band(axis, center, half, soft=0.0):
    i = 'xyz'.index(axis); return lambda P, N, **k: (np.abs(P[:, i] - center) < half).astype(float)
@tool('pattern')
def pattern_ring(centers, axis, radius, half):
    centers = [np.array(c, float) for c in centers]
    def f(P, N, **k):
        m = np.zeros(len(P), bool)
        for c in centers:
            a, b, t = _ax(P - c, axis); m |= np.abs(np.sqrt(a * a + b * b) - radius) < half
        return m.astype(float)
    return f
@tool('pattern')
def pattern_mul(*fs): return lambda P, N, **k: np.prod([f(P, N, **k) for f in fs], 0)

# ---------- materials ----------
class Material:
    def __init__(s, kind, color=(0.5, 0.5, 0.5), color2=None, pattern=None, rough=0.3, f0=0.04, flake=0.0, emit=None, emit_pattern=None, interior=None, coat=False, bump=0.0, wave=0.0, dust=0.0, trace=True):
        s.kind, s.color, s.color2, s.pattern, s.rough, s.f0 = kind, np.array(color, float), None if color2 is None else np.array(color2, float), pattern, rough, f0
        s.wave, s.dust, s.trace = wave, dust, trace
        s.flake, s.emit, s.emit_pattern, s.interior, s.coat, s.bump = flake, None if emit is None else np.array(emit, float), emit_pattern, interior, coat, bump
@tool('material')
def paint(color, flake=1.0, rough=0.16, **k): return Material('paint', color, flake=flake, rough=rough, coat=True, **k)
@tool('material')
def metal(color, rough=0.2, **k): return Material('metal', color, rough=rough, **k)
@tool('material')
def glass(tint=(0.004, 0.004, 0.005), interior=None, **k): return Material('glass', tint, interior=interior, **k)
@tool('material')
def rubber(color=(0.012, 0.012, 0.013), **k): return Material('rubber', color, rough=0.5, **k)
@tool('material')
def plastic(color=(0.014, 0.014, 0.015), rough=0.35, **k): return Material('plastic', color, rough=rough, **k)
@tool('material')
def light_emitter(color, strength, pattern=None, base=(0.01, 0.01, 0.012), **k): return Material('glass', base, emit=np.array(color) * strength, emit_pattern=pattern, **k)

@tool('material')
def ray_box(o, d, c, h):
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t0 = (c - h - o) * inv; t1 = (c + h - o) * inv
    tn = np.minimum(t0, t1); tf = np.maximum(t0, t1); tmin = tn.max(1); tmax = tf.min(1); ax = tn.argmax(1)
    hit = (tmax > np.maximum(tmin, 0.0)) & (tmin > 0)
    nrm = np.zeros_like(d); nrm[np.arange(d.shape[0]), ax] = -np.sign(np.take_along_axis(d, ax[:, None], 1))[:, 0]
    return np.where(hit, tmin, np.inf), nrm
@tool('material')
def volume_contents(P, V, boxes, ambient=(0.004, 0.004, 0.005)):
    """What you see through a transparent surface: a list of (center, half-size) boxes lit softly from above."""
    d = -V; n = P.shape[0]; best = np.full(n, np.inf); col = np.zeros((n, 3)) + np.array(ambient)
    for c, h in boxes:
        t, nr = ray_box(P, d, np.array(c, float), np.array(h, float)); m = t < best
        lit = 0.02 + 0.06 * clamp(nr[:, 2]) + 0.02 * np.abs(nr[:, 1]); col[m] = lit[m, None] * np.array([1.0, 0.95, 0.9]); best = np.where(m, t, best)
    return col

# ---------- lighting ----------
@tool('light')
def rect_light(d, az, el, haz, hel, rough, power):
    a = np.arctan2(d[:, 1], d[:, 0]); e = np.arcsin(clamp(d[:, 2], -1, 1))
    da = np.abs(((a - az + np.pi) % (2 * np.pi)) - np.pi); de = np.abs(e - el); w = 0.015 + rough * 0.5
    return (1 - smoothstep(haz - w, haz + w, da)) * (1 - smoothstep(hel - w, hel + w, de)) * power
class Lights:
    """List of softboxes (az, el, half-az, half-el, power, flag) + ambient + floor tone."""
    def __init__(s, boxes, ambient=0.03, floor=0.015): s.boxes, s.ambient, s.floor = boxes, ambient, floor
    def env(s, d, rough=0.02):
        L = s.ambient + 0.05 * clamp(d[:, 2])
        for b in s.boxes:
            az, el, haz, hel, pw, sign = b[:6]; grad = b[6] if len(b) > 6 else 0.0
            r = rect_light(d, az, el, haz, hel, rough, 1.0)
            if grad:
                e = np.arcsin(clamp(d[:, 2], -1, 1)); r = r * (1 - grad * np.minimum(np.abs(e - el) / hel, 1.0))
            L = L + pw * r if sign >= 0 else L * (1 - 0.7 * r)
        L = np.where(d[:, 2] < 0, s.floor + 0.03 * np.exp(-((d[:, 2]) / 0.25) ** 2), L)
        return np.repeat(L[:, None], 3, 1) * np.array([1.0, 1.0, 1.05])
    def irradiance(s, N):
        up = clamp(N[:, 2]); side = np.abs(N[:, 1]); return (0.05 + 0.75 * up + 0.22 * side * (1 - up))[:, None] * np.array([1, 1, 1.04])

# ---------- camera ----------
@tool('camera')
def camera_rays(W, H, pos, target, fov_deg, jitter=None):
    pos = np.array(pos, float); fw = vnorm(np.array(target, float) - pos); rt = vnorm(np.cross(fw, [0, 0, 1])); up = np.cross(rt, fw)
    ys, xs = np.mgrid[0:H, 0:W].astype(float)
    if jitter is not None: xs = xs + jitter[0]; ys = ys + jitter[1]
    u = (xs + 0.5 - W / 2) / H; v = -(ys + 0.5 - H / 2) / H; sc = np.tan(np.radians(fov_deg) / 2) * 2
    d = fw[None, None] + rt[None, None] * (u * sc)[..., None] + up[None, None] * (v * sc)[..., None]
    return pos, vnorm(d).reshape(-1, 3)

@tool('camera')
def camera_rays_lens(W, H, pos, target, fov_deg, aperture, focus_dist, jitter=None, seed=0):
    """Thin-lens camera: rays start on a disc of the given aperture and converge at focus_dist (depth of field)."""
    o, d = camera_rays(W, H, pos, target, fov_deg, jitter)
    fw = vnorm(np.array(target, float) - np.array(pos, float)); rt = vnorm(np.cross(fw, [0, 0, 1])); up = np.cross(rt, fw)
    rng = np.random.default_rng(seed); r = aperture * np.sqrt(rng.random(len(d))); a = rng.random(len(d)) * 2 * np.pi
    off = rt[None] * (r * np.cos(a))[:, None] + up[None] * (r * np.sin(a))[:, None]
    focus_pt = np.array(pos, float) + d * (focus_dist / vdot(d, fw[None]))[:, None]
    o2 = np.array(pos, float)[None] + off
    return o2, vnorm(focus_pt - o2)
@tool('noise')
def worley(p, scale=1.0):
    q = p * scale; i = np.floor(q); f = q - i; best = np.full(len(p), 9.0)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                o = np.array([dx, dy, dz], float); r = np.stack([hash3(i + o), hash3(i + o + 17.1), hash3(i + o + 41.7)], 1)
                best = np.minimum(best, vlen(o + r - f))
    return best
@tool('noise')
def ridged(p, o=3): return 1.0 - np.abs(2 * fbm(p, o) - 1.0)
@tool('pattern')
def pattern_noise(scale, threshold=0.5, soft=0.1, octaves=3):
    return lambda P, N, **k: smoothstep(threshold - soft, threshold + soft, fbm(P * scale, octaves))
@tool('pattern')
def pattern_cells(scale, thickness=0.08):
    return lambda P, N, **k: smoothstep(thickness, thickness * 2.0, worley(P, scale))
@tool('pattern')
def pattern_gradient(axis, lo, hi):
    i = 'xyz'.index(axis); return lambda P, N, **k: clamp((P[:, i] - lo) / (hi - lo))
@tool('pattern')
def pattern_brushed(scale=(900.0, 8.0, 8.0)):
    sc = np.array(scale); return lambda P, N, **k: fbm(P * sc, 2)

# ---------- scene + renderer ----------
class Obj:
    def __init__(s, name, sdf, mat, layers=None): s.name, s.sdf, s.mat, s.layers = name, sdf, mat, layers or []
class Scene:
    def __init__(s, objs, lights, key=(0.5, -0.35, 1.0), bbox=((-2.7, -1.25, -0.05), (2.7, 1.25, 1.55)), floor_pool=0.38, floor_gloss=0.28):
        s.objs, s.lights, s.key = objs, lights, vnorm(np.array(key, float))
        s.bmin, s.bmax = np.array(bbox[0], float), np.array(bbox[1], float); s.floor_pool, s.floor_gloss = floor_pool, floor_gloss
        s.mats = []; s.obj_mat = []; s.layer_mats = []
        for o in objs:
            s.mats.append(o.mat); s.obj_mat.append(len(s.mats) - 1); lm = []
            for (mask, m, dk) in o.layers:
                if m is not None: s.mats.append(m); lm.append(len(s.mats) - 1)
                else: lm.append(-1)
            s.layer_mats.append(lm)
    def parts(s, P): return np.stack([o.sdf(P) for o in s.objs])
    def sdf(s, P): return s.parts(P).min(0)
    def normal(s, P):
        e = 0.0012; k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float); n = 0
        for kk in k: n = n + kk * s.sdf(P + kk * e)[:, None]
        return vnorm(n)
    def bbox_hit(s, o, d):
        inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d); t0 = (s.bmin - o) * inv; t1 = (s.bmax - o) * inv
        tn = np.minimum(t0, t1).max(1); tf = np.maximum(t0, t1).min(1); return np.maximum(tn, 0), tf, tf > np.maximum(tn, 0)
    def march(s, o, d, steps=120, eps=0.0006):
        n = d.shape[0]; o = np.broadcast_to(o, d.shape); tn, tf, hit = s.bbox_hit(o, d)
        t = np.where(hit, tn, np.inf); res = np.full(n, np.inf); act = np.nonzero(hit)[0]
        for _ in range(steps):
            if act.size == 0: break
            P = o[act] + d[act] * t[act][:, None]; dist = s.sdf(P)
            done = dist < eps * np.maximum(t[act], 1.0); res[act[done]] = t[act[done]]; t[act] = t[act] + dist * 0.62
            act = act[(~done) & (t[act] < tf[act])]
        return res
    def soft_shadow(s, P, L, k=10.0, steps=26):
        t = np.full(P.shape[0], 0.02); sh = np.ones(P.shape[0])
        for _ in range(steps):
            d = s.sdf(P + L * t[:, None]); sh = np.minimum(sh, k * d / t); t = t + np.clip(d, 0.02, 0.4)
        return clamp(sh)
    def ao(s, P, N):
        o = 0; w = 1.0
        for i in range(1, 6): h = 0.04 * i; d = s.sdf(P + N * h); o += (h - d) * w; w *= 0.62
        return clamp(1 - 2.2 * o)
    def material_ids(s, P, N):
        part = np.argmin(s.parts(P), 0); mid = np.array(s.obj_mat)[part]; dark = np.ones(len(P))
        for oi, o in enumerate(s.objs):
            sel = part == oi
            if not sel.any(): continue
            idx = np.nonzero(sel)[0]; Ps, Ns = P[idx], N[idx]
            for li, (mask, m, dk) in enumerate(o.layers):
                mm = mask(Ps, Ns)
                if m is not None: mid[idx[mm]] = s.layer_mats[oi][li]
                if dk is not None: dark[idx[mm]] *= dk
        return mid, dark
    def shade(s, P, N, V, depth=0):
        n = len(P); mid, dark = s.material_ids(P, N); R = reflect(-V, N); ndv = clamp(vdot(N, V)); col = np.zeros((n, 3))
        L = s.lights; irr = L.irradiance(N)
        ao = s.ao(P, N) if depth == 0 else np.ones(n)
        sh = s.soft_shadow(P + N * 0.01, s.key, 8, 18) if depth == 0 else np.ones(n)
        for k, m in enumerate(s.mats):
            sel = np.nonzero(mid == k)[0]
            if sel.size == 0: continue
            p, nn, vv, rr, nd, ir, a_, sh_ = P[sel], N[sel], V[sel], R[sel], ndv[sel], irr[sel], ao[sel], sh[sel]
            pat = m.pattern(p, nn) if m.pattern else None
            base = m.color[None] * np.ones((len(sel), 1))
            if m.color2 is not None and pat is not None: base = mix(base, m.color2[None], pat[:, None])
            if m.kind == 'paint':
                Nf = nn
                if m.flake:
                    q = np.floor(p * 520); jit = np.stack([hash3(q), hash3(q + 7.3), hash3(q + 3.1)], 1) - 0.5
                    pk = np.stack([fbm(p * 55), fbm(p * 55 + 9.1), fbm(p * 55 + 4.7)], 1) - 0.5
                    Nf = vnorm(nn + 0.035 * m.flake * jit + 0.05 * pk)
                    spark = 0.55 + 0.9 * hash3(q) ** 6 + 0.25 * fbm(p * 9)
                else: spark = np.ones(len(sel))
                if m.wave:
                    wv = np.stack([fbm(p * 3.1), fbm(p * 3.1 + 5.2), fbm(p * 3.1 + 9.7)], 1) - 0.5
                    Nf = vnorm(Nf + m.wave * wv)
                Rf = reflect(-vv, Nf)
                b = base * (ir * 0.22 * (0.30 + 0.70 * sh_[:, None]) + 1.15 * L.env(Rf, m.rough) * spark[:, None] * 0.55)
                c = b + schlick(nd, 0.05)[:, None] * L.env(rr, 0.008) * 1.25
                c = c * (0.35 + 0.65 * a_)[:, None]
            elif m.kind == 'metal':
                c = base * L.env(rr, m.rough) * schlick(nd, m.f0)[:, None] / np.maximum(m.f0, 0.04) * (1 if m.f0 > 0.5 else 1) * (0.45 + 0.55 * a_)[:, None] + 0.006
            elif m.kind == 'glass':
                inner = volume_contents(p, vv, m.interior) if m.interior else base
                c = 0.75 * inner + 0.004 + schlick(nd, 0.08)[:, None] * L.env(rr, 0.008) * 1.2
            else:  # rubber, plastic
                c = base * ir * 1.0 + 0.05 * L.env(rr, m.rough) * schlick(nd, 0.04)[:, None] * 3
            if m.dust:
                dm = m.dust * (0.25 + 0.75 * clamp(nn[:, 2])) * (0.4 + 0.6 * (1 - a_)) * (0.5 + fbm(p * 14))
                c = mix(c, np.array([0.09, 0.085, 0.08])[None] * ir, clamp(dm)[:, None])
            if depth == 0 and m.trace and m.kind in ('paint', 'metal', 'glass'):
                c = c + s.trace_term(m, p, nn, vv, rr, nd)
            if m.emit is not None:
                e = m.emit_pattern(p, nn) if m.emit_pattern else np.ones(len(sel))
                c = c + m.emit[None] * e[:, None]
            col[sel] = c
        return col * dark[:, None]
    def trace_term(s, m, p, nn, vv, rr, nd):
        """Replace the studio-env reflection with what the reflection ray really hits (other parts, floor)."""
        t = s.march(p + nn * 0.004, rr, steps=60); hit = np.isfinite(t); out = np.zeros((len(p), 3))
        F = schlick(nd, 0.05)[:, None] * 1.25 if m.kind == 'paint' else (schlick(nd, 0.08)[:, None] * 1.2 if m.kind == 'glass' else schlick(nd, m.f0)[:, None] * m.color[None])
        env = s.lights.env(rr, 0.01)
        if hit.any():
            hi = np.nonzero(hit)[0]; Ph = p[hi] + rr[hi] * t[hi][:, None]; col = s.shade(Ph, s.normal(Ph), -rr[hi], depth=1)
            out[hi] = (col - env[hi]) * F[hi]
        fl = (~hit) & (rr[:, 2] < -0.02)
        if fl.any():
            fi = np.nonzero(fl)[0]; tf = -p[fi, 2] / rr[fi, 2]; Pf = p[fi] + rr[fi] * tf[:, None]
            r2 = (Pf[:, 0] - 0.1) ** 2 / 28 + (Pf[:, 1] ** 2) / 20; fr = (0.018 + np.exp(-r2) * s.floor_pool * 0.35)[:, None] * np.array([1, 1.02, 1.1])
            fr = fr * np.exp(-np.sqrt(Pf[:, 0] ** 2 + Pf[:, 1] ** 2) / 10.0)[:, None] * 0.35
            out[fi] = (fr - env[fi]) * F[fi]
        return out
    def render_chunk(s, o, d):
        n = d.shape[0]; out = np.zeros((n, 3)); out[:] = np.array([0.012, 0.013, 0.017]) + 0.01 * clamp(d[:, 2])[:, None]
        oz = o[:, 2] if o.ndim == 2 else o[2]
        tf = np.where(d[:, 2] < -1e-4, -oz / np.minimum(d[:, 2], -1e-9), np.inf); tobj = s.march(o, d)
        fm = np.isfinite(tf) & (tf < np.where(np.isfinite(tobj), tobj, np.inf)); idx = np.nonzero(fm)[0]
        if idx.size:
            P = (o[idx] if o.ndim == 2 else o[None]) + d[idx] * tf[idx][:, None]; r2 = (P[:, 0] - 0.1) ** 2 / 28 + (P[:, 1] ** 2) / 20
            fc = (0.018 + np.exp(-r2) * s.floor_pool * 0.35)[:, None] * np.array([1, 1.02, 1.1]); dist = np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2)
            Rd = d[idx].copy(); Rd[:, 2] *= -1; F = schlick(clamp(-d[idx][:, 2]), 0.05)[:, None]
            refl = s.lights.env(Rd, 0.12) * s.floor_gloss; tr = s.march(P + np.array([0, 0, 0.002]), Rd, steps=70); rh = np.isfinite(tr)
            if rh.any():
                ri = np.nonzero(rh)[0]; Pr = P[ri] + Rd[ri] * tr[ri][:, None]; refl[ri] = s.shade(Pr, s.normal(Pr), -Rd[ri], depth=1)
            dmin = s.sdf(P); occl = clamp(dmin / 0.9) ** 0.7; shw = s.soft_shadow(P + np.array([0, 0, 0.003]), s.key, 6, 22)
            fc = fc * (0.30 + 0.70 * shw[:, None]) * (0.25 + 0.75 * occl[:, None]); fade = np.exp(-dist / 10.0)[:, None]
            spec = refl * F * (0.25 + 0.75 * np.exp(-dist / 9.0))[:, None]; col = (fc + spec) * (0.4 + 0.6 * occl[:, None])
            out[idx] = col * fade + out[idx] * (1 - fade)
        ci = np.nonzero(np.isfinite(tobj) & ~fm)[0]
        if ci.size:
            P = (o[ci] if o.ndim == 2 else o[None]) + d[ci] * tobj[ci][:, None]; out[ci] = s.shade(P, s.normal(P), -d[ci])
        return out
    def render(s, W, H, cam, jit=None, chunk=30000, seed=0):
        if cam.get('aperture'): o, D = camera_rays_lens(W, H, cam['pos'], cam['target'], cam['fov'], cam['aperture'], cam['focus'], jit, seed)
        else: o, D = camera_rays(W, H, cam['pos'], cam['target'], cam['fov'], jit)
        out = np.zeros((D.shape[0], 3)); t0 = time.time()
        for i in range(0, D.shape[0], chunk):
            out[i:i + chunk] = s.render_chunk(o[i:i + chunk] if o.ndim == 2 else o, D[i:i + chunk]); print('rendered', min(i + chunk, D.shape[0]), '/', D.shape[0], round(time.time() - t0), 's', flush=True)
        return out.reshape(H, W, 3)

# ---------- post ----------
@tool('post')
def box_blur(img, r):
    if r < 1: return img
    k = 2 * r + 1; out = img
    for ax in (0, 1):
        pad = [(r + 1, r) if a == ax else (0, 0) for a in range(3)]; c = np.cumsum(np.pad(out, pad, mode='edge'), axis=ax)
        a = [slice(None)] * 3; b = [slice(None)] * 3; a[ax] = slice(k, None); b[ax] = slice(0, -k); out = (c[tuple(a)] - c[tuple(b)]) / k
    return out
@tool('post')
def gauss(img, r):
    for _ in range(3): img = box_blur(img, max(1, int(r / 1.7)))
    return img
@tool('post')
def bloom(img, thresh=1.0, amt=0.25):
    br = np.maximum(img - thresh, 0); return img + amt * (gauss(br, 6) * 0.5 + gauss(br, 18) * 0.35 + gauss(br, 48) * 0.5)
@tool('post')
def streak(img, thresh=2.5, amt=0.05, r=70):
    br = np.maximum(img - thresh, 0); k = 2 * r + 1; c = np.cumsum(np.pad(br, [(0, 0), (r + 1, r), (0, 0)], mode='edge'), axis=1)
    return img + amt * (c[:, k:] - c[:, :-k]) / k
@tool('post')
def aces(x):
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14; return clamp((x * (a * x + b)) / (x * (c * x + d) + e))
@tool('post')
def color_grade(img, teal=0.03): return img + np.array([-teal, 0.0, teal]) * (1 - img) * 0.5
@tool('post')
def vignette(img, s=0.35):
    H, W = img.shape[:2]; yy, xx = np.mgrid[0:H, 0:W]; r = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
    return img * (1 - s * r / 2)[..., None]
@tool('post')
def grain(img, a=0.008, seed=3): return img + np.random.default_rng(seed).normal(0, a, img.shape)
@tool('post')
def halation(img, thresh=1.2, amt=0.08):
    br = np.maximum(img - thresh, 0) * np.array([1.0, 0.35, 0.2]); return img + amt * gauss(br, 22)
@tool('post')
def ca_radial(img, amt=1.5):
    H, W = img.shape[:2]; out = img.copy(); yy, xx = np.mgrid[0:H, 0:W]
    for ch, sgn in ((0, 1), (2, -1)):
        sx = np.clip(xx + sgn * amt * (xx - W / 2) / (W / 2), 0, W - 1).astype(int); sy = np.clip(yy + sgn * amt * (yy - H / 2) / (H / 2), 0, H - 1).astype(int)
        out[..., ch] = img[sy, sx, ch]
    return out
@tool('post')
def unsharp(img, r=2, amt=0.35): return img + amt * (img - gauss(img, r))
@tool('post')
def s_curve(x, k=0.25): return clamp(x + k * (x - 0.5) * (1 - np.abs(2 * x - 1)))
@tool('post')
def despeckle(img, k=2.2, r=1):
    """Replace fireflies: pixels much brighter than the local median."""
    H, W = img.shape[:2]; pad = np.pad(img, [(r, r), (r, r), (0, 0)], mode='edge')
    stack = np.stack([pad[dy:dy + H, dx:dx + W] for dy in range(2 * r + 1) for dx in range(2 * r + 1)], 0)
    med = np.median(stack, 0); bad = img.mean(-1) > k * med.mean(-1) + 0.05
    return np.where(bad[..., None], med, img)
@tool('post')
def bilateral(img, r=2, sc=0.12):
    H, W = img.shape[:2]; pad = np.pad(img, [(r, r), (r, r), (0, 0)], mode='edge'); acc = 0; wt = 0
    for dy in range(2 * r + 1):
        for dx in range(2 * r + 1):
            sh = pad[dy:dy + H, dx:dx + W]; w = np.exp(-((sh - img) ** 2).sum(-1) / (2 * sc * sc) - ((dy - r) ** 2 + (dx - r) ** 2) / (2 * (r / 1.5) ** 2))
            acc = acc + sh * w[..., None]; wt = wt + w
    return acc / wt[..., None]
@tool('shape')
def bolt_ring(P, axis, c, radius, n, bolt_r, bolt_h):
    Q = polar_fold(P - c, axis, n); Q2 = Q.copy(); i = {'x': 1, 'y': 0, 'z': 0}[axis]
    Q2[:, i] -= radius; return cylinder(Q2, axis, np.zeros(3), bolt_r, bolt_h, 0.003)
@tool('op')
def round_edges(d, r): return d - r
@tool('op')
def onion(d, t): return np.abs(d) - t
@tool('op')
def blend_by_mask(a, b, mask): return np.where(mask, b, a)
@tool('post')
def develop(hdr, path, exposure=1.0):
    from PIL import Image
    hdr = bilateral(despeckle(hdr, 2.0, 1), 2, 0.25); x = halation(streak(bloom(hdr * exposure))); x = aces(x) ** (1 / 2.2); x = s_curve(ca_radial(x, 0.35), 0.1); x = grain(vignette(color_grade(unsharp(x, 2, 0.15))))
    Image.fromarray((clamp(x) * 255).astype('uint8')).save(path)
def tool_report():
    cats = {}
    for k, (c, f) in TOOLS.items(): cats[c] = cats.get(c, 0) + 1
    return len(TOOLS), cats
