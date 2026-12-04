"""transmit1: light through thin surfaces and from sources inside a form, baked into the emissive channel.
shade1 has directional lights only and no transmission, so a sheet lit from behind renders as an unlit dark back face.
These functions compute an additive per-point term that shade1.render takes as `emissive`. numpy only.

  depth_gap(P, light_dir, res)         distance from each point back to the first surface toward the light (orthographic
                                       depth map). A thin sheet's own other face counts as ~0 (own_thickness removes it).
  backlight(P, N, albedo, light_dir, light_color, gain, sigma, own_thickness, tint_pow)
                                       a point whose normal faces away from the light glows with the albedo-tinted light
                                       that came through: gain * |N.L| * exp(-sigma * gap). sigma is how fast light dies
                                       passing through other sheets (a stack of sheets goes dark with depth).
  point_glow(P, N, albedo, centre, color, intensity, radius, wrap)
                                       a soft source at `centre`: inverse-square-ish falloff, no occlusion, lights both faces.
Limits (see gap report): no occlusion for point_glow, backlight sees one depth map (no scattering sideways), and it is a
bake on the emissive channel so it does not respond to the camera or to shade1's exposure matching.
"""
import numpy as np
from scipy import ndimage


def _frame(L):
    L = np.asarray(L, float); L = L / np.linalg.norm(L)
    a = np.array([0, 0, 1.0]) if abs(L[2]) < 0.95 else np.array([1.0, 0, 0])
    r = np.cross(L, a); r /= np.linalg.norm(r); u = np.cross(r, L)
    return L, r, u


def depth_gap(P, light_dir, res=768, grow=1):
    """light_dir points from the surface toward the light. Returns gap (n,) >= 0."""
    L, r, u = _frame(light_dir); P = np.asarray(P, float)
    x, y, d = P @ r, P @ u, P @ L                     # d large = closer to the light
    x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max(); s = max(x1 - x0, y1 - y0) / (res - 1) + 1e-12
    ix = np.clip(((x - x0) / s).astype(int), 0, res - 1); iy = np.clip(((y - y0) / s).astype(int), 0, res - 1)
    top = np.full((res, res), -np.inf); np.maximum.at(top, (iy, ix), d)
    top = np.where(np.isfinite(top), top, -1e9)
    if grow: top = ndimage.maximum_filter(top, size=2 * grow + 1)
    return np.maximum(top[iy, ix] - d, 0.0)


def backlight(P, N, albedo, light_dir, light_color=(1.0, 0.95, 0.9), gain=1.0, sigma=6.0, own_thickness=0.02, tint_pow=1.0, gap=None):
    L = np.asarray(light_dir, float); L = L / np.linalg.norm(L)
    g = depth_gap(P, L) if gap is None else gap
    back = np.clip(-(np.asarray(N, float) @ L), 0, 1)
    att = np.exp(-sigma * np.maximum(g - own_thickness, 0.0))
    tint = np.clip(np.asarray(albedo, float), 1e-3, 1) ** tint_pow
    return gain * (back * att)[:, None] * tint * np.asarray(light_color, float)[None]


def point_glow(P, N, albedo, centre, color=(1.0, 0.8, 0.5), intensity=1.0, radius=0.3, wrap=0.4):
    P = np.asarray(P, float); d = np.asarray(centre, float)[None] - P; r = np.linalg.norm(d, axis=1, keepdims=True)
    dirn = d / np.maximum(r, 1e-9); cosv = np.abs((np.asarray(N, float) * dirn).sum(1, keepdims=True))
    f = intensity / (1.0 + (r / radius) ** 2) * (wrap + (1 - wrap) * cosv)
    return f * np.clip(np.asarray(albedo, float), 0.02, 1) * np.asarray(color, float)[None]
