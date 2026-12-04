# Archived: only wrappers over core ops, called by no scene. Needs the core imports to run.

# ARCHIVED from core/core9.py: wrapper: intersect of two lofts
@tool('shape')
def view_solid(P, side_pts, top_pts, side_plane='xz', top_plane='xy'):
    """Shape from two curves: a side-view profile intersected with a top-view outline.
    Two views cut against each other give a wide flat face with sharp corners, not a dome."""
    return np.maximum(polygon_prism(P, side_pts, side_plane), polygon_prism(P, top_pts, top_plane))

# ARCHIVED from core/core9.py: car wheel-opening wrapper = cut + lip + barrel (cut_plane/subtract + revolve)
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

# ARCHIVED from core/core9.py: wrapper: subtract + bevel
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

# ARCHIVED from core/core9.py: wrapper: recess + shell
@tool('shape')
def flush_glass(d, P, glass, inset=0.004, gap=0.0035, project=None):
    """Sit a glass shell flush: cut a shallow recess the size of the glass plus a gap,
    so the glass drops in with an even surround instead of sitting on top of the body."""
    grown = glass - (inset + gap)
    out = smax_safe(d, -(-grown + 0.0), 0.002)
    return out

# ARCHIVED from core/core8.py: wrapper: groove along a plane
@tool('shape')
def chamfer_edge(d, P, n, offset, width=0.01, depth=0.004, sign=1.0):
    """Chamfer along a plane edge: a V band cut into the surface just inside the edge
    where the plane n.P = offset meets the body. Keeps the edge sharp but not razor thin."""
    s = sign * (vdot(P, np.array(n, float)[None]) - offset)
    prof = clamp(1.0 - np.abs(s + width) / max(width, 1e-6))
    return d + depth * prof

# ARCHIVED from core/core8.py: wrapper: subtract + raised ring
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

# ARCHIVED from core/core8.py: wrapper: a prism cut (polygon_prism + subtract)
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

# ARCHIVED from core/core8.py: car glasshouse wrapper = two lofts intersected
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

# ARCHIVED from core/core8.py: wrapper of swept_sheet / box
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

# ARCHIVED from core/core8.py: wrapper of swept_sheet
@tool('shape')
def blade_sweep(P, pts, half_h, half_t, taper=0.0, axis='z'):
    """A thin blade swept along a polyline (skirt, splitter edge, window trim)."""
    d_line = polyline_dist(P, pts)
    k = np.linspace(0.0, 1.0, len(pts))
    prof = half_h * (1.0 - taper * k.mean())
    return np.maximum(d_line - half_t, np.abs(P[:, 2] - np.mean(np.array(pts)[:, 2])) - prof)

