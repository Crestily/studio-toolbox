"""Thin members rendered as real geometry, not through a distance field.

A field extractor has a cell size; anything thinner than about one cell vanishes. These tools mesh
thin members directly, so a skeleton can keep thinning for as many generations as it likes and every
twig still renders with its true radius.

tubes(segs, sides) -> (verts, faces)
    Each member is swept into a tapered tube of `sides` facets with its real start and end radii.
    Chained members meet at their shared joint; no caps, because another member (or a leaf) is there.
split_thin(segs, r) -> (thick, thin)
    One call that parts a skeleton at the radius where the field stops seeing members.
"""
import numpy as np
from core27 import _vnorm, _perp


def split_thin(segs, r=0.030):
    thick = [s for s in segs if s[3] > r]
    thin = [s for s in segs if s[3] <= r]
    return thick, thin


def tubes(segs, sides=5):
    if not segs:
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    A = np.array([s[0] for s in segs], float); B = np.array([s[1] for s in segs], float)
    RA = np.array([s[2] for s in segs], float); RB = np.array([s[3] for s in segs], float)
    n = len(segs)
    D = _vnorm(B - A)
    U = np.stack([_perp(d) for d in D])
    W = np.cross(D, U)
    t = np.arange(sides) * (2 * np.pi / sides)
    ring = np.cos(t)[:, None, None] * U[None] + np.sin(t)[:, None, None] * W[None]   # sides, n, 3
    VA = A[None] + ring * RA[None, :, None]
    VB = B[None] + ring * RB[None, :, None]
    V = np.concatenate([VA.transpose(1, 0, 2), VB.transpose(1, 0, 2)], 1).reshape(-1, 3)  # per member: sides A-verts, sides B-verts
    i = np.arange(sides); j = (i + 1) % sides
    base = np.arange(n) * 2 * sides
    a0 = (base[:, None] + i[None]).ravel(); b0 = (base[:, None] + sides + i[None]).ravel()
    a1 = (base[:, None] + j[None]).ravel(); b1 = (base[:, None] + sides + j[None]).ravel()
    F = np.stack([np.stack([a0, b0, b1], 1), np.stack([a0, b1, a1], 1)], 1).reshape(-1, 3)
    return V, F.astype(int)
