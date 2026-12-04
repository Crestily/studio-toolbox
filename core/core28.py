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


def fill(segs, env, count=26000, reach=1.1, shell_bias=1.6, min_q=0.0, seed=0.0, outward=0.5, scatter=0.0, clump=0.0, clump_scale=1.6):
    """Sample `count` elements inside `env` (q < 1). Acceptance = shell weight q**shell_bias times a
    falloff in the distance to the nearest member, so the crown surface is denser than its middle and
    nothing floats farther than `reach` from wood. Returns positions and unit aim vectors."""
    rng = np.random.default_rng(int(abs(seed) * 977 + 5))
    M, D, R = _members(segs)
    tree = cKDTree(M)
    lo = np.asarray(env['centre']) - np.asarray(env['radii']) * 1.1
    hi = np.asarray(env['centre']) + np.asarray(env['radii']) * 1.1
    out_p = []; have = 0
    while have < count:
        P = rng.uniform(lo, hi, (count * 3, 3))
        q = envelope_q(P, env)
        d, i = tree.query(P)
        w = np.clip(q, 0, 1) ** shell_bias * np.exp(-(d / reach) ** 2)
        if clump:
            c = P / clump_scale + seed
            nz = np.sin(c[:, 0] * 2.1 + np.sin(c[:, 1] * 1.3)) * np.sin(c[:, 1] * 1.9 + np.sin(c[:, 2] * 1.7)) * np.sin(c[:, 2] * 2.3 + np.sin(c[:, 0] * 1.1))
            w = w * np.clip(0.5 + 0.5 * nz / max(clump, 1e-3) + (1 - clump) * 0.5, 0.0, 1.0)
        ok = (q < 1.0) & (q >= min_q) & (rng.random(len(P)) < w / max(w.max(), 1e-9))
        sel = P[ok]; out_p.append(sel); have += len(sel)
    P = np.concatenate(out_p)[:count]
    d, i = tree.query(P)
    away = P - np.asarray(env['centre']); away /= np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 1e-9)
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
