"""sample1: points distributed by SURFACE AREA, not by grid cell or vertex.

One point per grid cell covers a cliff at density cos(slope) of a meadow (area per cell = cell^2 / cos), thin walls and twigs get
dots, and per-vertex sampling follows the mesher's vertex density. Here the target is points per square metre of true surface.
  sample_mesh(V, F, density, ...)            any triangle mesh (closed or not)
  sample_field(field, bmin, bmax, density)   an implicit surface: extracted finely, sampled, then pulled onto the exact surface
  sample_heightfield(Z, x0, y0, dx, dy, density)  z = f(x, y): the height-field case is just a mesh, nothing special
Each triangle gets n = A * density * boost points (stochastic rounding keeps the total unbiased), placed by a per-triangle-offset
R2 low-discrepancy sequence, so coverage is even (fewer clumps and gaps than uniform random). boost >= 1 grows with curvature:
boost = clip(1 + curvature_gain * kappa * spacing, 1, max_boost), kappa = largest normal turn per metre across the triangle's edges
and spacing = 1/sqrt(density): a fold that turns 0.25 rad per point spacing gets 1 + curvature_gain * 0.25 times the density.
Returns dict(P, N, tri, boost). Normals are interpolated from area-weighted vertex normals (smooth) or the face normal (smooth=False);
for fields they are the field gradient at the projected point."""
import numpy as np

_A1 = 0.7548776662466927; _A2 = 0.5698402909980532      # R2 sequence constants


def _tri_geom(V, F):
    p = V[F]; c = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); ar = np.linalg.norm(c, axis=1)
    return p, c / np.maximum(ar, 1e-300)[:, None], 0.5 * ar


def _vertex_normals(V, F, fn, area):
    vn = np.zeros_like(V)
    for k in range(3): np.add.at(vn, F[:, k], fn * area[:, None])
    return vn / np.maximum(np.linalg.norm(vn, axis=1), 1e-300)[:, None]


def triangle_curvature(V, F, fn=None):
    """Per-triangle kappa (rad per metre): the largest normal turn / centroid distance over the edge-neighbours. 0 on open edges."""
    p, n, ar = _tri_geom(V, F)
    nF = len(F); d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); fid = np.repeat(np.arange(nF), 3)
    u = np.sort(d, axis=1); key = u[:, 0].astype(np.int64) * len(V) + u[:, 1]
    o = np.argsort(key, kind='stable'); ks = key[o]; same = np.nonzero(ks[1:] == ks[:-1])[0]
    f0 = fid[o[same]]; f1 = fid[o[same + 1]]
    cen = p.mean(1)
    ang = np.arccos(np.clip((n[f0] * n[f1]).sum(1), -1, 1)); dist = np.maximum(np.linalg.norm(cen[f0] - cen[f1], axis=1), 1e-12)
    kap = np.zeros(nF); k = ang / dist
    np.maximum.at(kap, f0, k); np.maximum.at(kap, f1, k)
    return kap


def sample_mesh(V, F, density, curvature_gain=0.0, max_boost=4.0, seed=0, smooth=True, min_points=0):
    """density: points per square metre. Returns dict(P, N, tri, boost)."""
    V = np.asarray(V, float); F = np.asarray(F, np.int64)
    rng = np.random.default_rng(seed)
    p, fn, area = _tri_geom(V, F)
    boost = np.ones(len(F))
    if curvature_gain > 0:
        kap = triangle_curvature(V, F); boost = np.clip(1 + curvature_gain * kap / np.sqrt(density), 1.0, max_boost)
    lam = area * density * boost
    cnt = np.floor(lam + rng.random(len(F))).astype(np.int64)
    if min_points: cnt = np.maximum(cnt, np.where(area > 0, min_points, 0))
    tri = np.repeat(np.arange(len(F)), cnt)
    if len(tri) == 0: return dict(P=np.zeros((0, 3)), N=np.zeros((0, 3)), tri=tri, boost=boost)
    start = np.cumsum(cnt) - cnt; j = np.arange(len(tri)) - np.repeat(start, cnt)
    off = rng.random((len(F), 2))[tri]
    s = (off[:, 0] + (j + 1) * _A1) % 1.0; t = (off[:, 1] + (j + 1) * _A2) % 1.0
    m = s + t > 1; s[m] = 1 - s[m]; t[m] = 1 - t[m]
    P = p[tri, 0] + s[:, None] * (p[tri, 1] - p[tri, 0]) + t[:, None] * (p[tri, 2] - p[tri, 0])
    if smooth:
        vn = _vertex_normals(V, F, fn, area); w = np.stack([1 - s - t, s, t], 1)
        N = (vn[F[tri]] * w[:, :, None]).sum(1); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-300)[:, None]
    else: N = fn[tri]
    return dict(P=P, N=N, tri=tri, boost=boost)


def sample_heightfield(Z, x0, y0, dx, dy, density, **kw):
    """z = f(x, y) on a grid. The cliff case needs nothing special: the triangle's true area already carries the 1/cos(slope)."""
    Z = np.asarray(Z, float); ny, nx = Z.shape
    X, Y = np.meshgrid(x0 + dx * np.arange(nx), y0 + dy * np.arange(ny))
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1); ii = np.arange(ny * nx).reshape(ny, nx)
    a = ii[:-1, :-1].ravel(); b = ii[:-1, 1:].ravel(); c = ii[1:, 1:].ravel(); d = ii[1:, :-1].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    r = sample_mesh(V, F, density, **kw); r['V'] = V; r['F'] = F
    return r


def _grad(field, P, e):
    g = np.stack([(field(P + e * np.eye(3)[a]) - field(P - e * np.eye(3)[a])) / (2 * e) for a in range(3)], 1)
    return g


def sample_field(field, bmin, bmax, density, h=None, curvature_gain=0.0, max_boost=4.0, seed=0, project=True, fuse_extract=None):
    """Implicit surface sampler. Extracts at h (default 0.6 * point spacing, so the mesh resolves what the points can show), samples by
    area, then pulls each point onto the exact zero set with 2 Newton steps and takes the normal from the field gradient."""
    if h is None: h = 0.6 / np.sqrt(density)
    import core12
    V, F, _ = core12.mesh_extract(field, np.asarray(bmin, float), np.asarray(bmax, float), h=h)
    V = np.asarray(V, float); F = np.asarray(F, np.int64)
    r = sample_mesh(V, F, density, curvature_gain=curvature_gain, max_boost=max_boost, seed=seed, smooth=True)
    P = r['P']; e = 0.05 * h
    if project and len(P):
        for _ in range(2):
            d = field(P); g = _grad(field, P, e); P = P - (d / np.maximum((g * g).sum(1), 1e-12))[:, None] * g
        g = _grad(field, P, e); N = g / np.maximum(np.linalg.norm(g, axis=1), 1e-12)[:, None]
        r['P'] = P; r['N'] = N
    r['V'] = V; r['F'] = F
    return r


# ----------------------------------------------------------------------------- blue noise
def blue_noise(P, N, radius, priority=None, normal_weight=0.5, max_rounds=12):
    """Poisson-disk selection from an oversampled candidate set, fully vectorised (parallel Luby rounds): a candidate is kept when no
    live candidate within its radius has a higher random priority; kept points delete their neighbours; repeat until none are left.
    radius: scalar or per-point (pair distance limit is min(r_i, r_j)). Distance is taken in (position, normal_weight * radius * normal)
    so the two faces of a thin wall do not suppress each other. Returns kept indices."""
    from scipy.spatial import cKDTree
    n = len(P); r = np.broadcast_to(np.asarray(radius, float), (n,)).copy()
    rng = np.random.default_rng(5); pr = rng.random(n) if priority is None else priority
    rmax = r.max(); X = np.concatenate([P, N * (normal_weight * rmax)], 1)
    alive = np.ones(n, bool); kept = np.zeros(n, bool)
    for _ in range(max_rounds):
        idx = np.nonzero(alive)[0]
        if len(idx) == 0: break
        pairs = cKDTree(X[idx]).query_pairs(rmax, output_type='ndarray')
        if len(pairs):
            a = idx[pairs[:, 0]]; b = idx[pairs[:, 1]]
            d = np.linalg.norm(X[a] - X[b], axis=1); ok = d < np.minimum(r[a], r[b]); a = a[ok]; b = b[ok]
        else: a = b = np.zeros(0, np.int64)
        lose = np.zeros(n, bool); lo = np.where(pr[a] < pr[b], a, b); lose[lo] = True
        win = alive & ~lose; kept |= win
        dead = np.zeros(n, bool); dead[win] = True
        w_a = win[a]; w_b = win[b]; dead[b[w_a]] = True; dead[a[w_b]] = True
        alive &= ~dead
    return np.nonzero(kept)[0]


def sample_mesh_blue(V, F, density, oversample=3.0, r_factor=0.7, curvature_gain=0.0, max_boost=4.0, seed=0):
    """Area-uniform AND blue-noise points: oversample by `oversample`, keep a Poisson-disk subset with radius r_factor / sqrt(local density).
    Achieved density is about 0.9-1.05 of the target (reported in info['achieved'] = kept / (target points))."""
    r = sample_mesh(V, F, density * oversample, curvature_gain=curvature_gain, max_boost=max_boost, seed=seed)
    # candidates carry boost already (their density = density * oversample * boost); the radius follows the boosted target density
    rad = r_factor / np.sqrt(density * r['boost'][r['tri']])
    keep = blue_noise(r['P'], r['N'], rad)
    out = dict(P=r['P'][keep], N=r['N'][keep], tri=r['tri'][keep], boost=r['boost'])
    p, fn, area = _tri_geom(np.asarray(V, float), np.asarray(F, np.int64))
    out['achieved'] = len(keep) / float((area * density * r['boost']).sum())
    return out
