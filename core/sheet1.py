"""sheet1: thin curved sheets from a few curves, with thickness, and deformers that cup, curl and ruffle them.
numpy only. Nothing here knows an object: a sheet is a spine curve, a width profile and a handful of bend numbers.

A sheet lives in its own frame: u runs 0..1 along the length (local +y), v runs -1..1 across (local +x),
local +z is the face normal. Everything is evaluated on a (nu, nv) grid, so any scalar field of (u, v) can be
sampled on it (colour, glow, thickness) without a second parameterisation.

  sheet(spine, width, ...)        -> Sheet (P (nu,nv,3), N, U, V, thickness T, cell size, edge weight E)
    spine   : (k,2) control points (y, z) of the centre line, Catmull-Rom, resampled by arclength
    width   : (m,) half-width control values along u (0 at a pointed end), Catmull-Rom
    cup     : sideways curvature, z += cup * (v*w)^2 * profile(u).  profile may be a number or f(u)
    edge    : extra edge roll (z += edge * |v|^edge_pow * w), negative rolls the other way
    curl    : extra spine rotation toward the end, angle(u) = curl * u^curl_pow (radians) added along the length
    ruffle  : amplitude of wavy edges, weight |v|^ruffle_pow, frequency (fu, fv), seeded
    skew    : asymmetric half-widths, x = v*w*(1 + skew*sign(v))
    sway    : sideways bow of the spine, x += sway*sin(pi*u)
    twist   : rotation of the cross-section about the spine, angle(u) = twist * u
    wrap    : roll the cross-section round the spine as a circular arc, total angle in radians (number or f(u)). The arc keeps its
              arc length (2*width), so radius = 2*width/wrap: a cone where width grows, a flare where wrap shrinks. The spine becomes the
              AXIS of the roll and the +z face is the inside. wrap > 2*pi makes the sheet overlap itself.
    wrap_pitch: radial gap per full turn (length). Past one turn the sheet spirals outward by this much, so the overlapping layers sit
              at that clearance and cannot intersect. Set it a little above the thickness for a contact that touches and does not cross.
    follow  : offsets across the spine (cup, edge, ruffle, wrap) are taken along the spine normal instead of global z, so a spine
              that bends or curls carries its cross-section round with it. Off by default (old sheets are unchanged).
    thickness: number or f(u, |v|): sheet thickness; thinning to `edge_thin` at the rim is built in
  Sheet.skin(side) -> points, normals, uv for the +z face (side=+1) or the -z face (side=-1), offset by T/2
  Sheet.mesh()     -> (V, F) quads of the mid surface (open, not for bool1)
  place(sheet_points, M)          apply a 4x4 placement
  smooth_noise(x, y, seed)        core.fbm, zero-centred
  measure_overlap(...)            sheet-vs-sheet clearance report (see below)
  push_apart(...)                 rotate sheets about a hinge until a clearance holds, and report what it could not do
"""
import numpy as np
from scipy.spatial import cKDTree
from surf1 import catmull, curve_points
from core import fbm


def _arclen_resample(ctrl, n):
    """Spine points evenly by arclength (surf1.curve_points) and the curve length."""
    q = curve_points(ctrl, n)
    return q, float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum())


def smooth_noise(x, y, seed=0, octaves=3):
    """Zero-centred noise in about [-1, 1] on (x, y), from core.fbm (reused, not rewritten); seed offsets the lattice."""
    p = np.stack([np.asarray(x, float), np.asarray(y, float), np.full(np.shape(x), 17.31 * seed + 0.5)], -1)
    return (fbm(p, octaves) - 0.44) * 2.3


class Sheet:
    def __init__(self, P, U, V, T, E, length, cell):
        self.P, self.U, self.V, self.T, self.E, self.length, self.cell = P, U, V, T, E, length, cell
        self.N = self._normals(P)

    @staticmethod
    def _normals(P):
        du = np.gradient(P, axis=0); dv = np.gradient(P, axis=1)
        n = np.cross(dv, du)                       # v x u -> +z when u=+y, v=+x
        l = np.linalg.norm(n, axis=2, keepdims=True)
        # at pointed ends du or dv can vanish: fall back to the neighbouring row
        bad = l[..., 0] < 1e-9
        if bad.any():
            for _ in range(3):
                n[bad] = np.roll(n, 1, axis=0)[bad]; l = np.linalg.norm(n, axis=2, keepdims=True); bad = l[..., 0] < 1e-9
        return n / np.maximum(l, 1e-12)

    def skin(self, side=1, M=None):
        """Points, normals, (u, v), thickness for one face, offset half a thickness off the mid surface. M places them."""
        P = self.P + side * self.N * (self.T / 2)[..., None]; N = self.N * side
        UV = np.stack([self.U, self.V], -1)
        P, N, UV, T = P.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), self.T.reshape(-1)
        if M is not None:
            M = np.asarray(M, float); P = P @ M[:3, :3].T + M[:3, 3]; Rn = M[:3, :3] / np.linalg.norm(M[:3, :3], axis=0); N = N @ Rn.T
        return P, N, UV, T

    def mesh(self):
        nu, nv = self.U.shape; idx = np.arange(nu * nv).reshape(nu, nv)
        F = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
        return self.P.reshape(-1, 3), F


def sheet(spine, width, length_samples=None, nu=90, nv=48, cup=0.0, cup_profile=1.0, edge=0.0, edge_pow=3.0,
          curl=0.0, curl_pow=3.0, ruffle=0.0, ruffle_pow=2.0, ruffle_freq=(3.0, 4.0), twist=0.0,
          thickness=0.01, edge_thin=0.25, seed=0, spacing=None, ruffle_octaves=3, skew=0.0, sway=0.0, wrap=0.0, wrap_pitch=0.0, follow=False):
    """See module doc. Lengths are in scene units; `width` is half-width, so the sheet is 2*max(width) across (before cup)."""
    sp, L = _arclen_resample(spine, nu)                                 # (nu,2): y, z along the spine
    u = np.linspace(0, 1, nu); v = np.linspace(-1, 1, nv)
    U, V = np.meshgrid(u, v, indexing='ij')
    w = catmull(np.asarray(width, float)[:, None], u * (len(width) - 1))[:, 0]
    w = np.maximum(w, 0.0)
    # curl: rotate the spine's tangent by an extra angle growing toward the end, re-integrate by arclength
    ds = np.linalg.norm(np.diff(sp, axis=0), axis=1); tang = np.diff(sp, axis=0); ang = np.arctan2(tang[:, 1], tang[:, 0])
    ang = ang + curl * (((u[:-1] + u[1:]) / 2) ** curl_pow)
    sp2 = np.vstack([sp[0], sp[0] + np.cumsum(np.stack([ds * np.cos(ang), ds * np.sin(ang)], 1), axis=0)])
    y, z = sp2[:, 0][:, None] * np.ones_like(V), sp2[:, 1][:, None] * np.ones_like(V)
    x = V * w[:, None] * (1 + skew * np.sign(V))                      # skew: one side wider than the other
    x = x + sway * np.sin(np.pi * u)[:, None] * np.ones_like(V)         # sway: the whole sheet bows sideways along its length
    prof = cup_profile(u) if callable(cup_profile) else np.full(nu, float(cup_profile))
    dz = cup * (x ** 2) * prof[:, None] + edge * np.abs(V) ** edge_pow * w[:, None]
    E = np.abs(V)                                                       # 0 centre, 1 rim
    if ruffle:
        n = smooth_noise(U * ruffle_freq[0] * 2, V * ruffle_freq[1], seed, ruffle_octaves)
        dz = dz + ruffle * (E ** ruffle_pow) * np.minimum(w[:, None] / max(w.max(), 1e-9) * 2, 1) * n
    if twist:
        a = twist * U; c, s = np.cos(a), np.sin(a)
        x, dz = x * c - dz * s, x * s + dz * c
    if wrap is not None and (callable(wrap) or np.any(np.asarray(wrap) != 0)):
        wr = np.maximum(wrap(u) if callable(wrap) else np.full(nu, float(wrap)), 1e-3)[:, None]
        R = 2 * w[:, None] / wr
        if wrap_pitch:
            turn = (V + 1) / 2 * wr / (2 * np.pi)                       # turns completed at v
            R = R + wrap_pitch * turn * np.minimum(1.0, R / (4 * wrap_pitch))
        ph = wr * V / 2
        x, dz = R * np.sin(ph), dz - R * np.cos(ph)
        E = np.abs(V)
    if follow:
        a = np.arctan2(np.gradient(z, axis=0), np.gradient(y, axis=0))
        y = y - dz * np.sin(a); zz = z + dz * np.cos(a)
        P = np.stack([x, y, zz], -1)
    else:
        P = np.stack([x, y, z + dz], -1)
    T = thickness(U, E) if callable(thickness) else np.full(U.shape, float(thickness))
    T = T * (1 - (1 - edge_thin) * E ** 3)
    cell = float(np.median([np.linalg.norm(np.diff(P, axis=0), axis=2).mean(), np.linalg.norm(np.diff(P, axis=1), axis=2).mean()])) if spacing is None else spacing
    return Sheet(P, U, V, T, E, L, cell)


def measure_overlap(pointsets, ids_inner_of, clearance, k=1):
    """For each sheet i, how close do its points come to the union of the sheets listed in ids_inner_of[i]?
    pointsets: list of (n,3) sample clouds. Returns dict(min_dist (n_sheets,), pen (n_sheets,) count of points closer than `clearance`).
    Distance only (no inside/outside sign): a report of near-contact, not of which side."""
    out_min = np.full(len(pointsets), np.inf); out_pen = np.zeros(len(pointsets), int)
    for i, others in enumerate(ids_inner_of):
        if len(others) == 0: continue
        tree = cKDTree(np.vstack([pointsets[j] for j in others]))
        d, _ = tree.query(pointsets[i], k=k); out_min[i] = d.min(); out_pen[i] = int((d < clearance).sum())
    return dict(min_dist=out_min, pen=out_pen)


def push_apart(make_points, angle0, hinge_dirs, ids_inner_of, clearance, step_deg=1.5, max_deg=40.0, signed_ref=None):
    """Per-sheet hinge rotation until the sheet clears the sheets it must sit outside of.
    make_points(i, extra_angle_rad) -> (n,3) sample points of sheet i after rotating it extra_angle about its hinge.
    ids_inner_of[i]: sheets that i must clear. Sheets are resolved in index order, so list inner ones first.
    Returns (extra_angles, report) where report lists sheets still closer than `clearance` at max_deg (never silent)."""
    n = len(angle0); extra = np.zeros(n); rep = []
    cache = [None] * n
    for i in range(n):
        inner = ids_inner_of[i]
        if len(inner) == 0:
            cache[i] = make_points(i, 0.0); continue
        tree = cKDTree(np.vstack([cache[j] for j in inner]))
        a = 0.0
        while True:
            pts = make_points(i, np.radians(a)); d, _ = tree.query(pts)
            if (d < clearance).sum() == 0 or a >= max_deg: break
            a += step_deg
        extra[i] = np.radians(a); cache[i] = pts
        if (d < clearance).sum() > 0: rep.append(dict(sheet=i, close_points=int((d < clearance).sum()), min=float(d.min()), pushed_deg=a))
    return extra, rep


def ramp(t, stops):
    """Piecewise-linear colour ramp. t: array in [0,1] (clipped). stops: list of (position, (r,g,b)), ascending positions.
    vary1.colour only blends two colours; a colour that changes several times across one surface needs this."""
    t = np.clip(np.asarray(t, float), 0, 1); pos = np.array([s[0] for s in stops], float); col = np.array([s[1] for s in stops], float)
    return np.stack([np.interp(t, pos, col[:, k]) for k in range(3)], -1)


def violations(points, inner_points, inner_normals, clearance, near=3.0):
    """Signed sheet-vs-sheet test. `points` (n,3) must lie on the back side of the inner sheets (opposite their normals).
    A point violates if it is closer than `clearance` to an inner point, or is on the normal side of the nearest inner point
    within near*clearance (a crossing). Returns a boolean (n,). Distance and sign from the nearest sample only, so it can
    misjudge at sheet edges; a report of likely contact, not a proof."""
    tree = cKDTree(inner_points); d, j = tree.query(points)
    sgn = ((points - inner_points[j]) * inner_normals[j]).sum(1)
    return (d < clearance) | ((sgn > 0.5 * clearance) & (d < near * clearance))
