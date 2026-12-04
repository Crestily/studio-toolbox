# core9: fairing, two-view shapes, arches, panel gaps, deep cuts, flush glass, analysis views.
# General: nothing here knows about cars.
from core8 import *
import numpy as np


# ---------------- 1. fairing: smooth a curve but keep its creases ----------------
@tool('shape')
def fair_curve(pts, passes=1, kink_deg=22.0, strength=0.5):
    """Laplacian fairing of a control polygon that refuses to round off real kinks:
    a vertex whose turn exceeds kink_deg is held fixed, so creases survive smoothing."""
    P = np.asarray(pts, float).copy()
    if len(P) < 3: return P
    for _ in range(passes):
        Q = P.copy()
        for i in range(1, len(P) - 1):
            a, b, c = P[i - 1], P[i], P[i + 1]
            u, v = b - a, c - b
            nu, nv = np.linalg.norm(u), np.linalg.norm(v)
            if nu < 1e-9 or nv < 1e-9: continue
            ang = np.degrees(np.arccos(np.clip((u @ v) / (nu * nv), -1, 1)))
            if ang > kink_deg: continue                       # keep the crease
            Q[i] = b + strength * (0.5 * (a + c) - b)
        P = Q
    return P


@tool('shape')
def curvature_of(sdf, P, e=0.004):
    """Signed mean curvature of an SDF surface at P, from the divergence of the normal.
    Positive = convex bump, negative = concave dip. Use it to find unfair surfaces."""
    def nrm(Q):
        out = np.zeros_like(Q)
        for i in range(3):
            o = np.zeros(3); o[i] = e
            out[:, i] = sdf(Q + o) - sdf(Q - o)
        return out / np.maximum(vlen(out), 1e-9)[:, None]
    N = nrm(P); k = np.zeros(len(P))
    for i in range(3):
        o = np.zeros(3); o[i] = e
        k += (nrm(P + o)[:, i] - nrm(P - o)[:, i]) / (2 * e)
    return k


@tool('light')
def zebra_env(stripes=22, contrast=1.0, base=0.02):
    """A striped environment for reflection checks: zebra bands make surface bumps obvious
    because the reflection lines bend where the surface is unfair."""
    H, W = 256, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    el = (0.5 - yy / H) * np.pi                                   # -pi/2..pi/2
    az = (xx / W) * 2 * np.pi
    band = (np.sin(az * stripes + el * 2.0) > 0).astype(float)
    img = base + contrast * band
    return np.repeat(img[..., None], 3, axis=2)


# ---------------- 2. nose from two curves: side view intersected with top view ----------------
@tool('shape')
def polygon_prism(P, pts, plane='xz', inset=0.0):
    """Convex polygon extruded along the third axis, from a list of 2D points.
    plane picks which two coordinates the polygon lives in; the result is a prism."""
    ax = {'xy': (0, 1), 'xz': (0, 2), 'yz': (1, 2)}[plane]
    q = P[:, list(ax)]
    pts = np.asarray(pts, float)
    d = np.full(len(P), -1e9)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        e = b - a; nrm = np.array([e[1], -e[0]]); nrm /= max(np.linalg.norm(nrm), 1e-9)
        d = np.maximum(d, (q - a[None]) @ nrm + inset)             # inside = all edges negative
    return d


@tool('shape')
def view_solid(P, side_pts, top_pts, side_plane='xz', top_plane='xy'):
    """Shape from two curves: a side-view profile intersected with a top-view outline.
    Two views cut against each other give a wide flat face with sharp corners, not a dome."""
    return np.maximum(polygon_prism(P, side_pts, side_plane), polygon_prism(P, top_pts, top_plane))


# ---------------- 3. arch cutter: wheel opening, lip, inner barrel, flare ----------------
@tool('shape')
def arch_cut(d, P, c, r_open=0.372, r_well=0.352, depth=0.26, lip=0.010, lip_h=0.004,
             flare=0.0, flare_r=(0.372, 0.52), axis='y'):
    """Wheel opening with a rolled lip and an inner barrel. flare>0 raises a fender bulge
    around the opening between flare_r[0] and flare_r[1]."""
    c = np.asarray(c, float)
    u, v, w = _axis_uv(P, c, axis)
    rad = np.sqrt(u * u + v * v)
    out = d
    if flare:
        band = smoothstep(flare_r[0], flare_r[0] + 0.04, rad) * (1.0 - smoothstep(flare_r[1] - 0.10, flare_r[1], rad))
        out = out - flare * band
    opening = np.maximum(rad - r_open, np.abs(w) - depth)
    out = smax_safe(out, -opening, 0.004)                          # clean opening
    ring = np.maximum(np.abs(rad - r_open) - lip, np.abs(np.abs(w) - depth * 0.62) - lip_h)
    out = np.minimum(out, ring)                                    # lip
    barrel = np.maximum(rad - r_well, np.abs(w) - depth * 0.95)
    return np.minimum(out, barrel)


# ---------------- 4. panel gap: a thin even slot along a curve ----------------
@tool('shape')
def panel_gap(d, P, pts, width=0.0035, depth=0.008, project=None, bevel=0.0012, gate=None):
    """Thin even slot cut along a curve: hood, doors, bumper and fender separations.
    project='xz' etc. measures in that view plane so the slot runs over the whole panel edge."""
    if project is not None:
        ax = {'xy': (0, 1), 'xz': (0, 2), 'yz': (1, 2)}[project]
        t = polyline_dist(P[:, list(ax)], [tuple(pt[i] for i in ax) for pt in pts])
    else:
        t = polyline_dist(P, pts)
    prof = clamp((width - t) / max(bevel, 1e-6))                   # flat bottom, small bevel
    if gate is not None: prof = prof * gate
    return d + depth * prof


# ---------------- 5. deep cut: depth, wall angle and bevel ----------------
@tool('shape')
def deep_cut(d, P, c, normal, dirv, length, width, depth, wall=0.22, bevel=0.004, tip=0.35):
    """A real pocket cut, not a sticker: walls lean by `wall`, the rim gets a small bevel,
    the ends taper. Use it for lamps, intakes and grille pockets."""
    c = np.asarray(c, float)
    n = vnorm(np.asarray(normal, float)[None])[0]; dv = vnorm(np.asarray(dirv, float)[None])[0]
    side = np.cross(n, dv); side /= max(np.linalg.norm(side), 1e-9)
    s = vdot(P - c[None], np.broadcast_to(n, P.shape))
    t = vdot(P - c[None], np.broadcast_to(dv, P.shape))
    w = vdot(P - c[None], np.broadcast_to(side, P.shape))
    taper = clamp((length * (1.0 - tip) - np.abs(t)) / max(length * tip, 1e-6))
    wid = width * (0.45 + 0.55 * taper)
    depth_at = depth * taper
    wallf = clamp(1.0 - (s / np.maximum(depth_at, 1e-6)) * wall)     # walls lean inward
    cut = np.maximum(s - depth_at, (np.abs(w) - wid * wallf) * 0.6)
    cut = cut - bevel * np.exp(-((np.abs(w) - wid) / max(bevel, 1e-6)) ** 2)
    return smax_safe(d, -cut, 0.0015)


# ---------------- 6. window surround and flush glass ----------------
@tool('shape')
def flush_glass(d, P, glass, inset=0.004, gap=0.0035, project=None):
    """Sit a glass shell flush: cut a shallow recess the size of the glass plus a gap,
    so the glass drops in with an even surround instead of sitting on top of the body."""
    grown = glass - (inset + gap)
    out = smax_safe(d, -(-grown + 0.0), 0.002)
    return out


# ---------------- 8. reference overlay and contours ----------------
@tool('check')
def silhouette_overlay(a, b, thresh=0.05):
    """Edge overlay of two renders: b's silhouette drawn in red over a, so a shape change
    reads as a line offset instead of two pictures to compare by eye."""
    def sil(x):
        lum = x.mean(-1); m = lum > (lum.max() * 0.06 + thresh)
        e = np.zeros_like(m)
        e[1:, :] |= m[1:, :] != m[:-1, :]; e[:, 1:] |= m[:, 1:] != m[:, :-1]
        return m, e
    ma, ea = sil(a); mb, eb = sil(b)
    out = np.array(a, float).copy()
    out[ea] = out[ea] * 0.35 + np.array([0.2, 0.2, 0.25]) * 0.65
    out[eb] = np.array([0.95, 0.15, 0.12])
    return out


@tool('check')
def contour_lines(img, levels=12, dark=0.45):
    """Contour lines of the image luminance: flat panels show wide spacing, unfair areas
    bunch up, which is how a studio checks a surface."""
    lum = img.mean(-1)
    q = np.floor(lum * levels) / levels
    edge = np.zeros(lum.shape, bool)
    edge[1:, :] |= q[1:, :] != q[:-1, :]; edge[:, 1:] |= q[:, 1:] != q[:, :-1]
    out = np.array(img, float).copy(); out[edge] *= dark
    return out


# --- later general tools, recovered verbatim from the transcript patches (9:25 - 9:47) ---
@tool('shape')
def skin_inset(d, P, shape, depth=0.010, corner=0.002):
    """Cut a shallow recess into a surface by removing a skin layer `depth` thick inside `shape`.
    Because the layer follows the body's own offset the depth stays even on curved panels."""
    layer = np.maximum(d, -d - depth)
    return smax_safe(d, -np.maximum(layer, shape), corner)


@tool('op')
def plan_taper_above(d, P, z0, z1, w0, w1, corner=0.05):
    """Narrow a body above a height so the sides lean in: half-width w0 at z0 to w1 at z1, w1 above."""
    t = clamp((P[:, 2] - z0) / max(z1 - z0, 1e-6), 0.0, 1.0)
    w = w0 + (w1 - w0) * t
    return smax_safe(d, np.abs(P[:, 1]) - w, corner)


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
    """Cut a slot that follows a 3D polyline, so it can wrap round a corner; removes a skin layer only."""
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
