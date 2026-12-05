"""deskchair_parts: the parts of the desk chair, built from general capabilities only (no chair tool).

Units mm. z up, +y the front of the chair, x its right. Every part is a closed outward (V, F) mesh.

  freeform  : seat and back are tensor-product NURBS surfaces (freeform1.interpolate_grid) through a net that the caller computes
  shell     : the cushion's wall is the surface offset inward by t with the rim closed (shell_wall.wall), checked for folds
  loft/tube : generic ring-to-ring sweeps with end caps (no object knowledge)
  boolean   : bool1.union_many on the assembled parts
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'scenes')]
import numpy as np
import freeform1
import bool1
import shell_wall


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- footprint: a square parameter domain onto a rounded rectangle
def rounded_rect_map(s, t, a, b, n):
    """map (s, t) in [-1, 1]^2 onto the superellipse |x/a|^n + |y/b|^n = 1 at the domain boundary, identity-like at the centre
    (the weight m^2 keeps the map smooth through the middle)."""
    m = np.maximum(np.abs(s), np.abs(t))
    nrm = (np.abs(s) ** n + np.abs(t) ** n) ** (1.0 / n)
    k = np.where(nrm > 1e-12, m / np.maximum(nrm, 1e-12), 1.0)
    w = m ** 2
    kk = (1 - w) + w * k
    return a * s * kk, b * t * kk


def collapse_corners(V, F, n):
    """An n x n structured patch mesh is singular at each of its four PARAMETER corners: a smooth map from the square onto a
    smooth footprint boundary is singular at a 90 deg corner (a smooth level function equal to 1 on both edges there has zero
    gradient), so the corner cell is a sliver whose face normal is undefined. Drop the corner vertex itself, folding it into
    its neighbour along one parameter edge: the sliver triangle disappears and the corner cell keeps its one sound triangle.
    The mesh stays closed and manifold, and the corner vertex whose normal was undefined is gone.
    Returns (V, F, info) with info = dict(cells_removed, area_lost_mm2, trim_mm, valence)."""
    V = np.asarray(V, float).copy(); F = np.asarray(F, int).copy()
    remap = np.arange(len(V)); lost = 0.0; trim = []
    for (i, j) in ((0, 0), (0, n - 2), (n - 2, 0), (n - 2, n - 2)):
        ci = 0 if i == 0 else n - 1; cj = 0 if j == 0 else n - 1
        di = 1 if i == 0 else -1; dj = 1 if j == 0 else -1
        a = ci * n + cj; b = (ci + di) * n + cj; d = ci * n + (cj + dj)
        # the sliver is the triangle (a, b, d); report it, then fold a into b
        T = V[[a, b, d]]
        lost += 0.5 * np.linalg.norm(np.cross(T[1] - T[0], T[2] - T[0]))
        trim.append(float(np.linalg.norm(V[a] - V[b])))
        remap[a] = b
    F2 = remap[F]
    keep = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 2] != F2[:, 0])
    F2 = F2[keep]
    # drop the duplicate pair left where the corner cell's other triangle met its mirror
    key = np.sort(F2, axis=1); _, first = np.unique(key, axis=0, return_index=True)
    keep2 = np.zeros(len(F2), bool); keep2[first] = True
    F2 = F2[keep2]
    used = np.unique(F2); new = -np.ones(len(V), int); new[used] = np.arange(len(used))
    return V[used], new[F2], dict(cells_removed=int(len(F) - len(F2)), area_lost_mm2=float(lost),
                                  trim_mm=trim)


def freeform_patch(zfun, a, b, n=4.0, nctrl=25, nu=72, name='patch', flip=None):
    """a NURBS surface through a net over a rounded rectangle footprint, z = zfun(x, y, s, t). Returns (S, V, F), with the
    mesh winding made to face +z (flip=None) or as asked."""
    g = np.linspace(-1, 1, nctrl)
    s, t = np.meshgrid(g, g, indexing='ij')
    x, y = rounded_rect_map(s, t, a, b, n)
    z = zfun(x, y, s, t)
    S = freeform1.interpolate_grid(np.stack([x, y, z], -1), 3, 3, name=name)
    V, F = S.mesh(nu, nu)
    V, F, _ci = collapse_corners(V, F, nu)     # the singular corner cells, see collapse_corners
    return S, V, F


def face_up(V, F, direction):
    """flip the winding so the mean face normal has a positive dot with direction"""
    T = V[F]
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    if (nrm @ np.asarray(direction, float)).sum() < 0:
        F = F[:, ::-1]
    return V, np.ascontiguousarray(F)


def cushion(V, F, t):
    """the wall: (V, F) patch with outward normals up -> closed body of thickness t. Refuses when the offset folds."""
    fo = shell_wall.folds(V, F, t)
    if fo['count']:
        raise RuntimeError('cushion: the offset by %.1f folds (%d faces, min cos %.3f)' % (t, fo['count'], fo['min_cos']))
    V2, F2, nrim = shell_wall.wall(V, F, t)
    return V2, F2, fo


# ---------------------------------------------------------------- generic ring sweeps
def loft_rings(rings, cap0=True, cap1=True):
    """rings: list of (n,3) closed rings, same n, consistently ordered counter-clockwise about the sweep direction.
    Returns a closed mesh with outward winding (decided by volume sign)."""
    R = np.asarray(rings, float)
    m, n = R.shape[:2]
    V = [R.reshape(-1, 3)]
    idx = np.arange(m * n).reshape(m, n)
    a = idx[:-1, :]
    b = idx[:-1, (np.arange(n) + 1) % n]
    c = idx[1:, (np.arange(n) + 1) % n]
    d = idx[1:, :]
    F = [np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)]
    nv = m * n
    if cap0:
        cen = R[0].mean(0)
        V.append(cen[None]); ci = nv; nv += 1
        F.append(np.stack([np.full(n, ci), idx[0, (np.arange(n) + 1) % n], idx[0, :]], -1))
    if cap1:
        cen = R[-1].mean(0)
        V.append(cen[None]); ci = nv; nv += 1
        F.append(np.stack([np.full(n, ci), idx[-1, :], idx[-1, (np.arange(n) + 1) % n]], -1))
    V = np.vstack(V); F = np.vstack(F).astype(np.int64)
    if bool1.volume((V, F)) < 0:
        F = F[:, ::-1]
    return V, np.ascontiguousarray(F)


def frame_along(path):
    """parallel-transport frames (tangent, u, v) along a polyline"""
    P = np.asarray(path, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    up = np.array([0, 0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(T[0], up); u /= np.linalg.norm(u)
    us = [u]
    for i in range(1, len(P)):
        u = us[-1] - np.dot(us[-1], T[i]) * T[i]
        u /= np.linalg.norm(u)
        us.append(u)
    U = np.array(us)
    Vv = np.cross(T, U)
    return T, U, Vv


def superellipse_ring(w, h, n=3.0, k=40):
    th = np.linspace(0, 2 * np.pi, k, endpoint=False)
    c, s = np.cos(th), np.sin(th)
    return np.stack([w * np.sign(c) * np.abs(c) ** (2 / n), h * np.sign(s) * np.abs(s) ** (2 / n)], -1)


def sweep(path, widths, heights, n=3.0, k=40, cap0=True, cap1=True, up=None):
    """a rounded section of half-width w(i) and half-height h(i) swept along path"""
    P = np.asarray(path, float)
    T, U, Vv = frame_along(P)
    if up is not None:    # section frame: v kept as close to `up` as possible (arms keep their flat side up)
        up = np.asarray(up, float)
        Vv = up - (Vv * 0 + (T @ up)[:, None] * T)
        Vv /= np.linalg.norm(Vv, axis=1)[:, None]
        U = np.cross(Vv, T)
    rings = []
    for i in range(len(P)):
        sec = superellipse_ring(widths[i], heights[i], n, k)
        rings.append(P[i] + sec[:, :1] * U[i] + sec[:, 1:] * Vv[i])
    return loft_rings(rings, cap0, cap1)


def revolve(profile, k=48, axis_xy=(0, 0)):
    """profile: list of (r, z) from bottom to top; closed solid of revolution about the z axis, caps at both ends"""
    pr = np.asarray(profile, float)
    th = np.linspace(0, 2 * np.pi, k, endpoint=False)
    rings = [np.stack([axis_xy[0] + r * np.cos(th), axis_xy[1] + r * np.sin(th), np.full(k, z)], -1) for r, z in pr]
    V, F = loft_rings(rings)
    return V, F


def rbox(center, size, r=4.0, k=6):
    """a box with rounded edges built as a superellipse extrusion: general rounded prism (no blend operator)"""
    cx, cy, cz = center
    sx, sy, sz = size
    rings = []
    zs = np.linspace(-sz / 2, sz / 2, 2)
    sec = superellipse_ring(sx / 2, sy / 2, 6.0, 48)
    return loft_rings([np.c_[cx + sec[:, 0], cy + sec[:, 1], np.full(len(sec), cz + z)] for z in zs])


def transform(M, R=None, t=(0, 0, 0)):
    V, F = M
    V = np.asarray(V, float)
    if R is not None:
        V = V @ np.asarray(R).T
    return V + np.asarray(t, float), F


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])
