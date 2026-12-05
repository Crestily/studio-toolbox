"""Anisotropic deformation engine: reshape a region of an existing triangle surface with influence fields. Numbers only.

Nothing here knows an object. A Region is a place (a point with an oriented ellipsoid of radii, or a polyline with
across/along radii) plus a falloff profile. A Field says what the region does to the surface. Meshes are (V,F), F triangles.

Region(center, axes, radii, profile)      oriented ellipsoid influence; radii differ per axis = anisotropic falloff
CurveRegion(pts, r_across, r_along, ...)  influence around a polyline (folds, creases, ridges, tendons)
Each region .weight(P) -> (n,) in [0,1], .coords(P) -> (s_along, d_across_signed, d_perp) for pattern fields.

ops (each returns a displacement (n,3) before weighting; deform() applies weight and composes):
  expand(amount)               along vertex normal, + out (local volume expansion), - in (local compression)
  scale(sxyz)                  scale about the region centre in region axes (per-axis, anisotropic volume change)
  displace(vec, frame)         directional displacement, world or region frame
  ridge(amp, wavelength, ...)  periodic ridges along normal, direction set by the region; sharp valleys; fold detail
  fold(depth, lip, sigma)      one crease: groove along a curve with a raised lip on one side
  pinch(amount)                pull points toward the region centreline (contraction toward an axis)
deform(V, F, [(region, op), ...], mode='blend'|'add', preserve_curvature=0..n, keep_volume=mask or None)
  multi-region influence: 'add' sums the displacements; 'blend' divides by max(1, total weight) so overlap never doubles
  preserve_curvature=k: the deformation is applied to a k-times Laplacian-smoothed copy and the original high-frequency
                   detail (V - smooth) is carried in the local normal frame, so fine detail survives the reshaping.
  keep_volume: weight mask (n,) of vertices that may move along their normal to restore the enclosed volume exactly.
"""
import numpy as np


def _n(a, eps=1e-12):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), eps)


def normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], n)
    return _n(N)


def volume(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def profile(r, kind='smooth'):
    """falloff of normalised distance r (0 at the centre, 1 at the edge); compact support."""
    r = np.clip(r, 0, 1)
    if kind == 'smooth': return (1 - r * r) ** 3
    if kind == 'cos': return 0.5 + 0.5 * np.cos(np.pi * r)
    if kind == 'linear': return 1 - r
    if kind == 'flat': return np.clip((1 - r) * 3, 0, 1)            # plateau, then falls off in the outer third
    if kind == 'gauss': return np.exp(-4.5 * r * r) * (1 - r * r) ** 2
    raise ValueError(kind)


class Region:
    def __init__(self, center, axes=None, radii=(1, 1, 1), profile='smooth'):
        self.c = np.asarray(center, float)
        A = np.eye(3) if axes is None else np.asarray(axes, float)
        self.A = A / np.linalg.norm(A, axis=1, keepdims=True)           # rows = region axes
        self.r = np.asarray(radii, float); self.kind = profile

    def local(self, P): return (np.asarray(P) - self.c) @ self.A.T
    def weight(self, P):
        q = self.local(P) / self.r
        return profile(np.sqrt((q * q).sum(1)), self.kind)
    def coords(self, P):
        q = self.local(P); return q[:, 0], q[:, 1], q[:, 2]


class CurveRegion:
    """polyline influence: along-curve fade and across-curve falloff. r_across may be a scalar or (side+, side-)."""
    def __init__(self, pts, r_across, r_along=None, up=(0, 0, 1), profile='smooth', end_fade=0.15):
        self.p = np.asarray(pts, float); self.kind = profile; self.up = _n(np.asarray(up, float))
        self.ra = (r_across, r_across) if np.isscalar(r_across) else tuple(r_across)
        self.fade = end_fade
        seg = np.diff(self.p, axis=0); self.sl = np.linalg.norm(seg, axis=1); self.cum = np.r_[0, np.cumsum(self.sl)]
        self.L = self.cum[-1]; self.t = seg / self.sl[:, None]

    def nearest(self, P):
        P = np.asarray(P); best = np.full(len(P), 1e9); S = np.zeros(len(P)); D = np.zeros((len(P), 3))
        for i in range(len(self.sl)):
            a = self.p[i]; w = P - a; u = np.clip(w @ self.t[i] / self.sl[i], 0, 1)
            q = a + u[:, None] * (self.p[i + 1] - a); d = P - q; dd = np.linalg.norm(d, axis=1)
            m = dd < best; best[m] = dd[m]; S[m] = self.cum[i] + u[m] * self.sl[i]; D[m] = d[m]
        # the sign says which side: the side of the tangent x up direction
        i = np.clip(np.searchsorted(self.cum, S, side='right') - 1, 0, len(self.sl) - 1)
        side = np.cross(self.t[i], self.up[None, :]); sg = np.sign(np.einsum('ij,ij->i', D, side)); sg[sg == 0] = 1
        return S, best * sg

    def coords(self, P):
        S, d = self.nearest(P); return S, d, np.abs(d)

    def weight(self, P):
        S, d = self.nearest(P)
        r = np.where(d >= 0, d / self.ra[0], -d / self.ra[1])
        w = profile(r, self.kind)
        if self.fade > 0:
            e = self.fade * self.L; w = w * np.clip(S / e, 0, 1) * np.clip((self.L - S) / e, 0, 1)
        return w


# ---------------------------------------------------------------- ops. each: f(region, P, N) -> (n,3) full-strength displacement
def expand(amount):
    return lambda R, P, N: N * amount

def scale(sxyz):
    s = np.asarray(sxyz, float) - 1.0
    def f(R, P, N):
        q = R.local(P); return (q * s) @ R.A
    return f

def displace(vec, frame='world'):
    v = np.asarray(vec, float)
    def f(R, P, N):
        w = v if frame == 'world' else v @ R.A
        return np.tile(w, (len(P), 1))
    return f

def pinch(amount):
    """move points toward the region's first axis (a line through the centre): contraction toward a centreline."""
    def f(R, P, N):
        q = R.local(P); q[:, 0] = 0; return -(q @ R.A) * amount
    return f

def ridge(amp, wavelength, sharp=2.0, phase=0.0, axis=1, jitter=None):
    """normal displacement amp*profile of periodic ridges along region coord `axis` (0=along, 1=across).
    sharp>1 makes narrow valleys and broad crests. jitter(P)->(n,) shifts the phase so folds are not ruled lines."""
    def f(R, P, N):
        co = R.coords(P)[axis]
        ph = co / wavelength + phase + (0 if jitter is None else jitter(P))
        s = 0.5 + 0.5 * np.cos(2 * np.pi * ph)                      # 1 on crests, 0 in valleys
        return N * (amp * (s ** sharp - 0.35))[:, None]
    return f

def fold(depth, lip=0.35, sigma=None):
    """one crease along a CurveRegion: a groove at the curve and a raised lip on the + side."""
    def f(R, P, N):
        S, d = R.nearest(P); sg = sigma or 0.5 * R.ra[0]
        groove = np.exp(-(d / sg) ** 2)
        rim = np.exp(-((d - 1.8 * sg) / (1.2 * sg)) ** 2)
        return N * (depth * (-groove + lip * rim))[:, None]
    return f


# ---------------------------------------------------------------- smoothing, carrying detail
def _adj(F, n):
    import scipy.sparse as sp
    i = np.r_[F[:, 0], F[:, 1], F[:, 2], F[:, 1], F[:, 2], F[:, 0]]; j = np.r_[F[:, 1], F[:, 2], F[:, 0], F[:, 0], F[:, 1], F[:, 2]]
    A = sp.coo_matrix((np.ones(len(i)), (i, j)), shape=(n, n)).tocsr(); A.data[:] = 1
    return sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A

def smooth(V, F, iters, lam=0.6):
    W = _adj(F, len(V)); S = V.copy()
    for _ in range(iters): S = S + lam * (W @ S - S)
    return S

def _frames(V, F):
    N = normals(V, F); a = np.where(np.abs(N[:, :1]) < 0.9, 1.0, 0.0) * np.array([1, 0, 0]) + np.where(np.abs(N[:, :1]) < 0.9, 0.0, 1.0) * np.array([0, 1, 0])
    T = _n(np.cross(N, a)); B = np.cross(N, T); return N, T, B


def keep_volume_offset(V, F, mask, target, iters=40):
    """offset vertices along their normal, weighted by mask, by one scalar chosen so volume(V) == target."""
    N = normals(V, F); lo, hi = -0.02, 0.02
    f = lambda t: volume(V + N * (mask * t)[:, None], F) - target
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0: hi = mid
        else: lo = mid
    t = 0.5 * (lo + hi); return V + N * (mask * t)[:, None], t


def deform(V, F, regions, mode='blend', preserve_curvature=0, keep_volume=None, return_info=False):
    """apply [(region, op), ...] to the surface. Weights come from the regions, the op gives the full-strength displacement."""
    V = np.asarray(V, float); F = np.asarray(F)
    base = smooth(V, F, preserve_curvature) if preserve_curvature else V
    detail = None
    if preserve_curvature:
        N0, T0, B0 = _frames(base, F); d = V - base
        detail = np.stack([np.einsum('ij,ij->i', d, N0), np.einsum('ij,ij->i', d, T0), np.einsum('ij,ij->i', d, B0)], 1)
    N = normals(base, F)
    D = np.zeros_like(base); Wt = np.zeros(len(V))
    for R, op in regions:
        w = R.weight(base); m = w > 1e-6
        if not m.any(): continue
        d = np.zeros_like(base); d[m] = op(R, base[m], N[m]) if _takes_subset(R) else op(R, base, N)[m]
        D += d * w[:, None]; Wt += w
    if mode == 'blend': D = D / np.maximum(1.0, Wt)[:, None]
    out = base + D
    if preserve_curvature:
        N1, T1, B1 = _frames(out, F)
        out = out + N1 * detail[:, :1] + T1 * detail[:, 1:2] + B1 * detail[:, 2:3]
    info = dict(max_move=float(np.abs(D).max()), volume_before=volume(V, F), volume_after=volume(out, F))
    if keep_volume is not None:
        out, t = keep_volume_offset(out, F, np.asarray(keep_volume, float), info['volume_before'])
        info['volume_after'] = volume(out, F); info['volume_offset'] = t
    return (out, info) if return_info else out

def _takes_subset(R): return False


# ---------------------------------------------------------------- anisotropic surface relief (metric field)
def _h2(ix, iy, seed):
    """2D value-noise hash, integer lattice -> [-1,1]. Self-contained so this module needs nothing but numpy."""
    h = (ix * 374761393 + iy * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0 * 2.0 - 1.0


def _vnoise2(u, v, seed=0):
    """Bilinear value noise on the unit lattice, smoothstep interpolated. Unit feature wavelength."""
    iu = np.floor(u).astype(np.int64); iv = np.floor(v).astype(np.int64)
    fu = u - iu; fv = v - iv
    su = fu * fu * (3 - 2 * fu); sv = fv * fv * (3 - 2 * fv)
    a = _h2(iu, iv, seed); b = _h2(iu + 1, iv, seed)
    c = _h2(iu, iv + 1, seed); d = _h2(iu + 1, iv + 1, seed)
    return (a + (b - a) * su) * (1 - sv) + (c + (d - c) * su) * sv


def _bands(lam_u, lam_v, n_dir, seed, jitter=0.15):
    """Wavevectors drawn on the ELLIPSE of constant feature length: |(lam_u kx, lam_v ky)| = 2*pi. A circle is the
    isotropic case; the ellipse is the whole of the anisotropy, and its two semi-axes are the two wavelengths."""
    rng = np.random.default_rng(seed)
    th = rng.uniform(0.0, 2 * np.pi, n_dir)
    r = 1.0 + rng.uniform(-jitter, jitter, n_dir)
    return (2 * np.pi * r * np.cos(th) / lam_u, 2 * np.pi * r * np.sin(th) / lam_v,
            rng.uniform(0.0, 2 * np.pi, n_dir))


def metric_field(amp, lam_u, lam_v, angle=0.0, octaves=1, lacunarity=2.0, gain=0.5, seed=0, n_dir=24, sharp=1.0):
    """ANISOTROPIC SURFACE RELIEF, band-limited in METRIC coordinates: the feature wavelength is lam_u along the region's
    first in-plane axis and lam_v along its second, ON THE SAME PATCH, because every wavevector of the band lies on the
    ellipse |(lam_u kx, lam_v ky)| = 2*pi. A scalar frequency cannot express two lengths at once; a 2x2 metric can.

    This is not stacked octaves: each octave is its OWN ellipse, so the anisotropy is carried at every scale. Stacking
    isotropic octaves puts every octave's spectrum on a circle and cannot produce a ratio other than 1.

    amp is the RMS normal displacement of the first octave; later octaves take amp*gain^k. angle rotates the metric
    inside the region's plane, in degrees. n_dir sets how many wavevectors per band (the band's narrowness).
    """
    a = np.radians(angle); ca, sa = np.cos(a), np.sin(a)
    bands = []
    for k in range(octaves):
        kx, ky, ph = _bands(lam_u / lacunarity ** k, lam_v / lacunarity ** k, n_dir, seed + 17 * k)
        bands.append((kx, ky, ph, amp * gain ** k))
    norm = 1.0 / np.sqrt(n_dir / 2.0)
    def f(R, P, N):
        q = R.local(P)
        u = ca * q[:, 0] + sa * q[:, 1]
        v = -sa * q[:, 0] + ca * q[:, 1]
        out = np.zeros(len(P))
        for kx, ky, ph, w in bands:
            out += w * np.cos(np.outer(u, kx) + np.outer(v, ky) + ph).sum(1)
        out *= norm
        if sharp != 1.0:
            out = np.sign(out) * np.abs(out) ** sharp
        return N * out[:, None]
    return f


def stacked_isotropic(amp, lam_min, lam_max, octaves, gain=0.5, seed=0):
    """THE CONTROL, not a capability: the SAME band-limited machinery, one isotropic band per octave at a different
    scale - which is exactly what "stacked octaves" means. Every band is a circle, so the measured wavelength along any
    two directions is the same and the ratio stays at 1. It exists so the measurement can be shown to read 1 when
    there is no anisotropy: an instrument that cannot fail proves nothing."""
    lams = np.geomspace(lam_max, lam_min, octaves)
    ops = [metric_field(amp * gain ** k, lam, lam, seed=seed + 101 * k) for k, lam in enumerate(lams)]
    def f(R, P, N):
        out = np.zeros(len(P))
        for op in ops:
            out += (op(R, P, N) * N).sum(1)     # the op returns N*scalar; take the scalar, not the x component
        return N * out[:, None]
    return f
