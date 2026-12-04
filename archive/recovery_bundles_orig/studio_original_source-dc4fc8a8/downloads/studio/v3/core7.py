# core7: better light, better edges, procedural surface detail. General: nothing here knows about cars.
from core6 import *
import numpy as np


# ---------------- ambient occlusion and contact shadow ----------------
@tool('light')
def ao_field(sdf, P, N, n_dir=6, steps=5, step=0.055, bias=1.9, seed=3):
    """Hemisphere-sampled SDF ambient occlusion: n_dir jittered directions per point,
    march a few steps along each, occlude by the largest (h - d) / h seen."""
    rng = np.random.default_rng(seed)
    occ = np.zeros(len(P)); wsum = 0.0
    for i in range(n_dir):
        a = rng.normal(size=(len(P), 3)); a /= np.maximum(vlen(a), 1e-6)[:, None]
        a = a - N * vdot(a, N)[:, None]; a /= np.maximum(vlen(a), 1e-6)[:, None]
        # bias the direction upward from the normal so grazing rays dominate, as in real crevices
        d = vnorm(N + 0.85 * a)
        o = np.zeros(len(P)); w = 1.0
        for j in range(1, steps + 1):
            h = step * j
            o += np.maximum(h - eval_chunked(sdf, P + d * h), 0.0) * w
            w *= 0.72
        occ += o; wsum += 1.0
    return clamp(1.0 - bias * occ / max(wsum, 1e-6))


@tool('light')
def contact_shadow(sdf, P, N, radius=0.05, steps=4, bias=2.6):
    """Short-range occlusion for crevices: panel gaps, grille slats, lamp housings.
    Same idea as ao_field but tight, so only the last few mm of a gap go dark."""
    occ = np.zeros(len(P)); w = 1.0
    for j in range(1, steps + 1):
        h = radius * j / steps
        occ += np.maximum(h - eval_chunked(sdf, P + N * h), 0.0) * w
        w *= 0.6
    return clamp(1.0 - bias * occ)


@tool('light')
def ground_contact(sdf, P, N, height=0.35, k=2.4):
    """Extra darkening for points low on the body, where the floor eats the light."""
    z = P[:, 2]
    near = np.exp(-np.maximum(z, 0.0) / height)
    return clamp(1.0 - 0.35 * near * (1.0 - clamp(np.abs(N[:, 2]) * 1.4)))


# ---------------- edge-aware antialiasing ----------------
@tool('camera')
def camera_rays_at(pos, target, fov_deg, W, H, xs, ys):
    """Rays for arbitrary pixel coordinates (float), same mapping as camera_rays."""
    pos = np.array(pos, float); fw = vnorm(np.array(target, float) - pos)
    rt = vnorm(np.cross(fw, [0, 0, 1])); up = np.cross(rt, fw)
    sc = np.tan(np.radians(fov_deg) / 2) * 2
    u = (xs + 0.5 - W / 2) / H; v = -(ys + 0.5 - H / 2) / H
    d = fw[None] + rt[None] * (u * sc)[:, None] + up[None] * (v * sc)[:, None]
    return pos, vnorm(d)


@tool('camera')
def edge_mask(img, thresh=0.02, grow=1):
    """Pixels whose 4-neighbour difference is above thresh, grown by `grow` pixels."""
    g = np.zeros(img.shape[:2])
    for ax in (0, 1):
        d = np.abs(np.diff(img, axis=ax)).sum(-1)
        sl = [slice(None), slice(None)]
        sl[ax] = slice(0, -1); g[tuple(sl)] += d
        sl[ax] = slice(1, None); g[tuple(sl)] += d
    m = g > thresh
    for _ in range(grow):
        mm = m.copy()
        mm[1:, :] |= m[:-1, :]; mm[:-1, :] |= m[1:, :]; mm[:, 1:] |= m[:, :-1]; mm[:, :-1] |= m[:, 1:]
        m = mm
    return m


@tool('camera')
def supersample_edges(scene, cam, W, H, hdr, thresh=0.02, n=6, seed=0):
    """Re-render only the edge pixels with n jittered samples each. Everything flat keeps
    the single pass, so the cost is a fraction of a full multi-pass render."""
    m = edge_mask(hdr, thresh)
    ys, xs = np.nonzero(m)
    if len(xs) == 0: return hdr, 0
    rng = np.random.default_rng(seed)
    acc = np.zeros((len(xs), 3))
    for k in range(n):
        _, d = camera_rays_at(cam['pos'], cam['target'], cam['fov'], W, H,
                              xs + rng.random(len(xs)), ys + rng.random(len(xs)))
        acc += scene.render_chunk(np.array(cam['pos'], float), d)
    out = hdr.copy(); out[ys, xs] = acc / n
    return out, float(m.mean())


# ---------------- procedural surface detail (stands in for learned texture) ----------------
@tool('material')
def pattern_mottle(scale=6.0, amount=0.5, octaves=3, threshold=0.42, soft=0.25):
    """Paint mottling: low-frequency value variation, the thing a flat clearcoat never has."""
    def f(P, N, **k):
        v = fbm(P * scale, octaves)
        return clamp(0.5 + amount * (v - 0.5) * 2.0 * smoothstep(threshold - soft, threshold + soft, v))
    return f


@tool('material')
def pattern_scratches(scale=90.0, density=0.55, width=0.12):
    """Fine scratches: thin ridged noise, only on upward faces."""
    def f(P, N, **k):
        r = 1.0 - np.abs(2.0 * fbm(P * np.array([scale, scale * 0.16, scale * 0.5]), 2) - 1.0)
        s = smoothstep(1.0 - width, 1.0, r) * smoothstep(density, density + 0.2, fbm(P * 3.0, 2))
        return clamp(s * (0.4 + 0.6 * clamp(N[:, 2])))
    return f


@tool('material')
def pattern_roadfilm(scale=2.2, height=0.55, amount=0.8):
    """Road film and dust thrown up on the lower body: patchy, strongest low and on sills."""
    def f(P, N, **k):
        low = 1.0 - smoothstep(0.0, height, P[:, 2])
        patch = smoothstep(0.35, 0.75, fbm(P * scale + 3.3, 3))
        side = 1.0 - np.abs(N[:, 2])
        return clamp(amount * low * (0.45 + 0.55 * patch) * (0.35 + 0.65 * side))
    return f


@tool('material')
def worn_paint(color, film=0.35, mottle=0.25, scratch=0.15, **k):
    """Clearcoat paint with procedural wear on top: mottle in the colour, road film low down."""
    m = clearcoat_paint(color, **k)
    base = m.pattern
    m.pattern = pattern_roadfilm(amount=film)
    m.color2 = tuple(np.array(color) * (0.55 if sum(color) < 1.2 else 0.35) + 0.02)
    m.dust = film
    return m


# ---------------- multi-view consistency ----------------
@tool('check')
def silhouette_diff(a, b, thresh=0.04):
    """Fraction of pixels where two images disagree about what is background.
    Use it to compare a view against its mirror, or two angles that should agree."""
    def sil(x):
        lum = x.mean(-1)
        return lum > (lum.max() * 0.06 + thresh)
    sa, sb = sil(a), sil(b)
    return float((sa != sb).mean()), float(sa.mean()), float(sb.mean())


class Scene4(Scene3):
    """Same renderer, with occlusion that actually reads: hemisphere AO plus a tight
    contact term for gaps, plus floor darkening low on the body."""
    def ao(s, P, N):
        return ao_field(s.sdf, P, N) * contact_shadow(s.sdf, P, N) * ground_contact(s.sdf, P, N)
