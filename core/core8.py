# core8: structure tools on top of core7. General: nothing here knows about cars.
# Every tool takes its shape from parameters, so the car lives only in the scene file.
from core7 import *
import numpy as np


# ---------------- 1. crease: a sharp edge where two surfaces meet ----------------
@tool('shape')
def smin_safe(a, b, k):
    """Polynomial smooth min that never overestimates distance (safe for marching)."""
    if k <= 1e-9: return np.minimum(a, b)
    h = clamp(0.5 + 0.5 * (b - a) / k)
    return b + (a - b) * h - k * h * (1 - h)


@tool('shape')
def smax_safe(a, b, k):
    return -smin_safe(-a, -b, k)


@tool('shape')
def crease_join(d, other, sharp=0.0, mode='max'):
    """Join two surfaces with a real crease. sharp=0 is a hard min/max (perfectly crisp);
    sharp>0 rounds the edge by that radius only, so it still reads as an edge."""
    return smax_safe(d, other, sharp) if mode == 'max' else smin_safe(d, other, sharp)




# ---------------- 2. character line: a curve drawn along the body ----------------
@tool('shape')
def polyline_dist(P, pts):
    """Distance from every point to a polyline through pts (list of 3D points)."""
    pts = np.asarray(pts, float); best = np.full(len(P), 1e9)
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]; ab = b - a
        t = clamp(vdot(P - a[None], np.broadcast_to(ab, P.shape)) / max(float(ab @ ab), 1e-9))
        q = a[None] + t[:, None] * ab[None]
        best = np.minimum(best, vlen(P - q))
    return best


@tool('shape')
def character_line(d, P, pts, width=0.022, depth=0.006, lift=0.0, gate=None, profile=2.0, project=None):
    """Cut or raise the surface along a curve. depth>0 cuts a groove, lift>0 raises a ridge.
    project='xz'|'xy'|'yz' measures the distance in that view plane only, so a line drawn in a
    side or plan view cuts the whole flank it crosses. profile: 2 = soft, 6 = tight."""
    if project is not None:
        ax = {'xy': (0, 1), 'xz': (0, 2), 'yz': (1, 2)}[project]
        t = polyline_dist(P[:, list(ax)], [tuple(pt[i] for i in ax) for pt in pts]) / max(width, 1e-6)
    else:
        t = polyline_dist(P, pts) / max(width, 1e-6)
    prof = np.exp(-np.abs(t) ** profile)
    if gate is not None: prof = prof * gate
    return d + depth * prof - lift * prof


# ---------------- 3. dome and recess: bulge with a sharp rim, pocket with a frame ----------------
def _axis_uv(P, c, axis):
    c = np.asarray(c, float)
    q = P - c
    if axis == 'z': u, v, w = q[:, 0], q[:, 1], q[:, 2]
    elif axis == 'y': u, v, w = q[:, 0], q[:, 2], q[:, 1]
    else: u, v, w = q[:, 1], q[:, 2], q[:, 0]
    return u, v, w


@tool('shape')
def dome(d, P, c, radii, height, axis='z', power=4.0, rim=0.012, rim_h=0.0035):
    """Raised bulge inside a superellipse footprint, with a rim crease so the edge stays sharp.
    radii are the two footprint half-sizes; height is how far it rises."""
    u, v, w = _axis_uv(P, c, axis)
    ru, rv = radii
    rho = (np.abs(u / ru) ** power + np.abs(v / rv) ** power) ** (1.0 / power)
    inside = clamp(1.0 - rho)
    cap = height * inside ** 1.35
    out = d - cap
    out = out + rim_h * np.exp(-((rho - 1.0) / max(rim, 1e-6)) ** 2)      # rim crease
    return out




# ---------------- 4. blade cut: angled thin prism with a sharp tip ----------------


# ---------------- 5. plan view: width, taper and corner shape from above ----------------
@tool('shape')
def plan_clamp(d, P, wcurve, zlo=-1.0, zhi=4.0, corner=0.05, side_power=6.0):
    """Control the body in plan, independent of the side profile: the half-width must follow
    wcurve(x) between zlo and zhi. corner rounds the plan corner so it is not a wall."""
    w = wcurve(P[:, 0])
    lim = (np.abs(P[:, 1]) / np.maximum(w, 1e-6)) ** side_power
    gate = smoothstep(zlo - 0.02, zlo + 0.02, P[:, 2]) * (1.0 - smoothstep(zhi - 0.02, zhi + 0.02, P[:, 2]))
    lim = (lim - 1.0) * np.maximum(w, 1e-6) * 0.5 * gate
    return smax_safe(d, lim, corner)


# ---------------- 6. multi-spoke wheel ----------------
@tool('shape')
def spoked_wheel(P, c, rim_r=0.235, tyre_w=0.10, n=5, split=2, dish=0.022,
                 lip=0.014, hub_r=0.062, spoke_w=0.030, axis='y', face=0.088):
    """Any radial part: rim barrel, lip, hub and n spokes each split into `split` branches,
    with a dish depth. Everything is set by parameters, nothing is car specific."""
    c = np.asarray(c, float)
    u, v, w = _axis_uv(P, c, axis)          # w along the axle
    rad = np.sqrt(u * u + v * v); ang = np.arctan2(v, u)
    barrel = np.maximum(np.abs(rad - rim_r) - 0.012, np.abs(w) - tyre_w)
    lipr = np.maximum(np.abs(rad - rim_r + lip) - 0.008, np.abs(w - face * 0.92) - 0.010)
    hub = np.maximum(rad - hub_r, np.abs(w - face * 0.55) - 0.022)
    # spokes: fold the angle into one sector, then a Y split into `split` branches
    sec = 2 * np.pi / max(n, 1)
    a = np.mod(ang + sec * 0.5, sec) - sec * 0.5
    off = (np.arange(split) - (split - 1) / 2.0) * (spoke_w * 0.9)
    spoke = np.full(len(P), 1e9)
    for o in off:
        aa = a - np.arctan2(o, np.maximum(rad, 1e-6))
        half = spoke_w * 0.5 * (1.0 - 0.55 * clamp(rad / max(rim_r, 1e-6)))
        depth_at = face * (1.0 - dish * (rad / max(rim_r, 1e-6)) ** 2)
        sp = np.maximum(np.abs(rad * np.sin(aa)) - half, np.abs(w - depth_at) - 0.014)
        sp = np.maximum(sp, 0.055 - rad)                     # stop at the hub
        spoke = np.minimum(spoke, sp)
    return np.minimum(np.minimum(barrel, lipr), np.minimum(hub, spoke))


# ---------------- 7. curved glass: raked canopy with tumblehome ----------------


# ---------------- 8. lip and sill: thin flat blades ----------------


