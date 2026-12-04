# core3: three core upgrades on top of the general toolbox: real light, real camera, real surface. No object-specific code.
from core import *
import numpy as np, time
from scipy.ndimage import map_coordinates

# ---------------- LIGHT ----------------
def _wrap_gauss(img, sig):
    if sig < 0.5: return img
    r = int(3 * sig) + 1; k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2); k /= k.sum(); out = img
    out = np.pad(out, [(0, 0), (r, r), (0, 0)], mode='wrap'); out = sum(k[i] * out[:, i:i + img.shape[1]] for i in range(2 * r + 1))
    out = np.pad(out, [(r, r), (0, 0), (0, 0)], mode='edge'); out = sum(k[i] * out[i:i + img.shape[0]] for i in range(2 * r + 1))
    return out

@tool('light')
def studio_hdri(boxes, ambient=0.03, floor=0.015, W=512, H=256):
    """Procedural studio HDRI (equirectangular): softboxes/strips on a dark gradient, floor bounce below horizon, prefiltered per roughness."""
    u = (np.arange(W) + 0.5) / W; v = (np.arange(H) + 0.5) / H; az = (u * 2 - 1) * np.pi; el = (0.5 - v) * np.pi
    A, E = np.meshgrid(az, el); d = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1).reshape(-1, 3)
    L = ambient + 0.05 * clamp(d[:, 2])
    for b in boxes:
        a_, e_, haz, hel, pw, sign = b[:6]; grad = b[6] if len(b) > 6 else 0.0
        r = rect_light(d, a_, e_, haz, hel, 0.004, 1.0)
        if grad: ee = np.arcsin(clamp(d[:, 2], -1, 1)); r = r * (1 - grad * np.minimum(np.abs(ee - e_) / hel, 1.0))
        L = L + pw * r if sign >= 0 else L * (1 - 0.7 * r)
    L = np.where(d[:, 2] < 0, floor + 0.03 * np.exp(-((d[:, 2]) / 0.25) ** 2), L)
    base = np.repeat(L.reshape(H, W, 1), 3, 2) * np.array([1.0, 1.0, 1.05])
    sig = [0, 1.5, 4, 9, 20, 40]; levels = [_wrap_gauss(base, s) for s in sig]
    # cosine-weighted irradiance on a coarse normal grid
    sm = _wrap_gauss(base, 6)[::8, ::8]; h2, w2 = sm.shape[:2]
    a2 = ((np.arange(w2) + 0.5) / w2 * 2 - 1) * np.pi; e2 = (0.5 - (np.arange(h2) + 0.5) / h2) * np.pi; A2, E2 = np.meshgrid(a2, e2)
    D2 = np.stack([np.cos(E2) * np.cos(A2), np.cos(E2) * np.sin(A2), np.sin(E2)], -1).reshape(-1, 3); dw = (np.cos(E2) * (np.pi / h2) * (2 * np.pi / w2)).reshape(-1)
    Lc = sm.reshape(-1, 3); gu = 32; gv = 16; au = ((np.arange(gu) + 0.5) / gu * 2 - 1) * np.pi; ev = (0.5 - (np.arange(gv) + 0.5) / gv) * np.pi
    AU, EV = np.meshgrid(au, ev); Nn = np.stack([np.cos(EV) * np.cos(AU), np.cos(EV) * np.sin(AU), np.sin(EV)], -1).reshape(-1, 3)
    irr = (np.clip(Nn @ D2.T, 0, None) * dw[None]) @ Lc / np.pi
    return dict(levels=levels, sig=sig, irr=irr.reshape(gv, gu, 3), W=W, H=H)

def _bilerp(img, a, e):
    H, W = img.shape[:2]; x = (a / np.pi + 1) * 0.5 * W - 0.5; y = (0.5 - e / np.pi) * H - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]; y0 = y0.astype(int)
    g = lambda yy, xx: img[np.clip(yy, 0, H - 1), xx % W]
    return (g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy) + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy

@tool('light')
def env_lookup(hdri, d, rough=0.02):
    """Sample the HDRI along direction d, blurred to the surface roughness (sharp mirror to broad glossy)."""
    a = np.arctan2(d[:, 1], d[:, 0]); e = np.arcsin(clamp(d[:, 2], -1, 1))
    t = float(np.interp(rough, [0, 0.01, 0.06, 0.15, 0.35, 0.8], [0, 1, 2, 3, 4, 5])); i0 = int(np.floor(t)); i1 = min(i0 + 1, 5); f = t - i0
    L = hdri['levels']; return _bilerp(L[i0], a, e) * (1 - f) + _bilerp(L[i1], a, e) * f

@tool('light')
def irradiance_lookup(hdri, N):
    a = np.arctan2(N[:, 1], N[:, 0]); e = np.arcsin(clamp(N[:, 2], -1, 1)); return _bilerp(hdri['irr'], a, e)

@tool('light')
def soft_shadow_area(sdf, P, L, spread=0.22, n=4, k=14.0, steps=18, seed=1):
    """Shadow from an area light: average of several soft-shadow rays aimed across the light's angular size."""
    rng = np.random.default_rng(seed); tot = 0
    t1 = vnorm(np.cross(L, [0, 0, 1.0] if abs(L[2]) < 0.95 else [1.0, 0, 0])); t2 = np.cross(L, t1)
    for i in range(n):
        a = (i + rng.random()) / n * 2 * np.pi; r = spread * np.sqrt((i + 0.5) / n); Li = vnorm(L + (np.cos(a) * t1 + np.sin(a) * t2) * r)
        t = np.full(P.shape[0], 0.02); sh = np.ones(P.shape[0])
        for _ in range(steps):
            d = sdf(P + Li * t[:, None]); sh = np.minimum(sh, k * d / t); t = t + np.clip(d, 0.02, 0.45)
        tot = tot + clamp(sh)
    return tot / n

class Lights3:
    """Drop-in for Lights: same softbox list, but light comes from a baked procedural studio HDRI."""
    def __init__(s, boxes, ambient=0.03, floor=0.015): s.h = studio_hdri(boxes, ambient, floor)
    def env(s, d, rough=0.02): return env_lookup(s.h, d, rough)
    def irradiance(s, N): return irradiance_lookup(s.h, N) * 1.6 + 0.35 * (0.05 + 0.75 * clamp(N[:, 2]))[:, None]

# ---------------- SURFACE ----------------
@tool('surface')
def refract(i, n, eta):
    """Snell refraction of unit direction i at normal n (eta = n1/n2)."""
    c = -vdot(i, n); k = 1 - eta * eta * (1 - c * c); k = np.maximum(k, 0)
    return vnorm(eta * i + (eta * c - np.sqrt(k))[:, None] * n)
@tool('surface')
def thin_pane_offset(i, n, thickness=0.006, ior=1.52):
    """Lateral shift of a ray that crosses a flat glass pane of given thickness: t*(tan(in) - tan(out)) along the tilt."""
    c = np.clip(-vdot(i, n), 0.05, 1); s_in = np.sqrt(1 - c * c); s_out = s_in / ior; tin = s_in / c; tout = s_out / np.sqrt(1 - s_out ** 2)
    tang = vnorm(i + c[:, None] * n + 1e-9); return tang * (thickness * (tin - tout))[:, None]
@tool('surface')
def tinted_fresnel(cos, f0_rgb):
    f0 = np.asarray(f0_rgb, float)[None]; return f0 + (1 - f0) * ((1 - clamp(cos)) ** 5)[:, None]
@tool('surface')
def orange_peel_normal(p, n, amount=0.004, scale=38.0):
    w = np.stack([fbm(p * scale), fbm(p * scale + 5.2), fbm(p * scale + 9.7)], 1) - 0.5; return vnorm(n + amount * 12 * w)
@tool('surface')
def smooth_normal(sdf, P, eps=0.0025):
    k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float); n = 0
    for kk in k: n = n + kk * sdf(P + kk * eps)[:, None]
    return vnorm(n)
@tool('material')
def clearcoat_paint(color, flake=1.0, rough=0.28, coat_peel=0.004, **k):
    """Two layers: metallic flake base (broad gloss) under a thin clear coat (sharp F0 0.04 reflection + orange peel)."""
    m = Material('paint', color, flake=flake, rough=rough, coat=True, **k); m.peel = coat_peel; m.twolayer = True; return m
@tool('material')
def tinted_glass(tint=(0.85, 0.92, 0.9), interior=None, thickness=0.006, **k):
    m = Material('glass', (0.004, 0.004, 0.005), interior=interior, **k); m.tint_t = np.array(tint, float); m.thick = thickness; return m

# ---------------- CAMERA / POST ----------------
@tool('camera')
def exposure_ev(img, ev): return img * (2.0 ** ev)
@tool('camera')
def white_balance(img, kelvin_shift=0.0):
    """Positive = warmer. Scales R and B in opposite directions."""
    return img * np.array([1 + 0.08 * kelvin_shift, 1.0, 1 - 0.08 * kelvin_shift])
@tool('camera')
def lens_distort(img, k1=0.012, k2=0.0):
    """Barrel (k1>0) / pincushion radial distortion by resampling."""
    H, W = img.shape[:2]; yy, xx = np.mgrid[0:H, 0:W].astype(float); cx, cy = (W - 1) / 2, (H - 1) / 2; nx = (xx - cx) / (H / 2); ny = (yy - cy) / (H / 2); r2 = nx * nx + ny * ny; f = 1 + k1 * r2 + k2 * r2 * r2
    sx = cx + nx * f * (H / 2); sy = cy + ny * f * (H / 2)
    return np.stack([map_coordinates(img[..., c], [sy, sx], order=1, mode='nearest') for c in range(3)], -1)
@tool('camera')
def vignette_cos4(img, fov_deg=25.0, strength=1.0):
    H, W = img.shape[:2]; yy, xx = np.mgrid[0:H, 0:W]; r = np.hypot((xx - W / 2) / H, (yy - H / 2) / H) * 2 * np.tan(np.radians(fov_deg) / 2)
    return img * (1 / (1 + r * r) ** 2 * strength + (1 - strength))[..., None]
@tool('camera')
def sensor_noise(img, shot=0.012, read=0.0015, seed=7):
    """Signal-dependent shot noise + read noise, applied on the display-referred image."""
    rng = np.random.default_rng(seed); return img + rng.normal(0, 1, img.shape) * (shot * np.sqrt(np.clip(img, 0, 1)) + read)
@tool('post')
def filmic_tonemap(x, white=6.0):
    """Hable-style filmic curve with a white point."""
    f = lambda v: ((v * (0.15 * v + 0.10 * 0.50) + 0.20 * 0.02) / (v * (0.15 * v + 0.50) + 0.20 * 0.30)) - 0.02 / 0.30
    return clamp(f(2.0 * x) / f(white))
@tool('post')
def develop3(hdr, path, ev=0.4, warm=0.2, k1=0.012, fov=25.0):
    from PIL import Image
    x = bilateral(despeckle(hdr, 2.0, 1), 2, 0.25); x = exposure_ev(x, ev); x = halation(streak(bloom(x)))
    x = lens_distort(x, k1); x = white_balance(x, warm); x = vignette_cos4(x, fov, 0.9); x = filmic_tonemap(x) ** (1 / 2.2)
    x = sensor_noise(unsharp(x, 2, 0.15), 0.012, 0.0015)
    Image.fromarray((clamp(x) * 255).astype('uint8')).save(path)

# ---------------- SCENE with the new surface model ----------------
class Scene3(Scene):
    def normal(s, P): return smooth_normal(s.sdf, P, 0.0022)
    def soft_shadow(s, P, L, k=10.0, steps=26): return soft_shadow_area(s.sdf, P, L, 0.22, 4, 14.0, 18)
    def shade(s, P, N, V, depth=0):
        n = len(P); mid, dark = s.material_ids(P, N); R = reflect(-V, N); ndv = clamp(vdot(N, V)); col = np.zeros((n, 3))
        L = s.lights; irr = L.irradiance(N); ao = s.ao(P, N) if depth == 0 else np.ones(n)
        sh = s.soft_shadow(P + N * 0.01, s.key) if depth == 0 else np.ones(n)
        for k, m in enumerate(s.mats):
            sel = np.nonzero(mid == k)[0]
            if sel.size == 0: continue
            p, nn, vv, rr, nd, ir, a_, sh_ = P[sel], N[sel], V[sel], R[sel], ndv[sel], irr[sel], ao[sel], sh[sel]
            pat = m.pattern(p, nn) if m.pattern else None
            base = m.color[None] * np.ones((len(sel), 1))
            if m.color2 is not None and pat is not None: base = mix(base, m.color2[None], pat[:, None])
            if m.kind == 'paint':
                if m.flake:
                    q = np.floor(p * 520); jit = np.stack([hash3(q), hash3(q + 7.3), hash3(q + 3.1)], 1) - 0.5
                    pk = np.stack([fbm(p * 55), fbm(p * 55 + 9.1), fbm(p * 55 + 4.7)], 1) - 0.5
                    Nb = vnorm(nn + 0.035 * m.flake * jit + 0.05 * pk); spark = 0.55 + 0.9 * hash3(q) ** 6 + 0.25 * fbm(p * 9)
                else: Nb = nn; spark = np.ones(len(sel))
                if m.wave:
                    wv = np.stack([fbm(p * 3.1), fbm(p * 3.1 + 5.2), fbm(p * 3.1 + 9.7)], 1) - 0.5; Nb = vnorm(Nb + m.wave * wv)
                Nc = orange_peel_normal(p, nn, getattr(m, 'peel', 0.003)) if getattr(m, 'twolayer', False) else Nb
                Nc = vnorm(Nc + 0.6 * (Nb - nn) * 0 + (Nb - nn) * 0.0) if False else Nc
                Fc = schlick(clamp(vdot(Nc, vv)), 0.04)[:, None]                         # clear coat
                Rb = reflect(-vv, Nb); Rc = reflect(-vv, Nc)
                trans = (1 - Fc) ** 2                                                      # light enters and leaves the coat
                body = base * (ir * 0.22 * (0.30 + 0.70 * sh_[:, None]) + 1.0 * L.env(Rb, m.rough) * spark[:, None] * 0.6)
                c = body * trans + Fc * L.env(Rc, 0.006) * 1.25
                c = c * (0.35 + 0.65 * a_)[:, None]
            elif m.kind == 'metal':
                F = tinted_fresnel(nd, np.clip(m.color * 1.0, 0.02, 1.0)) if m.f0 > 0.5 or m.color.min() > 0.3 else tinted_fresnel(nd, np.clip(m.color, 0.02, 1.0))
                c = F * L.env(rr, m.rough) * (0.5 + 0.5 * a_)[:, None] + 0.004
            elif m.kind == 'glass':
                tT = getattr(m, 'tint_t', np.array([0.9, 0.95, 0.95])); th = getattr(m, 'thick', 0.006)
                pin = p + thin_pane_offset(-vv, nn, th)
                inner = volume_contents(pin, vv, m.interior) if m.interior else base
                Fg = schlick(nd, 0.04)[:, None]
                c = (1 - Fg) * 0.9 * inner * tT[None] + 0.004 + Fg * L.env(rr, 0.006) * 1.25
            elif m.kind == 'rubber':
                c = base * ir + schlick(nd, 0.04)[:, None] * L.env(rr, 0.55) * 0.35
            else:  # plastic
                c = base * ir + schlick(nd, 0.045)[:, None] * L.env(rr, max(m.rough, 0.02)) * (1.0 + 0.0 * a_[:, None])
            if m.dust:
                dm = m.dust * (0.25 + 0.75 * clamp(nn[:, 2])) * (0.4 + 0.6 * (1 - a_)) * (0.5 + fbm(p * 14))
                c = mix(c, np.array([0.09, 0.085, 0.08])[None] * ir, clamp(dm)[:, None])
            if depth == 0 and m.trace and m.kind in ('paint', 'metal', 'glass'): c = c + s.trace_term(m, p, nn, vv, rr, nd)
            if m.emit is not None:
                e = m.emit_pattern(p, nn) if m.emit_pattern else np.ones(len(sel)); c = c + m.emit[None] * e[:, None]
            col[sel] = c
        return col * dark[:, None]
