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


@tool('shape')
def chamfer_edge(d, P, n, offset, width=0.01, depth=0.004, sign=1.0):
    """Chamfer along a plane edge: a V band cut into the surface just inside the edge
    where the plane n.P = offset meets the body. Keeps the edge sharp but not razor thin."""
    s = sign * (vdot(P, np.array(n, float)[None]) - offset)
    prof = clamp(1.0 - np.abs(s + width) / max(width, 1e-6))
    return d + depth * prof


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


@tool('shape')
def recess_frame(d, P, c, radii, depth, axis='z', power=4.0, frame=0.012, frame_h=0.004):
    """Sunken pocket with a raised frame around it: grille bezels, vents, lamp wells."""
    u, v, w = _axis_uv(P, c, axis)
    ru, rv = radii
    rho = (np.abs(u / ru) ** power + np.abs(v / rv) ** power) ** (1.0 / power)
    pocket = depth * clamp(1.0 - rho)
    out = d + pocket
    out = out - frame_h * np.exp(-((rho - 1.0 - frame / ru) / max(frame * 0.8, 1e-6)) ** 2)
    return out


# ---------------- 4. blade cut: angled thin prism with a sharp tip ----------------
@tool('shape')
def blade_cut(d, P, c, normal, dirv, length, width, depth, tip=0.35):
    """Thin angled prism cut with a sharp tip: lamps, intakes, vent slots.
    normal points out of the surface, dirv runs along the blade, length is half-length."""
    c = np.asarray(c, float)
    n = vnorm(np.asarray(normal, float)[None])[0]; dv = vnorm(np.asarray(dirv, float)[None])[0]
    side = np.cross(n, dv); side /= max(np.linalg.norm(side), 1e-9)
    s = vdot(P - c[None], np.broadcast_to(n, P.shape))
    t = vdot(P - c[None], np.broadcast_to(dv, P.shape))
    w = vdot(P - c[None], np.broadcast_to(side, P.shape))
    tri = clamp((length * (1.0 - tip) - np.abs(t)) / max(length * tip, 1e-6))
    cut = np.maximum(s - depth * tri, np.abs(w) - width * (0.35 + 0.65 * tri))
    return smax_safe(d, -cut, 0.0015)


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
@tool('shape')
def canopy_shell(P, x_front, x_rear, z_belt, z_roof, w_belt, w_roof, tumble=0.10,
                 rake_front=0.35, rake_rear=0.55, thick=0.008, roof_flat=0.35):
    """A curved, raked glasshouse: the belt line and roof line are separate widths, the sides
    lean in (tumblehome), the front and rear edges are raked. Returns a thin shell."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    t = clamp((z - z_belt) / max(z_roof - z_belt, 1e-6))          # 0 at belt, 1 at roof
    w = w_belt + (w_roof - w_belt) * t - tumble * t * t            # tumblehome
    zf = z_roof - (z_roof - z_belt) * 0.0
    xf = x_front - rake_front * (z_roof - z) / max(z_roof - z_belt, 1e-6) * (z_roof - z_belt)
    xr = x_rear + rake_rear * (z_roof - z) / max(z_roof - z_belt, 1e-6) * (z_roof - z_belt)
    flat = np.maximum(np.abs(z - z_roof) - roof_flat * 0.0, 0.0)
    outer = np.maximum(np.abs(y) - w, np.maximum(x - xf, xr - x))
    outer = np.maximum(outer, np.maximum(z_belt - z, z - z_roof))
    inner = np.maximum(np.abs(y) - (w - thick), np.maximum(x - (xf - thick), (xr + thick) - x))
    inner = np.maximum(inner, np.maximum(z_belt + thick - z, z - (z_roof - thick)))
    return np.maximum(outer, -inner)


# ---------------- 8. lip and sill: thin flat blades ----------------
@tool('shape')
def lip_blade(P, c, size, tilt=0.0, tilt_axis='y'):
    """Thin flat blade: splitter, side skirt, edge lip. tilt is in radians about tilt_axis."""
    q = P - np.asarray(c, float)[None]
    ca, sa = np.cos(tilt), np.sin(tilt)
    if tilt_axis == 'y': u, v, w = q[:, 0] * ca + q[:, 2] * sa, q[:, 1], -q[:, 0] * sa + q[:, 2] * ca
    elif tilt_axis == 'x': u, v, w = q[:, 0], q[:, 1] * ca + q[:, 2] * sa, -q[:, 1] * sa + q[:, 2] * ca
    else: u, v, w = q[:, 0] * ca - q[:, 1] * sa, q[:, 0] * sa + q[:, 1] * ca, q[:, 2]
    hx, hy, hz = size
    return np.maximum(np.abs(u) - hx, np.maximum(np.abs(v) - hy, np.abs(w) - hz))


@tool('shape')
def blade_sweep(P, pts, half_h, half_t, taper=0.0, axis='z'):
    """A thin blade swept along a polyline (skirt, splitter edge, window trim)."""
    d_line = polyline_dist(P, pts)
    k = np.linspace(0.0, 1.0, len(pts))
    prof = half_h * (1.0 - taper * k.mean())
    return np.maximum(d_line - half_t, np.abs(P[:, 2] - np.mean(np.array(pts)[:, 2])) - prof)
