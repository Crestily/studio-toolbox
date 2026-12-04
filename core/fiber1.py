"""fiber1: procedural fiber engine. Guides -> interpolated strands -> clumps -> layered coats,
emitted as splat-ready point clouds for shade1/core16. Numbers only; nothing here names a subject.

The pipeline, each stage a function, build_coat() runs them all:

  place_roots   roots on a mesh, area-uniform (sample1) or blue-noise; density scalar or a map (P, N) -> per-m^2
  comb_*        growth direction field on the surface: callables (P, N) -> unit dir. Helpers: comb_normal,
                comb_dir, comb_tilt (rotate the normal toward a direction by an angle), comb_blend.
  grow          guide curves from roots: comb direction + gravity droop + wave + curl + length jitter,
                every parameter scalar or callable(P, N) so direction/curvature/length can change with location
  between       child strands interpolated between the k nearest guides (dense coat from few simulated guides)
  clump         strands gathered to clump guides; offset fades to the tip so a clump closes to a tuft
  emit          curves -> points. 'chain': one point per station, spacing = width (cheapest, for dense fur).
                'tube': core13.strands_to_cloud ribbon/tube (for sparse thick strands).
  build_coat    a coat is a list of layer dicts, e.g. underfur (short, dense, wavy) + guard (long, sparse, thick).
  resolve_report  numbers for what actually resolves in the splat renderer at a given camera:
                displayed strand width in output pixels, point totals, splat cost, and warnings.
  hash_rename   render file naming: pass name + 8-char content hash.
"""
import numpy as np


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _val(x, P, N):
    """A parameter is a scalar, a vector, or callable(P, N) -> per-root scalar/vector."""
    if callable(x):
        return np.asarray(x(P, N), float)
    return np.asarray(x, float)


# ----------------------------------------------------------------------------- combs (direction fields)

def comb_normal():
    return lambda P, N: N


def comb_dir(d):
    d = _unit(np.asarray(d, float))
    return lambda P, N: np.broadcast_to(d, (len(P), 3)).copy()


def comb_tilt(angle, toward):
    """Tilt the surface normal toward `toward` (a (3,) direction or callable(P, N) -> (n,3)) by `angle` radians
    (scalar or callable(P, N)). angle 0 keeps the normal; the tilt axis is the projection of `toward` onto the
    tangent plane, so this is a comb stroke across the surface."""
    def f(P, N):
        d = _unit(np.asarray(toward(P, N) if callable(toward) else np.broadcast_to(np.asarray(toward, float), (len(P), 3)), float))
        t = d - N * (d * N).sum(1, keepdims=True)
        t = _unit(t)
        a = _val(angle, P, N).reshape(-1, 1)
        return _unit(N * np.cos(a) + t * np.sin(a))
    return f


def comb_blend(c1, c2, w):
    """Blend two combs; w scalar or callable(P, N) -> per-point weight of c2."""
    def f(P, N):
        ww = _val(w, P, N).reshape(-1, 1)
        return _unit(np.asarray(c1(P, N)) * (1 - ww) + np.asarray(c2(P, N)) * ww)
    return f


# ----------------------------------------------------------------------------- roots

def place_roots(V, F, density, mask=None, blue=False, seed=0, max_roots=4_000_000):
    """Roots on a mesh. density: points/m^2, scalar or callable(P, N). mask: callable(P, N) -> bool.
    blue=True enforces a minimum spacing of 0.7/sqrt(density) (sample1.blue_noise). Returns (P, N)."""
    import sample1
    if callable(density):
        probe = sample1.sample_mesh(V, F, 2000.0, seed=seed)
        dmax = float(np.max(density(probe['P'], probe['N']))) if len(probe['P']) else 0.0
        if dmax <= 0: return np.zeros((0, 3)), np.zeros((0, 3))
        r = sample1.sample_mesh(V, F, dmax, seed=seed + 1)
        keep = np.random.default_rng(seed + 2).random(len(r['P'])) < (density(r['P'], r['N']) / dmax)
        P, N = r['P'][keep], r['N'][keep]
    else:
        r = sample1.sample_mesh(V, F, float(density), seed=seed)
        P, N = r['P'], r['N']
    if mask is not None and len(P):
        keep = np.asarray(mask(P, N), bool)
        P, N = P[keep], N[keep]
    if len(P) > max_roots:
        sel = np.random.default_rng(seed + 3).choice(len(P), max_roots, replace=False)
        P, N = P[sel], N[sel]
    if blue and len(P):
        d = np.asarray(density(P, N) if callable(density) else float(density), float)
        keep = sample1.blue_noise(P, N, 0.7 / np.sqrt(np.maximum(np.broadcast_to(d, (len(P),)), 1e-9)))
        P, N = P[keep], N[keep]
    return P, N


# ----------------------------------------------------------------------------- growth

def grow(P, N, comb, length, steps=14, gravity=0.0, g_axis=(0, 0, -1), wave=0.0, wave_len=0.05,
         curl=0.0, jitter=0.25, seed=0, keep_out=None, margin=0.004, damp=0.5):
    """Guide curves (n, steps+1, 3) from roots P with normals N.
    comb: callable(P, N) -> unit dirs. length, gravity, wave, curl: scalar or callable(P, N).
    gravity bends the strand toward g_axis increasingly toward the tip (droop).
    wave: sideways sine amplitude (m), wavelength wave_len along the strand. curl: direction turn rate, rad per unit t.
    jitter: fractional length spread. keep_out: signed-distance field; points inside +margin are pushed out."""
    rng = np.random.default_rng(seed)
    n = len(P)
    L = _val(length, P, N).reshape(-1) * (1 + _val(jitter, P, N).reshape(-1) * (rng.random(n) * 2 - 1))
    g = _val(gravity, P, N).reshape(-1, 1)
    wv = _val(wave, P, N).reshape(-1, 1)
    cu = _val(curl, P, N).reshape(-1, 1)
    ga = _unit(np.asarray(g_axis, float))
    d = _unit(np.asarray(comb(P, N), float))
    side = _unit(np.cross(d, ga + 1e-6)); side2 = _unit(np.cross(d, side))
    phase = rng.random((n, 1)) * 2 * np.pi
    wl = np.maximum(wave_len, 1e-6)
    p = P.copy(); out = [p.copy()]
    for s in range(steps):
        t = (s + 1) / steps
        want = d + ga * (g * t) \
            + side * (wv * (2 * np.pi / wl) * (L[:, None] / steps) * np.cos(2 * np.pi * t * L[:, None] / wl + phase)) \
            + side2 * (cu * 0.5 * np.sin(np.pi * t))
        d = _unit((1 - damp) * d + damp * _unit(want))
        p = p + d * (L / steps)[:, None]
        if keep_out is not None:
            for _ in range(2):
                f = keep_out(p); m = f < margin
                if m.any():
                    e = 0.004
                    k = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], float)
                    gr = sum(k[i] * keep_out(p[m] + k[i] * e)[:, None] for i in range(4))
                    p[m] += _unit(gr) * (margin - f[m])[:, None]
        out.append(p.copy())
    return np.stack(out, 1)


# ----------------------------------------------------------------------------- interpolation between guides

def between(guides, roots, k=3, sharp=2.0, frizz=0.0, seed=0):
    """Child strands interpolated between the k nearest guides (the classic dense-coat trick: simulate few,
    interpolate many). guides: (g, m, 3); roots: (n, 3) roots on the same surface between the guide roots.
    Strand i: root_i + sum_k w_k * (G_k(t) - G_k(0)), weights 1/d^sharp normalised. frizz: per-strand random
    tilt in radians std so interpolated strands are not copies. Returns (n, m, 3), (idx, w)."""
    from scipy.spatial import cKDTree
    g, m, _ = guides.shape
    groot = guides[:, 0, :]
    k = min(k, g)
    dist, idx = cKDTree(groot).query(roots, k=k)
    dist = np.atleast_2d(np.maximum(dist, 1e-6)); idx = np.atleast_2d(idx)
    w = 1.0 / dist ** sharp
    w = w / w.sum(1, keepdims=True)                     # (n, k)
    disp = guides[idx] - guides[idx][:, :, 0:1, :]      # (n, k, m, 3) displacements from each guide's root
    curves = roots[:, None, :] + (w[:, :, None, None] * disp).sum(1)
    if frizz > 0:
        rng = np.random.default_rng(seed)
        ax = _unit(rng.normal(size=(len(roots), 3)))
        ang = rng.normal(0, frizz, (len(roots), 1))
        v = curves - curves[:, 0:1, :]
        curves = curves[:, 0:1, :] + v * np.cos(ang)[:, :, None] \
            + np.cross(ax[:, None, :], v) * np.sin(ang)[:, :, None] \
            + ax[:, None, :] * (ax[:, None, :] * v).sum(2, keepdims=True) * (1 - np.cos(ang)[:, :, None])
    return curves, (idx, w)


def ruffle(curves, amp, wave_len=0.04, seed=0):
    """Per-strand perpendicular sine waviness on any curve set (guard-hair waviness, frizz texture).
    amp: metres, scalar or per-strand (n,). Pinned at root and tip."""
    rng = np.random.default_rng(seed)
    n, m, _ = curves.shape
    T = _unit(np.gradient(curves, axis=1))
    ref = np.array([0, 0, 1.0])
    B = _unit(np.cross(T, ref + 1e-3)); Nn = _unit(np.cross(T, B))
    t = np.linspace(0, 1, m)[None, :, None]
    a = np.broadcast_to(np.asarray(amp, float).reshape(-1, 1, 1), (n, 1, 1))
    seg = np.linalg.norm(np.diff(curves, axis=1), axis=2).sum(1, keepdims=True)[:, :, None]  # (n,1,1) arc length
    ph1 = rng.random((n, 1, 1)) * 2 * np.pi; ph2 = rng.random((n, 1, 1)) * 2 * np.pi
    s = np.sin(2 * np.pi * t * seg / max(wave_len, 1e-6) + ph1)
    c = np.cos(2 * np.pi * t * seg / max(wave_len, 1e-6) + ph2)
    env = np.sin(np.pi * np.clip(t, 0, 1)) ** 0.7
    return curves + (B * s + Nn * c) * a * env


# ----------------------------------------------------------------------------- clumping

def clump_centers(guide_roots, n_centers=None, spacing=None, seed=0):
    """Pick clump-center guide indices: farthest-point if n_centers given, else one per `spacing` of footprint."""
    rng = np.random.default_rng(seed)
    n = len(guide_roots)
    if n_centers is None:
        span = float(np.mean(np.ptp(guide_roots, axis=0)))
        n_centers = max(1, min(n, int((span / max(spacing, 1e-6)) ** 2)))
    pick = [int(rng.integers(n))]
    d = np.linalg.norm(guide_roots - guide_roots[pick[0]], axis=1)
    for _ in range(min(n_centers, n) - 1):
        pick.append(int(np.argmax(d)))
        d = np.minimum(d, np.linalg.norm(guide_roots - guide_roots[pick[-1]], axis=1))
    return np.array(pick)


def clump(curves, clump_curves, strength=0.7, power=1.5, keep=0.0):
    """Gather strands to their nearest clump curve. curves: (n, m, 3); clump_curves: (g, m, 3) the clump guides.
    w(t) = strength * t**power; the strand's offset from its clump root fades as (1-t), so the clump closes to
    a tuft at the tip. keep: fraction of strands left unclumped (flyaways)."""
    from scipy.spatial import cKDTree
    n, m, _ = curves.shape
    cro = clump_curves[:, 0, :]
    asg = cKDTree(cro).query(curves[:, 0, :])[1]
    t = np.linspace(0, 1, m)[None, :, None]
    w = strength * t ** power
    target = clump_curves[asg] + (curves[:, 0:1, :] - cro[asg][:, None, :]) * (1 - t)
    out = curves * (1 - w) + target * w
    if keep > 0:
        rng = np.random.default_rng(7)
        free = rng.random(n) < keep
        out[free] = curves[free]
    return out


# ----------------------------------------------------------------------------- emission

def emit(curves, width, taper=0.6, step=None, sides=1, tip=0.0, ref=(0, 0, 1)):
    """Curves (n, m, 3) -> splat-ready points.
    'chain' (sides=1 or 2): stations along each strand, spacing = local width so splats overlap into a tube.
    'tube' (sides>=3): core13.strands_to_cloud ribbon/tube with `sides` around the section.
    width: metres, scalar or per-strand (n,). taper: width at the tip is (1-taper) of the root.
    Returns dict(verts, normals, spacing, strand, t)."""
    n, m, _ = curves.shape
    w0 = np.broadcast_to(np.asarray(width, float).reshape(-1), (n,))
    if sides >= 3:
        import core13
        w = float(w0.mean())
        V, Nn, S = core13.strands_to_cloud(curves, width=w, taper=taper, flat=1.0, sides=sides,
                                           step=step or w * 0.8, ref=ref, tip=tip)
        k = len(V) // max(1, n * sides)
        t = np.tile(np.tile(np.linspace(0, 1, k), n), sides)
        return dict(verts=V, normals=Nn, spacing=np.full(len(V), w * 0.9),
                    strand=np.asarray(S, np.int64), t=t)
    step = step or float(np.median(w0)) * 0.7
    # resample every strand to stations spaced `step`, so the splat disc (not the station gap) sets the width
    u = np.linspace(0, m - 1, max(2, int(np.ceil(np.linalg.norm(np.diff(curves, axis=1), axis=2).sum(1).max() / step)) + 1))
    i0 = np.minimum(u.astype(int), m - 2); fr = (u - i0)[None, :, None]
    C = curves[:, i0] * (1 - fr) + curves[:, i0 + 1] * fr
    kmax = C.shape[1]
    T = _unit(np.gradient(C, axis=1))
    B = _unit(np.cross(T, np.asarray(ref, float) + 1e-3))
    t = (u / (m - 1))[None, :]                           # (1, kmax) strand parameter
    wt = w0[:, None] * (1 - taper * t ** 1.3)            # (n, kmax)
    seg = np.linalg.norm(np.diff(C, axis=1), axis=2)
    seg = np.concatenate([seg[:, :1], seg], 1)
    sp = np.maximum(wt * 0.9, seg / 1.8)                 # splat disc always overlaps the next station
    V = C.reshape(-1, 3)
    Nn = B.reshape(-1, 3)
    spv = sp.reshape(-1)
    if sides == 2:                                       # second pass on the far side: rounder shading, 2x cost
        V = np.concatenate([V + B.reshape(-1, 3) * (wt * 0.45).reshape(-1, 1),
                            V - B.reshape(-1, 3) * (wt * 0.45).reshape(-1, 1)])
        Nn = np.concatenate([Nn, -Nn])
        spv = np.concatenate([spv, spv])
    return dict(verts=V, normals=Nn, spacing=spv.copy(),
                strand=np.tile(np.repeat(np.arange(n), kmax), sides).copy(),
                t=np.tile(np.broadcast_to(t, (n, kmax)).reshape(-1), sides).copy())


# ----------------------------------------------------------------------------- the coat

def build_coat(V, F, layers, seed=0, guide_blue=True, progress=False):
    """A full coat from numbers. V, F: the skin mesh. layers: list of dicts, one per hair layer, keys:
      density       strands per m^2 (scalar or callable(P, N)); mask callable(P, N) -> bool (optional)
      guides        guides per m^2, default density/40 scalar densities, 400/m^2 for map densities
      length        metres, scalar or callable(P, N); jitter (fraction, default 0.25)
      width         strand width m; taper (default 0.6); step (station spacing, default width*0.8)
      comb          callable(P, N) -> dirs, default comb_normal()
      gravity, wave, wave_len, curl   growth parameters, each scalar or callable(P, N)
      k_interp      guides blended per strand (default 3); frizz (rad std, default 0.06)
      clump         None or dict(n_centers= or spacing=, strength=0.7, power=1.5, keep=0.0)
      ruffle_amp    post waviness metres (default 0); sides (1, 2, or >=3 for tube)
      color         (3,) or (root_rgb, tip_rgb); each (3,) or callable(P, N) -> (n,3); color_jitter (0..1)
    Returns dict(verts, normals, colors, spacing, strand, layer, counts) ready for a render PARTS entry."""
    Vv, Nn, Cc, Ss, St, Ll = [], [], [], [], [], []
    counts = []
    for li, st in enumerate(layers):
        s0 = seed + 1000 * li
        gd = st.get('guides') or (400.0 if callable(st['density']) else st['density'] / 40.0)
        gP, gN = place_roots(V, F, gd, mask=st.get('mask'), blue=guide_blue, seed=s0)
        if len(gP) == 0:
            counts.append(dict(layer=li, guides=0, strands=0, points=0)); continue
        comb = st.get('comb', comb_normal())
        G = grow(gP, gN, comb, st['length'], steps=st.get('steps', 14), gravity=st.get('gravity', 0.0),
                 g_axis=st.get('g_axis', (0, 0, -1)), wave=st.get('wave', 0.0), wave_len=st.get('wave_len', 0.05),
                 curl=st.get('curl', 0.0), jitter=st.get('jitter', 0.25), seed=s0 + 1,
                 keep_out=st.get('keep_out'), margin=st.get('margin', 0.004))
        rP, rN = place_roots(V, F, st['density'], mask=st.get('mask'), blue=False, seed=s0 + 2)
        if len(rP) == 0:
            counts.append(dict(layer=li, guides=len(gP), strands=0, points=0)); continue
        C, (idx, w) = between(G, rP, k=st.get('k_interp', 3), frizz=st.get('frizz', 0.06), seed=s0 + 3)
        cl = st.get('clump')
        if cl:
            ci = clump_centers(gP, n_centers=cl.get('n_centers'), spacing=cl.get('spacing'), seed=s0 + 4)
            C = clump(C, G[ci], strength=cl.get('strength', 0.7), power=cl.get('power', 1.5), keep=cl.get('keep', 0.0))
        if st.get('ruffle_amp', 0.0):
            C = ruffle(C, st['ruffle_amp'], wave_len=st.get('ruffle_len', 0.04), seed=s0 + 5)
        em = emit(C, st['width'], taper=st.get('taper', 0.6), step=st.get('step'), sides=st.get('sides', 1))
        col = st.get('color', (0.5, 0.4, 0.3))
        if isinstance(col, tuple) and len(col) == 2 and np.ndim(col[0]) >= 1:
            cr, ct = col
        else:
            cr = ct = col
        cr = np.asarray(cr(rP, rN) if callable(cr) else np.broadcast_to(np.asarray(cr, float), (len(rP), 3)), float)
        ct = np.asarray(ct(rP, rN) if callable(ct) else np.broadcast_to(np.asarray(ct, float), (len(rP), 3)), float)
        jit = 1 + st.get('color_jitter', 0.12) * (np.random.default_rng(s0 + 6).random((len(rP), 1)) * 2 - 1)
        tt = em['t'].reshape(-1, 1)
        per_strand_pts = len(em['verts']) // len(rP)
        cols = (np.repeat(cr * jit, per_strand_pts, 0) * (1 - tt) + np.repeat(ct * jit, per_strand_pts, 0) * tt)
        Vv.append(em['verts']); Nn.append(em['normals']); Cc.append(cols); Ss.append(em['spacing'])
        St.append(em['strand'] + (St[-1].max() + 1 if St else 0)); Ll.append(np.full(len(em['verts']), li))
        counts.append(dict(layer=li, guides=len(gP), strands=len(rP), points=len(em['verts'])))
        if progress: print('layer %d: %d guides, %d strands, %d points' % (li, len(gP), len(rP), len(em['verts'])), flush=True)
    if not Vv:
        return dict(verts=np.zeros((0, 3)), normals=np.zeros((0, 3)), colors=np.zeros((0, 3)),
                    spacing=np.zeros(0), strand=np.zeros(0, np.int64), layer=np.zeros(0, np.int64), counts=counts)
    return dict(verts=np.concatenate(Vv), normals=np.concatenate(Nn), colors=np.clip(np.concatenate(Cc), 0, 1),
                spacing=np.concatenate(Ss), strand=np.concatenate(St), layer=np.concatenate(Ll), counts=counts)


# ----------------------------------------------------------------------------- what resolves in the renderer

def resolve_report(result, cam, W, H, ss=2):
    """Numbers for what the splat renderer will actually show, from core16/shade1's own radius rule:
    splat radius rv (supersampled px) = clamp(ceil(0.9*spacing / (z*sc/(H*ss))), 1, 24), sc = 2*tan(fov/2).
    result: build_coat output. Reports per layer: median strand width in OUTPUT pixels, points, and warnings.
    A strand reads as a strand at >= ~1.2 output px; below that it is texture, above ~8 px it is ribbons."""
    from cam import _cam
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    V = result['verts']; z = float(np.median((V - pos) @ fw)) if len(V) else 1.0
    px_world = z * sc / H
    layers = result['layer']; sp = result['spacing']
    out = dict(depth_m=z, world_per_output_px=px_world, layers=[], total_points=len(V), warnings=[])
    for li in np.unique(layers):
        s = float(np.median(sp[layers == li])); npts = int((layers == li).sum())
        rv = int(min(24, max(1, np.ceil(0.9 * s / (z * sc / (H * ss))))))
        disp = 2 * rv / ss
        out['layers'].append(dict(layer=int(li), spacing_m=s, splat_radius_ss_px=rv,
                                  displayed_width_output_px=disp, points=npts))
        if disp < 1.2:
            out['warnings'].append('layer %d: strand width %.2f px is subpixel at this camera; it reads as texture, not strands (width %.4g m vs world/px %.4g m)' % (li, disp, s, px_world))
        if disp > 8:
            out['warnings'].append('layer %d: strand width %.1f px reads as ribbons, not hair' % (li, disp))
    if len(V) > 4_000_000:
        out['warnings'].append('%d points: splat+AO cost will be minutes per frame' % len(V))
    return out


def hash_rename(path, name):
    """Move a finished render to `name_<8-char content hash>.<ext>` next to itself; returns the new path.
    Every render carries its pass name and content hash, so no two passes share a filename."""
    import hashlib, os
    h = hashlib.md5(open(path, 'rb').read()).hexdigest()[:8]
    root, ext = os.path.splitext(path)
    new = os.path.join(os.path.dirname(path), '%s_%s%s' % (name, h, ext))
    os.replace(path, new)
    return new
