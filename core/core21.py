# Clay: the add side of the kit. Carve can only take away, so anything that has to stand out - a nose,
# a lip, a brow, a handle on a cup - has to be material placed on the mass and then worked. A lump is
# placed where the surface under it is, not at a hand-typed depth, and it joins with a blend radius so
# there is no seam. The same pass can still cut, so a nose is built up while the face is carved around it.
import numpy as np
from core20 import blend, surface_x, snap_ops, brush_stack

def surface_normal(field, p, eps=0.0015):
    """Outward normal of a field at a point, from its gradient. One field, six probes."""
    p = np.asarray(p, float)
    g = np.zeros(3)
    for i in range(3):
        a = p.copy(); b = p.copy(); a[i] -= eps; b[i] += eps
        g[i] = float(field(b[None, :])[0] - field(a[None, :])[0])
    return g / max(np.linalg.norm(g), 1e-9)

def clay_lumps(mass, P, lumps, lo, hi):
    """Place lumps of material on a mass and join them with a blend radius. A lump is:
    at (x, y, z) with x ignored when snap is on, size (rx, ry, rz), out = how far its centre stands
    outside the surface, k = blend radius (the seam width), and either kind 'ball' or 'capsule' with
    `to` and `r1`. Nothing here knows what the shape is."""
    d = mass(P)
    for L in lumps:
        at = np.asarray(L['at'], float).copy()
        if L.get('snap', True) and not L.get('resolved'):
            x = surface_x(mass, [(at[1], at[2])], lo, hi, n=241)[0]
            if np.isfinite(x):
                nrm = surface_normal(mass, [x, at[1], at[2]])
                at = np.array([x, at[1], at[2]]) + nrm * float(L.get('out', 0.0))
        sz = np.asarray(L.get('size', (0.01, 0.01, 0.01)), float)
        if L.get('kind', 'ball') == 'capsule':
            b = at + np.asarray(L.get('to', (0, 0, 0)), float)
            r1 = float(L.get('r1', sz[0]))
            f = capsule(P, at, b, float(sz[0]), r1)
        else:
            f = ellipsoid(P, at, sz)
        d = blend(d, f, float(L.get('k', 0.010)))
    return d

def resolve_lumps(mass, lumps, lo, hi):
    """Find where each lump sits on the mass once, so the SDF can then be evaluated without searching.
    A lump asked for at a (y, z) station comes back with its x and its outward offset already applied."""
    out = []
    for L in lumps:
        L = dict(L); at = np.asarray(L['at'], float).copy()
        x = surface_x(mass, [(at[1], at[2])], lo, hi, n=241)[0]
        if np.isfinite(x):
            nrm = surface_normal(mass, [x, at[1], at[2]])
            at = np.array([x, at[1], at[2]]) + nrm * float(L.get('out', 0.0))
        L['at'] = list(at); L['resolved'] = True
        out.append(L)
    return out

def capsule(P, a, b, r0, r1):
    """A tapered capsule: a round-ended rod from a to b. A lump, a coil, a strand, a finger."""
    P = np.asarray(P, float); a = np.asarray(a, float); b = np.asarray(b, float)
    ab = b - a; L2 = float(ab @ ab) + 1e-12
    t = np.clip(((P - a) @ ab) / L2, 0, 1)
    r = r0 + (r1 - r0) * t
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1) - r

def ellipsoid(P, c, r):
    P = np.asarray(P, float); c = np.asarray(c, float); r = np.asarray(r, float)
    q = (P - c) / r
    k0 = np.linalg.norm(q, axis=1); k1 = np.linalg.norm(q / r, axis=1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)

def coil_path(centre, axis, turns=3.0, radius=0.012, rise=0.0, n=64, up=(0, 0, 1)):
    """A helix: what a rolled coil of clay is. Feed it to brush_path as a stroke and it rolls a ridge."""
    c = np.asarray(centre, float); ax = np.asarray(axis, float); ax /= max(np.linalg.norm(ax), 1e-9)
    u = np.asarray(up, float); u = u - ax * (u @ ax)
    if np.linalg.norm(u) < 1e-6: u = np.array([1.0, 0, 0]) - ax * ax[0]
    u /= max(np.linalg.norm(u), 1e-9); w = np.cross(ax, u)
    out = []
    for i in range(n):
        a = 2 * np.pi * turns * i / (n - 1.0)
        out.append(list(c + radius * (np.cos(a) * u + np.sin(a) * w) + ax * (rise * i / (n - 1.0))))
    return out

def drag_path(centre, direction, length, n=8):
    """A stroke that drags material along a direction. A drag is a short straight path."""
    c = np.asarray(centre, float); d = np.asarray(direction, float); d /= max(np.linalg.norm(d), 1e-9)
    return [list(c + d * (length * i / (n - 1.0))) for i in range(n)]

def clay_pass(mass, P, spec, lo, hi):
    """One pass of add and carve on the same mass: lumps first (material placed and joined), then the
    brush stack (push, pull, cut, groove) on the surface that results. spec = {'lumps': [...], 'brush': [...]}
    `floor` keeps a wall of at least that thickness: a groove that would cut through the mass stops at the
    floor instead, which is what stops a crease from punching a hole in a thin cheek."""
    d = clay_lumps(mass, P, spec.get('lumps') or [], lo, hi)
    ops = spec.get('brush') or []
    if ops:
        host = lambda Q: clay_lumps(mass, Q, spec.get('lumps') or [], lo, hi)
        d = brush_stack(d, P, snap_ops(host, ops, lo, hi))
    floor = float(spec.get('floor', 0.0) or 0.0)
    if floor > 0.0:
        d = np.minimum(d, mass(P) + floor)
    return d
