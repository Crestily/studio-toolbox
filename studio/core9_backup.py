"""core9 = the 95-tool r3 core plus the structure/look tools added after r3.

The r3 core (core.py) came back intact from the restore zip. The post-r3 additions were
rebuilt here as a thin layer so scenes written against core9 keep working. Tools recovered
verbatim from the transcript are marked (recovered); the rest are reimplementations of the
same general idea, listed in LOG.md.
"""
from core import *   # noqa: F401,F403
import numpy as np
from core import tool, clamp, smoothstep, V3


@tool('math')
def smin_safe(a, b, k=0.02):
    """Polynomial smooth minimum that never returns NaN and never exceeds min(a,b)."""
    k = max(float(k), 1e-6)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


@tool('math')
def smax_safe(a, b, k=0.02):
    """Smooth maximum, mirror of smin_safe."""
    return -smin_safe(-a, -b, k)


@tool('shape')
def subtract_shape(a, b):
    """Boolean subtract of two distance arrays (kept for scenes written against it)."""
    return np.maximum(a, -b)


@tool('op')
def plan_taper_above(d, P, z0, z1, w0, w1, corner=0.05):
    """Narrow a body above a height so the sides lean in: half-width goes w0 at z0 to w1 at z1
    and stays w1 above. General: tapered cabin, hood crown, roof."""
    t = clamp((P[:, 2] - z0) / max(z1 - z0, 1e-6), 0.0, 1.0)
    w = w0 + (w1 - w0) * t
    return smax_safe(d, np.abs(P[:, 1]) - w, corner)


@tool('shape')
def skin_inset(d, P, shape, depth=0.010, corner=0.002):
    """Cut a shallow recess by removing a skin layer `depth` thick inside `shape`; depth stays even
    on curved panels. General: window recess, panel step, badge seat."""
    layer = np.maximum(d, -d - depth)
    return smax_safe(d, -np.maximum(layer, shape), corner)


@tool('op')
def opening_lip(d, P, c, r, lip_w=0.020, amount=0.012, y_in=0.78, axis='y'):
    """Roll a raised lip around a circular opening in a skin (wheel arch, vent, filler)."""
    if axis == 'y':
        rho = np.hypot(P[:, 0] - c[0], P[:, 2] - c[1]); ay = np.abs(P[:, 1])
    else:
        rho = np.hypot(P[:, 1] - c[1], P[:, 2] - c[2]); ay = np.abs(P[:, 0])
    band = np.exp(-((rho - r - lip_w * 0.5) / max(lip_w * 0.5, 1e-6)) ** 2) * smoothstep(y_in, y_in + 0.08, ay)
    return d - amount * band


@tool('shape')
def wrapped_cut(d, P, pts, width=0.022, depth=0.035, taper=0.30, corner=0.002):
    """Cut a slot that follows a 3D polyline so it can wrap round a corner; removes a skin layer only."""
    pts = np.asarray(pts, float)
    seg = np.diff(pts, axis=0); L = np.linalg.norm(seg, axis=1)
    cum = np.concatenate([[0.0], np.cumsum(L)]); total = float(cum[-1])
    best = np.full(len(P), 1e9); tbest = np.zeros(len(P))
    for i in range(len(pts) - 1):
        a, ab = pts[i], seg[i]
        t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        q = a + t[:, None] * ab
        dist = np.linalg.norm(P - q, axis=1)
        m = dist < best
        best = np.where(m, dist, best); tbest = np.where(m, cum[i] + t * L[i], tbest)
    tf = clamp(np.minimum(tbest, total - tbest) / max(taper, 1e-6))
    w = width * (0.40 + 0.60 * tf)
    layer = np.maximum(d, -d - depth * tf)
    return smax_safe(d, -np.maximum(layer, best - w), corner)


# ================= reimplemented post-r3 tools (names from LOG.md) =================
@tool('math')
def polyline_dist(P, pts, return_t=False):
    """Distance from every point to a 3D polyline, plus the arc-length parameter of the closest point.
    General: any trim line, character line, gap or weld seam."""
    pts = np.asarray(pts, float)
    seg = np.diff(pts, axis=0); L = np.linalg.norm(seg, axis=1)
    cum = np.concatenate([[0.0], np.cumsum(L)])
    best = np.full(len(P), 1e9); tb = np.zeros(len(P))
    for i in range(len(pts) - 1):
        a, ab = pts[i], seg[i]
        t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        q = a + t[:, None] * ab
        dist = np.linalg.norm(P - q, axis=1)
        m = dist < best
        best = np.where(m, dist, best); tb = np.where(m, cum[i] + t * L[i], tb)
    return (best, tb) if return_t else best


@tool('shape')
def character_line(d, P, pts, width=0.008, depth=0.006, taper=0.06, corner=0.001,
                   gate=None, project=None, profile=2.0):
    """A crisp groove along a 3D polyline that fades out at both ends. `project='xz'` measures the
    line in the x-z plane only, so one line serves both sides of a body; `gate` masks where it acts.
    General: body character lines, belt lines, shut lines, any drawn crease on a surface."""
    pts = np.asarray(pts, float)
    Q = P
    if project == 'xz':
        Q = P.copy(); Q[:, 1] = 0.0
        pts = pts.copy(); pts[:, 1] = 0.0
    dist, t = polyline_dist(Q, pts, True)
    total = float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1)))
    tf = clamp(np.minimum(t, total - t) / max(taper, 1e-6))
    g = 1.0 if gate is None else np.clip(np.asarray(gate, float), 0.0, 1.0)
    dep = depth * tf * g
    layer = np.maximum(d, -d - dep)
    band = np.maximum(layer, dist - width * (0.35 + 0.65 * tf) * (0.6 + 0.4 * g))
    return smax_safe(d, -band, corner)


@tool('op')
def crease_join(a, b, k=0.006):
    """Union two shapes with a tight fillet, so the join reads as a pressed crease rather than a soft
    blend. Small k = sharp join (a panel standing proud), large k = melted join."""
    return smin_safe(a, b, k)


@tool('op')
def chamfer_edge(d, P, n, p, width=0.010, corner=0.001):
    """Cut a flat chamfer of `width` along the edge where plane (n, p) meets the body."""
    n = np.asarray(n, float); n = n / max(np.linalg.norm(n), 1e-9)
    plane = (P - np.asarray(p, float)) @ n
    # bevel: cut with the plane moved in by width, then round the new edge with a small fillet
    return smax_safe(d, -(plane - width), corner)


@tool('shape')
def dome(d, P, c, r, h=0.020, axis='z', corner=0.004):
    """Raise a soft dome (power bulge, boss, blister) of radius r and height h at plan point c."""
    c = np.asarray(c, float)
    if axis == 'z':
        u, v = P[:, 0] - c[0], P[:, 1] - c[1]
    elif axis == 'y':
        u, v = P[:, 0] - c[0], P[:, 2] - c[1]
    else:
        u, v = P[:, 1] - c[1], P[:, 2] - c[2]
    q = (u * u + v * v) / max(r * r, 1e-12)
    bump = h * np.maximum(0.0, 1.0 - q)
    return smin_safe(d, d - bump, corner)


@tool('op')
def plan_clamp(d, P, wcurve, lo=None, hi=None, axis='x', corner=0.030):
    """Clamp a body's half-width in plan view to a width curve evaluated along `axis` (clipped to
    [lo, hi]). General: nose taper, waist, any body that must narrow seen from above."""
    ai = {'x': 0, 'y': 1}[axis]
    u = P[:, ai]
    if lo is not None:
        u = np.clip(u, lo, hi)
    w = wcurve(u) if callable(wcurve) else np.full(len(P), float(wcurve))
    return smax_safe(d, np.abs(P[:, 1]) - w, corner)


@tool('shape')
def panel_gap(d, P, pts, width=0.0022, depth=0.004, corner=0.0006, gate=None, project=None):
    """A thin shut line: a shallow near-zero-width slot along a polyline (door, hood, fuel flap)."""
    return character_line(d, P, pts, width=width, depth=depth, taper=0.02, corner=corner,
                          gate=gate, project=project)


@tool('shape')
def fender_flare(d, P, c, r, amount=0.05, corner=0.01):
    """Bulge the outer skin outward around a wheel arch centre: a smooth flare that dies out by r."""
    c = np.asarray(c, float)
    rho = np.hypot(P[:, 0] - c[0], P[:, 2] - c[1])
    w = np.maximum(0.0, 1.0 - (rho / max(r, 1e-6)) ** 2)
    side = smoothstep(0.30, 0.75, np.abs(P[:, 1]) / max(float(np.abs(P[:, 1]).max()), 1e-6))
    return d - amount * w * side


@tool('shape')
def spoked_wheel(P, c, rim_r=0.340, tyre_w=0.260, n=5, split=2, dish=0.020, lip=0.014,
                 hub_r=0.070, spoke_w=0.030, axis='y', face=0.055):
    """A wheel: barrel and rim lip, hub, and n spokes that may each be split into thin pairs
    (`split`), dished toward the inside by `dish`. General: any spoked wheel, fan or turbine."""
    c = np.asarray(c, float)
    ai = {'x': 0, 'y': 1, 'z': 2}[axis]
    o1, o2 = [i for i in range(3) if i != ai]
    u = P[:, o1] - c[o1]; v = P[:, o2] - c[o2]; ax = P[:, ai] - c[ai]
    rad = np.hypot(u, v)
    barrel = np.maximum(np.abs(rad - rim_r) - lip, np.abs(ax) - tyre_w * 0.5)
    lipring = np.maximum(np.abs(rad - (rim_r - lip)) - lip * 0.7, np.abs(ax - face) - lip)
    hub = np.maximum(rad - hub_r, np.abs(ax - face * 0.8) - face * 0.45)
    th = np.arctan2(v, u) % (2 * np.pi / n)
    th = np.minimum(th, 2 * np.pi / n - th)
    across = rad * np.sin(th)
    sep = spoke_w * 0.95 if split > 1 else 0.0
    w = spoke_w * 0.5
    spoke = np.maximum(np.abs(across - sep) - w, rad - (rim_r - lip * 1.5))
    spoke = np.maximum(spoke, hub_r * 0.55 - rad)
    spoke = np.maximum(spoke, np.abs(ax - (face - dish * np.clip(rad / max(rim_r, 1e-6), 0, 1))) - face * 0.22)
    return np.minimum(np.minimum(barrel, lipring), np.minimum(hub, spoke))


@tool('op')
def rake(d, P, x0, z0, amount=0.10, sign=1, corner=0.020):
    """Lean a body's end face back: above z0 the face moves in by `amount` per metre of height.
    sign=+1 for the front face (x grows toward it), -1 for the tail. General: windscreen rake,
    tailgate lean, any raked end."""
    plane = sign * (P[:, 0] - x0) + amount * np.maximum(P[:, 2] - z0, 0.0)
    return smax_safe(d, plane, corner)


@tool('material')
def tinted_glass(color=(0.010, 0.012, 0.014), rough=0.03, coat=True, interior=None):
    """Dark automotive glass: a tinted dielectric with an optional clear coat and optional interior
    blobs seen through it (seats, dash). General: any tinted glazing."""
    return glass(tint=color, rough=rough, coat=coat, interior=interior)


class Lights3:
    """Light rig that also accepts 7-item softboxes (the 7th is kept as an unused tag), so scenes
    written against the later rig keep loading. Same math as core.Lights."""

    def __init__(self, boxes, ambient=0.03, floor=0.015):
        norm = [tuple(b[:6]) for b in boxes]
        self._inner = Lights(norm, ambient=ambient, floor=floor)
        self.boxes = boxes

    def __getattr__(self, k):
        return getattr(self._inner, k)


@tool('shape')
def section_loft(P, lo, hi, top, bottom, wb, ws, szc, wr, cap_h=0.14, lean=1.0, roof_r=0.075,
                 crown=0.035, drop=0.03, corner=0.010):
    """Sweep a rounded section along x from a top curve, a bottom curve and two half-width curves:
    `wb` at the belt (z = szc) and `ws` at the shoulder, `lean` = how fast the section narrows above
    the belt (tumblehome), `wr` the plan corner radius, `roof_r` the roof edge radius, `crown` the
    roof crown, `cap_h`/`drop` the cap height and end fall-off. General: any lofted body whose upper
    section leans in, which a plain rounded-box loft cannot do."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    zt = top(x) + drop * (1.0 - smoothstep(lo + 0.05, lo + 0.60, x)) + drop * smoothstep(hi - 0.60, hi - 0.05, x)
    zb = bottom(x)
    belt = wb(x); sh = ws(x); r = np.minimum(wr(x), 0.30)
    zc0 = szc(x) if callable(szc) else np.full(len(x), float(szc))
    t = clamp((z - zb) / np.maximum(zt - zb, 1e-6))
    tb = clamp((zc0 - zb) / np.maximum(zt - zb, 1e-6))
    above = clamp((t - tb) / np.maximum(1.0 - tb, 1e-6))
    below = clamp((tb - t) / np.maximum(tb, 1e-6))
    w = belt * (1.0 - 0.10 * below) + (sh - belt) * above ** max(lean, 1e-3)
    zc = zt + crown * np.exp(-(np.abs(y) / np.maximum(sh, 1e-6)) ** 2)
    qy = np.abs(y) - np.maximum(w - r, 1e-6)
    qz = np.maximum(z - (zc - r), (zb + r) - z)
    d = np.hypot(np.maximum(qy, 0.0), np.maximum(qz, 0.0)) + np.minimum(np.maximum(qy, qz), 0.0) - r
    d = np.maximum(d, np.maximum(lo - x, x - hi))
    if roof_r:
        d = np.minimum(d, np.maximum(d + roof_r * 0.5, np.abs(z - zc) - cap_h) - roof_r * 0.5)
    return d


@tool('shape')
def canopy_shell(P, x0, x1, z0, z1, w0, w1, t=0.020, n=2.6, axis='x'):
    """A hollow tapered cabin shell: the greenhouse volume hollowed by `t`, so it reads as a frame
    whose window openings are cut later. General: any canopy, cockpit tub, visor frame."""
    ai, wi, hi = {'x': (0, 1, 2), 'y': (1, 0, 2), 'z': (2, 0, 1)}[axis]
    u, v, w = P[:, ai], P[:, wi], P[:, hi]
    tf = clamp((u - x0) / max(x1 - x0, 1e-6), 0.0, 1.0)
    hv = 0.5 * (w1 + (w0 - w1) * tf)
    hu = 0.5 * (z1 - z0) * (0.60 + 0.40 * np.sin(np.pi * tf) ** 0.5)
    zc = 0.5 * (z0 + z1)
    r = np.minimum(np.minimum(hv, hu) * 0.55, 0.10)
    qv = np.abs(v) - np.maximum(hv - r, 1e-6)
    qw = np.abs(w - zc) - np.maximum(hu - r, 1e-6)
    outer = np.hypot(np.maximum(qv, 0.0), np.maximum(qw, 0.0)) + np.minimum(np.maximum(qv, qw), 0.0) - r
    outer = np.maximum(outer, np.abs(u - 0.5 * (x0 + x1)) - 0.5 * (x1 - x0))
    return shell(outer, t)


@tool('shape')
def recess_frame(d, P, shape, depth=0.012, border=0.018, corner=0.002):
    """Recess only a frame-shaped band of a surface: where `shape` sits within `border` of its own
    edge. General: grille surrounds, badge seats, recessed panels with a raised rim."""
    band = np.maximum(shape, -(shape + border))
    return skin_inset(d, P, band, depth, corner)


@tool('op')
def blade_cut(d, P, n, offset, width=0.020, depth=0.030, gate=None, corner=0.002):
    """Cut a thin blade-shaped slot along a plane (lamp blades, vent slats). Only a skin layer of
    `depth` is removed, so it can never tunnel through a body."""
    n = np.asarray(n, float); n = n / max(np.linalg.norm(n), 1e-9)
    dist = (P - np.asarray(offset, float)) @ n
    layer = np.maximum(d, -d - depth)
    slot = np.abs(dist) - width * 0.5
    if gate is not None:
        slot = np.maximum(slot, -np.asarray(gate, float) * 1e3)
    return smax_safe(d, -np.maximum(layer, slot), corner)


@tool('shape')
def lip_blade(P, pts, thick=0.014, height=0.030, z_base=None, taper=0.05):
    """A thin upright blade that follows a plan polyline: splitter lip, spoiler lip, gutter."""
    pts = np.asarray(pts, float)
    plan = pts.copy(); plan[:, 2] = 0.0
    q = P.copy(); q[:, 2] = 0.0
    dist = polyline_dist(q, plan)
    z0 = float(pts[:, 2].min()) if z_base is None else float(z_base)
    return np.maximum(dist - thick * 0.5, np.maximum(z0 - P[:, 2], P[:, 2] - (z0 + height)))
