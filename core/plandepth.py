"""Boundary radius of a tapered, twisted rounded-square plan, solved analytically per direction.

No binning: the answer depends only on the point, so two points that happen to share a bin cannot influence each other.
The plan at height z is a rounded square of half width h(z) = (W0 - SETBACK*k) * (1 - TAPER*(z - k*DRUM_H)/DRUM_H) with corner radius
c(z) = CR*2*h(z), rotated by TWIST*z/DRUM_H. Along a ray at angle t from the origin the boundary is either a flat face, r = h / cos(t'),
or a corner arc: with the corner centre at distance (h - c) along the diagonal, r = (h - c)*cos(t') + sqrt(c^2 - (h - c)^2*sin(t')^2),
taking the root that exists. t' is the angle measured from the nearest face normal.
"""
import numpy as np


def boundary_radius(px, py, z, W0, SETBACK, TAPER, CR, TWIST, DRUM_H, ND=4):
    """Radius of the plan boundary along each point's own direction, at each point's own height. Vectorised over arrays."""
    px = np.asarray(px, float); py = np.asarray(py, float); z = np.asarray(z, float)
    k = np.clip((z // DRUM_H).astype(int), 0, ND - 1)
    f = 1.0 - TAPER * (z - k * DRUM_H) / DRUM_H
    h = (W0 - SETBACK * k) * f
    c = CR * 2.0 * h
    a0 = np.radians(TWIST * z / DRUM_H)
    cc, ss = np.cos(-a0), np.sin(-a0)
    lx = px * cc - py * ss
    ly = px * ss + py * cc
    # fold the plane onto one octant: work with |x| >= |y| so the nearest face normal is +x
    ax = np.abs(lx); ay = np.abs(ly)
    t = np.arctan2(np.minimum(ax, ay), np.maximum(ax, ay))   # 0 at a face normal, pi/4 at the diagonal
    d = (h - c) * np.sqrt(2.0)                   # corner centre, measured from the origin along the diagonal
    u = np.pi / 4.0 - t                        # angle between the ray and the corner centre's own direction
    s = d * np.sin(u)
    disc = c * c - s * s
    arc = d * np.cos(u) + np.sqrt(np.maximum(disc, 0.0))
    face = h / np.maximum(np.cos(t), 1e-12)
    t_tan = np.arctan2(h - c, h)                 # the angle at which the fillet takes over from the flat face
    return np.where(t <= t_tan, face, arc)


def depth_inside(px, py, z, **kw):
    """How far each point sits inside the plan boundary at its own height, in metres."""
    return boundary_radius(px, py, z, **kw) - np.hypot(px, py)
