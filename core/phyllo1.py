"""phyllo1: place instances by a divergence-angle spiral on a surface of revolution, and measure that the spiral came out right.
numpy + scipy. Nothing here knows an object: a spiral is a divergence angle, a radius law and a surface. It is what a seed head,
a pine cone, a succulent rosette, a sea-urchin shell or a screw thread of bolts have in common.

  profile_from_field(field, frame, r_max, ...) -> Surface   z(r) of a signed-distance solid, found along the frame's z axis, so the
                                                 placement sits on the surface that is actually meshed (nothing re-typed by hand)
  Surface(r, z)                                  .z(r)  .slope(r)  .normal_tilt(r) (angle of the normal off the axis, outward)
  spiral(n, R, power=0.5, angle=GOLDEN, start=0.5, r0=0) -> (r, theta)     index k at r = r0 + (R - r0) * ((k + start) / n) ** power
  ring(n, r, angle=GOLDEN)                       -> (r, theta)   constant radius, the same divergence angle (a ring of rays or bracts)
  place(r, theta, surface, frame=None, tilt=0, roll=0, lift=0, spin=0) -> (n, 4, 4)
        frame of each instance:  x = tangent (along theta), y = outward along the surface (radial), z = surface normal.
        tilt (rad, number | array | f(r/R)): lean the instance outward (+) about its tangent axis, from the surface normal.
        roll (rad): rotation about the instance's own z. lift: move along the surface normal. spin: add to theta.
        `frame` is a 4x4 head frame (z = the axis the surface is revolved about); None means world.
  neighbour_spacing(P, k=1)                      nearest-neighbour distance of each point (size things from this, not by hand)
  measure(M, frame=None)                         READ BACK what was placed: divergence angle, radius-law exponent and fit, the
                                                 visible spiral counts (parastichies) and packing evenness. Computed from the
                                                 matrices only, so it checks the frame maths too, not just the inputs.
Convention note: the divergence angle is measured about the +z of the frame; handedness (which way the spirals wind) follows it.
"""
import numpy as np
from scipy.spatial import cKDTree

GOLDEN = np.pi * (3.0 - 5.0 ** 0.5)          # 137.5077 degrees, in radians


class Surface:
    """A surface of revolution z(r) about the frame's z axis, tabulated. Linear interpolation, finite-difference slope."""
    def __init__(self, r, z):
        self.r = np.asarray(r, float); self.zt = np.asarray(z, float)
        k = max(1, len(self.r) // 24)                                      # smooth the slope: tabulated z is only piecewise linear
        zs = np.convolve(np.pad(self.zt, k, mode='edge'), np.ones(2 * k + 1) / (2 * k + 1), mode='valid')
        self.dz = np.gradient(zs, self.r)
    def z(self, r): return np.interp(r, self.r, self.zt)
    def slope(self, r): return np.interp(r, self.r, self.dz)
    def normal_tilt(self, r):
        """Angle (rad) of the outward normal away from the +z axis, toward +r. A dome has positive values."""
        return np.arctan(-self.slope(r))


def flat(z0=0.0):
    r = np.linspace(0, 10, 3); return Surface(r, np.full(3, z0))


def profile_from_field(field, frame=None, r_max=1.0, z_span=(-1.0, 1.0), nr=96, nz=1200):
    """Height z(r) of the first surface met coming down the frame's +z axis, for r in 0..r_max.
    field: signed distance, negative inside. Radii where no surface is found are dropped (count in .missing)."""
    M = np.eye(4) if frame is None else np.asarray(frame, float)
    r = np.linspace(0, r_max, nr); zs = np.linspace(z_span[1], z_span[0], nz)
    P = np.stack([np.repeat(r[:, None], nz, 1), np.zeros((nr, nz)), np.repeat(zs[None], nr, 0)], -1).reshape(-1, 3)
    W = P @ M[:3, :3].T + M[:3, 3]
    f = np.asarray(field(W), float).reshape(nr, nz)
    out = np.full(nr, np.nan)
    for i in range(nr):
        s = np.where((f[i, :-1] > 0) & (f[i, 1:] <= 0))[0]
        if len(s):
            j = s[0]; t = f[i, j] / (f[i, j] - f[i, j + 1]); out[i] = zs[j] + t * (zs[j + 1] - zs[j])
    ok = np.isfinite(out)
    if not ok.any(): raise ValueError('profile_from_field: no surface found along the frame axis inside z_span')
    s = Surface(r[ok], out[ok]); s.missing = int((~ok).sum()); return s


def spiral(n, R, power=0.5, angle=GOLDEN, start=0.5, r0=0.0):
    """Index k = 0..n-1 (0 is innermost). power 0.5 gives equal area per element (the seed head law)."""
    k = np.arange(n, dtype=float)
    return r0 + (R - r0) * ((k + start) / n) ** power, np.mod(k * angle, 2 * np.pi)


def ring(n, r, angle=GOLDEN):
    k = np.arange(n, dtype=float); return np.full(n, float(r)), np.mod(k * angle, 2 * np.pi)


def _f(v, r, R):
    return np.asarray(v(r / R), float) * np.ones(r.shape) if callable(v) else np.broadcast_to(np.asarray(v, float), r.shape)


def place(r, theta, surface=None, frame=None, tilt=0.0, roll=0.0, lift=0.0, spin=0.0, R=None):
    surface = flat() if surface is None else surface
    r = np.asarray(r, float); Rn = R or max(float(r.max()), 1e-9); n = len(r)
    th = np.asarray(theta, float) + _f(spin, r, Rn)
    z = surface.z(r); a = surface.normal_tilt(r)                       # normal = (sin a, 0, cos a) in the (radial, z) plane
    tl = _f(tilt, r, Rn); rl = _f(roll, r, Rn); lf = _f(lift, r, Rn)
    c, s = np.cos(th), np.sin(th)
    rad = np.stack([c, s, np.zeros(n)], -1); tan = np.stack([-s, c, np.zeros(n)], -1); ez = np.array([0, 0, 1.0])
    nrm = np.cos(a)[:, None] * ez + np.sin(a)[:, None] * rad            # surface normal
    yax = np.cos(a)[:, None] * rad - np.sin(a)[:, None] * ez            # surface direction going outward
    zl = np.cos(tl)[:, None] * nrm + np.sin(tl)[:, None] * yax          # lean outward: z turns toward y
    yl = np.cos(tl)[:, None] * yax - np.sin(tl)[:, None] * nrm
    cr, sr = np.cos(rl)[:, None], np.sin(rl)[:, None]
    x2 = cr * tan + sr * yl; y2 = -sr * tan + cr * yl
    pos = rad * r[:, None] + z[:, None] * ez + nrm * lf[:, None]
    M = np.tile(np.eye(4), (n, 1, 1)); M[:, :3, 0], M[:, :3, 1], M[:, :3, 2], M[:, :3, 3] = x2, y2, zl, pos
    if frame is not None: M = np.asarray(frame, float)[None] @ M
    return M


def neighbour_spacing(P, k=1):
    """Distance to the k-th nearest other point, per point."""
    P = np.asarray(P, float); d, _ = cKDTree(P).query(P, k=k + 1); return d[:, k]


def measure(M, frame=None):
    """Recover the law from placed matrices (index order = placement order, innermost first).
    Returns dict(n, angle_deg, angle_err_deg, power, power_fit_r2, parastichies (three commonest index gaps), packing_cv)."""
    M = np.asarray(M, float); F = np.eye(4) if frame is None else np.asarray(frame, float)
    P = (M[:, :3, 3] - F[:3, 3]) @ F[:3, :3]                                # into the head frame
    n = len(P); k = np.arange(n); r = np.hypot(P[:, 0], P[:, 1]); th = np.arctan2(P[:, 1], P[:, 0])
    d = np.mod(np.diff(th), 2 * np.pi)
    ang = float(np.degrees(np.angle(np.exp(1j * d).mean()) % (2 * np.pi)))
    m = (k > 3) & (r > 0)
    ex, c0 = np.polyfit(np.log(k[m] + 0.5), np.log(r[m]), 1)
    lr = np.log(r[m]); ss = ((lr - (ex * np.log(k[m] + 0.5) + c0)) ** 2).sum(); st = ((lr - lr.mean()) ** 2).sum()
    sel = np.where((k > 0.25 * n) & (k < 0.75 * n))[0]
    Q = P[:, :2]; tree = cKDTree(Q); _, nb = tree.query(Q[sel], k=7)
    diffs = np.abs(nb[:, 1:] - sel[:, None]).ravel()
    vals, cnt = np.unique(diffs, return_counts=True); top = [int(v) for v in vals[np.argsort(-cnt)][:3]]
    dn, _ = tree.query(Q[sel], k=2); cv = float(dn[:, 1].std() / dn[:, 1].mean())
    return dict(n=n, angle_deg=ang, angle_err_deg=float(ang - np.degrees(GOLDEN)), power=float(ex), power_fit_r2=float(1 - ss / max(st, 1e-12)),
                parastichies=tuple(top), packing_cv=cv)


def is_fibonacci(v, cap=5000):
    a, b = 1, 2
    while a <= cap:
        if a == v: return True
        a, b = b, a + b
    return False
