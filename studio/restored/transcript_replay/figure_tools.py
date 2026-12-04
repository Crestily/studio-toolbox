"""General organic-figure tools on top of the studio core: tapered and curved limbs, hair
spikes, smooth blob unions, rounded plates, belts that follow a body, grooves, rotation.
Pure numpy; no character or object knowledge lives here.
"""
import numpy as np


def _a(v):
    return np.asarray(v, dtype=float)


def taper_capsule(P, a, b, r0, r1=None):
    """Round cone from a to b: radius r0 at a, r1 at b. A limb, a finger, a hair spike."""
    a = _a(a); b = _a(b)
    if r1 is None:
        r1 = r0
    ab = b - a
    L2 = float(ab @ ab)
    if L2 < 1e-12:
        return np.linalg.norm(P - a, axis=1) - max(r0, r1)
    t = np.clip(((P - a) @ ab) / L2, 0.0, 1.0)
    proj = a + t[:, None] * ab
    return np.linalg.norm(P - proj, axis=1) - (r0 + (r1 - r0) * t)


def curved_capsule(P, a, b, ctrl, r0, r1=None, segs=6):
    """A limb or spike with a bend: chain of tapered capsules along a quadratic curve."""
    if r1 is None:
        r1 = r0
    a = _a(a); b = _a(b); c = _a(ctrl)
    ts = np.linspace(0.0, 1.0, segs + 1)
    pts = [((1 - t) ** 2) * a + 2 * (1 - t) * t * c + (t * t) * b for t in ts]
    d = None
    for i in range(segs):
        seg = taper_capsule(P, pts[i], pts[i + 1], r0 + (r1 - r0) * ts[i], r0 + (r1 - r0) * ts[i + 1])
        d = seg if d is None else np.minimum(d, seg)
    return d


def spikes(P, roots, tips, r0=0.02, r1=0.003, bend=0.25, segs=5):
    """Hair or quill spikes: one bowed tapered capsule per root, unioned."""
    d = None
    for a, b in zip(roots, tips):
        a = _a(a); b = _a(b)
        L = np.linalg.norm(b - a)
        out = (b - a) / max(L, 1e-9)
        side = np.cross(out, np.array([0.0, 0.0, 1.0]))
        if np.linalg.norm(side) < 1e-6:
            side = np.array([1.0, 0.0, 0.0])
        side = side / np.linalg.norm(side)
        ctrl = 0.5 * (a + b) + side * bend * L
        s = curved_capsule(P, a, b, ctrl, r0, r1, segs=segs)
        d = s if d is None else np.minimum(d, s)
    return d


def blob(parts, k=0.02):
    """Smooth union of a list of distance arrays: an organic mass from simple blobs."""
    d = parts[0]
    for p in parts[1:]:
        h = np.clip(0.5 + 0.5 * (p - d) / k, 0.0, 1.0)
        d = p * (1 - h) + d * h - k * h * (1 - h)
    return d


def rounded_plate(P, c, half, r):
    """A plate with rounded edges: a protector plate, a buckle, a badge."""
    q = np.abs(P - _a(c)) - (_a(half) - r)
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(1), 0.0) - r


def belt(P, c, radii, thick, z0, half_h):
    """A belt that follows an ellipsoid body: a headband, a cuff, a hem."""
    q = (P - _a(c)) / _a(radii)
    e = (np.linalg.norm(q, axis=1) - 1.0) * float(np.min(radii))
    return np.maximum(np.abs(e) - thick, np.abs(P[:, 2] - z0) - half_h)


def rot_about(P, c, axis, deg):
    """Rotate points about an axis through c, in degrees."""
    c = _a(c); ax = _a(axis); ax = ax / np.linalg.norm(ax)
    th = np.radians(deg)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    R = np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * (K @ K)
    return (P - c) @ R.T + c
