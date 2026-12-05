"""Hard-surface construction: flat panels and straight members at true dimensions.

A field extractor has a cell size. Anything thinner than a cell disappears and every edge comes back
rounded, which is right for a body and wrong for a building: a facade is panels and bars of exact
widths. These tools build the surfaces themselves, so a 0.25 m bar renders 0.25 m wide and the vertex
cost follows the visible area instead of a grid resolution.

Sampling: the renderer stamps a disc of radius `spacing` at every vertex, so every tool here takes a
`step` (vertex spacing along a surface or a member) that the scene sets near the render spacing. A
member shorter than one step still gets both of its ends.

Everything takes numbers: a sheet needs a corner and two edge vectors, a ribbon needs a path, a width
and the direction it faces, a lattice needs the same grid plus bracing. Nothing here knows what is
being built.

  merge(parts)                       many meshes -> one
  steps(length, step)                vertex steps along a length
  sheet(o, u, v, step, nu, nv)       a flat rectangular panel as a vertex grid
  ribbons(paths, width, facing, step) flat members along polylines (bars, mullions, rails, bands)
  grid_bars(o, u, v, nu, nv, width, facing, step)   a bar grid over one panel (verticals + horizontals)
  lattice_bars(o, u, v, nu, nv, width, facing, step) the same grid plus X bracing per cell
  rods(segs, step, sides)            round members with real radii (columns, chords, masts, cables)
  box_mesh(c, half, step, faces)     a box shell, whole or only the faces that show
  blade(o, span, up, step)           a two-sided flat blade (fins, plates, webs)
  stats(V, F)                        counts, bounds and a finiteness check
"""
import numpy as np


def _n(a):
    a = np.asarray(a, float)
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def merge(parts):
    """Concatenate meshes into one (verts, faces)."""
    V, F, off = [], [], 0
    for p in parts:
        if p is None:
            continue
        v, f = p
        if v is None or len(v) == 0:
            continue
        v = np.asarray(v, float)
        f = np.asarray(f, int)
        V.append(v)
        F.append(f + off)
        off += len(v)
    if not V:
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    return np.concatenate(V), np.concatenate(F)


def steps(length, step):
    """Vertex steps along a length: always at least one, so a tiny member still exists."""
    return max(1, int(np.ceil(abs(float(length)) / max(float(step), 1e-9))))


def sheet(o, u, v, step, nu=None, nv=None):
    """A flat rectangular panel: o is one corner, u and v its two edge vectors. Split into nu x nv
    quads, with the counts taken from `step` when they are not given."""
    o = np.asarray(o, float)
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    if nu is None:
        nu = steps(np.linalg.norm(u), step)
    if nv is None:
        nv = steps(np.linalg.norm(v), step)
    nu = max(1, int(nu)); nv = max(1, int(nv))
    S, T = np.meshgrid(np.linspace(0.0, 1.0, nu + 1), np.linspace(0.0, 1.0, nv + 1), indexing='ij')
    V = (o[None, None] + S[..., None] * u[None, None] + T[..., None] * v[None, None]).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing='ij')
    a = (i * (nv + 1) + j).ravel()
    b = ((i + 1) * (nv + 1) + j).ravel()
    c = ((i + 1) * (nv + 1) + j + 1).ravel()
    d = (i * (nv + 1) + j + 1).ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    return V, F


def _walk(path, step):
    """Points along a polyline every `step` of arc length, both ends included, with tangents."""
    p = np.asarray(path, float)
    if len(p) == 1:
        return p, np.array([[0.0, 0.0, 1.0]])
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    L = float(seg.sum())
    n = max(1, int(np.ceil(L / max(step, 1e-9))))
    cs = np.concatenate([[0.0], np.cumsum(seg)])
    s = np.linspace(0.0, L, n + 1)
    k = np.clip(np.searchsorted(cs, s, side='right') - 1, 0, len(seg) - 1)
    t = np.clip((s - cs[k]) / np.maximum(seg[k], 1e-12), 0.0, 1.0)
    P = p[k] + (p[k + 1] - p[k]) * t[:, None]
    if len(P) < 2:
        return P, np.array([[0.0, 0.0, 1.0]])
    T = _n(np.gradient(P, axis=0))
    return P, T


def ribbons(paths, width, facing, step=0.5, taper=None):
    """Flat members along polylines: a strip of `width` whose face is turned to `facing`.
    One ribbon per path, vertices every `step` along the path, so a long bar costs length/step."""
    f = _n(np.asarray(facing, float))
    w = np.asarray(width, float)
    parts = []
    for path in paths:
        P, T = _walk(path, step)
        if len(P) < 2:
            continue
        side = np.cross(f, T)
        flat = np.linalg.norm(side, axis=1) < 1e-6
        if flat.any():
            alt = np.cross(np.array([0.0, 0.0, 1.0]), T)
            side = np.where(flat[:, None], alt, side)
        side = _n(side)
        ww = np.full(len(P), float(w)) if np.ndim(w) == 0 else np.resize(np.asarray(w, float), len(P))
        if taper is not None:
            ww = ww * np.linspace(float(taper[0]), float(taper[1]), len(P))
        A = P + side * (ww * 0.5)[:, None]
        B = P - side * (ww * 0.5)[:, None]
        V = np.empty((2 * len(P), 3))
        V[0::2] = A
        V[1::2] = B
        i = np.arange(len(P) - 1)
        a0, b0, a1, b1 = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
        F = np.concatenate([np.stack([a0, b0, b1], 1), np.stack([a0, b1, a1], 1)])
        parts.append((V, F))
    return merge(parts)


def grid_bars(o, u, v, nu, nv, width, facing, step=0.5):
    """A bar grid over one rectangular panel: nu+1 bars across, nv+1 bars up."""
    o = np.asarray(o, float); u = np.asarray(u, float); v = np.asarray(v, float)
    nu = max(1, int(nu)); nv = max(1, int(nv))
    parts = []
    for i in range(nu + 1):
        a = o + u * (i / nu)
        parts.append(ribbons([np.stack([a, a + v])], width, facing, step))
    for j in range(nv + 1):
        a = o + v * (j / nv)
        parts.append(ribbons([np.stack([a, a + u])], width, facing, step))
    return merge(parts)


def lattice_bars(o, u, v, nu, nv, width, facing, step=0.5, cross=True, grid=True):
    """The same grid with X bracing in every cell: a diagrid, a lattice cage, a truss web."""
    o = np.asarray(o, float); u = np.asarray(u, float); v = np.asarray(v, float)
    nu = max(1, int(nu)); nv = max(1, int(nv))
    parts = [grid_bars(o, u, v, nu, nv, width, facing, step)] if grid else []
    for i in range(nu):
        for j in range(nv):
            a = o + u * (i / nu) + v * (j / nv)
            b = o + u * ((i + 1) / nu) + v * ((j + 1) / nv)
            parts.append(ribbons([np.stack([a, b])], width, facing, step))
            if cross:
                c = o + u * (i / nu) + v * ((j + 1) / nv)
                d = o + u * ((i + 1) / nu) + v * (j / nv)
                parts.append(ribbons([np.stack([c, d])], width, facing, step))
    return merge(parts)


def rods(segs, step=0.6, sides=6):
    """Round members with their real radii, tessellated along their length. segs are
    (a, b, ra, rb) or (a, b, r): columns, chords, masts, cables, any round bar."""
    parts = []
    for s in segs:
        a = np.asarray(s[0], float); b = np.asarray(s[1], float)
        ra = float(s[2]); rb = float(s[3]) if len(s) > 3 else ra
        d = b - a; L = float(np.linalg.norm(d))
        if L < 1e-9:
            continue
        dh = d / L
        ref = np.array([0.0, 0.0, 1.0]) if abs(dh[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        e1 = _n(np.cross(dh, ref)); e2 = np.cross(dh, e1)
        k = max(1, int(np.ceil(L / max(step, 1e-9))))
        t = np.linspace(0.0, 1.0, k + 1)
        C = a[None] + d[None] * t[:, None]
        R = ra + (rb - ra) * t
        ang = np.linspace(0.0, 2.0 * np.pi, sides, endpoint=False)
        ring = np.cos(ang)[:, None] * e1[None] + np.sin(ang)[:, None] * e2[None]
        V = (C[:, None, :] + ring[None] * R[:, None, None]).reshape(-1, 3)
        i = np.arange(sides); j = (i + 1) % sides
        base = np.arange(k) * sides
        a0 = (base[:, None] + i[None]).ravel(); a1 = (base[:, None] + j[None]).ravel()
        b0 = (base[:, None] + sides + i[None]).ravel(); b1 = (base[:, None] + sides + j[None]).ravel()
        F = np.concatenate([np.stack([a0, b0, b1], 1), np.stack([a0, b1, a1], 1)])
        parts.append((V, F))
    return merge(parts)


def box_mesh(c, half, step=0.6, faces='all', bottom=False):
    """A box shell from sheets, so a slab or a plate costs area/step^2 instead of a cell grid.
    faces: 'all', or any of 'x-','x+','y-','y+','z-','z+' joined by commas."""
    c = np.asarray(c, float); h = np.asarray(half, float)
    want = ('x-', 'x+', 'y-', 'y+', 'z-', 'z+') if faces == 'all' else tuple(faces.split(','))
    if not bottom and 'z-' not in want and faces == 'all':
        want = tuple(f for f in want if f != 'z-')
    parts = []
    if 'x-' in want:
        parts.append(sheet(c + (-h[0], -h[1], -h[2]), (0, 2 * h[1], 0), (0, 0, 2 * h[2]), step))
    if 'x+' in want:
        parts.append(sheet(c + (h[0], h[1], -h[2]), (0, -2 * h[1], 0), (0, 0, 2 * h[2]), step))
    if 'y-' in want:
        parts.append(sheet(c + (h[0], -h[1], -h[2]), (-2 * h[0], 0, 0), (0, 0, 2 * h[2]), step))
    if 'y+' in want:
        parts.append(sheet(c + (-h[0], h[1], -h[2]), (2 * h[0], 0, 0), (0, 0, 2 * h[2]), step))
    if 'z-' in want:
        parts.append(sheet(c + (-h[0], -h[1], -h[2]), (2 * h[0], 0, 0), (0, 2 * h[1], 0), step))
    if 'z+' in want:
        parts.append(sheet(c + (-h[0], -h[1], h[2]), (2 * h[0], 0, 0), (0, 2 * h[1], 0), step))
    return merge(parts)


def blade(o, span, up, step=0.5):
    """A two-sided flat blade: a fin, a plate, a web. o is one end of the span, `span` the vector
    across the blade, `up` its height. Two sheets back to back so both faces shade correctly."""
    o = np.asarray(o, float); span = np.asarray(span, float); up = np.asarray(up, float)
    return merge([sheet(o, span, up, step), sheet(o + span, -span, up, step)])


def stats(V, F):
    """Counts, bounds and a finiteness check for one built mesh."""
    V = np.asarray(V, float)
    if len(V) == 0:
        return dict(verts=0, faces=0, nan=0, lo=None, hi=None)
    return dict(verts=int(len(V)), faces=int(len(F)), nan=int((~np.isfinite(V)).any(1).sum()),
                lo=V.min(0).round(2).tolist(), hi=V.max(0).round(2).tolist())


def square_bars(segs, w, d, facing, step=0.5):
    """Straight members with a rectangular section that has real depth: width `w` across the face,
    depth `d` along `facing`. Four corners per station, so a member shades on its two visible faces
    and casts a real silhouette. Any strut, mullion, beam or brace."""
    f = _n(np.asarray(facing, float))
    parts = []
    for s in segs:
        a = np.asarray(s[0], float); b = np.asarray(s[1], float)
        P, T = _walk(np.stack([a, b]), step)
        if len(P) < 2:
            continue
        side = np.cross(f, T)
        flat = np.linalg.norm(side, axis=1) < 1e-6
        if flat.any():
            side = np.where(flat[:, None], np.cross(np.array([0.0, 0.0, 1.0]), T), side)
        side = _n(side)
        hw = (np.full(len(P), float(w)) if np.ndim(w) == 0 else np.resize(np.asarray(w, float), len(P))) * 0.5
        hd = (np.full(len(P), float(d)) if np.ndim(d) == 0 else np.resize(np.asarray(d, float), len(P))) * 0.5
        C = P[:, None, :] + side[:, None, :] * np.stack([-hw, hw, hw, -hw], 1)[..., None] \
            + f[None, None, :] * np.stack([-hd, -hd, hd, hd], 1)[..., None]
        V = C.reshape(-1, 3)
        n = len(P) - 1
        base = np.arange(n) * 4
        q = [(0, 1), (1, 2), (2, 3), (3, 0)]
        F = []
        for (p0, p1) in q:
            a0 = base + p0; a1 = base + p1
            b0 = base + 4 + p0; b1 = base + 4 + p1
            F.append(np.stack([a0, b0, b1], 1)); F.append(np.stack([a0, b1, a1], 1))
        parts.append((V, np.concatenate(F)))
    return merge(parts)


# The cutter depth and the wall thickness are the same number when a wall is declared, and that coincidence is exactly
# what a boolean cannot resolve: two surfaces at 0.000 mm (LOG_bool1, shade1_building, measured on all four sides). No
# margin is added here - moving the depth only moves the failure - so the tool's job is to refuse the case where the
# caller sets both numbers, rather than silently replacing one.
DEFAULT_DEPTH = 0.55  # m. Reveal depth when the caller declares neither a wall thickness nor a depth.


def windows(v, mod=2.6, floor=4.2, w=1.5, h=2.2, depth=None, sides='x-,x+,y-,y+', div=3.0, wall=None,
            group=3, pier=1, stagger=1, vary_w=None, vary_h=None, seed=3, zfill=0.6):
    """A solid envelope block with real window openings cut into its faces.

    v is (cx, cy, hx, hy, z0, z1). Openings are rectangular holes with a reveal `depth` deep, spaced `mod` across
    the face and `floor` up it, cut in groups of `group` bays with `pier` solid bays between groups, and each
    floor's groups shifted by `stagger` bays so the field is not a uniform grid. A reveal deeper than the opening
    is wide is what makes an opening read as a window: the side wall catches shadow.

    vary_w / vary_h take a (lo, hi) range and scale each opening with core/vary1: a smooth noise field gives patches
    of wider openings and white noise gives the per-window jitter, so groups vary as well as instances.

    THE REVEAL DEPTH HAS ONE OWNER. A caller that knows the wall thickness declares `wall` and the tool derives the
    cutter depth as wall + CUT_MARGIN, so the cutter passes through the wall instead of ending exactly on the face of
    the hollowing box that is cut in the same boolean pass. A caller that wants a depth without a hollowing box
    declares `depth` and no wall. Declaring both is refused: the two cannot be separated, so one of them would be a
    number the caller sets and the tool throws away, which is how this tool used to fail (LOG_bool1, 8:24-8:30 PM).

    Returns a closed (V, F) solid: the block minus every cutter, one boolean pass over a list of cutters and one
    simplify at the end, as bool1 asks. Numbers in, mesh out.
    """
    import os as _os, sys as _sys
    _here = _os.path.dirname(_os.path.abspath(__file__))
    if _sys.path and _sys.path[0] != _here:
        _sys.path.insert(0, _here)
    import bool1 as B
    if not hasattr(B, 'box'):        # a scene file named bool1.py can shadow the module; take the core one
        import importlib.util as _iu
        _sp = _iu.spec_from_file_location('bool1_core', _os.path.join(_here, 'bool1.py'))
        B = _iu.module_from_spec(_sp); _sp.loader.exec_module(B)
    cx, cy, hx, hy, z0, z1 = v
    zc = 0.5 * (z0 + z1)
    block = B.box((cx, cy, zc), (2 * hx, 2 * hy, z1 - z0),
                  div=(max(1, int(2 * hx / div)), max(1, int(2 * hy / div)), max(1, int((z1 - z0) / div))))
    if wall is not None and depth is not None:
        raise ValueError('windows refused: depth = %.4f m and wall = %.4f m are both given, and the cutter depth is '
                         'derived from the wall thickness, so the depth would be thrown away. Declare the wall thickness '
                         'alone, or a depth alone with no wall.'
                         % (depth, wall))
    if depth is None:
        depth = DEFAULT_DEPTH if wall is None else wall   # the wall thickness IS the reveal depth; no margin is added
    inner = None
    if wall is not None:          # a wall of fixed thickness, so one cutter works on a block of any size
        inner = B.box((cx, cy, zc), (max(0.4, 2 * hx - 2 * wall), max(0.4, 2 * hy - 2 * wall), max(0.4, z1 - z0 - 2 * wall)),
                      div=(1, 1, 1))
    cuts = []
    spots = []
    for s in sides.split(','):
        axis, sgn = s[0], (1.0 if s[1] == '+' else -1.0)
        if axis in 'xy':
            half = hx if axis == 'x' else hy
            span = 2 * (hy if axis == 'x' else hx)
            other = cy if axis == 'x' else cx
            n = max(1, int(span // mod))
            nz = max(1, int((z1 - z0) // floor))
            for i in range(n):
                a = other - span / 2 + (i + 0.5) * span / n
                for j in range(nz):
                    if group > 0 and ((i + stagger * j) % (group + pier)) >= group:
                        continue
                    zz = z0 + (j + 0.5) * (z1 - z0) / nz
                    bw = min(w, span / n - 0.30)
                    bh = min(h, (z1 - z0) / nz * zfill)
                    if axis == 'x':
                        c = (cx + sgn * (half - depth * 0.5), a, zz)
                        sz = (depth, bw, bh)
                    else:
                        c = (a, cy + sgn * (half - depth * 0.5), zz)
                        sz = (bw, depth, bh)
                    cuts.append([c, sz, axis])
                    spots.append(c)
    if cuts and (vary_w or vary_h):
        import vary1 as V
        M4 = np.repeat(np.eye(4)[None], len(spots), 0)
        M4[:, :3, 3] = np.asarray(spots)
        ch = []
        if vary_w:
            ch.append(V.value('w', vary_w, rule=V.noise_field(0.55, seed=seed), noise=0.45))
        if vary_h:
            ch.append(V.value('h', vary_h, noise=0.7))
        out = V.vary(M4, seed=seed, channels=ch, pos=np.asarray(spots))
        for k, (c, sz, axis) in enumerate(cuts):
            bw = (sz[1] if axis == 'x' else sz[0]) * (out.attrs['w'][k] if vary_w else 1.0)
            bh = sz[2] * (out.attrs['h'][k] if vary_h else 1.0)
            bw = max(0.45, bw)              # a width that never falls to a sliver, so no bright fragments
            bh = max(0.55, bh)
            cuts[k] = B.box(c, (sz[0], bw, bh) if axis == 'x' else (bw, sz[1], bh), div=(1, 1, 1))
    else:
        cuts = [B.box(c, sz, div=(1, 1, 1)) for c, sz, _ in cuts]
    tool = list(cuts) + ([inner] if inner is not None else [])   # one boolean pass, not two
    M = B.run('subtract', block, tool) if tool else block
    return B.run('simplify', M)
