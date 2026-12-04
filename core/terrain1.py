"""core/terrain1.py: height fields with layered operations. numpy + scipy only. Numbers in, arrays out.

A terrain is a 2D height field h[y, x] in metres plus a cell size. Nothing here knows about mountains:
a crater is a negative peak plus a ridge ring, a coastline is a threshold on h, a canyon is erosion of a
plateau with hard and soft layers. Reuses core.vnoise / core.smax / core.smoothstep (not copied).

Build:   grid, warp, fbm2 (value-noise fbm, optional ridged), peak, ridge_line, blend (smooth max)
Layers:  strata (bed id / hardness / position in bed from a tilted, folded coordinate), erodibility
Erode:   erode  (stream power + sediment deposition + hardness-aware talus slump; D8 flow routing)
Read:    slope_deg, normals, curvature, flow_area
Masks:   cover_mask (height line x slope limit x concavity x aspect, soft edges: snow, scree, forest...)
Output:  surface_points (verts, normals for shade1), aerial_perspective (height-exponential haze, post)

Known limits (also in docs/LOG_terrain1.md): pits are filled by a few local passes, not priority-flood;
erosion is explicit and clamped, not an implicit solve; resolution rule: any ridge or gully narrower
than ~2 cells is lost, so cell size must be <= 1/3 of the narrowest feature you want.
"""
import numpy as np
from scipy import ndimage
from core import vnoise, smoothstep, smax


# ---------------------------------------------------------------- domain and noise
def grid(nx, ny, x_range, y_range):
    """Cell-centre coordinates in metres. Returns X, Y (ny,nx) and cell size (square cells assumed)."""
    xs = np.linspace(x_range[0], x_range[1], nx); ys = np.linspace(y_range[0], y_range[1], ny)
    X, Y = np.meshgrid(xs, ys)
    return X, Y, (xs[1] - xs[0])


def noise2(X, Y, wavelength, seed=0):
    """Value noise 0..1, feature size = wavelength metres."""
    s = 1.0 / wavelength
    p = np.stack([X * s + seed * 17.31, Y * s + seed * 5.77, np.full_like(X, seed * 3.1 + 0.37)], -1)
    return vnoise(p)


def fbm2(X, Y, wavelength, octaves=5, gain=0.5, lac=2.0, seed=0, ridged=False):
    """fbm of noise2. ridged=True folds each octave (1-|2n-1|)^2, giving sharp crest lines. Returns 0..1."""
    tot = 0.0; a = 1.0; norm = 0.0; w = wavelength
    for o in range(octaves):
        n = noise2(X, Y, w, seed + o * 11)
        if ridged:
            n = 1.0 - np.abs(2 * n - 1)
            n = n * n
        tot = tot + a * n; norm += a; a *= gain; w /= lac
    return tot / norm


def warp(X, Y, amp, wavelength, seed=0):
    """Domain warp: coordinates displaced by up to amp metres of smooth noise. Bends ridges so they stop being straight."""
    dx = (noise2(X, Y, wavelength, seed + 101) - 0.5) * 2 * amp
    dy = (noise2(X, Y, wavelength, seed + 202) - 0.5) * 2 * amp
    return X + dx, Y + dy


# ---------------------------------------------------------------- shapes
def peak(X, Y, cx, cy, height, radius, power=1.6, aspect=1.0, angle=0.0, profile='cone', k=2.6):
    """Height above base of one summit. r is elliptical (aspect, angle in radians), normalised to radius.
    profile='cone': height*(1-r)^power; it reaches zero height at r=1 with a slope of height*power/radius, so it ends in a
    hard foot. profile='exp': height*(exp(-k r)-exp(-k))/(1-exp(-k)), steep at the top and flattening to a toe
    (slope at r=1 is ~height*k*e^-k/radius), which is how mountain feet and valley floors actually meet."""
    c, s = np.cos(angle), np.sin(angle)
    u = (X - cx) * c + (Y - cy) * s; v = -(X - cx) * s + (Y - cy) * c
    r = np.clip(np.sqrt(u * u + (v * aspect) ** 2) / radius, 0, 1)
    if profile == 'exp':
        return height * (np.exp(-k * r) - np.exp(-k)) / (1 - np.exp(-k))
    return height * (1 - r) ** power


def ridge_line(X, Y, p0, p1, h0, h1, width, power=1.4):
    """A crest from p0 to p1 with height interpolated h0->h1 and a profile falling off over `width` metres."""
    a = np.array(p0, float); b = np.array(p1, float); ab = b - a
    t = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / (ab @ ab), 0, 1)
    d = np.hypot(X - (a[0] + t * ab[0]), Y - (a[1] + t * ab[1]))
    return (h0 + (h1 - h0) * t) * np.clip(1 - d / width, 0, 1) ** power


def blend(fields, k):
    """Smooth max of several height contributions (core.smax): peaks merge into one massif with saddles
    instead of overlapping as separate cones. k = blend width in metres."""
    out = fields[0]
    for f in fields[1:]:
        out = smax(out, f, k)
    return out


# ---------------------------------------------------------------- layers
def strata(X, Y, Z, thickness=(25.0, 90.0), dip_deg=14.0, dip_azimuth=0.6, fold_amp=140.0,
           fold_wavelength=5000.0, folds=(), group=1, heavy_tail=0.0, seed=0, n_max=400):
    """Bedding from a tilted, folded coordinate s = dot(p, bed normal) + folds; beds are the intervals of s between random
    thicknesses. folds: sequence of (amplitude m, wavelength m, azimuth rad) sinusoidal folds (anticline/syncline pairs
    running across azimuth), added to s, plus the noise fold (fold_amp, fold_wavelength). Amplitude must be several bed
    thicknesses or the outcrop reads as flat stripes. group: beds per formation (hue is shared inside a formation, 70%).
    heavy_tail 0..1 stretches some beds to massive layers. Returns dict: id, t (0..1 in bed), hard (0..1 per bed),
    hue (0..1 per bed), s. Beds follow height AND tilt AND fold."""
    d = np.radians(dip_deg)
    n = np.array([np.sin(d) * np.cos(dip_azimuth), np.sin(d) * np.sin(dip_azimuth), np.cos(d)])
    s = X * n[0] + Y * n[1] + Z * n[2]
    s = s + (fbm2(X, Y, fold_wavelength, 3, seed=seed + 5) - 0.5) * 2 * fold_amp
    for amp, wl, az in folds:
        s = s + amp * np.sin(2 * np.pi * (X * np.cos(az) + Y * np.sin(az)) / wl + 1.7 * np.sin(az))
    rng = np.random.default_rng(seed)
    th = rng.uniform(thickness[0], thickness[1], n_max)
    if heavy_tail:
        th = th * np.where(rng.random(n_max) < 0.15, 1 + 3 * heavy_tail, 1.0)
    edges = np.concatenate([[0.0], np.cumsum(th)])
    edges = edges - edges[n_max // 2] + 0.5 * (s.min() + s.max())     # centre the stack on the data
    idx = np.clip(np.searchsorted(edges, s, side='right') - 1, 0, n_max - 1)
    t = (s - edges[idx]) / (edges[idx + 1] - edges[idx])
    hard = rng.random(n_max)
    hue = 0.7 * rng.random(n_max // group + 1)[np.arange(n_max) // group] + 0.3 * rng.random(n_max)
    return dict(id=idx, t=np.clip(t, 0, 1), hard=hard[idx], hue=hue[idx], s=s)


def erodibility(hard, lo=0.35, hi=1.5):
    """Map bed hardness 0..1 (1 = hard) to a multiplier on erosion rate: hard beds erode slowly and hold ledges."""
    return hi + (lo - hi) * np.clip(hard, 0, 1)


# ---------------------------------------------------------------- reading a field
def gradient(h, cell):
    gy, gx = np.gradient(h, cell)
    return gx, gy


def slope_deg(h, cell):
    gx, gy = gradient(h, cell)
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def normals(h, cell):
    gx, gy = gradient(h, cell)
    n = np.stack([-gx, -gy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def curvature(h, cell, sigma=1.5):
    """Laplacian of a lightly blurred field, per metre. Positive = concave (gullies, hollows), negative = convex (crests)."""
    hs = ndimage.gaussian_filter(h, sigma)
    return (np.roll(hs, 1, 0) + np.roll(hs, -1, 0) + np.roll(hs, 1, 1) + np.roll(hs, -1, 1) - 4 * hs) / cell ** 2


_NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _fill_pits(h, cell, passes=40):
    """Local pit raising (not priority-flood): a cell at or below all 8 neighbours rises to just above the lowest one."""
    hr = h.copy()
    for _ in range(passes):
        p = np.pad(hr, 1, mode='edge')
        ny, nx = hr.shape
        nb = np.stack([p[1 + dy:ny + 1 + dy, 1 + dx:nx + 1 + dx] for dy, dx in _NB])
        lo = nb.min(0)
        pit = hr <= lo
        pit[0, :] = pit[-1, :] = False; pit[:, 0] = pit[:, -1] = False   # border cells are outlets
        if not pit.any():
            break
        hr[pit] = lo[pit] + 1e-3 * cell
    return hr


def route(h, cell):
    """D8 flow: flat receiver index per cell (self if none), slope to receiver, outlet flag. Border cells drain off the map."""
    ny, nx = h.shape
    p = np.pad(h, 1, mode='edge')
    best = np.zeros(h.shape); bk = np.full(h.shape, -1)
    for k, (dy, dx) in enumerate(_NB):
        dist = cell * np.hypot(dy, dx)
        sl = (h - p[1 + dy:ny + 1 + dy, 1 + dx:nx + 1 + dx]) / dist
        m = sl > best
        best[m] = sl[m]; bk[m] = k
    ii, jj = np.mgrid[0:ny, 0:nx]
    dys = np.array([o[0] for o in _NB] + [0])[bk]; dxs = np.array([o[1] for o in _NB] + [0])[bk]
    recv = np.clip(ii + dys, 0, ny - 1) * nx + np.clip(jj + dxs, 0, nx - 1)
    recv = np.where(bk < 0, ii * nx + jj, recv)
    border = (ii == 0) | (jj == 0) | (ii == ny - 1) | (jj == nx - 1)
    recv = np.where(border, ii * nx + jj, recv)       # border cells are outlets: collect flow, never erode
    return recv.ravel(), best.ravel(), border.ravel()


def _accumulate(hr, recv):
    order = np.argsort(-hr.ravel(), kind='stable')
    rl = recv.tolist(); A = [1.0] * len(rl)
    for i in order.tolist():
        r = rl[i]
        if r != i:
            A[r] += A[i]
    return np.array(A), order, rl


def flow_area(h, cell):
    """Upstream cell count per cell, via D8 routing over a pit-filled copy."""
    hr = _fill_pits(h, cell)
    recv, _, _ = route(hr, cell)
    return _accumulate(hr, recv)[0].reshape(h.shape)


# ---------------------------------------------------------------- erosion
def erode(h, cell, iters=20, K=0.35, m=0.5, erod=None, Kc=2.5, mc=0.9, kd=0.5, talus_deg=(34.0, 62.0),
          hard=None, diffuse=0.004, fill_passes=40, uplift=None, callback=None, max_cut=0.45, dep_max=3.0, dep_smooth=1.2, incision_width=0.0, width_area=None, head_area=None):
    """Hydraulic erosion. Per iteration: route D8 flow on a pit-filled copy; cut each cell by
    K*erod*A^m*slope (A = upstream cells, so channels deepen and widen downhill), clamped to max_cut of the drop
    to its receiver; carry the sediment downstream and drop it where transport capacity K*Kc*A^mc*slope (Kc = capacity per unit detachment, so it exceeds local cutting on steep ground and drops below the load only where slope falls) falls below
    the load (fans at the base, flat valley floors); then slump over-steep cells toward a talus angle that is
    higher on hard beds (talus_deg=(soft, hard); `hard` = 0..1 field or callable(h)), and diffuse a little.
    erod: scalar, array, or callable(h)->array re-evaluated each iteration (height-dependent beds).
    uplift: optional metres added per iteration. Returns h, dict(erosion, deposit) totals in metres."""
    h = h.astype(float).copy()
    ny, nx = h.shape
    tot_e = np.zeros_like(h); tot_d = np.zeros_like(h)
    for it in range(iters):
        er = erod(h) if callable(erod) else (1.0 if erod is None else erod)
        hr = _fill_pits(h, cell, fill_passes)
        recv, S, border = route(hr, cell)
        A, order, rl = _accumulate(hr, recv)
        Af = A ** m
        # implicit stream-power step (Braun-Willett, n=1): every cell is lowered toward its receiver's NEW height,
        # so a cell can never be cut below its receiver (no pitting, any K is stable)
        ny_, nx_ = h.shape
        ridx = np.arange(h.size)
        di = np.abs(recv // nx_ - ridx // nx_); dj = np.abs(recv % nx_ - ridx % nx_)
        dist = cell * np.where(di + dj == 2, 1.41421356, 1.0)
        F = (K * np.broadcast_to(er, h.shape).ravel() * Af / dist)
        if head_area is not None:    # channel head: no cutting until the upstream area (cells) reaches head_area (scalar or per-cell array); varying it per catchment breaks the phase between neighbouring gullies
            F = F * np.clip(A / np.broadcast_to(head_area, h.shape).ravel(), 0, 1) ** 2
        F = np.where(border | (recv == ridx), 0.0, F).tolist()
        hl = h.ravel().tolist(); hn = hl[:]
        for i in order.tolist()[::-1]:
            r = rl[i]
            if r != i and F[i] > 0:
                v = (hl[i] + F[i] * hn[r]) / (1.0 + F[i])
                hn[i] = v if v < hl[i] else hl[i]
        e = np.array(hl) - np.array(hn)
        if width_area is not None:   # width_area=(sigma_small, sigma_large, A_small, A_large): incision spread grows with drainage area (cells), log-interpolated, so small catchments get fine ribs and big ones wide valleys; volume conserved
            s0, s1, a0, a1 = width_area
            w = np.clip(np.log(np.maximum(A, 1) / a0) / np.log(a1 / a0), 0, 1).reshape(h.shape)
            eh = e.reshape(h.shape); sg = [s0 + (s1 - s0) * t for t in (0, 0.5, 1)]
            f = [ndimage.gaussian_filter(eh, x) for x in sg]
            e2 = np.where(w < 0.5, f[0] * (1 - 2 * w) + f[1] * 2 * w, f[1] * (2 - 2 * w) + f[2] * (2 * w - 1))
            e = (e2 * (e.sum() / max(e2.sum(), 1e-9))).ravel()
        elif incision_width > 0:     # width floor: a cut one cell wide is a crease finer than the lattice; spread it so channels are >= ~3 cells wide (sigma 1.2 cells), conserving the removed volume
            e2 = ndimage.gaussian_filter(e.reshape(h.shape), incision_width)
            e = (e2 * (e.sum() / max(e2.sum(), 1e-9))).ravel()
        cap = (K * Kc * (A ** mc) * S).tolist(); el = e.tolist()
        Q = [0.0] * h.size; dep = [0.0] * h.size
        for i in order.tolist():
            q = Q[i] + el[i]
            c = cap[i]
            if q > c:
                d = min(kd * (q - c), dep_max)
                dep[i] = d; q -= d
            r = rl[i]
            if r != i:
                Q[r] += q
        e = e.reshape(h.shape); dep = np.array(dep).reshape(h.shape)
        if dep_smooth > 0:
            dep = ndimage.gaussian_filter(dep, dep_smooth)    # deposit spread over neighbours: per-cell deposit makes a bead every 2-3 cells along a channel
        h = h - e + dep
        tot_e += e; tot_d += dep
        if uplift is not None:
            h = h + uplift
        hardf = np.zeros_like(h) if hard is None else (hard(h) if callable(hard) else hard)
        T = np.tan(np.radians(talus_deg[0] + (talus_deg[1] - talus_deg[0]) * hardf))
        for _ in range(3):
            p = np.pad(h, 1, mode='edge'); out = np.zeros_like(h); moves = []
            for dy, dx in _NB:
                dist = cell * np.hypot(dy, dx)
                ex = np.maximum(h - p[1 + dy:ny + 1 + dy, 1 + dx:nx + 1 + dx] - T * dist, 0) * 0.12
                ex[0, :] = ex[-1, :] = 0; ex[:, 0] = ex[:, -1] = 0
                out += ex; moves.append((dy, dx, ex))
            h = h - out
            for dy, dx, ex in moves:
                h = h + np.roll(np.roll(ex, dy, 0), dx, 1)
        if diffuse > 0:
            h = (1 - diffuse) * h + diffuse * ndimage.uniform_filter(h, 3, mode='nearest')
        if callback:
            callback(it, h)
    return h, dict(erosion=tot_e, deposit=tot_d)


# ---------------------------------------------------------------- masks, output
def cover_mask(h, cell, line, line_band=200.0, slope_limit=(40.0, 56.0), concave_bonus=6.0,
               aspect_dir=(0.0, 1.0), aspect_shift=150.0, X=None, Y=None, wobble=0.0, wavelength=700.0, seed=0):
    """0..1 cover of something that sits where it is high enough and flat enough (snow, scree, grass...).
    line: height (m) where cover begins (scalar or field); full cover line_band m above it. slope_limit: degrees
    where cover starts to fail and where it is gone (raised by concave_bonus degrees in hollows, where material
    collects). aspect_shift lowers the line by that many metres on faces looking along aspect_dir.
    wobble: metres of noise on the line (and wobble/10 degrees on the slope limit) so edges are ragged, not contour-straight.
    For cover below a line (forest) use 1 - result with line set to the top."""
    sl = slope_deg(h, cell); cv = curvature(h, cell)
    ln = line + 0.0 * h
    if aspect_shift:
        gx, gy = gradient(h, cell)
        facing = (gx * aspect_dir[0] + gy * aspect_dir[1]) / np.maximum(np.hypot(gx, gy), 1e-6)   # +1: the face looks along aspect_dir
        ln = ln - aspect_shift * np.clip(-facing, -1, 1) * np.clip(sl / 30.0, 0, 1)
    wob = 0.0
    if wobble:
        ln = ln + (fbm2(X, Y, wavelength, 4, seed=seed + 31) - 0.5) * 2 * wobble
        wob = (fbm2(X, Y, wavelength * 0.5, 3, seed=seed + 47) - 0.5) * wobble / 5.0
    up = smoothstep(0, 1, (h - ln) / line_band)
    bonus = concave_bonus * np.clip(cv / 0.004, -0.6, 1.0)
    lim = 1 - smoothstep(slope_limit[0] + bonus + wob, slope_limit[1] + bonus + wob, sl)
    return up * lim


def surface_points(X, Y, h, nrm, scale=1.0):
    """Grid -> flat (n,3) verts and normals for shade1. scale converts metres to scene units (1e-3 = km)."""
    V = np.stack([X * scale, Y * scale, h * scale], -1).reshape(-1, 3)
    return V, nrm.reshape(-1, 3)


def extra_samples(h, cell, X, Y, mask, offsets=((0.5, 0.0), (0.0, 0.5), (0.5, 0.5), (-0.5, 0.0), (0.0, -0.5)), scale=1.0):
    """A height field sampled on a grid is sparse on steep faces (the surface is 1/cos(slope) longer than the grid
    step), so splats leave gaps there. For cells where mask is True, add sub-cell points on the cubic-interpolated surface.
    Returns verts (m,3) in scene units and the flat parent-cell index (m,) so the caller copies normals/colours/roughness."""
    ii, jj = np.nonzero(mask)
    V = []; P = []
    flat = ii * h.shape[1] + jj
    for oy, ox in offsets:
        z = ndimage.map_coordinates(h, [ii + oy, jj + ox], order=3, mode='nearest')
        V.append(np.stack([X[ii, jj] + ox * cell, Y[ii, jj] + oy * cell, z], -1) * scale); P.append(flat)
    return np.concatenate(V), np.concatenate(P)


def aerial_perspective(img, depth, cam_pos, rays, haze_color, density=1.0 / 22000.0,
                       height_falloff=1.0 / 2200.0, floor=0.0):
    """Display-space haze after tonemapping. Optical depth along each view ray with density falling off
    exponentially with height, integrated analytically: far and low surfaces go to haze_color, near and high ones
    keep their colour. img (H,W,3); depth (H,W) distance along the view axis in metres (inf = no hit);
    rays (H,W,3) unit view directions with depth measured along the axis (converted here); cam_pos in metres."""
    d = np.where(np.isfinite(depth), depth, 2e5)
    dirz = rays[..., 2]; k = height_falloff; z0 = cam_pos[2]
    small = np.abs(dirz) < 1e-4
    seg = np.where(small, d * np.exp(-k * z0),
                   np.exp(-k * z0) * (1 - np.exp(-k * dirz * d)) / (k * np.where(small, 1.0, dirz)))
    T = np.maximum(np.exp(-density * seg), floor)
    out = img * T[..., None] + np.asarray(haze_color)[None, None, :] * (1 - T[..., None])
    return out, T
