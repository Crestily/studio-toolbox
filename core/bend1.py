"""bend1: how a thin blade hangs under its own weight, and how wide blades must be to fill a ring. numpy only.
Nothing here knows an object: a blade is a length, a thickness, a material constant and the direction gravity has in the blade's own frame.
A petal, a leaf, a fern frond, a feather, an ear, a flag, a fin out of water: all are a cantilever carrying its own weight.

Physics, one line: a strip of width w, thickness t, density rho, Young's modulus E has bending stiffness E w t^3 / 12 and weight rho w t per
length, so the width cancels and the curvature at s is
    d(theta)/ds = (12 / (e t^3)) * M'(s),   M'(s) = integral over s' > s of  cross2(p(s') - p(s), g_hat) ds'
with e = E / rho / G the one material constant (`flex` = G / (E / rho), scene length units, bigger = floppier). Deflection is large-angle:
positions come from the angles, the moments from the positions, iterated to a fixed point.

  blade_spine(L, t, flex, g_local, n=16, rest=0.0, iters=40) -> (n, 2) points (y, z) of the centre line in the blade's own frame
        y along the blade at the root, z the face normal (the frame sheet1.sheet uses). g_local: gravity direction in that frame (3-vector,
        only its y, z parts bend the blade; the x part is torsion and is ignored and reported by `lateral`). rest: intrinsic curvature
        (rad per unit length, number or f(s/L)), a blade that is not straight when unloaded.
  flex_from_droop(L, t, tip_angle, g_local=(0, 0, -1))   calibrate `flex` from one observed tip angle of one blade (one measured number)
  gravity_in_frame(M, g_world=(0, 0, -1))                the blade's local gravity from its 4x4 placement
  ring_halfwidth(n, r_hinge, s_widest, spread=0.0, tiers=1, cover=1.0)
        half-width of the widest station so that the blades of one tier just fill the circle at that station:
        circumference 2 pi (r_hinge + s_widest cos(spread)) shared by n / tiers blades, times cover (1 = touching, > 1 overlap)
"""
import numpy as np


def _f(v, s):
    return np.asarray(v(s), float) * np.ones_like(s) if callable(v) else np.full_like(s, float(v))


def blade_spine(L, t, flex, g_local, n=16, rest=0.0, iters=40):
    g = np.asarray(g_local, float); gy, gz = g[1], g[2]; lateral = float(abs(g[0]))
    s = np.linspace(0, L, n); ds = L / (n - 1); k0 = _f(rest, s / L)
    kk = 12.0 * flex / t ** 3
    th = np.cumsum(np.r_[0.0, 0.5 * (k0[1:] + k0[:-1]) * ds]); th_new = th
    def step(th, load):
        seg = np.stack([np.cos(th), np.sin(th)], 1) * ds
        p = np.vstack([[0, 0], np.cumsum(0.5 * (seg[1:] + seg[:-1]), axis=0)])
        cy = p[:, 0] * gz - p[:, 1] * gy                      # cross2(p, g)
        suf_c = np.cumsum((cy * ds)[::-1])[::-1]; suf_w = np.cumsum(np.full(n, ds))[::-1]
        M = suf_c - cy * suf_w                                # sum over s' > s of cross2(p(s') - p(s), g) ds
        d = k0 + load * kk * M
        return np.cumsum(np.r_[0.0, 0.5 * (d[1:] + d[:-1]) * ds])
    for load in np.linspace(1.0 / 8, 1.0, 8):                 # continuation: raise the load in steps, start each from the last answer
        for _ in range(iters):
            th_new = step(th, load); th = 0.6 * th + 0.4 * th_new
    th_new = step(th, 1.0)
    seg = np.stack([np.cos(th), np.sin(th)], 1) * ds
    p = np.vstack([[0, 0], np.cumsum(0.5 * (seg[1:] + seg[:-1]), axis=0)])
    blade_spine.last = dict(tip_angle=float(th[-1]), lateral=lateral, residual=float(np.abs(th_new - th).max()))
    return p


def flex_from_droop(L, t, tip_angle, g_local=(0.0, 0.0, -1.0), lo=1e-12, hi=1e-2):
    """Bisect on log(flex) for blade_spine's tip angle to match. Sign of tip_angle must match the direction gravity bends the blade."""
    a, b = np.log(lo), np.log(hi)
    for _ in range(60):
        m = 0.5 * (a + b); blade_spine(L, t, np.exp(m), g_local); ang = blade_spine.last['tip_angle']
        if abs(ang) < abs(tip_angle): a = m
        else: b = m
    return float(np.exp(0.5 * (a + b)))


def gravity_in_frame(M, g_world=(0.0, 0.0, -1.0)):
    R = np.asarray(M, float)[:3, :3]; R = R / np.maximum(np.linalg.norm(R, axis=0), 1e-12)
    return R.T @ np.asarray(g_world, float)


def ring_halfwidth(n, r_hinge, s_widest, spread=0.0, tiers=1, cover=1.0):
    circ = 2 * np.pi * (r_hinge + s_widest * np.cos(spread))
    return 0.5 * cover * circ / max(n / tiers, 1)
