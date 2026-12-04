"""Masses: oriented superellipsoid solids as signed fields (negative inside), for fuse()/carve. General, no object names.
ellipsoid(center, radii, euler_deg=(0,0,0), power=2)  radii along the local x,y,z; rotated by yaw(z), pitch(x), roll(y) in degrees.
Carries .bmin/.bmax. Distance is first-order (scaled by the smallest radius), good for smooth-min fillets up to ~its radius."""
import numpy as np

def rot(euler_deg):
    a, b, c = np.radians(euler_deg)
    Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    Ry = np.array([[np.cos(c), 0, np.sin(c)], [0, 1, 0], [-np.sin(c), 0, np.cos(c)]])
    return Rz @ Rx @ Ry

def ellipsoid(center, radii, euler_deg=(0, 0, 0), power=2.0):
    c = np.asarray(center, float); r = np.asarray(radii, float); R = rot(euler_deg); m = r.min()
    def f(P):
        q = np.abs(((np.asarray(P) - c) @ R) / r)
        return ((q ** power).sum(1) ** (1.0 / power) - 1.0) * m
    ext = np.abs(R) @ r
    f.bmin = c - ext - 1e-3; f.bmax = c + ext + 1e-3
    return f
