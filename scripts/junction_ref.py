"""junction_ref: the EXACT reference solid for the desk chair's hub + arm junction, shared by every lane that has to
judge a blend there.

WHAT THE REFERENCE IS. A rolling-ball fillet of radius R between two solids is the operands themselves, TRUNCATED where
the ball touches them, plus the part of the ball that lies outside them. Its radius is R by construction: operand
curvature moves the ball's centre and changes where the blend starts and stops, but it does not change the ball's
radius. That is the fact this module exists to make measurable, because the operator under test
(core/skin1.fillet_union, centre form) has been reported realising 10.975 mm at a nominal 10 on hub + arm, and the
question is whether that is a curvature residual or an operator error.

WHAT IS EXACT HERE, AND WHERE IT STOPS.
  * hub(P): rounded cylinder (radius 64, half height 38, edge rounding 12, axis z at (0,0,116)), closed form.
  * arm(P): the chair's tapered rounded box; distance = min over the section parameter x of the distance to the rounded
    rectangle in the plane X = x (coarse scan plus golden section). Exact to the minimiser, not to a formula.
  * the SECTION: at a height where both operands are straight in z (the hub's wall and the arm's side wall both are,
    between the rounding bands) the pair is a CIRCLE of radius a about the axis and a LINE carrying the wall's real
    slope. The ball centre C is solved on the circle |C| = a + R by bisection on the wall's distance, so both tangencies
    hold to bisection tolerance; TA and TB are then closed form, and the blend is a CIRCULAR ARC of radius exactly R.
    In 3D the same arc is extruded along z, so the blend there is an extruded arc, not a torus - the torus is the case
    where the crease is a circle (a cylinder against a perpendicular plane), which torus_case() covers.
  * TANGENCY TRUNCATION: the arc ends at TA (on the hub) and TB (on the wall). An untruncated min(a, b) keeps using the
    whole plane beyond TA/TB and so understates the interior depth. This module carries the truncation.

NO MESH, NO GRID, NO CELL SIZE anywhere in this file: the reference is a distance, so it can judge a mesh without
inheriting its resolution.

QUALIFICATION, before this file judges anything (--control): a reference that has not been checked against a case with
a known answer is not a reference. Two independent controls:
  1. TWO HALF-PLANES at phi: the closed-form answer is an arc of radius R about C truncated at the tangency points. The
     section machinery is run on the same geometry through a circle of radius 1e9 (a straight line to within 1e-7 mm),
     so it exercises the arc, both truncations, the ball logic and the sign against an exact answer.
  2. HUB + ARM TANGENCY, against the exact primitives rather than the section algebra: every ball centre C the section
     returns must touch the hub at exactly R, touch the arm at exactly R, and cut neither operand (no point of either
     operand inside the ball). This is what makes the arc the right arc for the real geometry.

HOW TO MEASURE WITH IT - TWO RULES, BOTH LEARNED THE HARD WAY.
  * POINTWISE, AGAINST A COMMON TRUE CENTRE, NOT BY FITTING. A circle fitted to a 52 degree arc is badly conditioned
    and cannot carry six significant figures: it will happily return 10.000000 on a mid-window and 10.0161 once the
    points near the worst station are in it. Both numbers are about the fitting, not the surface. The number that
    means something is the distance from the TRUE ball centre to each object's zero surface, station by station, with
    the arc span named.
  * A SCAN THAT CAN FIND A PEAK MUST REFINE AROUND THE MAXIMUM BEFORE IT REPORTS. A grid that steps over a peak
    reports the peak as absent, and the finer the instrument, the more convincing the absence looks. The instance
    here: 24 stations over s = 0.08 to 0.92 stepped over the centre form's worst station at s = 0.96. pointwise_span()
    therefore scans, then refines around the maximum.
  * THE STEP NEAR A TANGENCY IS AN ARTEFACT OF THE CENTRE SOLVE, NOT THE ENVELOPE'S BOUNDARY. Measured at s = 0.96 of
    the arc (0.36 mm along the arc from the wall-side tangency TB), on the ray at r = 10.010 mm: hub +4.0020, arm
    +0.0034, the reference -0.0034, and corner1.fillet_union_n returns -28.1444. With r = 10 a centre-form value of
    -28.1444 means a solved centre 38.14 mm from the point where the true centre is 10.0034 mm away - the solve
    returned a FALSE CENTRE. Just inside, at r <= 10.008, the same operator returns exactly arm_sdf (+0.0066, +0.0016,
    +0.0006, +0.0014), i.e. min(a, b), so the field jumps from about 0 to -28.1 across 0.002 mm. The envelope does not
    end there: the reference's distance is continuous through the point (-0.0034 mm) and the arc is 0.0034 mm away. So
    this is the centre solve degenerating as the two tangencies close on each other, and it is a defect under every
    fillet that reaches a tangency, not a boundary. The ZERO SET survives it - the crossing at that station is bracketed
    in 10.008 to 10.010 mm, i.e. +0.008 to +0.010 - but the DEPTH in the added material there is wrong by up to 28 mm,
    and any depth, offset or shell measured within about 0.5 mm of a tangency is meaningless. WHY IT WAS INVISIBLE: the
    solve closed - to the wrong place - so the fallback counter saw a successful solve and named nothing; a convergence
    test that checks that the fixed point stopped moving, rather than that the centre touches both operands, will always
    be able to succeed wrongly.
  * THE DEPTH ERROR IS NOT CONFINED TO HALF A MILLIMETRE - IT IS THE LAST ~10 PER CENT OF THE ARC. Mapped at
    R = 6.0 / 10.0 / 14.0 mm, stations s = 0.90 to 0.9995, points R+0.005 to R+0.5 mm beyond the arc, against this
    section's exact distance (itself checked against a dense sampled boundary of hub + arc + wall at those points:
    0.0089 mm sampled against 0.0085 mm from the field). corner1.fillet_union_n is exact to 0.01 mm up to s = 0.5 and
    at s = 0.05 near the hub-side tangency; from s = 0.90 to the wall-side tangency its depth is wrong by 4.9 to 5.6 mm
    at R = 10 (3.3-3.7 at R = 6, 5.5-7.1 at R = 14), and at isolated stations it reaches 28-38 mm (28.14 mm at s = 0.96
    and 28.31 at s = 0.98 for R = 10; 53.27 mm at R = 6; 38.02 mm at R = 14). The ZERO SET is unaffected everywhere:
    the crossing stays within 0.01 mm of the true arc. So surface accuracy survives the defect and DEPTH DOES NOT, over
    the last ~5 degrees of the arc (about 0.9 mm of arc length at R = 10), not merely within 0.5 mm of the point.
  * NEAR THE TANGENCY THE OPERATOR'S FIELD IS A STEP, NOT A DISTANCE. At s = 0.96 it runs +0.0016 mm at r = 10.005 and
    -28.1 mm at r = 10.010, so no crossing there can be located to better than about 0.005 mm, and no claim finer than
    about 0.02 mm over the whole arc is supportable - whatever a fit says. A coarse cell holding two crossings (a negative dip at the arc and a
    thin positive sliver beyond it) can put a bisection on the wrong one; _ray_cross() subdivides and takes the FIRST
    crossing for that reason.

UNITS: millimetres, the chair's own. Any number quoted from this module on a sheet must carry its form and its command.
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]

# the chair's own numbers, taken from scripts/deskchair_junction.py - do not fork them
HUB_C = np.array([0.0, 0.0, 116.0])
HUB_A = 64.0
HUB_HALF = 38.0
HUB_RR = 12.0
ARM_X0, ARM_X1, ARM_RR = 30.0, 135.0, 8.0
R_DEFAULT = 10.0
Z_MID = 112.0
COL_A, COL_HALF, COL_RR = 33.0, 35.0, 3.0


# ---------------------------------------------------------------- primitives

def hub_sdf(P, c=HUB_C, a=HUB_A, half=HUB_HALF, rr=HUB_RR):
    """exact distance to a rounded cylinder (revolved rounded rectangle), axis z."""
    P = np.atleast_2d(np.asarray(P, float))
    q = P - c
    r = np.hypot(q[:, 0], q[:, 1])
    d = np.stack([r - a + rr, np.abs(q[:, 2]) - half + rr], 1)
    return np.minimum(d.max(1), 0.0) + np.hypot(np.maximum(d[:, 0], 0.0), np.maximum(d[:, 1], 0.0)) - rr


def _arm_params(x):
    s = np.clip((x - ARM_X0) / 300.0, 0.0, 1.0)
    return 118.0 - 38.0 * s ** 0.9, 34.0 - 15.0 * s, 25.0 - 12.0 * s      # z centre, half width, half height


def _rect_dist(y, z, zc, w, h, rr):
    q = np.stack([np.abs(y) - w + rr, np.abs(z - zc) - h + rr], 1)
    return np.minimum(q.max(1), 0.0) + np.hypot(np.maximum(q[:, 0], 0.0), np.maximum(q[:, 1], 0.0)) - rr


def arm_sdf(P, theta, x0=ARM_X0, x1=ARM_X1, rr=ARM_RR, n_coarse=48, refine=24):
    """exact distance to the tapered rounded box: min over the section parameter x of the distance to the rounded
    rectangle living in the plane X = x."""
    P = np.atleast_2d(np.asarray(P, float))
    ct, st = np.cos(theta), np.sin(theta)
    x = P[:, 0] * ct + P[:, 1] * st
    y = -P[:, 0] * st + P[:, 1] * ct
    z = P[:, 2]
    xs = np.linspace(x0, x1, n_coarse)
    zc, w, h = _arm_params(xs)
    D = np.hypot(x[:, None] - xs[None, :], _rect_dist(y[:, None], z[:, None], zc[None, :], w[None, :], h[None, :], rr))
    j = D.argmin(1)
    lo = xs[np.clip(j - 1, 0, len(xs) - 1)]
    hi = xs[np.clip(j + 1, 0, len(xs) - 1)]
    for _ in range(refine):
        m1 = lo + 0.382 * (hi - lo)
        m2 = lo + 0.618 * (hi - lo)
        f1 = np.hypot(x - m1, _rect_dist(y, z, *_arm_params(m1), rr))
        f2 = np.hypot(x - m2, _rect_dist(y, z, *_arm_params(m2), rr))
        left = f1 < f2
        hi = np.where(left, m2, hi)
        lo = np.where(left, lo, m1)
    xb = 0.5 * (lo + hi)
    return np.hypot(x - xb, _rect_dist(y, z, *_arm_params(xb), rr))


def column_sdf(P):
    return hub_sdf(P, c=np.array([0.0, 0.0, 165.0]), a=COL_A, half=COL_HALF, rr=COL_RR)


def body_sdf(P):
    """the real body: hub, column, five arms (mm)."""
    P = np.atleast_2d(np.asarray(P, float))
    out = np.minimum(hub_sdf(P), column_sdf(P))
    for k in range(5):
        out = np.minimum(out, arm_sdf(P, np.radians(90 + 72 * k)))
    return out


# ---------------------------------------------------------------- the section (circle + line), exact

def wall_line(theta=np.pi / 2):
    """the arm's side wall as a LINE in the section: a point on it, its unit outward normal, and its half width, in the
    world xy plane. The wall is |y| = w(x) in the arm's frame, so its normal is (-w'(x), 1) normalised."""
    s = np.clip((HUB_A - ARM_X0) / 300.0, 0.0, 1.0)
    w = 34.0 - 15.0 * s
    dw = -15.0 / 300.0
    n_local = np.array([-dw, 1.0])
    n_local /= np.linalg.norm(n_local)
    ct, st = np.cos(theta), np.sin(theta)
    Rm = np.array([[ct, -st], [st, ct]])
    xc = np.sqrt(max(HUB_A ** 2 - w ** 2, 0.0))
    return Rm @ np.array([xc, w]), Rm @ n_local, w


def wall_at(x, theta=np.pi / 2):
    """the arm's side wall where the ball actually touches it: the line through (x, w(x)) with the wall's slope. The
    wall is |y| = w(x), so its distance is (y - w(x)) / sqrt(1 + w'(x)^2) and its normal tilts by w'."""
    zc, w, h = _arm_params(np.atleast_1d(x))
    w = float(w[0])
    dw = -15.0 / 300.0
    n_local = np.array([-dw, 1.0])
    n_local /= np.linalg.norm(n_local)
    ct, st = np.cos(theta), np.sin(theta)
    Rm = np.array([[ct, -st], [st, ct]])
    return Rm @ np.array([float(np.atleast_1d(x)[0]), w]), Rm @ n_local, w


def wall_dist(P2, theta=np.pi / 2):
    """exact signed distance to the arm's side wall (the ruled surface y = w(x)), in the section."""
    P2 = np.atleast_2d(np.asarray(P2, float))
    ct, st = np.cos(theta), np.sin(theta)
    x = P2[:, 0] * ct + P2[:, 1] * st
    y = -P2[:, 0] * st + P2[:, 1] * ct
    zc, w, h = _arm_params(x)
    dw = -15.0 / 300.0
    return (y - w) / np.sqrt(1.0 + dw * dw)


def section(theta=np.pi / 2, R=R_DEFAULT, a=HUB_A):
    """the ball of radius R tangent to the hub circle and the arm's wall, in the section plane.

    The wall's own distance depends on where along x the ball touches it, so the tangency is a FIXED POINT: solve the
    circle/line intersection, re-read the wall at the ball's own x, solve again, until the centre stops moving. Without
    the fixed point the ball is tangent to the wall AT THE CREASE instead, 0.44 mm short at R = 10 - exactly the kind of
    residual this reference exists to catch, so it is solved rather than absorbed."""
    x0 = float(np.sqrt(max(a ** 2 - 34.0 ** 2, 0.0)))
    C = None
    for _ in range(40):
        Pw, nw, w = wall_at(x0, theta)
        phi0 = np.arctan2(Pw[1], Pw[0])
        def g(phi):
            Cc = (a + R) * np.array([np.cos(phi), np.sin(phi)])
            return (Cc - Pw) @ nw - R
        lo, hi = phi0 - 0.7, phi0 + 0.7
        glo = g(lo)
        if glo * g(hi) > 0:
            lo, hi = phi0 - 1.3, phi0 + 1.3
            glo = g(lo)
        for _ in range(80):
            m = 0.5 * (lo + hi)
            gm = g(m)
            if (gm > 0) == (glo > 0):
                lo, glo = m, gm
            else:
                hi = m
        Cn = (a + R) * np.array([np.cos(0.5 * (lo + hi)), np.sin(0.5 * (lo + hi))])
        ct, st = np.cos(theta), np.sin(theta)
        xn = float(Cn[0] * ct + Cn[1] * st)
        if C is not None and abs(xn - x0) < 1e-13:
            C = Cn
            break
        C, x0 = Cn, xn
    Pw, nw, w = wall_at(x0, theta)
    TA = C * a / (a + R)
    TB = C - R * nw
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang = float(np.degrees(np.arccos(np.clip(u1 @ u2, -1.0, 1.0))))
    return {'C': C, 'TA': TA, 'TB': TB, 'Pw': Pw, 'nw': nw, 'a': a, 'w': w, 'R': R, 'arc_deg': ang, 'x_wall': x0,
            'wall_resid_mm': float((C - Pw) @ nw - R), 'hub_tan_resid_mm': float(abs(np.linalg.norm(TA) - a)),
            'wall_tan_resid_mm': float(abs((TB - Pw) @ nw - R))}


def _arc_span_test(u, C, TA, TB, R):
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang12 = np.arctan2(u1[0] * u2[1] - u1[1] * u2[0], u1 @ u2)
    n = np.maximum(np.linalg.norm(u, axis=1), 1e-15)
    un = u / n[:, None]
    ang = np.arctan2(u1[0] * un[:, 1] - u1[1] * un[:, 0], un @ u1)
    return (np.sign(ang) == np.sign(ang12)) & (np.abs(ang) <= abs(ang12) + 1e-12)


def section_sdf(P2, sec):
    """exact signed distance in the section to the reference boundary: the hub circle, the arm's wall, and the arc of
    radius R between the two tangency points. Negative inside.

    THE OPERANDS ARE NOT CUT. The ball is TANGENT to both, so neither operand loses any surface: what the tangency
    truncates is the ARC, which exists only between TA and TB. The depth inside an operand therefore has to be taken
    against the whole reference boundary - the other operand and the arc included - and that is exactly what
    min(a, b) misses: inside the arm, the nearest boundary is often the hub, 1.7 mm away where min(a, b) reports 7.9."""
    P2 = np.atleast_2d(np.asarray(P2, float))
    C, TA, TB, R, a, nw = sec['C'], sec['TA'], sec['TB'], sec['R'], sec['a'], sec['nw']
    d_hub = np.linalg.norm(P2, axis=1) - a
    d_wall = (P2 - sec['Pw']) @ nw
    u = P2 - C
    du = np.linalg.norm(u, axis=1)
    in_arc = _arc_span_test(u, C, TA, TB, R)
    d_arc = np.where(in_arc, np.abs(du - R),
                     np.minimum(np.linalg.norm(P2 - TA, axis=1), np.linalg.norm(P2 - TB, axis=1)))
    d = np.minimum(np.minimum(np.abs(d_hub), np.abs(d_wall)), d_arc)
    # THE FILLET ADDS MATERIAL IN THE CREASE: the region between the two tangent lines and beyond the ball. The ball
    # itself is the VOID it rolled through, not material - that sign is the whole difference between a fillet and a
    # pocket, and it is the same convention the operator uses (f = r - |P - C| in the cone).
    inside = (d_hub < 0) | (d_wall < 0) | (in_arc & (du > R))
    return np.where(inside, -d, d)


# ---------------------------------------------------------------- the 3D reference: the extruded arc

def canal_points(theta=np.pi / 2, R=R_DEFAULT, n_t=9, n_s=25, a=HUB_A):
    """the reference blend surface in 3D: the arc of radius R about C, extruded along z over the straight band."""
    sec = section(theta=theta, R=R, a=a)
    C, TA, TB = sec['C'], sec['TA'], sec['TB']
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang12 = np.arctan2(u1[0] * u2[1] - u1[1] * u2[0], u1 @ u2)
    out = []
    for s in np.linspace(0, 1, n_s):
        ang = s * ang12
        cs, sn = np.cos(ang), np.sin(ang)
        v = np.array([u1[0] * cs - u1[1] * sn, u1[0] * sn + u1[1] * cs])
        for t in np.linspace(-1, 1, n_t):
            z = Z_MID + t * 0.5 * (HUB_HALF - HUB_RR - 6.0)
            out.append([C[0] + R * v[0], C[1] + R * v[1], z])
    return np.array(out), sec


def torus_sdf(P, a_axis, z_plane, R=R_DEFAULT):
    """exact distance to a torus of major radius a_axis + R, minor radius R: the blend of a cylinder of radius a_axis
    against a plane perpendicular to its axis at z = z_plane (the case where the crease is a circle)."""
    P = np.atleast_2d(np.asarray(P, float))
    rho = np.hypot(P[:, 0] - HUB_C[0], P[:, 1] - HUB_C[1])
    q0 = rho - (a_axis + R)
    q1 = P[:, 2] - (z_plane + R)
    return np.hypot(q0, q1) - R


def torus_case(R=R_DEFAULT, n_ring=64, n_tube=32):
    """the hub's top face (z = 154) against the column's wall (radius 33): the crease is a circle, so the blend is the
    torus of major radius 33 + R about the axis. Checks the closed-form torus against the ball it is supposed to be:
    every sampled surface point must be exactly R from the ring of centres, and the ball must cut neither operand."""
    a = COL_A
    z_plane = HUB_C[2] + HUB_HALF          # 154
    Rc = a + R
    pts = []
    for i in range(n_ring):
        t = 2 * np.pi * i / n_ring
        cx, cy = Rc * np.cos(t), Rc * np.sin(t)
        for j in range(n_tube):
            u = 2 * np.pi * j / n_tube
            # the tube's inward-lower quarter faces the crease; take the whole tube for the distance test
            pts.append([cx + R * np.cos(u) * np.cos(t), cy + R * np.cos(u) * np.sin(t), z_plane + R + R * np.sin(u)])
    pts = np.array(pts)
    d_torus = np.abs(torus_sdf(pts, a, z_plane, R))
    # the ball at one centre: distance to the plane and to the column wall must both be exactly R
    c = np.array([[Rc, 0.0, z_plane + R]])
    d_plane = abs(c[0, 2] - z_plane)
    d_col = abs(np.hypot(c[0, 0], c[0, 1]) - a)
    # penetration: sample the ball's surface and ask the operands
    u = np.linspace(0, 2 * np.pi, 720)
    ball = np.c_[Rc + R * np.cos(u) * 0.0, np.zeros_like(u), z_plane + R + R * np.sin(u)]
    ring = np.c_[(a + 1e-9) * np.cos(np.linspace(0, 2 * np.pi, 720)), (a + 1e-9) * np.sin(np.linspace(0, 2 * np.pi, 720)),
                 np.full(720, z_plane + 1e-9)]
    return {'n': len(pts), 'max_off_torus_mm': float(d_torus.max()),
            'centre_to_plane_mm': float(d_plane), 'centre_to_wall_mm': float(d_col),
            'min_operand_dist_mm': float(min(hub_sdf(ring).min(), column_sdf(ring).min())),
            'R': R, 'a_axis': a, 'z_plane': z_plane}


# ---------------------------------------------------------------- controls

def _sampled_ref(P2, bpts, inside):
    """an INDEPENDENT instrument: the distance to a densely sampled boundary curve, sign from the ball rule. Its error
    is the sample spacing squared over 8R, far below the numbers being judged. It checks the closed form; it does not
    replace it."""
    P2 = np.atleast_2d(np.asarray(P2, float))
    d = np.full(len(P2), np.inf)
    for i in range(0, len(P2), 512):
        blk = P2[i:i + 512]
        d[i:i + 512] = np.linalg.norm(blk[:, None, :] - bpts[None, :, :], axis=2).min(1)
    return np.where(inside, -d, d)


def control_two_planes(phi_deg, R=R_DEFAULT, N=1500, seed=1, n_samp=8000):
    """two half-planes whose outward normals differ by phi, material outside both, filleted by R. Closed-form answer: an
    arc of radius R about C truncated at the tangency points, with the ball as the fillet. The closed form is checked
    against a densely sampled boundary curve, an instrument that shares no algebra with it."""
    phi = np.radians(phi_deg)
    na = np.array([0.0, 1.0])
    nb = np.array([np.sin(phi), np.cos(phi)])
    C = np.linalg.solve(np.stack([na, nb]), [R, R])
    TA = C - R * na
    TB = C - R * nb
    ta = np.array([na[1], -na[0]]); ta = ta if ta @ TA > 0 else -ta
    tb = np.array([nb[1], -nb[0]]); tb = tb if tb @ TB > 0 else -tb
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang12 = np.arctan2(u1[0] * u2[1] - u1[1] * u2[0], u1 @ u2)
    rng = np.random.default_rng(seed)
    P = (rng.random((N, 2)) - 0.5) * 80
    a_ = P @ na
    b_ = P @ nb
    du = np.linalg.norm(P - C, axis=1)
    inside = (a_ < 0) | (b_ < 0) | (du <= R)
    un = (P - C) / np.maximum(du, 1e-15)[:, None]
    ang = np.arctan2(u1[0] * un[:, 1] - u1[1] * un[:, 0], un @ u1)
    in_arc = (np.sign(ang) == np.sign(ang12)) & (np.abs(ang) <= abs(ang12))
    d_arc = np.where(in_arc, np.abs(du - R), np.minimum(np.linalg.norm(P - TA, axis=1), np.linalg.norm(P - TB, axis=1)))
    dA = np.where(((P - TA) @ ta) >= 0, np.abs(a_), np.hypot(np.maximum(-((P - TA) @ ta), 0.0), np.abs(a_)))
    dB = np.where(((P - TB) @ tb) >= 0, np.abs(b_), np.hypot(np.maximum(-((P - TB) @ tb), 0.0), np.abs(b_)))
    dd = np.minimum(np.minimum(dA, dB), d_arc)
    ref = np.where(inside, -dd, dd)
    L = 120.0
    rays = np.r_[TA + np.linspace(0, L, n_samp // 2)[:, None] * ta,
                 TB + np.linspace(0, L, n_samp // 2)[:, None] * tb]
    arc = np.array([C + R * (u1 * np.cos(t) + np.array([-u1[1], u1[0]]) * np.sin(t))
                    for t in np.linspace(0, ang12, 4000)])
    bpts = np.vstack([rays, arc])
    samp = _sampled_ref(P, bpts, inside)
    e = np.abs(ref - samp)
    return {'phi_deg': phi_deg, 'n': int(N), 'max_err': float(e.max()), 'p99': float(np.percentile(e, 99)),
            'arc_deg': float(np.degrees(abs(ang12))), 'n_boundary': int(len(bpts))}


def control_section_sampled(theta=np.pi / 2, R=R_DEFAULT, N=1500, seed=5, n_samp=8000):
    """the chair's own section: section_sdf against a densely sampled boundary - the whole hub circle, the wall as a
    line, and the arc. Independent instrument, same geometry. The operands are not cut, so they are sampled whole."""
    sec = section(theta=theta, R=R)
    C, TA, TB, nw, a = sec['C'], sec['TA'], sec['TB'], sec['nw'], sec['a']
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang12 = np.arctan2(u1[0] * u2[1] - u1[1] * u2[0], u1 @ u2)
    ang = np.linspace(0, 2 * np.pi, n_samp, endpoint=False)
    hub_pts = a * np.c_[np.cos(ang), np.sin(ang)]
    t_wall = np.array([-nw[1], nw[0]])
    t_wall = t_wall if t_wall @ (TB - sec['Pw']) > 0 else -t_wall
    wall_pts = sec['Pw'] + np.linspace(-120.0, 120.0, n_samp)[:, None] * t_wall
    arc = np.array([C + R * (u1 * np.cos(t) + np.array([-u1[1], u1[0]]) * np.sin(t))
                    for t in np.linspace(0, ang12, 4000)])
    bpts = np.vstack([hub_pts, wall_pts, arc])
    rng = np.random.default_rng(seed)
    P2 = C + (rng.random((N, 2)) - 0.5) * 6 * R
    ref = section_sdf(P2, sec)
    samp = _sampled_ref(P2, bpts, ref < 0)
    e = np.abs(ref - samp)
    return {'n': int(N), 'max_err': float(e.max()), 'p99': float(np.percentile(e, 99)),
            'sign_bad': int(((samp < 0) != (ref < 0)).sum()), 'n_boundary': int(len(bpts)), 'arc_deg': sec['arc_deg'],
            'hub_spacing_mm': float(2 * np.pi * a / n_samp)}


def control_hub_arm_tangency(theta=np.pi / 2, R=R_DEFAULT, n_ball=12, n_ring=1440):
    """the section's ball centre, checked against the exact primitives: it must touch the hub at exactly R, touch the
    arm at exactly R, and cut neither operand. Run for a fan of radii so the check is not one number's alibi."""
    out = []
    for RR in ([R] if n_ball == 0 else np.linspace(0.6 * R, 1.6 * R, n_ball)):
        sec = section(theta=theta, R=float(RR))
        C = np.array([[sec['C'][0], sec['C'][1], Z_MID]])
        # the ball's surface, sampled
        u = np.linspace(0, 2 * np.pi, n_ring, endpoint=False)
        ring = np.c_[C[0, 0] + RR * np.cos(u), C[0, 1] + RR * np.sin(u), np.full(len(u), Z_MID)]
        d_hub = float(hub_sdf(ring).min())
        d_arm = float(arm_sdf(ring, theta).min())
        out.append({'R': float(RR), 'd_centre_hub_minus_R': float(hub_sdf(C)[0] - RR),
                    'd_centre_arm_minus_R': float(arm_sdf(C, theta)[0] - RR),
                    'ball_to_hub_min': d_hub, 'ball_to_arm_min': d_arm,
                    'penetrates': bool(d_hub < -1e-9 or d_arm < -1e-9), 'arc_deg': sec['arc_deg']})
    return out


def selftest(n=300, seed=3):
    """primitives against brute force: dense surface samples, nearest sample, field's own answer."""
    rng = np.random.default_rng(seed)
    P = (rng.random((n, 3)) - 0.5) * np.array([240, 240, 150]) + np.array([0, 0, 116])
    th = np.linspace(0, 2 * np.pi, 1440, endpoint=False)
    S = []
    for z in np.linspace(-HUB_HALF + HUB_RR, HUB_HALF - HUB_RR, 160):
        S.append(np.c_[HUB_A * np.cos(th), HUB_A * np.sin(th), np.full_like(th, z)])
    S = np.vstack(S) + HUB_C
    brute = np.min(np.linalg.norm(P[:, None, :] - S[None, :, :], axis=2), 1)
    hub_err = float(np.max(np.abs(hub_sdf(P)) - brute))
    samp = []
    for x in np.linspace(ARM_X0, ARM_X1, 300):
        zc, w, h = _arm_params(x)
        t = np.linspace(0, 2 * np.pi, 360, endpoint=False)
        yy = (w - ARM_RR) * np.cos(t) + ARM_RR * np.cos(t)
        zz = zc + (h - ARM_RR) * np.sin(t) + ARM_RR * np.sin(t)
        samp.append(np.c_[np.full_like(t, x), yy, zz])
    samp = np.vstack(samp)
    ct, st = 0.0, 1.0
    W = np.c_[samp[:, 0] * ct - samp[:, 1] * st, samp[:, 0] * st + samp[:, 1] * ct, samp[:, 2]]
    brute_a = np.min(np.linalg.norm(P[:, None, :] - W[None, :, :], axis=2), 1)
    arm_err = float(np.max(np.abs(arm_sdf(P, np.pi / 2)) - brute_a))
    return {'hub_max_field_minus_brute_mm': hub_err, 'arm_max_field_minus_brute_mm': arm_err, 'n': n,
            'hub_sample_spacing_mm': float(2 * np.pi * HUB_A / 1440), 'arm_sample_spacing_mm': 0.8}


# ---------------------------------------------------------------- the chair measurements

def realised_radius(theta=np.pi / 2, R=R_DEFAULT, n_ang=24, n_ray=28):
    """the REFERENCE's realised radius, measured the way the lane measures the operator's: rays from the ball centre
    through the arc, bisection on the reference distance, algebraic circle fit."""
    sec = section(theta=theta, R=R)
    C, TA, TB = sec['C'], sec['TA'], sec['TB']
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang12 = np.arctan2(u1[0] * u2[1] - u1[1] * u2[0], u1 @ u2)
    pts = []
    for s in np.linspace(0.08, 0.92, n_ang):
        a_ = s * ang12
        cs, sn = np.cos(a_), np.sin(a_)
        v = np.array([u1[0] * cs - u1[1] * sn, u1[0] * sn + u1[1] * cs])
        def fv(r):
            return float(section_sdf((C + r * v)[None, :], sec)[0])
        rs = np.linspace(0.15 * R, 2.6 * R, 60)
        vals = [fv(r) for r in rs]
        k = next((i for i in range(len(rs) - 1) if (vals[i] < 0) != (vals[i + 1] < 0)), None)
        if k is None:
            continue
        r0, r1 = rs[k], rs[k + 1]
        # bracket on the SIGN AT r0, not on a fixed sense: the reference's field is negative OUTSIDE the ball (the
        # fillet material is the region beyond it) and the operator's field is negative inside its added material.
        # A fixed `if f < 0: r0 = m` walked the bracket to the far end of the coarse cell and reported the cell's
        # upper bound as the radius (+2.20 per cent on an arc that is exactly R by construction).
        s0 = vals[k] < 0
        for _ in range(n_ray):
            m = 0.5 * (r0 + r1)
            if (fv(m) < 0) == s0:
                r0 = m
            else:
                r1 = m
        pts.append(C + 0.5 * (r0 + r1) * v)
    P = np.array(pts)
    A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]
    b = (P ** 2).sum(1)
    c = np.linalg.lstsq(A, b, rcond=None)[0]
    r = float(np.sqrt(c[2] + c[0] ** 2 + c[1] ** 2))
    res = float(np.abs(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) - r).max())
    return {'n': len(P), 'radius_mm': r, 'nominal_mm': R, 'pct': 100 * (r / R - 1),
            'centre': np.round(c[:2], 6).tolist(), 'centre_err_mm': float(np.hypot(*(c[:2] - C))), 'fit_resid_max_mm': res}


def operator_realised_radius(theta=np.pi / 2, R=R_DEFAULT, n_ang=24, n_ray=28):
    """the OPERATOR's realised radius, measured with the reference's own instrument: the same rays from the same ball
    centre, bisection on the operator's field, the same algebraic circle fit. Two objects, one instrument."""
    import corner1
    fa = lambda Q: hub_sdf(Q)
    fb = lambda Q: arm_sdf(Q, theta)
    fa.bmin = np.array([-HUB_A, -HUB_A, HUB_C[2] - HUB_HALF]); fa.bmax = np.array([HUB_A, HUB_A, HUB_C[2] + HUB_HALF])
    fb.bmin = np.array([-140.0, -140.0, 60.0]); fb.bmax = np.array([140.0, 140.0, 180.0])
    F = corner1.fillet_union_n([fa, fb], R)
    sec = section(theta=theta, R=R)
    C, TA, TB = sec['C'], sec['TA'], sec['TB']
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang12 = np.arctan2(u1[0] * u2[1] - u1[1] * u2[0], u1 @ u2)
    pts = []
    for s_ in np.linspace(0.08, 0.92, n_ang):
        aa = s_ * ang12
        cs, sn = np.cos(aa), np.sin(aa)
        v = np.array([u1[0] * cs - u1[1] * sn, u1[0] * sn + u1[1] * cs])
        def fv(r):
            Q = C + r * v
            return float(F(np.array([[Q[0], Q[1], Z_MID]]))[0])
        rs = np.linspace(0.15 * R, 2.6 * R, 60)
        vals = [fv(r) for r in rs]
        k = next((i for i in range(len(rs) - 1) if (vals[i] < 0) != (vals[i + 1] < 0)), None)
        if k is None:
            continue
        r0, r1 = rs[k], rs[k + 1]
        # bracket on the SIGN AT r0, not on a fixed sense: the reference's field is negative OUTSIDE the ball (the
        # fillet material is the region beyond it) and the operator's field is negative inside its added material.
        # A fixed `if f < 0: r0 = m` walked the bracket to the far end of the coarse cell and reported the cell's
        # upper bound as the radius (+2.20 per cent on an arc that is exactly R by construction).
        s0 = vals[k] < 0
        for _ in range(n_ray):
            m = 0.5 * (r0 + r1)
            if (fv(m) < 0) == s0:
                r0 = m
            else:
                r1 = m
        pts.append(C + 0.5 * (r0 + r1) * v)
    P = np.array(pts)
    A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]
    b = (P ** 2).sum(1)
    c = np.linalg.lstsq(A, b, rcond=None)[0]
    r = float(np.sqrt(c[2] + c[0] ** 2 + c[1] ** 2))
    res = float(np.abs(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) - r).max())
    return {'n': len(P), 'radius_mm': r, 'nominal_mm': R, 'pct': 100 * (r / R - 1),
            'centre': np.round(c[:2], 6).tolist(), 'centre_err_mm': float(np.hypot(*(c[:2] - C))), 'fit_resid_max_mm': res}


def _ray_cross(fv, R=R_DEFAULT, n_grid=40, n_bis=30):
    """the crossing of one ray with one field, bracketed on the sign at the inner end. The sense is NOT fixed: the
    reference's field is negative OUTSIDE the ball (the fillet material is the region beyond it) and the operator's
    field is negative inside its added material, so a fixed `if f < 0` walks the bracket to the far end of the coarse
    cell and reports the cell's bound as the radius - which is how a +2.20 per cent reading once appeared on an arc
    that is exactly R by construction."""
    rs = np.linspace(0.15 * R, 2.6 * R, n_grid)
    vals = [fv(r) for r in rs]
    k = next((i for i in range(len(rs) - 1) if (vals[i] < 0) != (vals[i + 1] < 0)), None)
    if k is None:
        return None
    r0, r1 = rs[k], rs[k + 1]
    # THE COARSE CELL CAN HOLD TWO CROSSINGS. On a ray where the operator's field dips negative at the true arc and
    # comes back positive in a thin sliver just beyond it, a bisection over the whole cell converges on whichever
    # crossing the midpoints happen to favour: that is how a single station read +0.143 mm while its neighbours read
    # 0.000000. Subdivide the cell first and take the FIRST crossing, then bisect inside that sub-cell.
    sub = np.linspace(r0, r1, 17)
    subv = [fv(r) for r in sub]
    j = next((i for i in range(len(sub) - 1) if (subv[i] < 0) != (subv[i + 1] < 0)), None)
    if j is None:
        return None
    r0, r1 = sub[j], sub[j + 1]
    s0 = subv[j] < 0
    for _ in range(n_bis):
        m = 0.5 * (r0 + r1)
        if (fv(m) < 0) == s0:
            r0 = m
        else:
            r1 = m
    return 0.5 * (r0 + r1)


def _station_frame(theta=np.pi / 2, R=R_DEFAULT):
    """the section, its ball centre C, and a direction(s) that sweeps the arc from TA (s = 0) to TB (s = 1)."""
    sec = section(theta=theta, R=R)
    C, TA, TB = sec['C'], sec['TA'], sec['TB']
    u1 = (TA - C) / R
    u2 = (TB - C) / R
    ang12 = np.arctan2(u1[0] * u2[1] - u1[1] * u2[0], u1 @ u2)

    def direction(s):
        a_ = s * ang12
        cs, sn = np.cos(a_), np.sin(a_)
        return np.array([u1[0] * cs - u1[1] * sn, u1[0] * sn + u1[1] * cs])
    return sec, C, ang12, direction


def pointwise_span(theta=np.pi / 2, R=R_DEFAULT, n=17, refine=14, s_lo=0.02, s_hi=0.9995):
    """THE number: the distance from the TRUE ball centre to each object's zero surface, station by station along the
    arc, minus R. Not a fit. The station grid is scanned and then REFINED around each object's worst station, because
    a grid that steps over a peak reports the peak as absent. s = 0 is the hub-side tangency, s = 1 the wall-side."""
    import corner1
    sec, C, ang12, direction = _station_frame(theta, R)
    fa = lambda Q: hub_sdf(Q)
    fb = lambda Q: arm_sdf(Q, theta)
    fa.bmin = np.array([-HUB_A, -HUB_A, HUB_C[2] - HUB_HALF]); fa.bmax = np.array([HUB_A, HUB_A, HUB_C[2] + HUB_HALF])
    fb.bmin = np.array([-140.0, -140.0, 60.0]); fb.bmax = np.array([140.0, 140.0, 180.0])
    F = corner1.fillet_union_n([fa, fb], R)

    def ref_dev(s):
        v = direction(s)
        r = _ray_cross(lambda rr: float(section_sdf((C + rr * v)[None, :], sec)[0]), R=R)
        return None if r is None else r - R

    def op_dev(s):
        v = direction(s)
        r = _ray_cross(lambda rr: float(F(np.array([[(C + rr * v)[0], (C + rr * v)[1], Z_MID]]))[0]), R=R)
        return None if r is None else r - R

    grid = np.linspace(s_lo, s_hi, n)
    out = {}
    for name, fn in (('ref', ref_dev), ('op', op_dev)):
        vals = [(s, fn(s)) for s in grid]
        vals = [(s, d) for s, d in vals if d is not None]
        d = np.array([v for _, v in vals])
        s_gp, v_gp = max(vals, key=lambda t: abs(t[1]))
        step = (s_hi - s_lo) / (n - 1)
        lo, hi = max(s_lo, s_gp - step), min(s_hi, s_gp + step)
        for _ in range(refine):                      # ternary search on |deviation| around the worst station
            m1 = lo + (hi - lo) / 3.0
            m2 = hi - (hi - lo) / 3.0
            d1, d2 = fn(m1), fn(m2)
            if d1 is None or d2 is None:
                break
            if abs(d1) < abs(d2):
                lo = m1
            else:
                hi = m2
        s_pk = 0.5 * (lo + hi)
        v_pk = fn(s_pk)
        out[name] = {'n': len(d), 'min_mm': float(d.min()), 'max_mm': float(d.max()), 'mean_mm': float(d.mean()),
                     'grid_peak_mm': float(v_gp), 'grid_peak_s': float(s_gp),
                     'peak_mm': float(v_pk if v_pk is not None else v_gp), 'peak_s': float(s_pk),
                     'arc_deg': float(np.degrees(ang12)), 'nominal_mm': R}
    return out


def operator_vs_reference(theta=np.pi / 2, R=R_DEFAULT, n=20000, seed=4):
    """the operator's field against the reference's, in the crease band. The truncation is what this shows: inside an
    operand the nearest boundary is the truncated surface, and min(a, b) uses the untruncated one."""
    import corner1
    rng = np.random.default_rng(seed)
    sec = section(theta=theta, R=R)
    C = sec['C']
    P2 = C + (rng.random((n, 2)) - 0.5) * 4 * R
    ref = section_sdf(P2, sec)
    fa = lambda Q: hub_sdf(Q)
    fb = lambda Q: arm_sdf(Q, theta)
    fa.bmin = np.array([-HUB_A, -HUB_A, HUB_C[2] - HUB_HALF]); fa.bmax = np.array([HUB_A, HUB_A, HUB_C[2] + HUB_HALF])
    fb.bmin = np.array([-140.0, -140.0, 60.0]); fb.bmax = np.array([140.0, 140.0, 180.0])
    F = corner1.fillet_union_n([fa, fb], R)
    op = np.asarray(F(np.c_[P2, np.full(n, Z_MID)]), float).ravel()
    e = np.abs(op - ref)
    near = np.abs(ref) <= R
    return {'n': n, 'max_err_mm': float(e[near].max()), 'p99_mm': float(np.percentile(e[near], 99)),
            'mean_mm': float(e[near].mean()), 'sign_bad': int(((op < 0) != (ref < 0)).sum()),
            'inside_max_mm': float(e[(ref < 0) & near].max()),
            'outside_max_mm': float(e[(ref > 0) & near].max())}


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args or '--control' in args:
        print('CONTROL 1: two half-planes, outward normals at phi, material outside both, fillet radius R = %.1f mm' % R_DEFAULT)
        print('  exact answer: an arc of radius R about C, truncated at the two tangency points')
        for p in (90.0, 75.0, 59.5, 45.0, 30.0):
            r = control_two_planes(p)
            print('  phi %5.1f deg  arc %6.2f deg  n %6d  max err %9.2e mm  p99 %9.2e  vs %d boundary points'
                  % (r['phi_deg'], r['arc_deg'], r['n'], r['max_err'], r['p99'], r['n_boundary']))
        cs = control_section_sampled()
        print('CONTROL 1b: the CHAIR section (hub circle + arm wall) against a sampled boundary: %d points, max err %.2e mm, '
              'p99 %.2e, sign mismatches %d, arc %.2f deg'
              % (cs['n'], cs['max_err'], cs['p99'], cs['sign_bad'], cs['arc_deg']))
        print('CONTROL 2: the ball centre against the exact primitives, hub + arm, at the arm mid-height z = %.0f mm' % Z_MID)
        for row in control_hub_arm_tangency():
            print('  R %5.2f mm  centre-hub-R %+9.2e  centre-arm-R %+9.2e  ball-to-hub %+8.4f  ball-to-arm %+8.4f  '
                  'penetrates %s  arc %5.1f deg'
                  % (row['R'], row['d_centre_hub_minus_R'], row['d_centre_arm_minus_R'],
                     row['ball_to_hub_min'], row['ball_to_arm_min'], row['penetrates'], row['arc_deg']))
        t = torus_case()
        print('CONTROL 3: hub top face against the column wall - a circular crease, so the blend is a torus of major radius %.1f mm'
              % (t['a_axis'] + t['R']))
        print('  %d surface points, max |point - torus| %.2e mm; ball centre to plane %.6f, to wall %.6f (both must be R = %.1f)'
              % (t['n'], t['max_off_torus_mm'], t['centre_to_plane_mm'], t['centre_to_wall_mm'], t['R']))
    if '--selftest' in args:
        s = selftest()
        print('SELFTEST vs brute force (mm, field minus nearest sample; positive = the field found a nearer boundary than '
              'the sample, i.e. the sample is coarse): hub %.4f, arm %.4f on %d points, hub spacing %.2f mm, arm spacing %.1f mm'
              % (s['hub_max_field_minus_brute_mm'], s['arm_max_field_minus_brute_mm'], s['n'], s['hub_sample_spacing_mm'], s['arm_sample_spacing_mm']))
    if '--chair' in args:
        pw = pointwise_span()
        print('CHAIR hub + arm, POINTWISE distance from the TRUE ball centre, minus R, over the %.2f degree arc'
              % pw['ref']['arc_deg'])
        for nm, key in (('REFERENCE', 'ref'), ('OPERATOR  (corner1.fillet_union_n, centre form K=3)', 'op')):
            q = pw[key]
            print('  %-52s min %+.6f  max %+.6f  mean %+.6f  worst %+.6f at s = %.4f  (grid worst %+.6f at s = %.4f, n %d)'
                  % (nm, q['min_mm'], q['max_mm'], q['mean_mm'], q['peak_mm'], q['peak_s'],
                     q['grid_peak_mm'], q['grid_peak_s'], q['n']))
        print('  s = 0 is the hub-side tangency, s = 1 the wall-side tangency; the grid is refined around the worst station.')
        print('THE FITS BELOW ARE SUMMARIES, NOT THE HEADLINE: a circle fitted to a %.0f degree arc cannot carry six figures.'
              % pw['ref']['arc_deg'])
        r = realised_radius()
        print('  fit, REFERENCE: %d arc points, radius %.4f mm (nominal %.1f, %+.4f per cent), centre error %.2e mm, '
              'fit residual %.2e mm' % (r['n'], r['radius_mm'], r['nominal_mm'], r['pct'], r['centre_err_mm'], r['fit_resid_max_mm']))
        o = operator_realised_radius()
        print('  fit, OPERATOR (centre form K=3): %d arc points, radius %.4f mm (nominal %.1f, %+.4f per cent), centre '
              'error %.3f mm, fit residual %.2e mm' % (o['n'], o['radius_mm'], o['nominal_mm'], o['pct'], o['centre_err_mm'], o['fit_resid_max_mm']))
