"""relief1: surface relief for any surface, band-limited to the sampling and scaled to the part. Numbers only.

    P2, d, info = relief(P, N, feature, amplitude, spacing, axis=None, stretch=1.0, ridged=0.0, seed=0, mask=None)

P, N     points and unit normals of ONE part (a mesh's vertices work; keep the faces and recompute normals afterwards).
feature  size of the biggest relief feature in metres (a ridge spacing, a rock block). Derive it from the part: part_scale().
amplitude  peak displacement in metres along the normal. Derive it from the part too: amplitude_for(scale, ratio).
spacing  the renderer's point spacing in metres for this part.
axis     direction features run ALONG (bark ridges run along a trunk); stretch > 1 elongates them that way. None = isotropic.
ridged   0 round lumps .. 1 sharp creases and fissures (1 - |v| fold per octave).
mask     optional f(P) -> 0..1 weight, e.g. 0 where another part meets this one, so no seam cracks.

BAND LIMIT. Octave k has wavelength feature / 2^k. An octave is kept only while its wavelength >= min_period * spacing
(default 3 points per wavelength; below that a splat renderer turns the detail into noise, the bead-ladder trap in LOG.md),
and the last kept octave is faded in, so the octave count is chosen by the sampling, never by taste.
CEILING. If feature < min_period * spacing nothing resolves; info['ceiling'] says so and info['spacing_needed'] is the point
spacing at which the asked feature would resolve (points per m^2 = 1 / spacing^2).
CONTINUITY. The displacement is a pure function of world position (and the shared axis/stretch/seed), so two parts that
meet get the same value at the meeting point. Along-normal displacement of differing normals still opens a gap of up to
amplitude * |n1 - n2| at a sharp join; use `mask` to fade relief to zero near joins (and report it).
SILHOUETTE. Points move along their own normals, so on the outline they move sideways in the picture; the outline only breaks
if the relief varies ALONG the outline. For a long thin part that means stretch is not enough on its own: the noise is warped
(warp) so ridges wander along the axis; info['outline_gain'] is not measured here, render and measure (scripts/relief_measure.py).
"""
import numpy as np
from core import vnoise


def part_scale(P, axis=None):
    """Radius of the part's cross-section: median distance of points from the part's own long axis (PCA if axis is None).
    Returns (radius, axis, centre). A part-relative length, so relief never uses a world constant."""
    P = np.asarray(P, float); c = np.median(P, 0)
    if axis is None:
        w, v = np.linalg.eigh(np.cov((P - c).T)); axis = v[:, -1]
    a = np.asarray(axis, float); a = a / np.linalg.norm(a)
    r = np.linalg.norm((P - c) - ((P - c) @ a)[:, None] * a, axis=1)
    return float(np.median(r)), a, c


def amplitude_for(scale, ratio=0.06):
    return float(scale) * float(ratio)


def octaves(feature, spacing, min_period=3.0, lac=2.0, max_octaves=8, gain=0.5):
    """(wavelengths, weights, ceiling_info). Last kept octave is faded from min_period to 1.6*min_period points."""
    fine = min_period * spacing; W = []; wts = []; w = float(feature); k = 0
    while w >= fine * 0.999 and k < max_octaves:
        t = np.clip((w / spacing - min_period) / (0.6 * min_period), 0, 1); t = t * t * (3 - 2 * t)
        W.append(w); wts.append(gain ** k * (t if w < 1.6 * fine else 1.0)); w /= lac; k += 1
    info = dict(ceiling=len(W) == 0, spacing_needed=float(feature / min_period), finest=(W[-1] if W else None),
                finest_over_spacing=(W[-1] / spacing if W else None), n_octaves=len(W))
    return W, wts, info


def _frame(axis):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a)
    t = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(a, t); u /= np.linalg.norm(u); return a, u, np.cross(a, u)


def field(P, feature, spacing, axis=None, stretch=1.0, ridged=0.0, seed=0, warp=0.35, min_period=3.0, lac=2.0, gain=0.5):
    """The relief scalar in about [-1, 1] at world points P (zero mean). Pure function of position."""
    P = np.asarray(P, float); W, wts, info = octaves(feature, spacing, min_period, lac, gain=gain)
    if not W: return np.zeros(len(P)), info
    if axis is None: Q = P.copy()
    else:
        a, u, v = _frame(axis); Q = np.stack([(P @ a) / max(stretch, 1e-6), P @ u, P @ v], 1)
    tot = np.zeros(len(P)); norm = 0.0
    for k, (w, wt) in enumerate(zip(W, wts)):
        q = Q / w + seed * 7.13 + k * 3.7
        if warp:   # wander: the lattice is bent by a lower-frequency copy of itself so ridges drift along the axis
            q = q + warp * (np.stack([vnoise(q * 0.31 + 11.0), vnoise(q * 0.31 + 23.0), vnoise(q * 0.31 + 37.0)], 1) - 0.5) * 2
        v = (vnoise(q) - 0.5) * 2
        if ridged:   # crease rounded over min_period*spacing: a sharp |v| crease has content finer than the point lattice and aliases into a regular ladder
            eps = min(1.0, min_period * spacing / w); sa = np.sqrt(v * v + eps * eps) - eps
            v = (1 - ridged) * v + ridged * (1 - 2 * sa)
        tot += wt * v; norm += wt
    out = tot / max(norm, 1e-9); out = out - np.mean(out)
    return out, info


def relief(P, N, feature, amplitude, spacing, axis=None, stretch=1.0, ridged=0.0, seed=0, mask=None, warp=0.35, min_period=3.0, gain=0.5):
    P = np.asarray(P, float); N = np.asarray(N, float)
    f, info = field(P, feature, spacing, axis, stretch, ridged, seed, warp, min_period, gain=gain)
    m = np.ones(len(P)) if mask is None else np.asarray(mask(P), float)
    d = amplitude * f * m
    info.update(amplitude=float(amplitude), feature=float(feature), spacing=float(spacing), rms=float(np.sqrt(np.mean(d ** 2))),
                max_abs=float(np.abs(d).max()), mean=float(d.mean()))
    return P + N * d[:, None], d, info


def weld(V, F, tol=1e-6):
    """Merge vertices at the same position (within tol) and remap faces. Run BEFORE normals/relief: unwelded duplicates get different
    normals, so displacing along them tears the surface into a lattice of cracks (found on a bisected trunk: 49% duplicates)."""
    q = np.round(np.asarray(V, float) / tol).astype(np.int64)
    _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    return np.asarray(V)[first], inv[F]
