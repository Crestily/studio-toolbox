"""core13: strands and fibres. One family for hair, fur, grass, rope, wire, whiskers, tassels.
Data: guide curves (n, m, 3). Operations: sample_surface (roots), grow_guides (flow, gravity, curl, noise, keep-out),
clump_strands (children around guides, tightening to the tip), strands_to_cloud (ribbon or tube points with normals, width taper).
Nothing here names a subject. A style is a dict of numbers (see build_strands)."""
import numpy as np


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def sample_surface(verts, faces, n, include=(), exclude=(), seed=0):
    """n roots on a mesh, area weighted, kept where every include plane (normal, offset) has n.p > offset and no exclude box
    (lo, hi) holds the point. Returns points and unit normals."""
    rng = np.random.RandomState(seed)
    f = np.asarray(faces); a, b, c = verts[f[:, 0]], verts[f[:, 1]], verts[f[:, 2]]
    cr = np.cross(b - a, c - a); area = np.linalg.norm(cr, axis=1) / 2
    ctr = (a + b + c) / 3
    ok = np.ones(len(f), bool)
    for nrm, off in include: ok &= ctr @ np.asarray(nrm, float) > off
    for lo, hi in exclude: ok &= ~np.all((ctr > np.asarray(lo)) & (ctr < np.asarray(hi)), 1)
    idx = np.nonzero(ok)[0]
    if len(idx) == 0: return np.zeros((0, 3)), np.zeros((0, 3))
    w = area[idx] / area[idx].sum()
    pick = idx[rng.choice(len(idx), size=n, p=w)]
    u, v = rng.rand(n, 1), rng.rand(n, 1); fl = (u + v) > 1; u[fl], v[fl] = 1 - u[fl], 1 - v[fl]
    P = a[pick] + u * (b[pick] - a[pick]) + v * (c[pick] - a[pick])
    return P, _unit(cr[pick])


def _fd_grad(field, P, e=0.004):
    k = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], float)
    g = sum(k[i] * field(P + k[i] * e)[:, None] for i in range(4))
    return _unit(g)


def grow_guides(roots, normals, length, steps=16, lead=0.6, up=0.0, out=0.0, gravity=0.0, curl=0.0, wave=0.0,
                axis=(0, 0, 1), centre=(0, 0, 0), noise=0.0, keep_out=None, margin=0.006, length_var=0.25, seed=0):
    """Grow one guide curve from each root. Start direction is the surface normal; every step turns it toward `up` (a
    world axis, negative = down), `out` (away from `centre`), then adds gravity (pull along -axis, growing with length),
    a curl (sideways turn rate) and a low random wobble. keep_out is a field: points inside it (+margin) are pushed out.
    Returns (n, steps+1, 3)."""
    rng = np.random.RandomState(seed)
    n = len(roots); ax = _unit(np.asarray(axis, float)); ce = np.asarray(centre, float)
    L = length * (1 + length_var * (rng.rand(n, 1) * 2 - 1))
    d = normals.copy(); p = roots.copy(); out_c = [p.copy()]
    side0 = _unit(np.cross(d, ax + 1e-3))
    for s in range(steps):
        t = (s + 1) / steps
        radial = _unit(p - ce)
        want = d * lead + ax * up + radial * out - ax * gravity * t
        want = want + side0 * (curl * np.sin(np.pi * t)) + wave * np.sin(rng.rand(n, 1) * 6.28 + t * 9.0) * _unit(np.cross(d, ax + 1e-3))
        if noise: want = want + noise * rng.randn(n, 3)
        d = _unit(0.55 * d + 0.45 * _unit(want))
        p = p + d * (L / steps)
        if keep_out is not None:
            for _ in range(2):
                f = keep_out(p); m = f < margin
                if m.any(): p[m] += _fd_grad(keep_out, p[m]) * (margin - f[m])[:, None]
        out_c.append(p.copy())
    return np.stack(out_c, 1)


def clump_strands(guides, children=5, radius=0.012, tighten=0.8, length_shrink=0.25, seed=0):
    """Each guide gets `children` strands around it. Offsets are in the plane across the guide and shrink toward the tip by
    `tighten` (1 = they meet at the tip), so a clump closes to a point. Some children are shorter. Returns (n*children, m, 3)."""
    rng = np.random.RandomState(seed)
    n, m, _ = guides.shape
    T = _unit(np.gradient(guides, axis=1))
    ref = np.array([0, 0, 1.0]); B = _unit(np.cross(T, ref + 1e-3)); N = _unit(np.cross(T, B))
    tt = np.linspace(0, 1, m)[None, :, None]
    prof = (1 - tighten * tt ** 1.2)
    out = []
    for c in range(children):
        a = rng.rand(n, 1, 1) * 6.283; r = radius * (0.35 + 0.65 * rng.rand(n, 1, 1)) if c else radius * 0
        off = (np.cos(a) * B + np.sin(a) * N) * r * prof
        g = guides + off
        k = 1 - length_shrink * rng.rand(n, 1, 1) if c else 1.0
        if c:
            g = guides[:, :1] + (g - guides[:, :1]) * k
        out.append(g)
    return np.concatenate(out, 0)


def strands_to_cloud(curves, width=0.008, taper=0.9, flat=0.4, sides=8, step=0.003, ref=(0, 0, 1), tip=0.0):
    """Thick curves as dense surface points with normals (a ribbon of half-width `width` and half-thickness width*flat that
    tapers to (1-taper) of its width at the tip). flat=1 gives a round tube. Returns verts, normals, strand id per vertex."""
    n, m, _ = curves.shape
    T = _unit(np.gradient(curves, axis=1))
    B = _unit(np.cross(T, np.asarray(ref, float) + 1e-3)); N = _unit(np.cross(T, B))
    seg = np.linalg.norm(np.diff(curves, axis=1), axis=2).sum(1).max()
    k = max(m, int(seg / step))
    u = np.linspace(0, m - 1, k)
    i0 = np.minimum(u.astype(int), m - 2); fr = (u - i0)[None, :, None]
    C = curves[:, i0] * (1 - fr) + curves[:, i0 + 1] * fr
    Bi = _unit(B[:, i0] * (1 - fr) + B[:, i0 + 1] * fr); Ni = _unit(N[:, i0] * (1 - fr) + N[:, i0 + 1] * fr)
    t = (u / (m - 1))[None, :, None]
    w = width * (1 - taper * t ** 1.3)
    if tip > 0:                       # round tip: the last `tip` of the length closes like a hemisphere
        q = np.clip((t - (1 - tip)) / tip, 0, 1); w = w * np.sqrt(np.clip(1 - q * q, 0, 1))
    V, Nn, S = [], [], []
    for th in np.linspace(0, 2 * np.pi, sides, endpoint=False):
        ct, st = np.cos(th), np.sin(th)
        V.append(C + (ct * w) * Bi + (st * w * flat) * Ni)
        Nn.append(_unit(ct / np.maximum(w, 1e-6) * Bi + st / np.maximum(w * flat, 1e-6) * Ni))
        S.append(np.broadcast_to(np.arange(n)[:, None], (n, k)))
    return np.concatenate([v.reshape(-1, 3) for v in V]), np.concatenate([x.reshape(-1, 3) for x in Nn]), np.concatenate([s.reshape(-1) for s in S])


def build_strands(surface_v, surface_f, style, keep_out=None, seed=0):
    """A strand family member from numbers only. style keys: roots {n, include, exclude}, grow {...grow_guides args},
    clump {children, radius, tighten, length_shrink} or None, shape {width, taper, flat, sides}. Several layers: pass a
    list of styles. Returns verts, normals."""
    layers = style if isinstance(style, list) else [style]
    V, N = [], []
    for i, st in enumerate(layers):
        if 'curves' in st:               # explicit guides: a finger, a stem, a wire
            from core14 import curve_guides
            g = curve_guides(st['curves'], st.get('steps', 12))
            if 'place' in st:
                pl = st['place']; from core11 import _rot
                Ri = _rot(pl['axis'], -pl['deg']); src = np.asarray(pl['src']); dst = np.asarray(pl['dst'])
                g = (g - src) @ Ri + dst
            if st.get('clump'): g = clump_strands(g, seed=seed + 7 * i, **st['clump'])
            v, n, _ = strands_to_cloud(g, **st['shape']); V.append(v); N.append(n); continue
        r = st['roots']
        P, Nr = sample_surface(surface_v, surface_f, r['n'], r.get('include', ()), r.get('exclude', ()), seed=seed + i)
        if len(P) == 0: continue
        g = grow_guides(P, Nr, keep_out=keep_out, seed=seed + 11 * i, **st['grow'])
        if st.get('clump'): g = clump_strands(g, seed=seed + 7 * i, **st['clump'])
        v, n, _ = strands_to_cloud(g, **st['shape'])
        V.append(v); N.append(n)
    return np.concatenate(V), np.concatenate(N)
