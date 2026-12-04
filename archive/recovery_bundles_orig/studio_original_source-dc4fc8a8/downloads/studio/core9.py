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
