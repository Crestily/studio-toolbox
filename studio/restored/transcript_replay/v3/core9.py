

# ---------------- 17. plan taper above a height: tumblehome / cabin lean ----------------
@tool('op')
def plan_taper_above(d, P, z0, z1, w0, w1, corner=0.05):
    """Narrow a body above a height so the sides lean in: the half-width allowed goes from
    w0 at z0 to w1 at z1 and stays w1 above. General: any tapered cabin, hood crown or roof."""
    t = clamp((P[:, 2] - z0) / max(z1 - z0, 1e-6), 0.0, 1.0)
    w = w0 + (w1 - w0) * t
    return smax_safe(d, np.abs(P[:, 1]) - w, corner)


# ---------------- 18. skin inset: a shallow recess that follows the panel's own offset ----------------
@tool('shape')
def skin_inset(d, P, shape, depth=0.010, corner=0.002):
    """Cut a shallow recess into a surface by removing a skin layer `depth` thick inside `shape`.
    Because the layer follows the body's own offset the depth stays even on curved panels.
    General: window recesses, panel steps, badge seats, any flush-fit pocket."""
    layer = np.maximum(d, -d - depth)
    return smax_safe(d, -np.maximum(layer, shape), corner)


# ---------------- 19. opening lip: a rolled edge around a cut opening ----------------
@tool('op')
def opening_lip(d, P, c, r, lip_w=0.020, amount=0.012, y_in=0.78, axis='y'):
    """Roll a raised lip around a circular opening in a skin (wheel arch, vent, filler). The lip sits
    just outside radius r, fades in lip_w, and only acts on the outer skin beyond y_in. General."""
    if axis == 'y':
        rho = np.hypot(P[:, 0] - c[0], P[:, 2] - c[1]); ay = np.abs(P[:, 1])
    else:
        rho = np.hypot(P[:, 1] - c[1], P[:, 2] - c[2]); ay = np.abs(P[:, 0])
    band = np.exp(-((rho - r - lip_w * 0.5) / max(lip_w * 0.5, 1e-6)) ** 2) * smoothstep(y_in, y_in + 0.08, ay)
    return d - amount * band


# ---------------- 20. wrapped cut: a cut that follows a 3D polyline round a corner ----------------
@tool('shape')
def wrapped_cut(d, P, pts, width=0.022, depth=0.035, taper=0.30, corner=0.002):
    """Cut a real slot that follows a 3D polyline, so it can wrap round a corner (lamp blades, vents,
    bumper corners). It removes only a skin layer `depth` thick, so it can never tunnel through the body."""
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
