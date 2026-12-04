# Studio v2: a registry of tools. Every function below is one tool the agent can call.
# No photos, no image model. Geometry is signed-distance shapes, light is computed.
import numpy as np, time, sys, os
TOOLS = {}
def tool(cat):
    def deco(f):
        TOOLS[f.__name__] = (cat, f); return f
    return deco

# ---------------- math / primitive tools ----------------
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
@tool('noise')
def hash3(p):
    return np.modf(np.sin(p[..., 0] * 12.9898 + p[..., 1] * 78.233 + p[..., 2] * 37.719) * 43758.5453)[0] % 1.0
@tool('noise')
def vnoise(p):
    i = np.floor(p); f = p - i; f = f * f * (3 - 2 * f)
    def h(o): return hash3(i + np.array(o, float))
    c = lambda a, b, t: a * (1 - t) + b * t
    x00 = c(h((0, 0, 0)), h((1, 0, 0)), f[..., 0]); x10 = c(h((0, 1, 0)), h((1, 1, 0)), f[..., 0])
    x01 = c(h((0, 0, 1)), h((1, 0, 1)), f[..., 0]); x11 = c(h((0, 1, 1)), h((1, 1, 1)), f[..., 0])
    return c(c(x00, x10, f[..., 1]), c(x01, x11, f[..., 1]), f[..., 2])
@tool('noise')
def fbm(p, o=3):
    s = 0; a = 0.5
    for _ in range(o): s = s + a * vnoise(p); p = p * 2.03; a *= 0.5
    return s

# ---------------- profile (curve) tools ----------------
@tool('shape')
def spline_lut(ctrl, xs):
    pts = np.array(ctrl, float); q = np.vstack([pts[:1], pts, pts[-1:]]); out = []
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = q[i - 1], q[i], q[i + 1], q[i + 2]
        for t in np.linspace(0, 1, 40, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1]); o = np.array(out)
    return np.interp(xs, o[:, 0], o[:, 1])

XS = np.linspace(-2.5, 2.5, 2501)
ROOF = [(-2.40, .78), (-2.33, .90), (-2.2, .985), (-1.9, 1.035), (-1.5, 1.06), (-1.25, 1.09), (-0.9, 1.22), (-0.55, 1.335), (-0.25, 1.385), (0.15, 1.39), (0.45, 1.34), (0.75, 1.20), (1.0, 1.08), (1.3, 1.045), (1.8, 1.0), (2.15, .91), (2.35, .76), (2.40, .62)]
FLOOR = [(-2.4, .30), (-2.2, .20), (-1.5, .17), (0, .16), (1.8, .16), (2.2, .13), (2.4, .11)]
WIDTH = [(-2.4, .70), (-2.2, .84), (-1.8, .92), (-1.43, .95), (-1.0, .915), (0, .89), (1.0, .90), (1.43, .935), (1.9, .90), (2.2, .85), (2.4, .75)]
LUT_T = spline_lut(ROOF, XS); LUT_B = spline_lut(FLOOR, XS); LUT_W = spline_lut(WIDTH, XS)
AXLES = (-1.43, 1.43)
WR = 0.34   # wheel radius
@tool('shape')
def lut(a, x): return np.interp(x, XS, a)

# ---------------- solid modelling tools ----------------
@tool('shape')
def round_box3(qx, qy, qz, r):
    m = np.maximum(np.maximum(qx, qy), qz)
    return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2) + np.minimum(m, 0) - r
@tool('shape')
def loft_body(x, y, z):
    """Car body: cross-section rounded box whose height, width and floor follow curves along x."""
    r = 0.095
    zt = lut(LUT_T, x); zb = lut(LUT_B, x); wd = lut(LUT_W, x)
    zt = zt + 0.022 * np.exp(-(y / 0.33) ** 2) * smoothstep(0.9, 1.3, x) * (1 - smoothstep(1.9, 2.25, x))  # power dome
    tum = clamp((z - 0.97) / 0.42)
    w = wd - 0.235 * tum ** 1.15 - 0.055 * clamp((0.42 - z) / 0.25)
    qx = np.abs(x) - (2.40 - r); qy = np.abs(y) - (w - r); qz = np.maximum((zb + r) - z, z - (zt - r))
    return round_box3(qx, qy, qz, r)
@tool('shape')
def character_lines(d, x, y, z):
    ay = np.abs(y)
    side = smoothstep(0.55, 0.8, ay)
    d = d + 0.012 * np.exp(-((z - 0.76 - 0.05 * np.tanh(x * 1.2)) / 0.018) ** 2) * side * smoothstep(-2.1, -1.6, x) * (1 - smoothstep(1.6, 2.0, x))  # shoulder crease
    d = d - 0.010 * np.exp(-((z - 0.50) / 0.03) ** 2) * side  # lower sill bulge
    d = d + 0.006 * np.exp(-(((x + 0.62)) / 0.004) ** 2) * side * (z > 0.35)  # door seams
    d = d + 0.006 * np.exp(-(((x - 0.50)) / 0.004) ** 2) * side * (z > 0.35)
    return d
@tool('shape')
def wheel_arches(d, x, y, z):
    for xa in AXLES:
        dc = np.sqrt((x - xa) ** 2 + (z - WR) ** 2) - 0.405
        cut = np.maximum(dc, 0.58 - np.abs(y))
        d = smax(d, -cut, 0.03)
    return d
@tool('shape')
def tire_sdf(x, y, z, xa):
    rho = np.sqrt((x - xa) ** 2 + (z - WR) ** 2); yy = np.abs(y) - 0.775
    q1 = rho - (0.335 - 0.065); q2 = np.abs(yy) - (0.135 - 0.065)
    d = np.sqrt(np.maximum(q1, 0) ** 2 + np.maximum(q2, 0) ** 2) + np.minimum(np.maximum(q1, q2), 0) - 0.065
    return np.maximum(d, -(rho - 0.24))
@tool('shape')
def rim_sdf(x, y, z, xa):
    dx, dz = x - xa, z - WR
    rho = np.sqrt(dx * dx + dz * dz); th = np.arctan2(dz, dx)
    s = np.abs(np.sin(5 * th + 0.35))
    spokes = s * rho - 0.028
    lip = 0.20 - rho
    sd2 = np.maximum(rho - 0.245, np.minimum(lip, spokes))
    sd2 = np.minimum(sd2, rho - 0.065)
    return np.maximum(sd2, np.abs(np.abs(y) - 0.812) - 0.058)
@tool('shape')
def brake_sdf(x, y, z, xa):
    dx, dz = x - xa, z - WR
    rho = np.sqrt(dx * dx + dz * dz); th = np.arctan2(dz, dx)
    disc = np.maximum(rho - 0.185, np.abs(np.abs(y) - 0.70) - 0.011)
    thd = np.abs(th - 0.9) * rho - 0.06
    cal = np.maximum(np.maximum(np.maximum(rho - 0.205, 0.12 - rho), thd), np.abs(np.abs(y) - 0.725) - 0.045)
    return disc, cal
@tool('shape')
def mirrors_sdf(x, y, z):
    ay = np.abs(y); qx = np.abs(x - 0.70) - 0.075; qy = np.abs(ay - 0.97) - 0.085; qz = np.abs(z - 1.045) - 0.045
    return round_box3(qx, qy, qz, 0.035)
@tool('shape')
def exhaust_sdf(x, y, z):
    ds = []
    for yc in (-0.74, -0.57, 0.57, 0.74):
        rr = np.sqrt((y - yc) ** 2 + (z - 0.31) ** 2)
        ring = np.maximum(np.maximum(rr - 0.052, 0.036 - rr), np.abs(x + 2.395) - 0.05)
        ds.append(ring)
    return np.minimum(np.minimum(ds[0], ds[1]), np.minimum(ds[2], ds[3]))

@tool('scene')
def car_parts(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    b = loft_body(x, y, z); b = character_lines(b, x, y, z); b = wheel_arches(b, x, y, z)
    tire = np.minimum(tire_sdf(x, y, z, AXLES[0]), tire_sdf(x, y, z, AXLES[1]))
    rim = np.minimum(rim_sdf(x, y, z, AXLES[0]), rim_sdf(x, y, z, AXLES[1]))
    d0, c0 = brake_sdf(x, y, z, AXLES[0]); d1, c1 = brake_sdf(x, y, z, AXLES[1])
    disc = np.minimum(d0, d1); cal = np.minimum(c0, c1)
    mir = mirrors_sdf(x, y, z); exh = exhaust_sdf(x, y, z)
    return np.stack([b, tire, rim, disc, cal, mir, exh])
@tool('scene')
def car_sdf(P):
    return car_parts(P).min(0)

# ---------------- camera tools ----------------
@tool('camera')
def camera_rays(W, H, pos, target, fov_deg, jitter=None):
    pos = np.array(pos, float); fw = vnorm(np.array(target, float) - pos)
    rt = vnorm(np.cross(fw, [0, 0, 1])); up = np.cross(rt, fw)
    ys, xs = np.mgrid[0:H, 0:W].astype(float)
    if jitter is not None: xs = xs + jitter[0]; ys = ys + jitter[1]
    u = (xs + 0.5 - W / 2) / H; v = -(ys + 0.5 - H / 2) / H
    sc = np.tan(np.radians(fov_deg) / 2) * 2
    d = fw[None, None] + rt[None, None] * (u * sc)[..., None] + up[None, None] * (v * sc)[..., None]
    return pos, vnorm(d).reshape(-1, 3)

# ---------------- lighting tools (procedural studio HDR) ----------------
@tool('light')
def rect_light(d, az, el, haz, hel, rough, power):
    a = np.arctan2(d[:, 1], d[:, 0]); e = np.arcsin(clamp(d[:, 2], -1, 1))
    da = np.abs(((a - az + np.pi) % (2 * np.pi)) - np.pi); de = np.abs(e - el)
    w = 0.015 + rough * 0.5
    return (1 - smoothstep(haz - w, haz + w, da)) * (1 - smoothstep(hel - w, hel + w, de)) * power
@tool('light')
def studio_env(d, rough=0.02):
    """Studio dome: big overhead softbox, two tall strips, back rim strip, low fill, dark floor/cove."""
    base = 0.03 + 0.05 * clamp(d[:, 2])
    L = base
    L = L + rect_light(d, 0.2, 1.25, 0.9, 0.38, rough, 5.0) * (d[:, 2] > 0.3)
    L = L + rect_light(d, np.radians(-105), 0.35, 0.10, 0.55, rough, 3.2)
    L = L + rect_light(d, np.radians(75), 0.35, 0.10, 0.55, rough, 2.4)
    L = L + rect_light(d, np.radians(165), 0.55, 0.09, 0.6, rough, 3.8)
    L = L + rect_light(d, np.radians(-165), 0.5, 0.09, 0.6, rough, 2.0)
    L = L + rect_light(d, np.radians(-20), 0.12, 0.6, 0.10, rough, 0.9)
    fl = d[:, 2] < 0
    L = np.where(fl, 0.015 + 0.03 * np.exp(-((d[:, 2]) / 0.25) ** 2), L)
    return np.repeat(L[:, None], 3, 1) * np.array([1.0, 1.0, 1.05])
@tool('light')
def irradiance(N):
    up = clamp(N[:, 2]); side = np.abs(N[:, 1])
    return (0.05 + 0.75 * up + 0.22 * side * (1 - up))[:, None] * np.array([1, 1, 1.04])
KEY = vnorm(np.array([0.5, -0.35, 1.0]))
@tool('light')
def floor_color(px, py, rough=0.1):
    r2 = (px - 0.1) ** 2 / 28 + (py ** 2) / 20
    pool = np.exp(-r2) * 0.55
    c = 0.018 + pool * 0.35
    return c[:, None] * np.array([1, 1.02, 1.1])

# ---------------- raymarch tools ----------------
BB_MIN = np.array([-2.7, -1.25, -0.05]); BB_MAX = np.array([2.7, 1.25, 1.55])
@tool('render')
def bbox_hit(o, d):
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t0 = (BB_MIN - o) * inv; t1 = (BB_MAX - o) * inv
    tn = np.minimum(t0, t1).max(1); tf = np.maximum(t0, t1).min(1)
    return np.maximum(tn, 0), tf, tf > np.maximum(tn, 0)
@tool('render')
def march(o, d, steps=120, eps=0.0006):
    n = d.shape[0]; o = np.broadcast_to(o, d.shape)
    tn, tf, hit = bbox_hit(o, d)
    t = np.where(hit, tn, np.inf); res = np.full(n, np.inf)
    act = np.nonzero(hit)[0]
    for _ in range(steps):
        if act.size == 0: break
        P = o[act] + d[act] * t[act][:, None]
        dist = car_sdf(P)
        done = dist < eps * np.maximum(t[act], 1.0)
        res[act[done]] = t[act[done]]
        t[act] = t[act] + dist * 0.62
        keep = (~done) & (t[act] < tf[act])
        act = act[keep]
    return res
@tool('render')
def normal_at(P):
    e = 0.0012; k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
    n = 0
    for kk in k: n = n + kk * car_sdf(P + kk * e)[:, None]
    return vnorm(n)
@tool('render')
def soft_shadow(P, L, k=10.0, steps=26):
    t = np.full(P.shape[0], 0.02); s = np.ones(P.shape[0])
    for _ in range(steps):
        d = car_sdf(P + L * t[:, None]); s = np.minimum(s, k * d / t); t = t + np.clip(d, 0.02, 0.4)
    return clamp(s)
@tool('render')
def ambient_occ(P, N):
    o = 0; s = 1.0
    for i in range(1, 6):
        h = 0.04 * i; d = car_sdf(P + N * h); o += (h - d) * s; s *= 0.62
    return clamp(1 - 2.2 * o)

# ---------------- surface / material tools ----------------
PAINT = np.array([0.012, 0.075, 0.42])
@tool('material')
def schlick(cos, f0): return f0 + (1 - f0) * (1 - clamp(cos)) ** 5
@tool('material')
def flake_sparkle(P):
    return 0.55 + 0.9 * hash3(np.floor(P * 520.0)) ** 6 + 0.25 * fbm(P * 9)
@tool('material')
def zone_masks(P, N, part):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]; ay = np.abs(y)
    body = part == 0
    zt = lut(LUT_T, x)
    g = {}
    cab = body & (z > 0.985) & (x > -1.32) & (x < 0.99)
    roof = body & (z > zt - 0.045) & (x > -0.55) & (x < 0.45) & (ay < 0.5) & (N[:, 2] > 0.7)
    pill_b = (x > -0.12) & (x < 0.0) & (np.abs(N[:, 1]) > 0.5)
    frame = body & (z > 0.985) & (z < 1.02) & (np.abs(N[:, 1]) > 0.5)
    g['glass'] = cab & (~roof) & (~pill_b) & (~frame) & (N[:, 2] < 0.97) & (z < zt - 0.03)
    g['trim'] = (cab & ~g['glass'] & ~roof & (N[:, 2] < 0.97) & (np.abs(N[:, 1]) > 0.3)) | (body & (z < 0.30) & (x < -2.1)) | (body & (z < 0.24) & (np.abs(x) < 2.0) & (ay > 0.45) & (np.abs(N[:, 1]) > 0.5))
    front = body & (N[:, 0] > 0.45) & (x > 2.12)
    rear = body & (N[:, 0] < -0.45) & (x < -2.12)
    g['grille'] = front & (ay < 0.36) & (z > 0.44) & (z < 0.72) & (((ay - 0.19) / 0.165) ** 2 + ((z - 0.6) / 0.15) ** 2 < 1.0)
    g['intake'] = front & (z < 0.40) & (z > 0.14) & (ay < 0.70)
    g['headlight'] = front & (ay > 0.42) & (ay < 0.86) & (z > 0.58) & (z < 0.74)
    g['tail'] = rear & (z > 0.72) & (z < 0.90) & (ay > 0.28) & (ay < 0.86)
    g['liner'] = body & (np.minimum(np.sqrt((x - AXLES[0]) ** 2 + (z - WR) ** 2), np.sqrt((x - AXLES[1]) ** 2 + (z - WR) ** 2)) < 0.42) & (ay < 0.88) & (z < 0.8)
    g['gill'] = body & (ay > 0.86) & (x > 1.0) & (x < 1.22) & (z > 0.5) & (z < 0.68) & (np.abs(N[:, 1]) > 0.5)
    return g
@tool('material')
def shade(P, N, V, part, depth=0):
    n = P.shape[0]; R = reflect(-V, N); ndv = clamp(vdot(N, V))
    col = np.zeros((n, 3))
    g = zone_masks(P, N, part)
    ao = ambient_occ(P, N) if depth == 0 else np.ones(n)
    irr = irradiance(N)
    pm = (part == 0) | (part == 5)
    spark = flake_sparkle(P)
    jit = np.stack([hash3(np.floor(P * 520)), hash3(np.floor(P * 520) + 7.3), hash3(np.floor(P * 520) + 3.1)], 1) - 0.5
    Nf = vnorm(N + 0.035 * jit)
    Rf = reflect(-V, Nf)
    sh = soft_shadow(P + N * 0.01, KEY, 8, 18) if depth == 0 else np.ones(n)
    base = PAINT[None] * (irr * 0.5 * (0.35 + 0.65 * sh[:, None]) + 0.85 * studio_env(Rf, 0.35) * spark[:, None] * 0.55)
    cc = schlick(ndv, 0.045)[:, None] * studio_env(R, 0.012) * 1.05
    paint = (base + cc) * (0.35 + 0.65 * ao)[:, None]
    col[pm] = paint[pm]
    gm = pm & g['glass']
    gl = (0.006 + 0.02 * clamp(N[:, 2]))[:, None] * np.array([1, 1.05, 1.2]) + schlick(ndv, 0.07)[:, None] * studio_env(R, 0.008) * 1.2
    col[gm] = gl[gm]
    tm = pm & g['trim']
    tr = 0.014 * irr + 0.05 * studio_env(R, 0.35) * schlick(ndv, 0.04)[:, None] * 3
    col[tm] = tr[tm]
    bars = (np.mod(P[:, 2] * 38, 1.0) < 0.45)[:, None]
    gr = np.where(bars, 0.012 + 0.05 * studio_env(R, 0.25), 0.003)
    col[pm & g['grille']] = gr[pm & g['grille']]
    mesh = (np.mod(P[:, 1] * 60, 1.0) < 0.5) & (np.mod(P[:, 2] * 60, 1.0) < 0.5)
    ik = np.where(mesh[:, None], 0.008 + 0.04 * studio_env(R, 0.3), 0.002)
    col[pm & g['intake']] = ik[pm & g['intake']]
    hm = pm & g['headlight']
    led = (np.abs(P[:, 2] - 0.665) < 0.010) | ((np.abs(P[:, 2] - 0.62) < 0.008) & (np.abs(np.abs(P[:, 1]) - 0.62) < 0.15))
    hl = 0.01 + schlick(ndv, 0.06)[:, None] * studio_env(R, 0.01) + np.where(led[:, None], 4.5, 0.0) * np.array([1, 1, 1.05])
    col[hm] = hl[hm]
    tmk = pm & g['tail']
    tl = np.array([0.18, 0.005, 0.008])[None] * irr + schlick(ndv, 0.06)[:, None] * studio_env(R, 0.01) + (np.abs(np.abs(P[:, 1]) - 0.62) < 0.2)[:, None] * ((np.abs(P[:, 2] - 0.82) < 0.014)[:, None] * np.array([3.0, 0.03, 0.04]))
    col[tmk] = tl[tmk]
    lm = pm & g['liner']
    col[lm] = (0.004 * irr)[lm]
    gi = pm & g['gill']
    sl = np.where((np.mod(P[:, 2] * 90, 1.0) < 0.5)[:, None], 0.01, 0.002) * np.ones((n, 3))
    col[gi] = sl[gi]
    ay = np.abs(P[:, 1])
    seam = ((np.abs(P[:, 0] + 0.62) < 0.0035) | (np.abs(P[:, 0] - 0.50) < 0.0035)) & (ay > 0.6) & (P[:, 2] > 0.36) & (P[:, 2] < 1.0)
    seam |= (np.abs(P[:, 0] - 1.02) < 0.0035) & (N[:, 2] > 0.6) & (P[:, 2] > 0.95) & (part == 0)
    seam |= (np.abs(P[:, 0] + 1.33) < 0.0035) & (N[:, 2] > 0.6) & (part == 0) & (ay < 0.7)
    col[seam & pm] *= 0.12
    hdl = (np.abs(P[:, 0] + 0.35) < 0.07) & (np.abs(P[:, 2] - 0.86) < 0.012) & (ay > 0.82)
    col[hdl & pm] = (col[hdl & pm] * 0.35 + 0.02)
    tm2 = part == 1
    tire = 0.012 * irr + 0.05 * studio_env(R, 0.5) * schlick(ndv, 0.04)[:, None] * 2.5
    col[tm2] = tire[tm2]
    rm = part == 2
    rim = np.array([0.5, 0.5, 0.54])[None] * studio_env(R, 0.22) * 0.9 + 0.01
    col[rm] = (rim * (0.4 + 0.6 * ao)[:, None])[rm]
    dm = part == 3
    col[dm] = (np.array([0.5, 0.5, 0.52])[None] * studio_env(R, 0.3) * 0.6 + 0.01)[dm] * (0.5 + 0.5 * ao[dm])[:, None]
    cm = part == 4
    cal = np.array([0.55, 0.015, 0.015])[None] * (irr * 0.8) + 0.05 * studio_env(R, 0.15)
    col[cm] = cal[cm]
    em = part == 6
    ch = np.array([0.9, 0.9, 0.92])[None] * studio_env(R, 0.07) * schlick(ndv, 0.7)[:, None]
    col[em] = ch[em]
    return col

# ---------------- scene render ----------------
@tool('render')
def render_chunk(o, d, W):
    n = d.shape[0]
    out = np.zeros((n, 3))
    out[:] = np.array([0.012, 0.013, 0.017]) + 0.01 * clamp(d[:, 2])[:, None]
    tf = np.where(d[:, 2] < -1e-4, -o[2] / np.minimum(d[:, 2], -1e-9), np.inf)
    tcar = march(o, d)
    fm = np.isfinite(tf) & (tf < np.where(np.isfinite(tcar), tcar, np.inf))
    idx = np.nonzero(fm)[0]
    if idx.size:
        P = o[None] + d[idx] * tf[idx][:, None]
        fc = floor_color(P[:, 0], P[:, 1])
        dist = np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2)
        Rd = d[idx].copy(); Rd[:, 2] *= -1
        cosv = clamp(-d[idx][:, 2]); F = schlick(cosv, 0.05)[:, None]
        refl = studio_env(Rd, 0.07) * 0.5
        tr = march(P + np.array([0, 0, 0.002]), Rd, steps=70)
        rh = np.isfinite(tr)
        if rh.any():
            ri = np.nonzero(rh)[0]
            Pr = P[ri] + Rd[ri] * tr[ri][:, None]
            Nr = normal_at(Pr); partr = np.argmin(car_parts(Pr), 0)
            refl[ri] = shade(Pr, Nr, -Rd[ri], partr, depth=1)
        dmin = car_sdf(P)
        occl = clamp(dmin / 0.9) ** 0.7
        shw = soft_shadow(P + np.array([0, 0, 0.003]), KEY, 6, 22)
        fc = fc * (0.30 + 0.70 * shw[:, None]) * (0.25 + 0.75 * occl[:, None])
        fadef = np.exp(-dist / 14.0)[:, None]
        spec = refl * F * (0.25 + 0.75 * np.exp(-dist / 9.0))[:, None]
        col = (fc + spec) * (0.4 + 0.6 * occl[:, None])
        out[idx] = col * fadef + out[idx] * (1 - fadef)
    ci = np.nonzero(np.isfinite(tcar) & ~fm)[0]
    if ci.size:
        P = o[None] + d[ci] * tcar[ci][:, None]
        N = normal_at(P); part = np.argmin(car_parts(P), 0)
        out[ci] = shade(P, N, -d[ci], part)
    return out

# ---------------- post-processing tools ----------------
@tool('post')
def box_blur(img, r):
    if r < 1: return img
    k = 2 * r + 1; out = img
    for ax in (0, 1):
        pad = [(r + 1, r) if a == ax else (0, 0) for a in range(3)]
        c = np.cumsum(np.pad(out, pad, mode='edge'), axis=ax)
        a = [slice(None)] * 3; b = [slice(None)] * 3
        a[ax] = slice(k, None); b[ax] = slice(0, -k)
        out = (c[tuple(a)] - c[tuple(b)]) / k
    return out
@tool('post')
def gauss(img, r):
    for _ in range(3): img = box_blur(img, max(1, int(r / 1.7)))
    return img
@tool('post')
def bloom(img, thresh=1.0, amt=0.18):
    br = np.maximum(img - thresh, 0)
    return img + amt * (gauss(br, 6) * 0.5 + gauss(br, 18) * 0.35 + gauss(br, 48) * 0.5)
@tool('post')
def aces(x):
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e))
@tool('post')
def vignette(img, s=0.30):
    H, W = img.shape[:2]; yy, xx = np.mgrid[0:H, 0:W]
    r = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
    return img * (1 - s * r / 2)[..., None]
@tool('post')
def grain(img, a=0.012, seed=3):
    return img + np.random.default_rng(seed).normal(0, a, img.shape)
@tool('post')
def chroma_ab(img, px=1):
    out = img.copy(); out[..., 0] = np.roll(img[..., 0], px, 1); out[..., 2] = np.roll(img[..., 2], -px, 1); return out

def run(W, H, jit=None, chunk=30000, cam=None):
    cam = cam or dict(pos=(5.1, -5.0, 1.45), target=(0.05, 0.0, 0.58), fov=29)
    o, D = camera_rays(W, H, cam['pos'], cam['target'], cam['fov'], jit)
    out = np.zeros((D.shape[0], 3)); t0 = time.time()
    for i in range(0, D.shape[0], chunk):
        out[i:i + chunk] = render_chunk(o, D[i:i + chunk], W)
        print('rendered', min(i + chunk, D.shape[0]), '/', D.shape[0], round(time.time() - t0), 's', flush=True)
    return out.reshape(H, W, 3)

def finish(hdr, path, exposure=1.0):
    from PIL import Image
    x = bloom(hdr * exposure)
    x = aces(x) ** (1 / 2.2)
    x = vignette(x, 0.35); x = chroma_ab(x, 1); x = grain(x)
    Image.fromarray((clamp(x) * 255).astype('uint8')).save(path)

if __name__ == '__main__':
    W = int(sys.argv[1]); H = int(sys.argv[2]); path = sys.argv[3]
    hdr = run(W, H)
    np.save(path + '.npy', hdr.astype('float32'))
    finish(hdr, path)
    cats = {}
    for k, (c, f) in TOOLS.items(): cats[c] = cats.get(c, 0) + 1
    print('TOOLS', len(TOOLS), cats)
