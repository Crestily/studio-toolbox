"""A SWEPT TUBE: a closed solid along a polyline, with per-station radii, that ends in a POINT when asked to.

General - it knows about a curve, a radius and a section, not about claws. It exists because the eagle's claws and
toes were declared to the implicit body as thin bones and extracted at a 13 mm cell: the hallux claw's tip came out
as a closed 36-face island sitting a fraction of a millimetre clear of the claw it belongs to, and the thin-feature
guard measured 25 of 37 declared bones thinner than one cell. A feature thinner than the cell is not a resolution
setting to tune, it is a feature that has to be meshed rather than sampled.

WHY A POINT AND NOT A TINY RING. The tail's vane grids narrow to a point by collapsing their last row, which is
22 zero-area triangles at the tip and the reason PRIM_TIP_FLOOR exists in the scene. A tube that ends at r = 0 ends
at ONE VERTEX with a fan onto the last real ring, so there is no collapsed row to degenerate: the tip is a point in
the geometry, not a ring of coincident vertices pretending to be one.

  sweep_tube(P, R)        closed, chi +2, no degenerate faces, apex when a terminal radius is 0
  volume(V, F)            signed volume, used by the pins and to orient the faces
  chi(V, F)               V - E + F, validated before it is read (an odd chi is a pinch, not a genus)

Frames are carried along the curve by parallel transport, so a curved sweep does not spin about its own axis.
"""
import numpy as np


def _rot(v, ax, ang):
    c, s = np.cos(ang), np.sin(ang)
    return v * c + np.cross(ax, v) * s + ax * float(ax @ v) * (1.0 - c)


def _frames(P):
    """Tangent plus a parallel-transported normal at every station."""
    m = len(P)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    up = np.array([0.0, 0.0, 1.0]) if abs(float(T[0][2])) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(up, T[0]); e1 /= max(np.linalg.norm(e1), 1e-12)
    E1 = [e1]
    for i in range(1, m):
        v = np.cross(T[i - 1], T[i]); s = float(np.linalg.norm(v))
        if s < 1e-12:
            E1.append(E1[-1])
        else:
            E1.append(_rot(E1[-1], v / s, np.arctan2(s, float(T[i - 1] @ T[i]))))
    E1 = np.asarray(E1)
    E1 -= (E1 * T).sum(1, keepdims=True) * T
    E1 /= np.maximum(np.linalg.norm(E1, axis=1, keepdims=True), 1e-12)
    E2 = np.cross(T, E1)
    return T, E1, E2


def sweep_tube(P, R, ry=None, n=24, e=2.0):
    """Closed solid swept along the polyline P (m,3) with semi-axes R (and ry, default R) per station.

    `e` is the section's superellipse exponent: e = 2 is an ellipse, and a larger e squares the section off toward a
    plate. A plate is what a tail is, and a plate with a real edge is the whole reason a tail gets meshed rather than
    sampled - an extractor at one cell cannot hold a 13 mm slab's edge and pinches at its midplane.

    A station whose two radii are both 0 becomes a single vertex, and the surface meets it in a fan - so a claw
    tapers to a real point with no degenerate triangles and no tip floor."""
    P = np.asarray(P, float)
    m = len(P)
    R = np.broadcast_to(np.asarray(R, float), (m,)).astype(float)
    ry = R.copy() if ry is None else np.broadcast_to(np.asarray(ry, float), (m,)).astype(float)
    T, E1, E2 = _frames(P)
    th = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    V, rings = [], []
    for i in range(m):
        if R[i] <= 0.0 and ry[i] <= 0.0:
            rings.append([len(V)]); V.append(P[i])
        else:
            idx = []
            for t in th:
                idx.append(len(V))
                c, s_ = np.cos(t), np.sin(t)
                if e == 2.0:
                    cx, cy = c, s_
                else:
                    k = 2.0 / e
                    cx = np.sign(c) * abs(c) ** k
                    cy = np.sign(s_) * abs(s_) ** k
                V.append(P[i] + R[i] * cx * E1[i] + ry[i] * cy * E2[i])
            rings.append(idx)
    F = []
    # a terminal RING is closed by a fan to its own centre; a terminal POINT is closed by the side loop itself,
    # and adding a cap fan there as well would duplicate every face of the cone.
    if len(rings[0]) > 1:
        c0 = len(V); V.append(P[0])
        for j in range(n):
            F.append([c0, rings[0][(j + 1) % n], rings[0][j]])
    for i in range(m - 1):
        a, b = rings[i], rings[i + 1]
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for j in range(n):
                k = (j + 1) % n
                F.append([a[0], b[k], b[j]])
        elif len(b) == 1:
            for j in range(n):
                k = (j + 1) % n
                F.append([a[j], a[k], b[0]])
        else:
            for j in range(n):
                k = (j + 1) % n
                F.append([a[j], a[k], b[k]])
                F.append([a[j], b[k], b[j]])
    if len(rings[-1]) > 1:
        c1 = len(V); V.append(P[-1])
        for j in range(n):
            F.append([c1, rings[-1][j], rings[-1][(j + 1) % n]])
    V = np.asarray(V, float); F = np.asarray(F, int)
    if volume(V, F) < 0.0:
        F = F[:, ::-1].copy()
    return V, F


def volume(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def chi(V, F):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.sort(e, axis=1)
    return len(V) - len(np.unique(e, axis=0)) + len(F)
