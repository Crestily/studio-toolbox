"""leafgen: place many small things on a hierarchy of members, by branch order. General, numbers only.

ordered(segs, ...) takes members as (a, b, r0, r1, order) and returns (at, aim) for instancing.
Rules (no object names, no image):
  1. density follows member size: leaves ride on the finest members, density falls as the member
     radius rises (dens = exp(-(r - r_min) / r_decay)), and members thicker than r_max carry none.
  2. every member belongs to a chain of ancestors; at three size levels (coarse, mid, fine) the ancestor
     that first drops under that radius owns a random vigour (lognormal, with a chance of zero).
     A member's density is multiplied by the product of its three owners' vigours, so a whole sub-tree
     can thin out or go bare, at three scales. That is what makes many gaps of different sizes.
  3. leaves are placed along the member, on its surface, aimed along the member blended with the outward
     direction from a centre and a little upward, with a random cone.
"""
import numpy as np
from scipy.spatial import cKDTree


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def parents(A, B):
    """Index of the member whose end is this member's start (-1 for roots)."""
    tree = cKDTree(B)
    d, i = tree.query(A)
    par = np.where(d < 1e-6, i, -1)
    idx = np.arange(len(A))
    par[par == idx] = -1
    return par


def owner_at(par, r, level_r):
    """For every member, the nearest ancestor (or itself) whose radius is >= level_r (itself if none)."""
    own = np.arange(len(par))
    order = np.argsort(-r)          # thick first: parents are thicker than children along a chain, mostly
    out = np.full(len(par), -1)
    # iterate until stable: walk up while the radius is below level_r
    cur = own.copy()
    for _ in range(64):
        up = (r[cur] < level_r) & (par[cur] >= 0)
        if not up.any():
            break
        cur = np.where(up, par[cur], cur)
    return cur


LEVELS = ((0.060, 0.35, 0.30), (0.028, 0.45, 0.20), (0.012, 0.55, 0.08))


def ordered(segs, n_leaves=34000, r_min=0.004, r_decay=0.010, r_max=0.040,
            levels=((0.060, 0.35, 0.30), (0.028, 0.45, 0.20), (0.012, 0.55, 0.08)),
            centre=(0.0, 0.0, 6.8), outward=0.55, up_bias=0.25, cone=0.55, seed=1.0):
    """levels: (owner radius, lognormal sigma of vigour, probability the owner is bare)."""
    rng = np.random.default_rng(int(seed * 7919))
    A = np.array([s[0] for s in segs], float); B = np.array([s[1] for s in segs], float)
    r = 0.5 * (np.array([s[2] for s in segs], float) + np.array([s[3] for s in segs], float))
    L = np.linalg.norm(B - A, axis=1)
    par = parents(A, B)
    w = np.exp(-(r - r_min) / r_decay) * (r < r_max)
    for rad, sig, p0 in levels:
        own = owner_at(par, r, rad)
        uniq, inv = np.unique(own, return_inverse=True)
        vig = np.exp(rng.normal(-0.5 * sig * sig, sig, len(uniq))) * (rng.random(len(uniq)) > p0)
        w = w * vig[inv]
    mass = w * L
    rate = n_leaves / max(mass.sum(), 1e-9)
    cnt = rng.poisson(mass * rate)
    seg = np.repeat(np.arange(len(segs)), cnt)
    n = len(seg)
    t = rng.random(n)
    d = _unit(B[seg] - A[seg])
    P = A[seg] + t[:, None] * (B[seg] - A[seg])
    out = _unit(P - np.asarray(centre, float))
    rnd = _unit(rng.normal(size=(n, 3)))
    aim = _unit(d * (1.0 - outward) + out * outward + np.array([0, 0, up_bias]) + cone * rnd)
    P = P + rnd * r[seg][:, None] * 1.1
    return P, aim
