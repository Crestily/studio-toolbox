"""High-level tools over the growth, relief and instancing layers. Numbers only, no object names.

fill(skeleton, envelope, ...)  -> (at, aim): elements through a volume, not a shell. Density rises
                                  toward the envelope surface (shell_bias) and falls with distance
                                  from the nearest member (reach); each element aims along the nearest
                                  member direction blended with outward.
bark(d, P, scales)             -> displaced field: a stack of ridge scales from one list of numbers.
rig(preset)                    -> dict(light, clay): sun direction and clay-render settings, one name.
frame(bbox, aspect, fov)       -> a view dict that fits a stated extent.
"""
import numpy as np
from scipy.spatial import cKDTree
from core27 import envelope_q
from core26 import ridge_disp


def _members(segs, step=0.12):
    pts, dirs, rad = [], [], []
    for a, b, ra, rb, lv in segs:
        a = np.asarray(a, float); b = np.asarray(b, float); v = b - a; L = np.linalg.norm(v)
        if L < 1e-9: continue
        n = max(2, int(L / step))
        for k in range(n + 1):
            u = k / n
            pts.append(a + v * u); dirs.append(v / L); rad.append(ra + (rb - ra) * u)
    return np.array(pts), np.array(dirs), np.array(rad)


def _q(P, env):
    envs = env if isinstance(env, (list, tuple)) else [env]
    return np.min([envelope_q(P, e) for e in envs], axis=0)


def fill(segs, env, count=26000, reach=1.1, shell_bias=1.6, min_q=0.0, seed=0.0, outward=0.5, scatter=0.0, clump=0.0, clump_scale=1.6, clear=0.0, clear_min_r=0.1):
    """Sample `count` elements inside `env` (q < 1). Acceptance = shell weight q**shell_bias times a
    falloff in the distance to the nearest member, so the crown surface is denser than its middle and
    nothing floats farther than `reach` from wood. Returns positions and unit aim vectors."""
    rng = np.random.default_rng(int(abs(seed) * 977 + 5))
    M, D, R = _members(segs)
    tree = cKDTree(M)
    envs = env if isinstance(env, (list, tuple)) else [env]
    lo = np.min([np.asarray(e['centre']) - np.asarray(e['radii']) * 1.1 for e in envs], axis=0)
    hi = np.max([np.asarray(e['centre']) + np.asarray(e['radii']) * 1.1 for e in envs], axis=0)
    ctr = np.mean([np.asarray(e['centre']) for e in envs], axis=0)
    out_p = []; have = 0
    while have < count:
        P = rng.uniform(lo, hi, (count * 3, 3))
        q = _q(P, env)
        d, i = tree.query(P)
        w = np.clip(q, 0, 1) ** shell_bias * np.exp(-(d / reach) ** 2)
        if clear:
            Rm = R[i]; w = w * np.where(Rm > clear_min_r, np.clip((d - Rm * clear) / (Rm * 2.0), 0.03, 1.0), 1.0)
        if clump:
            c = P / clump_scale + seed
            nz = np.sin(c[:, 0] * 2.1 + np.sin(c[:, 1] * 1.3)) * np.sin(c[:, 1] * 1.9 + np.sin(c[:, 2] * 1.7)) * np.sin(c[:, 2] * 2.3 + np.sin(c[:, 0] * 1.1))
            w = w * np.clip(0.5 + 0.5 * nz / max(clump, 1e-3) + (1 - clump) * 0.5, 0.0, 1.0)
        ok = (q < 1.0) & (q >= min_q) & (rng.random(len(P)) < w / max(w.max(), 1e-9))
        sel = P[ok]; out_p.append(sel); have += len(sel)
    P = np.concatenate(out_p)[:count]
    d, i = tree.query(P)
    away = P - ctr; away /= np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 1e-9)
    aim = D[i] * rng.normal(0, 0.6, (len(P), 1)) + away * float(outward) + rng.normal(0, 0.55, P.shape)
    aim /= np.maximum(np.linalg.norm(aim, axis=1, keepdims=True), 1e-9)
    if scatter: P = P + rng.normal(0, scatter, P.shape)
    return P, aim


def bark(d, P, scales, axis=(0.0, 0.0, 1.0)):
    """scales: list of (scale, amp, sharp, stretch). One call replaces a hand-written ridge stack."""
    for k, (s, a, sh, st) in enumerate(scales):
        d = ridge_disp(d, P, axis=axis, scale=s, amp=a, sharp=sh, stretch=st, seed=1.0 + 4.0 * k)
    return d


_PRESETS = {
    'overcast': dict(light=(-0.45, -0.35, 0.80), clay=dict(wrap=0.60, ambient=0.55, key=0.55, fill=0.18, ao=0.55,
                     sky=(0.78, 0.80, 0.86), ground=(0.62, 0.58, 0.48), rim=0.10)),
    'noon':     dict(light=(-0.30, -0.25, 0.92), clay=dict(wrap=0.45, ambient=0.40, key=0.80, fill=0.12, ao=0.55,
                     sky=(0.70, 0.78, 0.92), ground=(0.60, 0.56, 0.44), rim=0.15)),
    'low_sun':  dict(light=(-0.75, -0.30, 0.45), clay=dict(wrap=0.35, ambient=0.34, key=0.95, fill=0.10, ao=0.60,
                     sky=(0.66, 0.72, 0.88), ground=(0.58, 0.50, 0.38), rim=0.25)),
}


def rig(preset='overcast', **over):
    p = _PRESETS[preset]; c = dict(p['clay']); c.update(over)
    c.update(smooth=2.0, ink=0.0, ao_radius=7.0, bg=(0.95, 0.95, 0.94), bg_bottom=(0.90, 0.90, 0.88))
    return dict(light=p['light'], clay=c)


def frame(bbox, aspect=1.5, fov=34.0, azimuth=50.0, elevation=8.0, margin=1.08):
    """Camera that fits the box: distance from the bounding sphere and the narrower field angle."""
    lo, hi = np.asarray(bbox[0], float), np.asarray(bbox[1], float)
    c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2 * 0.62
    half_v = np.radians(fov) / 2; half_h = np.arctan(np.tan(half_v) * aspect)
    dist = r * margin / np.sin(min(half_v, half_h)) * 0.8
    az, el = np.radians(azimuth), np.radians(elevation)
    pos = c + dist * np.array([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)])
    return dict(pos=tuple(pos), target=tuple(c), fov=fov)


def plane(P, z=0.0, radius=14.0, thick=0.03, undulate=0.0, scale=2.5):
    """A flat disc as a field: top surface at z (with optional gentle undulation), thickness `thick`."""
    P = np.asarray(P, float)
    zz = z + undulate * (np.sin(P[:, 0] / scale) * np.sin(P[:, 1] / (scale * 1.3)) + 0.5 * np.sin(P[:, 0] / (scale * 0.37) + P[:, 1] / scale))
    d_side = np.hypot(P[:, 0], P[:, 1]) - radius
    d_z = np.maximum(P[:, 2] - zz, zz - thick - P[:, 2])
    return np.maximum(d_z, d_side)


def speckle(V, scale=0.35, seed=0.0):
    """Cheap multi-frequency value in 0..1 from position, for colour variation."""
    a = np.sin(V[:, 0] / scale + seed) * np.sin(V[:, 1] / scale * 1.3 - seed) + 0.6 * np.sin(V[:, 0] / (scale * 0.31) + V[:, 2] * 3.0) * np.sin(V[:, 1] / (scale * 0.27))
    return np.clip(0.5 + 0.35 * a, 0, 1)


def shade_rule(light_dir, lo, hi, base=None, tone=None, strength=0.6, soft=2.0, res=700, bias=0.35, limit=13.0):
    """A paint-rule function: optional base colour variation (tone(V) -> 0..1 between two colours), then
    multiplied by visibility from the light. The light depth buffer is built once from all vertices."""
    from core25 import shadow_visibility
    cache = {}
    def fn(V, N, C, mask):
        import time; _t = time.time()
        C = C.copy(); idx = np.where(mask)[0]
        key = (len(V), float(V[:1000].sum()))
        if key not in cache:
            cache[key] = shadow_visibility(V, N, lo, hi, light_dir, res=res, spacing=0.02, soft=soft, strength=1.0, bias=bias)
        vis = cache[key][idx]
        vis = np.where((np.abs(V[idx, 0]) > limit) | (np.abs(V[idx, 1]) > limit), 1.0, vis)
        col = C[idx]
        if base is not None:
            t = tone(V[idx])[:, None]; col = np.array(base[0])[None] * (1 - t) + np.array(base[1])[None] * t
        sh = 1.0 - strength * (1.0 - vis)
        C[idx] = col * sh[:, None]; print('shade_rule %.1fs n=%d' % (time.time() - _t, len(idx)), flush=True); return C
    return fn


def translucent_rule(light_dir, gain=0.6, tint=(1.0, 0.95, 0.45)):
    """Paint-rule function: surfaces facing away from the light glow with a warm tint (light through thin parts)."""
    L = np.asarray(light_dir, float); L = L / np.linalg.norm(L)
    def fn(V, N, C, mask):
        C = C.copy(); idx = np.where(mask)[0]
        back = np.clip(-(N[idx] @ L), 0, 1)[:, None]
        C[idx] = C[idx] * (1 + gain * back * np.array(tint)[None])
        return np.clip(C, 0, 1.4)
    return fn


def depth_rule(env, dark=0.55, power=1.0):
    """Paint-rule function: colour darkens toward the inside of a volume (q small = deep), so layered masses read."""
    def fn(V, N, C, mask):
        C = C.copy(); idx = np.where(mask)[0]
        q = np.clip(_q(V[idx], env), 0, 1) ** power
        C[idx] = C[idx] * (dark + (1 - dark) * q)[:, None]; return C
    return fn


def fill_clumps(segs, env, clumps=420, per=34, radius=0.55, flat=0.6, thin=0.06, seed=0.0, shell=0.5, up=0.25,
                min_level=-1, aim_along=0.0):
    """Elements gathered into separate clumps on the thin ends of a skeleton, so the mass reads as layered balls
    with gaps between them. Clump centres sit on members thinner than `thin` (ends and middles) inside `env`;
    each clump is a flattened shell (`flat` squashes it vertically) of `per` elements aimed outward.
    `min_level` binds the clumps to branch order: only members at that generation or finer carry elements.
    `aim_along` tilts element aims toward the member's own direction, so leaves on terminals point outward
    along their twig instead of straight up."""
    rng = np.random.default_rng(int(abs(seed) * 977 + 17))
    cand = []; cdir = []
    for a, b, ra, rb, lv in segs:
        if lv < min_level or float(ra) > thin:
            continue
        a = np.asarray(a, float); b = np.asarray(b, float)
        cand += [b, a + (b - a) * 0.66, a + (b - a) * 0.33]
        cdir += [b - a] * 3
    cand = np.array(cand) if cand else np.zeros((0, 3))
    keep = _q(cand, env) < 1.05 if len(cand) else np.zeros(0, bool)
    cand = cand[keep]; cdir = np.array(cdir)[keep] if cdir else np.zeros((0, 3))
    if not len(cand):
        return np.zeros((0, 3)), np.zeros((0, 3))
    idx = rng.choice(len(cand), size=min(clumps, len(cand)), replace=len(cand) < clumps)
    C = cand[idx] + rng.normal(0, radius * 0.25, (len(idx), 3))
    D = cdir[idx]; D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-9)
    R = radius * rng.uniform(0.7, 1.3, len(idx))
    u = rng.normal(0, 1, (len(idx), per, 3)); u /= np.maximum(np.linalg.norm(u, axis=2, keepdims=True), 1e-9)
    r = R[:, None] * (1.0 - shell * rng.random((len(idx), per))) ** 1.0
    sq = np.array([1.0, 1.0, flat])
    P = C[:, None, :] + u * r[..., None] * sq
    A = u * np.array([1.0, 1.0, 1.0]) + np.array([0, 0, up]) + float(aim_along) * D[:, None, :]
    A /= np.maximum(np.linalg.norm(A, axis=2, keepdims=True), 1e-9)
    return P.reshape(-1, 3), A.reshape(-1, 3)
