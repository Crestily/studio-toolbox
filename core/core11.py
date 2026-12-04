# core11: phase 1 (blending, warping, repetition) and phase 2 (general shape tools).
# General: nothing in this file knows about any subject.
from core10 import *
from core8 import _axis_uv
from core import _ax
import numpy as np


# ================= PHASE 1.1  blend profiles =================
def _band(a, b, k):
    """1 inside the join band, 0 outside it, with zero slope at both ends (safe for marching)."""
    u = clamp(1.0 - np.abs(a - b) / max(k, 1e-9))
    return u * u * (3.0 - 2.0 * u)


@tool('op')
def blend(a, b, k=0.05, profile='round', mode='union'):
    """Join two fields with a chosen edge character.
    profile='round'   circular fillet (the classic soft blend)
            'tight'   narrow fillet: a soft edge that still reads crisp
            'sharp'   hard edge, no fillet at all
            'chamfer' 45 degree flat bevel across the join
            'wide'    broad, very soft falloff (cloth, flesh, clouds)
    mode='union' joins a and b, 'subtract' cuts b out of a. Every profile is Lipschitz-safe:
    none of them can move the surface further than k."""
    if mode == 'subtract':
        return -blend(-a, b, k, profile, 'union')
    if profile == 'sharp' or k <= 1e-9:
        return np.minimum(a, b)
    if profile == 'chamfer':
        return np.minimum(np.minimum(a, b), 0.6 * (a + b - k))
    u = _band(a, b, k)
    if profile == 'tight':
        return np.minimum(a, b) - 0.30 * k * u
    if profile == 'wide':
        return np.minimum(a, b) - 0.50 * k * u
    return smin_safe(a, b, k)


@tool('op')
def bound_blend(a, b, k=0.05, bound=None, profile='round', mode='union'):
    """A smooth join that is only allowed where a third field permits it. `bound` is a field with
    the usual sign (negative inside the allowed region): the join rounds off there and goes hard
    everywhere else. This is what stops a smooth union from webbing two limbs together, or from
    rounding an edge you want to keep."""
    hard = np.minimum(a, b) if mode == 'union' else np.maximum(a, -b)
    if bound is None or k <= 1e-9:
        return hard
    soft = blend(a, b, k, profile, mode)
    t = smoothstep(0.0, max(k, 1e-9), -bound)              # 1 deep inside, 0 outside
    return hard + (soft - hard) * t


# ================= PHASE 1.2  domain warps =================
@tool('op')
def warp_twist(P, axis='z', amount=0.0, center=(0, 0, 0)):
    """Twist the query space around an axis: the rotation angle grows with the coordinate along
    the axis (radians per unit). Evaluate any field at the warped points to twist the shape."""
    c = np.asarray(center, float); q = P - c
    i = 'xyz'.index(axis); j, k = [n for n in range(3) if n != i]
    ang = amount * q[:, i]
    ca, sa = np.cos(ang), np.sin(ang)
    out = q.copy()
    out[:, j] = q[:, j] * ca - q[:, k] * sa
    out[:, k] = q[:, j] * sa + q[:, k] * ca
    return out + c


@tool('op')
def warp_bend(P, along='x', toward='z', radius=1.0, center=(0, 0, 0)):
    """Bend the query space into an arc of `radius` in the (along, toward) plane. A straight beam
    comes out curved: hair sweep, cloth drape, a limb that follows a body. Negative radius bends
    the other way."""
    R = float(radius)
    c = np.asarray(center, float); q = P - c
    if abs(R) < 1e-6: return P
    ia, iu = 'xyz'.index(along), 'xyz'.index(toward)
    t, u = q[:, ia], q[:, iu]
    th = t / R
    out = q.copy()
    out[:, ia] = (R - u) * np.sin(th)
    out[:, iu] = R - (R - u) * np.cos(th)
    return out + c


@tool('op')
def warp_taper(P, axis='z', z0=0.0, z1=1.0, s0=1.0, s1=1.0, center=(0.0, 0.0)):
    """Scale the cross-section perpendicular to `axis` by a factor running from s0 at z0 to s1 at
    z1. s>1 widens the shape there, s<1 narrows it. The two numbers in `center` are the axis
    position in the two other coordinates."""
    i = 'xyz'.index(axis); j, k = [n for n in range(3) if n != i]
    t = clamp((P[:, i] - z0) / max(z1 - z0, 1e-9))
    s = s0 + (s1 - s0) * (t * t * (3.0 - 2.0 * t))
    out = P.copy()
    out[:, j] = center[0] + (P[:, j] - center[0]) / np.maximum(s, 1e-6)
    out[:, k] = center[1] + (P[:, k] - center[1]) / np.maximum(s, 1e-6)
    return out


@tool('op')
def warp_taper_scale(P, axis='z', z0=0.0, z1=1.0, s0=1.0, s1=1.0):
    """The distance scale that goes with warp_taper: multiply the warped field by this so a
    narrowed section (s<1) does not overestimate distance and punch holes in the march."""
    i = 'xyz'.index(axis)
    t = clamp((P[:, i] - z0) / max(z1 - z0, 1e-9))
    s = s0 + (s1 - s0) * (t * t * (3.0 - 2.0 * t))
    return np.minimum(s, 1.0)


@tool('op')
def warp_bend_scale(P, toward='z', radius=1.0, center=(0, 0, 0)):
    """The distance scale that goes with warp_bend: multiply the warped field by this."""
    R = float(radius); c = np.asarray(center, float)
    if abs(R) < 1e-6: return np.ones(len(P))
    u = (P - c)[:, 'xyz'.index(toward)]
    return clamp((R - u) / R, 0.0, 1.0)


@tool('op')
def warp_shear(P, axis='z', along='x', amount=0.0, ref=0.0):
    """Shift every point along `along` in proportion to its coordinate on `axis`: a lean, a skew,
    a raked panel. amount is the shift per unit of the axis."""
    i, j = 'xyz'.index(axis), 'xyz'.index(along)
    out = P.copy(); out[:, j] = P[:, j] - amount * (P[:, i] - ref)
    return out


@tool('op')
def warp_chain(*fns):
    """Compose domain warps in order: warp_chain(lambda P: warp_twist(P, 'z', 2.0),
    lambda P: warp_bend(P, radius=0.8)) applied to P gives the combined deformation."""
    def f(P):
        for fn in fns: P = fn(P)
        return P
    return f


# ================= PHASE 1.3  repetition =================
@tool('op')
def repeat(P, cell=(0.1, 0.1, 0.1), count=(1, 1, 1), center=(0, 0, 0), stagger=0.0):
    """Domain repetition with a bounded count: one shape becomes a row, a grid or a lattice.
    cell is the spacing per axis, count how many copies per axis (1 = no repeat). stagger shifts
    alternate rows along the first repeated axis, for brick or scale layouts."""
    c = np.asarray(center, float); q = P - c
    cell = np.asarray(cell, float); count = np.asarray(count, int)
    out = q.copy(); first = None
    for i in range(3):
        if count[i] <= 1 or cell[i] <= 0: continue
        lo = -(count[i] // 2); hi = lo + count[i] - 1
        u = q[:, i].copy()
        if stagger and first is not None: u = u - stagger * (first % 2)
        idx = np.clip(np.floor(u / cell[i] + 0.5), lo, hi)
        out[:, i] = u - idx * cell[i]
        if first is None: first = idx
    return out + c


@tool('op')
def repeat_field(field, cell=(0.1, 1.0, 1.0), count=(1, 1, 1), center=(0, 0, 0),
                 stagger=0.0, margin=0.0):
    """A repeated field that stays bounded: evaluates `field` on the folded space and intersects it
    with the box that holds every copy, so no stray copy appears outside the array."""
    cell = np.asarray(cell, float); count = np.asarray(count, int)
    c = np.asarray(center, float)
    half = np.maximum(cell * np.maximum(count, 1), 1e-6) * 0.5 + margin
    def f(P):
        return np.maximum(field(repeat(P, cell, count, c, stagger)), box(P, c, half, 0.0))
    return f


# ================= PHASE 2.0  a body from a table of sections =================
@tool('shape')
def taper_capsule(P, a, b, r0, r1=None):
    """Round cone from a to b: radius r0 at a, r1 at b. A limb, a finger, a tooth, a strut."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    if r1 is None: r1 = r0
    ab = b - a; L2 = float(ab @ ab)
    if L2 < 1e-12: return vlen(P - a) - max(r0, r1)
    t = clamp(((P - a) @ ab) / L2)
    return vlen(P - (a + t[:, None] * ab)) - (r0 + (r1 - r0) * t)


def _interp_smooth(t, ts, vals, passes=2):
    """Interpolate a station table through a smoothed dense curve, so the body does not crease at
    every station. passes=0 is plain linear interpolation (visible bands at each station)."""
    if passes <= 0 or len(ts) < 3: return np.interp(t, ts, vals)
    n = max(96, 16 * len(ts))
    tt = np.linspace(ts[0], ts[-1], n); vv = np.interp(tt, ts, vals)
    for _ in range(passes):
        vm = np.concatenate([[vv[0]], vv[:-1]]); vp = np.concatenate([vv[1:], [vv[-1]]])
        vv = 0.25 * vm + 0.5 * vv + 0.25 * vp
    return np.interp(t, tt, vv)


@tool('shape')
def loft_sections(P, axis='z', sections=None, power=2.0, cap=0.0, shear=0.0, smooth=2, safety=0.6):
    """A body swept through a table of cross-sections: one lofted torso instead of stacked blobs.
    Each section is (t, u, v, hu, hv): position t along `axis`, centre (u, v) in the two other
    coordinates, half-sizes hu and hv. Between stations the section is a superellipse of exponent
    `power` (2 = ellipse, 4 = rounded box). cap rounds the end rims, shear leans the body."""
    i = 'xyz'.index(axis); j, k = [n for n in range(3) if n != i]
    sec = np.asarray(sections, float)
    sec = sec[np.argsort(sec[:, 0])]
    ts = sec[:, 0]
    t = P[:, i] + shear * (P[:, j] - sec[:, 1].mean())
    cu = _interp_smooth(t, ts, sec[:, 1], smooth)
    cv = _interp_smooth(t, ts, sec[:, 2], smooth)
    hu = _interp_smooth(t, ts, sec[:, 3], smooth)
    hv = _interp_smooth(t, ts, sec[:, 4], smooth)
    du = (P[:, j] - cu) / np.maximum(hu, 1e-6)
    dv = (P[:, k] - cv) / np.maximum(hv, 1e-6)
    pw = _interp_smooth(t, ts, sec[:, 5], smooth) if sec.shape[1] > 5 else np.full(len(P), float(power))
    rho = (np.abs(du) ** pw + np.abs(dv) ** pw) ** (1.0 / np.maximum(pw, 1e-6))
    d = (rho - 1.0) * np.minimum(hu, hv) * safety
    ends = np.maximum(ts[0] - t, t - ts[-1])
    return smax_safe(d, ends, cap) if cap > 0 else np.maximum(d, ends)


# ================= PHASE 2.1  cavity =================
@tool('shape')
def cavity(d, P, c, radii, depth=0.02, axis='z', power=3.0, rim=0.0, rim_h=0.0,
           bevel=0.002, gate=None, tilt=0.0):
    """Hollow a surface: cut an opening with real depth, optionally raise a rim at its edge.
    radii are the opening's two half-sizes, depth how far it goes in, rim the rim width, rim_h its
    height, tilt leans the opening in the plane. One tool for a mouth, a vent, an intake, a scoop,
    a recessed panel. gate (a field, negative inside) limits the cut to part of the surface."""
    u, v, w = _axis_uv(P, np.asarray(c, float), axis)
    if tilt:
        a = np.radians(tilt); ca, sa = np.cos(a), np.sin(a)
        u, w = u * ca - w * sa, u * sa + w * ca
    ru, rv = float(radii[0]), float(radii[1])
    rho = (np.abs(u / ru) ** power + np.abs(v / rv) ** power) ** (1.0 / power)
    s = (rho - 1.0) * min(ru, rv)                       # ~distance to the opening edge
    slot = np.maximum(s, np.maximum(-(w + depth), w - 0.02))
    if gate is not None: slot = np.maximum(slot, gate)
    out = smax_safe(d, -slot, bevel)
    if rim_h > 0:
        band = np.exp(-((s - rim * 0.5) / max(rim * 0.5, 1e-6)) ** 2) * clamp(1.0 - np.abs(w) / 0.05)
        out = out - rim_h * band
    return out


# ================= PHASE 2.2  swept sheet =================
@tool('shape')
def swept_sheet(P, pts, half_w=0.02, half_t=0.004, taper=(1.0, 1.0), twist=0.0,
                up=(0.0, 0.0, 1.0), r=0.0):
    """Sweep a flat section along a curve: hair strands, fins, blades, cloth folds, straps.
    half_w is the sheet's half-width at the start, half_t its half-thickness, taper scales both
    along the sweep (1 = no change), twist turns the section by that many radians over the sweep,
    r rounds the section's long edges. `up` sets which way the sheet's face points."""
    pts = np.asarray(pts, float)
    seg = np.diff(pts, axis=0); L = vlen(seg)
    cum = np.concatenate([[0.0], np.cumsum(L)]); total = max(float(cum[-1]), 1e-9)
    best = np.full(len(P), 1e9); tt = np.zeros(len(P)); Q = np.zeros_like(P); TG = np.zeros_like(P)
    for i in range(len(pts) - 1):
        a, ab = pts[i], seg[i]
        s = clamp(((P - a) @ ab) / max(float(ab @ ab), 1e-12))
        q = a + s[:, None] * ab
        dist = vlen(P - q)
        m = dist < best
        if not m.any(): continue
        best = np.where(m, dist, best); tt = np.where(m, (cum[i] + s * L[i]) / total, tt)
        Q[m] = q[m]; TG[m] = ab / max(float(np.linalg.norm(ab)), 1e-9)
    t = clamp(tt)
    upv = vnorm(np.asarray(up, float)[None])[0]
    side = np.cross(TG, upv[None]); sl = vlen(side)
    alt = np.cross(TG, np.array([1.0, 0.0, 0.0])[None]); al = vlen(alt)          # fallback up
    side = np.where((sl > 1e-3)[:, None], side / np.maximum(sl, 1e-9)[:, None],
                    alt / np.maximum(al, 1e-9)[:, None])
    sl = np.maximum(sl, al)
    face = np.cross(side, TG)
    q = P - Q
    du = vdot(q, side); dv = vdot(q, face); ax = vdot(q, TG)
    sc = taper[0] + (taper[1] - taper[0]) * t
    hw = half_w * sc; ht = half_t * sc
    if twist:
        ang = twist * t; ca, sa = np.cos(ang), np.sin(ang)
        du, dv = du * ca - dv * sa, du * sa + dv * ca
    rr = min(r, 0.49 * float(np.min(hw)))
    q1 = np.abs(du) - np.maximum(hw - rr, 1e-6); q2 = np.abs(dv) - np.maximum(ht - rr, 1e-6)
    d2 = np.sqrt(np.maximum(q1, 0) ** 2 + np.maximum(q2, 0) ** 2) + np.minimum(np.maximum(q1, q2), 0) - rr
    axial = np.abs(ax)
    return np.where(d2 >= 0, np.sqrt(d2 * d2 + axial * axial),
                    np.where(axial <= 1e-9, d2, axial))


# ================= PHASE 2.3  shell offset =================
@tool('shape')
def shell_offset(d, P, thickness=0.01, region=None, rim=0.0, rim_h=0.0, inner=0.0):
    """A layer sitting on a body: the slab between the body's own surface and an outward offset
    `thickness`, trimmed to `region` (a field, negative inside), with an optional raised rim at
    the trim edge. This is how cloth, a panel or a plate reads as sitting on a body instead of
    being painted on it: the silhouette steps at the hem."""
    out = np.maximum(d - thickness, -d - inner)
    if region is None:
        return out
    out = np.maximum(out, region)
    if rim_h > 0:
        wall = np.maximum(np.maximum(np.abs(region) - max(rim, 1e-6), d - rim_h), -(d + thickness))
        out = np.minimum(out, wall)
    return out


# ================= PHASE 2.4  jointed chain =================
@tool('shape')
def jointed_chain(P, pts, radii, k=0.0, crease=0.0, crease_w=0.0):
    """A chain of tapered capsules along a path with per-joint radii: fingers, branches, cables,
    tails. k>0 rounds each joint by that radius; k=0 leaves a hard joint, and crease>0 cuts a
    groove ring of that depth at every interior joint so the joint reads as a knuckle."""
    pts = np.asarray(pts, float); radii = np.asarray(radii, float)
    d = None
    for i in range(len(pts) - 1):
        s = taper_capsule(P, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = s if d is None else (smin_safe(d, s, k) if k > 0 else np.minimum(d, s))
    if crease > 0:
        for i in range(1, len(pts) - 1):
            tv = vnorm((pts[i + 1] - pts[i - 1])[None])[0]
            q = P - pts[i]; a = vdot(q, tv[None]); rad = vlen(q - a[:, None] * tv[None])
            ring = np.maximum(np.abs(a) - max(crease_w, 1e-6), np.abs(rad - radii[i]) - crease)
            d = np.maximum(d, -ring)
    return d


# ================= PHASE 2.5  planar cut =================
@tool('shape')
def planar_cut(d, P, n, offset, gate=None, depth=None, bevel=0.002, side=1.0):
    """Cut a flat facet into a curved surface: intersect the body with the plane n.P = offset,
    limited to `gate` (a field, negative inside the window) and optionally to a slab `depth`
    thick. Brow plane, cheek plane, jaw plane, chamfer: a facet, not a groove."""
    nv = vnorm(np.asarray(n, float)[None])[0]
    s = side * (vdot(P, nv[None]) - offset)
    lim = s if gate is None else np.minimum(s, -gate)
    if depth is not None: lim = np.minimum(lim, depth - s)
    return smax_safe(d, lim, bevel)


# ================= PHASE 2.6  revolve =================
def _poly2d(x, y, pts):
    """Signed distance from points (x,y) to a closed polygon, negative inside."""
    pts = np.asarray(pts, float); n = len(pts)
    d = np.full(len(x), 1e9); inside = np.zeros(len(x), bool)
    for i in range(n):
        a = pts[i]; b = pts[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        wx, wy = x - a[0], y - a[1]
        t = clamp((wx * ex + wy * ey) / max(ex * ex + ey * ey, 1e-12))
        dx, dy = wx - t * ex, wy - t * ey
        d = np.minimum(d, np.sqrt(dx * dx + dy * dy))
        den = ey if abs(ey) > 1e-12 else 1e-12
        cond = ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / den + a[0])
        inside ^= cond
    return np.where(inside, -d, d)


@tool('shape')
def revolve(P, axis='z', c=(0.0, 0.0, 0.0), profile=None, wall=0.0, twist=0.0):
    """A surface of revolution from a profile of (rho, h) points, closed into a solid.
    wall>0 makes it a hollow shell of that thickness. twist adds lobes around the axis (0 = round).
    A bottle, a bowl, a wheel rim, a tapered post: one profile, no stacked discs."""
    a, b, t = _ax(P - np.asarray(c, float), axis)
    rho = np.sqrt(a * a + b * b)
    if twist:
        ang = np.arctan2(b, a) * twist
        rho = rho * (1.0 + 0.06 * np.sin(ang))
    d = _poly2d(rho, t, profile)
    return np.abs(d) - wall if wall > 0 else d


# ================= PHASE 4  two_view_loft =================


# ================= PHASE 5  swept_loft =================
@tool('shape')
def _catmull(arr, u, deriv=False):
    """Catmull-Rom through a table of rows at parameter u (0..len-1), or its derivative in u."""
    arr = np.asarray(arr, float)
    n = len(arr)
    i1 = np.clip(np.floor(u).astype(int), 0, n - 2)
    fv = (u - i1)[:, None]
    a0 = arr[np.clip(i1 - 1, 0, n - 1)]; a1 = arr[i1]
    a2 = arr[np.clip(i1 + 1, 0, n - 1)]; a3 = arr[np.clip(i1 + 2, 0, n - 1)]
    if deriv:
        return 0.5 * ((-a0 + a2) + 2.0 * (2.0 * a0 - 5.0 * a1 + 4.0 * a2 - a3) * fv +
                      3.0 * (-a0 + 3.0 * a1 - 3.0 * a2 + a3) * fv * fv)
    return 0.5 * (2.0 * a1 + (-a0 + a2) * fv + (2.0 * a0 - 5.0 * a1 + 4.0 * a2 - a3) * fv ** 2 +
                  (-a0 + 3.0 * a1 - 3.0 * a2 + a3) * fv ** 3)


def swept_loft(P, stations=None, cap=0.0, safety=0.55, samples=160, dome=(0.0, 0.0)):
    """Sweep a varying cross-section along a 3D path. Each station is
    (t, cx, cy, cz, half_u, half_v, roll_deg, power): the centre on the path, the two half-sizes of
    the section in the plane perpendicular to the path, its roll about the path, and the section
    exponent. Between stations every value interpolates on a smooth spline, so a limb can be round
    at the shoulder, swelled at the bicep and flat at the wrist in one continuous surface.
    General: any form that runs along a curve with a section that changes as it goes."""
    st = np.asarray(stations, float)
    C = st[:, 1:4]
    Q = st[:, 4:8].copy()
    Q[:, 3] = np.maximum(Q[:, 3], 1.2)
    n = len(st)
    # Sample the path at even distances along it, not at even steps of the station index: the
    # sections then change at a steady rate along the surface, and the field has no ripple where
    # one sample hands over to the next.
    uf = np.linspace(0.0, n - 1.0, 401)
    DSf = _catmull(C, uf)
    cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(DSf, axis=0), axis=1))])
    tot = max(cum[-1], 1e-6)
    ut = np.interp(np.linspace(0.0, tot, samples), cum, uf)
    DS = _catmull(C, ut)
    DQ = _catmull(Q, ut)
    DQ[:, 0] = np.maximum(DQ[:, 0], 1e-3)
    DQ[:, 1] = np.maximum(DQ[:, 1], 1e-3)
    DT = _catmull(C, ut, deriv=True)
    DT = DT / np.maximum(np.linalg.norm(DT, axis=1), 1e-9)[:, None]
    h = tot / (samples - 1.0)
    # nearest sample, then the position along the path between the samples either side of it, so the
    # field stays continuous where the nearest sample changes
    j = np.argmin((DS * DS).sum(1)[None, :] - 2.0 * (P @ DS.T), axis=1)
    off = np.einsum('ij,ij->i', P - DS[j], DT[j]) / h
    s = np.clip(j + np.clip(off, -0.5, 0.5), 0.0, samples - 1.0)
    # the spline runs through the arc-length knots themselves, so the path parameter and the shape
    # parameter are the same number: one rate all the way along, and no crease where knots hand over
    cp = _catmull(DS, s)
    T = _catmull(DS, s, deriv=True)
    T = T / np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]
    QQ = _catmull(DQ, s)
    HU = np.maximum(QQ[:, 0], 1e-3); HV = np.maximum(QQ[:, 1], 1e-3)
    RL, PW = np.radians(QQ[:, 2]), np.maximum(QQ[:, 3], 1.2)
    ref = np.where((np.abs(T[:, 2]) > 0.9)[:, None], np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]))
    uu = np.cross(ref, T)
    uu = uu / np.maximum(np.linalg.norm(uu, axis=1), 1e-9)[:, None]
    vv = np.cross(T, uu)
    ca, sa = np.cos(RL), np.sin(RL)
    U = uu * ca[:, None] + vv * sa[:, None]
    V = -uu * sa[:, None] + vv * ca[:, None]
    r = P - cp
    cu = np.einsum('ij,ij->i', r, U)
    cv = np.einsum('ij,ij->i', r, V)
    rho = (np.abs(cu / HU) ** PW + np.abs(cv / HV) ** PW) ** (1.0 / PW)
    d = (rho - 1.0) * np.minimum(HU, HV) * safety
    e0 = C[1] - C[0]
    e0 = e0 / max(np.linalg.norm(e0), 1e-9)
    e1 = C[-1] - C[-2]
    e1 = e1 / max(np.linalg.norm(e1), 1e-9)
    dome = np.broadcast_to(np.asarray(dome, float), (2,))
    r0 = dome[0] * min(st[0, 4], st[0, 5])
    r1 = dome[1] * min(st[-1, 4], st[-1, 5])
    # past the end plane AND outside the end sphere: the plane cuts the rest of the limb, the sphere
    # rounds the part past the end. The sphere term carries the side field's scale, so the dome meets
    # the side with no crease where the two are tangent.
    e_0 = -((P - C[0]) @ e0)
    e_1 = (P - C[-1]) @ e1
    if r0 > 0: e_0 = np.minimum(e_0, safety * (np.linalg.norm(P - C[0], axis=1) - r0))
    if r1 > 0: e_1 = np.minimum(e_1, safety * (np.linalg.norm(P - C[-1], axis=1) - r1))
    ends = np.maximum(e_0, e_1)
    d = np.maximum(d, ends)
    if cap > 0:
        d = smax_safe(d, ends, cap)
    return d


@tool('shape')
def bound_field(f, centre, radius, margin=0.05):
    """Wrap a field with its own bounding sphere. Far from that sphere the wrapper returns the
    distance to the sphere, which is a true lower bound on the shape, so a scene evaluating many
    parts per ray skips the expensive one instead of paying for it everywhere. The field itself is
    only evaluated inside the sphere, so the bound must enclose the whole shape."""
    c = np.asarray(centre, float)
    r = float(radius)
    m = float(margin)
    def g(P):
        d0 = np.linalg.norm(P - c, axis=1) - r
        near = d0 < m
        if not near.any():
            return d0
        out = d0.copy()
        idx = np.nonzero(near)[0]
        out[idx] = np.maximum(f(P[idx]), d0[idx])
        return out
    g.bound = (c, r)
    return g


@tool('shape')
def sculpt(d, P, ops):
    """Apply a list of soft blobs to a field, in order. One entry is one move a modeller makes:
    {'kind': 'add' | 'cut' | 'ball', 'at': centre, 'size': (half_u, half_v), 'axis': 'x'|'y'|'z',
     'amount': how far the surface moves, 'power', 'rim', 'rim_h', 'soft'}. 'add' raises a plane
    with a crease at its edge (a pectoral, a cheekbone), 'cut' hollows one (a socket, a crease),
    'ball' joins a soft mass (a muscle belly). The list can come from a rig, so the same moves work
    on any subject."""
    out = d
    for op in ops:
        kind = op.get('kind', 'add')
        at = tuple(op['at'])
        size = tuple(op['size'])
        amt = float(op.get('amount', 0.008))
        axis = op.get('axis', 'x')
        power = float(op.get('power', 2.4))
        rim = float(op.get('rim', 0.010))
        rim_h = float(op.get('rim_h', 0.0))
        if kind == 'add':
            out = dome(out, P, at, size, amt, axis=axis, power=power, rim=rim, rim_h=rim_h)
        elif kind == 'cut':
            out = cavity(out, P, at, size, amt, axis=axis, power=power, rim=rim, rim_h=rim_h)
        elif kind == 'ball':
            rr = size if len(size) == 3 else (size[0], size[1], size[1])
            out = blend(out, ellipsoid(P, V3(*at), V3(*rr)), amt)
    return out


# ================= PHASE 3  shape-kind tools, learned from the figure work =================
# Each of these came out of a body part but none of them names one. A section table, a field, a
# blob and a plane are the arguments; a torso, a vase or a branch are all just callers.
_AX = {'x': 0, 'y': 1, 'z': 2}


@tool('shape')
def surface_point(field, axis, u, v, lo=-0.06, hi=0.35, n=600):
    """Where a field crosses zero along one axis at (u, v) in the other two: the outer surface.
    axis 'x' scans x and (u, v) is (y, z); 'y' scans y with (x, z); 'z' scans z with (x, y).
    Returns the outermost crossing, or hi when the ray never leaves the field. Use it to anchor a
    plane, a pocket or a mark on any surface instead of guessing a coordinate."""
    other = {'x': (1, 2), 'y': (0, 2), 'z': (0, 1)}[axis]
    t = np.linspace(lo, hi, n)
    P = np.zeros((n, 3))
    P[:, _AX[axis]] = t
    P[:, other[0]] = u
    P[:, other[1]] = v
    val = field(P)
    idx = np.where((val[:-1] <= 0) & (val[1:] > 0))[0]
    return float(t[idx[-1] + 1]) if len(idx) else float(hi)


@tool('shape')
def grow_sections(stations, t):
    """A section table grown by t metres: same centres, same sweep path, every half size plus t.
    Exact millimetre offset of a table. This is how a garment, a casing or a wall gets its thickness;
    pushing a field out by t only does the same when the field is a true distance field."""
    return [(i, cx, cy, z, hu + t, hv + t, sp, pw) for (i, cx, cy, z, hu, hv, sp, pw) in stations]


@tool('shape')
def bump_sections(stations, bumps):
    """Reshape a section table with smooth bumps along the sweep.
    bumps: [(z0, d_hu, d_hv, width)] adds d * exp(-((z - z0) / width) ** 2) to each half size.
    One entry is a pinch or a swell; a list of them is a profile: a knee, a waist, a lip, a belly."""
    out = []
    for (i, cx, cy, z, hu, hv, sp, pw) in stations:
        a = b = 0.0
        for (z0, d_hu, d_hv, w) in bumps:
            e = np.exp(-((z - z0) / w) ** 2)
            a += d_hu * e
            b += d_hv * e
        out.append((i, cx, cy, z, hu + a, hv + b, sp, pw))
    return out


@tool('shape')
def blend_all(fields, k=0.01):
    """Join a list of fields with one fillet radius, left to right. An empty list gives None."""
    out = None
    for f in fields:
        out = f if out is None else blend(out, f, k)
    return out


@tool('shape')
def cut_plane(d, P, point, normal=(0.0, 0.0, 1.0)):
    """Cut a field with a half space: keep what is behind the plane, remove what is in front of it.
    The removed side is where (p - point) . normal > 0. normal (0, 0, 1) removes everything above
    the plane, (0, 0, -1) removes everything below: a floor, a table top, a water line."""
    n = np.asarray(normal, float)
    n = n / max(np.linalg.norm(n), 1e-9)
    p = np.asarray(point, float)
    return np.maximum(d, (P - p) @ n)


@tool('shape')
def blob_cluster(P, blobs, k=0.02, cut=None):
    """A mass built from ellipsoid blobs joined with one fillet, optionally cut by a plane.
    blobs: [((x, y, z), (rx, ry, rz)), ...]. cut: (point, normal) passed to cut_plane, or None.
    Any lumpy mass: a stone, a fruit, a foot, a shoulder."""
    out = blend_all([ellipsoid(P, V3(*c), V3(*r)) for (c, r) in blobs], k)
    if cut is not None:
        out = cut_plane(out, P, cut[0], cut[1])
    return out


# ================= PHASE 4  pose and strands: general, any chain, any field =================
def _rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    if axis == 'x':
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)
    if axis == 'y':
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


@tool('data')
def bend_chain(points, k, axis, deg):
    """Pose a joint chain: rotate every point after index k about points[k] around a world axis
    ('x', 'y' or 'z'), by deg degrees. Call it once per joint to build a pose: an elbow, a knee, a
    tail, a branch, a crane arm. Returns a new list of 3-vectors; the input is not changed."""
    pts = [np.asarray(p, float) for p in points]
    R = _rot(axis, deg)
    return pts[:k + 1] + [pts[k] + R @ (p - pts[k]) for p in pts[k + 1:]]


@tool('op')
def place_field(f, src, dst, axis=None, deg=0.0):
    """Move a field built at src to dst, optionally turned by deg about a world axis through dst.
    Use it to follow a posed joint with a part that was built upright at the rest position."""
    src = np.asarray(src, float)
    dst = np.asarray(dst, float)
    Ri = _rot(axis, -deg) if axis else np.eye(3)

    def g(P):
        return f((P - dst) @ Ri.T + src)
    return g


@tool('shape')
def strand_fan(centre, radii, n, length, polar=(0.3, 1.2), azimuth=(-3.1, 3.1), lean=(0.0, 0.0, 0.0),
               curl=0.0, seed=7):
    """Roots on an ellipsoid and a curved path off each one: fur, hair, grass, bristles, feathers.
    polar is the angle from the up axis, azimuth is around it (0 faces +x). lean is a world offset
    added to the tip (gravity or wind), curl bends the middle sideways. Returns the
    (root, mid, tip, width_scale, twist, up) rows swept_sheet takes."""
    rng = np.random.default_rng(seed)
    c = np.asarray(centre, float)
    r = np.asarray(radii, float)
    out = []
    for _ in range(n):
        th = rng.uniform(*azimuth)
        ph = rng.uniform(*polar)
        dv = np.array([np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph)])
        root = c + dv * r
        ln = rng.uniform(0.7, 1.2) * length
        tip = root + dv * ln + np.asarray(lean, float)
        mid = root + dv * ln * 0.5 + np.asarray(lean, float) * 0.35
        mid = mid + np.array([0.0, curl * ln * rng.uniform(-1, 1), 0.0])
        T = tip - root
        T = T / max(np.linalg.norm(T), 1e-9)
        up = (1.0, 0.0, 0.0) if abs(T[2]) > 0.80 else (0.0, 0.0, 1.0)
        out.append((tuple(root), tuple(mid), tuple(tip), rng.uniform(0.9, 1.4),
                    rng.uniform(-0.5, 0.5), up))
    return out


@tool('shape')
def offset_sections(stations, profile, axis='y'):
    """Shift the centres of a section table sideways by an amount that depends on height.
    profile: [(z, amount), ...] linearly interpolated, flat beyond the ends. axis 'x' or 'y'.
    An S curve is a spine or a trunk leaning; one bump is a sway; a ramp is a lean. The
    sweep's spline smooths the result."""
    zs = [p[0] for p in profile]
    vs = [p[1] for p in profile]
    out = []
    for (i, cx, cy, z, hu, hv, sp, pw) in stations:
        d = float(np.interp(z, zs, vs))
        out.append((i, cx + (d if axis == 'x' else 0.0), cy + (d if axis == 'y' else 0.0), z, hu, hv, sp, pw))
    return out


@tool('op')
def gather_folds(d, P, anchor, axis, spacing=0.022, amp=0.004, radius=0.07, side=None, warp=0.25):
    """Ridged folds around a point where a surface bunches: a bent elbow, a knee, a cinched waist,
    a gathered cuff, a tied sack. Rings run perpendicular to `axis` through `anchor`, spaced
    `spacing` apart, `amp` high, fading out over `radius`. `side` (a vector from the anchor) keeps
    the folds on the inside of a bend; None gives full rings. `warp` makes the rings wander so
    they do not read as threads on a screw. Keep amp small against spacing: the surface stays
    marchable while amp * 2*pi / spacing is about 1 or less."""
    a = np.asarray(anchor, float)
    ax = np.asarray(axis, float)
    ax = ax / np.linalg.norm(ax)
    r = P - a
    t = r @ ax
    dist = np.linalg.norm(r, axis=1)
    env = np.exp(-(dist / radius) ** 2)
    if side is not None:
        sd = np.asarray(side, float)
        sd = sd / np.linalg.norm(sd)
        cosang = (r @ sd) / np.maximum(dist, 1e-9)
        env = env * clamp((cosang + 0.2) / 0.8)
    wob = warp * spacing * np.sin(6.0 * (r @ np.cross(ax, [0.31, 0.77, 0.55])) / max(radius, 1e-6) * 3.0)
    ridge = 0.5 - 0.5 * np.cos(2 * np.pi * (t + wob) / spacing)
    return d - amp * env * ridge


@tool('shape')
def two_view_loft(P, axis='z', stations=None, cap=0.0, smooth=2, safety=0.6):
    """A body from its two outlines. stations: (t, u_centre, v_centre, half_u, half_v, power)
    along `axis`; half_u is the outline seen down one view, half_v the outline seen down the other,
    and the section exponent varies station by station so a chest can be flat where a waist is round.
    General: any form that has a front outline and a side outline."""
    i = 'xyz'.index(axis)
    j, k = [n for n in range(3) if n != i]
    sec = np.asarray(stations, float)
    sec = sec[np.argsort(sec[:, 0])]
    ts = sec[:, 0]
    t = P[:, i]
    cu = _interp_smooth(t, ts, sec[:, 1], smooth)
    cv = _interp_smooth(t, ts, sec[:, 2], smooth)
    hu = _interp_smooth(t, ts, sec[:, 3], smooth)
    hv = _interp_smooth(t, ts, sec[:, 4], smooth)
    pw = _interp_smooth(t, ts, sec[:, 5], smooth)
    du = (P[:, j] - cu) / np.maximum(hu, 1e-6)
    dv = (P[:, k] - cv) / np.maximum(hv, 1e-6)
    rho = (np.abs(du) ** pw + np.abs(dv) ** pw) ** (1.0 / pw)
    d = (rho - 1.0) * np.minimum(hu, hv) * safety
    ends = np.maximum(ts[0] - t, t - ts[-1])
    return smax_safe(d, ends, cap) if cap > 0 else np.maximum(d, ends)

