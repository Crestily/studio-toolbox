"""A rail, a section and a sweep: one primitive for a surface that bends and twists.

Numbers in, mesh out. No library shapes, no named objects, nothing measured from an image at run time.

The primitive is three functions and one field:

  catmull(pts, n)            a curve through control points, sampled n times, with end tangents carried in
  frames(P)                  a rotation-minimising frame along a sampled curve (double reflection, not Frenet)
  sweep(P, N, B, sec, m)     a closed surface: at every rail sample, a section in the frame's plane, joined by quads
  field(Q, P, N, B, sec)     for any point in space, the signed distance to that surface

`sec(u, theta)` is the section at rail parameter u (0..1) as a radius for a given angle, so a section can change
shape and rotate along the rail without the sweep knowing anything about it. That is the whole point: the envelope
bends because the rail bends, and it twists because the section rotates, and neither is a special case.

A rotation-minimising frame is not optional here. A twisting surface with a section that rotates passes through
configurations where a Frenet frame's normal flips, and the surface pinches or turns inside out at that height.
`frame_twist` reports the frame's own accumulated twist so a flip is a number before it is a picture.
"""
import numpy as np


def catmull(pts, n=200):
    """A centripetal Catmull-Rom curve through the control points, sampled n times, endpoints duplicated.

    DEPRECATED 2026-12-05, AND NOT CHANGED. Its index-to-position mapping depends on n: n is divided over the SEGMENTS, so the same
    index fraction is a different point for every n. Measured on four control points, index fraction 0.75 is 0.126 m apart between
    n=300 and n=20001 (0.274 m on the buildings agent's four points), while 0.5 agrees to 0.001 m. Any consumer that interpolates this
    by index therefore depends on how finely somebody else sampled the rail - a parameter that is not a parameter.

    Use at_arc() for anything that means "a position along the rail": it maps the fraction through ARC LENGTH, so 0.75 is three
    quarters of the way along the curve for any n. This function stays exactly as it is for the callers that already sample it, until
    each of them migrates: a thing that weakens goes to Deprecated with its history intact, never deleted and never changed underneath
    its callers.
    """
    P = np.asarray(pts, float)
    if len(P) == 2:                                   # a straight rail is a curve with two points
        t = np.linspace(0.0, 1.0, n)[:, None]
        return P[0] + (P[1] - P[0]) * t
    Q = np.vstack([P[0] + (P[0] - P[1]), P, P[-1] + (P[-1] - P[-2])])
    seg = len(P) - 1
    out = []
    for i in range(seg):
        p0, p1, p2, p3 = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
        t0 = 0.0
        t1 = t0 + np.linalg.norm(p1 - p0) ** 0.5
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5
        k = n // seg + (1 if i < n % seg else 0)
        for t in np.linspace(t1, t2, k, endpoint=(i == seg - 1)):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    return np.asarray(out)


def arc_table(pts, n=200):
    """The sampled curve and its CUMULATIVE ARC LENGTH: (s, P) where s[i] is the distance along the curve to P[i]."""
    P = catmull(pts, n)
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(d)]), P


def at_arc(pts, u, n=4096):
    """THE POINT AT ARC FRACTION u ALONG THE CURVE, independent of how finely it was sampled.

    u is measured along ARC LENGTH, not over the sample indices: u = 0.75 is three quarters of the way along the curve whether the
    rail was sampled 300 times or 20001. That is the whole difference from catmull()[index], whose index fraction moves with n by
    0.126 m at 0.75 on four control points.

    n is the sampling density used to MEASURE the arc length, not the parameterization: the answer converges as n grows, and the pin
    states the tolerance it actually meets (core/test_rail_arc.py). u is clamped to [0, 1]; u = 0 and u = 1 are the ends of the curve.
    """
    s, P = arc_table(pts, n)
    L = float(s[-1])
    if L <= 0.0:
        return np.asarray(P[0], float)
    u = min(1.0, max(0.0, float(u)))
    return np.array([np.interp(u * L, s, P[:, k]) for k in range(P.shape[1])])


def frames(P):
    """A rotation-minimising frame along a sampled curve: tangents by central difference, then double reflection.

    Returns (T, N, B) unit vectors at every sample. The first normal is chosen off the world up axis so the frame
    starts in a defined place; after that the frame only ever rotates by the curve's own turning, never by a flip.
    """
    P = np.asarray(P, float)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1), 1e-12)[:, None]
    up = np.array([0.0, 0.0, 1.0])
    n0 = up - T[0] * np.dot(up, T[0])
    if np.linalg.norm(n0) < 1e-6:
        n0 = np.array([1.0, 0.0, 0.0]) - T[0] * T[0][0]
    N = np.zeros_like(P); B = np.zeros_like(P)
    N[0] = n0 / np.linalg.norm(n0)
    B[0] = np.cross(T[0], N[0])          # the first binormal, without which ring 0 collapses onto a line and the
    _b0 = np.linalg.norm(B[0])           # sweep's first ring, its cap and any band on it are degenerate
    if _b0 < 1e-6:                       # a zero-length binormal is a construction error, not a knife edge to hide
        raise ValueError('rail1.frames: the first binormal is zero (tangent %s); the frame cannot be built' % (T[0],))
    B[0] /= _b0
    for i in range(1, len(P)):
        v1 = P[i] - P[i - 1]
        c1 = np.dot(v1, v1)
        if c1 < 1e-16:
            N[i] = N[i - 1]; B[i] = np.cross(T[i], N[i]); continue
        rL = N[i - 1] - (2.0 / c1) * np.dot(v1, N[i - 1]) * v1
        tL = T[i - 1] - (2.0 / c1) * np.dot(v1, T[i - 1]) * v1
        v2 = T[i] - tL
        c2 = np.dot(v2, v2)
        nxt = rL - (2.0 / c2) * np.dot(v2, rL) * v2 if c2 > 1e-16 else rL
        nxt -= T[i] * np.dot(nxt, T[i])
        N[i] = nxt / max(np.linalg.norm(nxt), 1e-12)
        B[i] = np.cross(T[i], N[i])
    return T, N, B


def frame_twist(T, N, B, at=(0.0, 0.25, 0.5, 0.75, 1.0)):
    """The frame's accumulated twist in degrees at given rail parameters, relative to the frame at u = 0.

    A rotation-minimising frame should return a number close to zero at every height. A large value, or a jump,
    means the frame flipped and the surface will pinch there.
    """
    n0, b0 = N[0], B[0]
    out = []
    for u in at:
        i = min(len(N) - 1, int(round(u * (len(N) - 1))))
        ang = np.degrees(np.arctan2(np.dot(N[i], b0), np.dot(N[i], n0)))
        out.append((round(float(u), 3), round(float(ang), 3)))
    return out


def section_points(sec, u, m, t=None):
    """A closed section at rail parameter u as m points in the frame plane: (cos, sin) scaled by sec(u, theta).

    `t` optionally supplies the section parameters instead of a uniform sweep, either as one array for every ring or
    as a callable t(u) evaluated per ring - a plan that changes shape with height needs the latter. A plan with corners needs it: a
    rounded square sampled uniformly in theta puts one point every 0.235 m on the flats and only about 15 points
    around a 2.19 m corner, so the corner is faceted at 6.5 degrees while the walls are smooth. Passing a
    corner-concentrated parameter fixes the corner without inflating m everywhere.
    """
    th = np.linspace(0.0, 2.0 * np.pi, m, endpoint=False) if t is None else np.asarray(t, float)
    if len(th) != m:
        raise ValueError('section_points: %d parameters for m=%d' % (len(th), m))
    r = np.asarray([sec(u, t) for t in th], float)
    return np.stack([r * np.cos(th), r * np.sin(th)], axis=1)


def sweep(P, N, B, sec, m=96, cap=True, t=None):
    """A closed surface from a rail and a section: quads between consecutive sections, fan caps at the ends."""
    P = np.asarray(P, float); n = len(P)
    V = np.zeros((n, m, 3)); F = []
    for i in range(n):
        u = i / (n - 1)
        s = section_points(sec, u, m, t(u) if callable(t) else t)
        V[i] = P[i] + s[:, :1] * N[i] + s[:, 1:] * B[i]
    V = V.reshape(-1, 3)
    for i in range(n - 1):
        for j in range(m):
            a = i * m + j; b = i * m + (j + 1) % m
            F.append((a, b, b + m)); F.append((a, b + m, a + m))
    if cap:
        c0 = len(V); V = np.vstack([V, P[0]])
        c1 = len(V); V = np.vstack([V, P[-1]])
        for j in range(m):
            F.append((c0, (j + 1) % m, j))
            F.append((c1, (n - 1) * m + j, (n - 1) * m + (j + 1) % m))
    F = np.asarray(F, int)
    vol = np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0
    if vol < 0.0:                       # the sweep's winding is a detail, but an inward-facing surface shades as if lit
        F = F[:, ::-1]                  # from inside, so the sign of the enclosed volume decides the orientation
    return V, F


def field(Q, P, N, B, sec, chunk=4096):
    """Signed distance from points Q to the swept surface: nearest rail sample, then the section radius there.

    Positive outside the surface, negative inside. This is the definition the envelope is built from: the surface is
    the zero set, and everything else (plates, panels, a ribbon's standoff) is a query against the same field.
    """
    Q = np.asarray(Q, float); P = np.asarray(P, float)
    out = np.zeros(len(Q))
    for s in range(0, len(Q), chunk):
        q = Q[s:s + chunk]
        d = ((q[:, None, :] - P[None, :, :]) ** 2).sum(2)
        i = np.argmin(d, axis=1)
        rel = q - P[i]
        x = np.einsum('ij,ij->i', rel, N[i]); y = np.einsum('ij,ij->i', rel, B[i])
        u = i / (len(P) - 1)
        th = np.arctan2(y, x) % (2.0 * np.pi)
        r = np.asarray([sec(float(u[k]), float(th[k])) for k in range(len(q))])
        out[s:s + chunk] = np.hypot(x, y) - r
    return out


def loop_normals(pts, up=(0.0, 0.0, 1.0)):
    """Outward horizontal direction at every point of a closed loop, taken from the tangent, not from the centroid.

    A radius that changes with angle - a lobe - moves the centroid away from the local centre, so the direction from
    the centroid is not the surface normal. A band built on that direction skews every section and the two inner
    corners of neighbouring sections cross, which is a mesh that is not a valid surface: a boolean on it is
    undefined, a volume is wrong and a renderer fights itself.
    """
    P = np.asarray(pts, float)
    U = np.asarray(up, float) / max(np.linalg.norm(up), 1e-12)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T -= U * (T @ U)[:, None]
    N = np.cross(np.broadcast_to(U, T.shape), T)
    ln = np.linalg.norm(N, axis=1)
    good = ln > 1e-9
    N[good] /= ln[good][:, None]
    c = P.mean(0)
    rad = P - c
    rad -= U * (rad @ U)[:, None]
    bad = ~good
    if bad.any():                                    # a repeated point has no tangent: fall back to the centroid
        rl = np.linalg.norm(rad[bad], axis=1)
        N[bad] = rad[bad] / np.maximum(rl, 1e-12)[:, None]
    flip = np.einsum('ij,ij->i', N, rad) < 0.0
    N[flip] *= -1.0
    return N


def loop_curvature(pts, up=(0.0, 0.0, 1.0)):
    """Smallest radius of curvature around a closed loop, in metres.

    A band of width w folds at its inner corner wherever w/2 exceeds this number, so this is the check to run before
    choosing a width, not after a render. Returns (min_radius, at_point_index).
    """
    P = np.asarray(pts, float)
    U = np.asarray(up, float) / max(np.linalg.norm(up), 1e-12)
    d = np.roll(P, -1, 0) - P
    d -= U * (d @ U)[:, None]
    ln = np.linalg.norm(d, axis=1)
    a = np.roll(P, -1, 0) - P
    b = np.roll(P, -2, 0) - np.roll(P, -1, 0)
    a -= U * (a @ U)[:, None]
    b -= U * (b @ U)[:, None]
    cosang = np.einsum('ij,ij->i', a, b) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-12)
    ang = np.arccos(np.clip(cosang, -1.0, 1.0))
    R = np.maximum(ln, 1e-12) / np.maximum(ang, 1e-12)
    k = int(np.argmin(R))
    return float(R[k]), k


def band_section(width, height, rim):
    """The section of a band, as offsets (radial, vertical) round a rectangle with every corner cut by `rim`.

    The rim is not decoration: a band whose top face meets a wall at a 90 degree corner reads as a disc lying on a
    surface rather than as part of it, and the corner is where a renderer's edge and a boolean's rim both land.
    `rim` is required - there is no default - because omitting it is how the corner gets forgotten.
    """
    if rim < 0.0:
        raise ValueError('band_section: rim must be >= 0, got %r' % (rim,))
    r = min(float(rim), 0.5 * min(width, height))
    a = width * 0.5; b = height * 0.5
    return np.array([(a, -b + r), (a - r, -b), (-a + r, -b), (-a, -b + r),
                     (-a, b - r), (-a + r, b), (a - r, b), (a, b - r)], float)


def ring_band(pts, width, height, rim, up=(0.0, 0.0, 1.0)):
    """A closed band swept along a closed polyline: a parapet, a plinth, a floor edge, a terrace rim.

    `pts` is a closed loop of points (the last point is not repeated). The section is a rectangle of `width` radially
    and `height` vertically with every corner cut by `rim` (see band_section; rim is required). One vertex ring per
    loop point per section point, so no two triangles share a place, and the width is taken along the loop's own
    normal, per vertex, so a changing radius cannot skew the section into itself.
    """
    P = np.asarray(pts, float)
    U = np.asarray(up, float) / max(np.linalg.norm(up), 1e-12)
    N = loop_normals(P, U)
    S = band_section(width, height, rim)
    ns = len(S)
    n = len(P)
    V = np.zeros((n, ns, 3))
    for k, (a, b) in enumerate(S):
        V[:, k] = P + N * a + U * b
    Vf = V.reshape(-1, 3)
    F = []
    for i in range(n):
        j = (i + 1) % n
        for k in range(ns):
            a = i * ns + k; b = i * ns + (k + 1) % ns
            c2 = j * ns + (k + 1) % ns; d = j * ns + k
            F.append((a, b, c2)); F.append((a, c2, d))
    F = np.asarray(F, int)
    vol = np.einsum('ij,ij->i', Vf[F[:, 0]], np.cross(Vf[F[:, 1]], Vf[F[:, 2]])).sum() / 6.0
    if vol < 0.0:
        F = F[:, ::-1]
    return Vf, F
