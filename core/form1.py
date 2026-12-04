"""form1: Mass = a spine plus keys. Mass authoring and cross-section authoring are one system.

A Key is (u, section modes, w, h, roll, dx, dy). The section is stored as FOURIER COEFFICIENTS in quadrature,
    r(t) = a0 + sum_k [ C_k cos(k t) + S_k sin(k t) ],     t the angle from +B towards +N (core41 convention),
and the polygon is DERIVED from the coefficients, never the other way round.

WHY QUADRATURE COEFFICIENTS, NOT (AMPLITUDE, PHASE). A first version stored a_k and p_k and blended both linearly. That is not a
blend of the shape: where a feature exists on one key and not the next, its amplitude goes to zero while its phase is noise, and the
phase of the neighbours drags the feature out of phase halfway along, so the feature collapses faster than it fades. Measured on a
keel fading out over 55% of the spine: amplitude/phase blending gave 0.0145 m of keel at the midpoint where the section should carry
0.0275 m, 53% of the blend it was supposed to be (test_form1.check_phase_blend_collapse). (C_k, S_k) is a linear space, so a linear
blend of it is a linear blend of the radius function: the keel fades exactly, and a rotation stays a rotation of each pair.

Blending between neighbouring keys (docs/FORM_AUTHORING.md has the measurement behind it):
  * a0, C, S blend LINEARLY in the key frame through a smoothstep, so a feature that exists on one key and not the next FADES, it does not step.
  * roll is declared on each key and blended as an angle. A rotation cannot be derived from two shapes (scripts/blend_roll_test.py).
  * w and h blend linearly.
ROLL IS BAKED INTO THE OUTLINE, not passed to sweep_field(roll=). Reason: sweep_field's roll turns the whole section frame, so with w != h
the width and height axes turn too and a wide body would become a tall one. Baked, the feature turns inside FIXED w and h axes, which is what
a keel moving round a wide belly needs. (Passing roll is right only when the whole section, axes included, should turn: a twisting tower.)
The kernel does no blending: it gets shape(u) and interpolates only between adjacent path samples.

Nothing here knows an object. Features are generic: bump(angle, height, width) is a section feature, a keel is a bump at the bottom,
a spine ridge a narrow bump on top, a belly a wide bump.
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import core41 as C

K_MODES = 12
M_PTS = 96
_T = np.linspace(0, 2 * np.pi, M_PTS, endpoint=False)
_TF = np.linspace(0, 2 * np.pi, 2048, endpoint=False)
_KT = np.arange(1, K_MODES + 1)[:, None]


def modes_from_radius(fn, K=K_MODES):
    """Fourier coefficients (a0, C, S) of a polar radius function fn(t), t in radians: r(t) = a0 + sum C_k cos kt + S_k sin kt."""
    r = np.asarray(fn(_TF), float) * np.ones_like(_TF)
    Fh = np.fft.rfft(r) / len(_TF)
    a0 = float(Fh[0].real)
    Cc = 2.0 * Fh[1:K + 1].real
    Ss = -2.0 * Fh[1:K + 1].imag
    return a0, Cc, Ss


def radius(modes, t):
    """r(t) for one key's modes, t in radians (array)."""
    a0, Cc, Ss = modes
    t = np.atleast_1d(np.asarray(t, float))
    return a0 + (Cc[:, None] * np.cos(_KT * t[None]) + Ss[:, None] * np.sin(_KT * t[None])).sum(0)


def bump(angle_deg, height, width_deg, base=1.0):
    """A section feature: a round section of radius `base` with a gaussian bump of `height` (fraction of base) at `angle_deg`, `width_deg` wide.
    A keel is a bump at the bottom, a spine ridge a narrow bump on top, a belly a bump of large width. Returns modes."""
    ang, w = np.radians(angle_deg), np.radians(width_deg)
    def fn(t):
        d = (t - ang + np.pi) % (2 * np.pi) - np.pi
        return base * (1.0 + height * np.exp(-0.5 * (d / w) ** 2))
    return modes_from_radius(fn)


class Key:
    def __init__(self, u, modes, w, h, roll=0.0, dx=0.0, dy=0.0):
        self.u, self.modes, self.w, self.h, self.roll, self.dx, self.dy = float(u), modes, float(w), float(h), float(roll), float(dx), float(dy)


def _smooth(t):
    return t * t * (3 - 2 * t)


class Mass:
    """A spine (control points of a smooth 3D curve, any shape) and keys. Edit a key, the field follows; nothing is recreated."""

    def __init__(self, ctrl, keys, up=(0, 0, 1), cap='round', step=False):
        self.ctrl = np.asarray(ctrl, float)
        self.keys = sorted(keys, key=lambda k: k.u)
        self.up, self.cap, self.step = up, cap, step
        us = [k.u for k in self.keys]
        assert all(b > a for a, b in zip(us, us[1:])), 'keys must be strictly increasing in u'

    def edit(self, i, **kw):
        k = self.keys[i]
        for n, v in kw.items():
            assert hasattr(k, n), n
            setattr(k, n, v)
        return self

    def _weights(self, u):
        us = np.array([k.u for k in self.keys])
        u = np.clip(np.asarray(u, float), us[0], us[-1])
        j = np.clip(np.searchsorted(us, u, side='right') - 1, 0, len(us) - 2)
        t = (u - us[j]) / (us[j + 1] - us[j])
        return j, (_smooth(t) if not self.step else (t > 0.5).astype(float))

    def _lin(self, j, t, vals):
        v = np.asarray(vals, float)
        return v[j] * (1 - t)[..., None] + v[j + 1] * t[..., None] if v.ndim > 1 else v[j] * (1 - t) + v[j + 1] * t

    def wh(self, u):
        j, t = self._weights(u)
        return self._lin(j, t, [k.w for k in self.keys]), self._lin(j, t, [k.h for k in self.keys])

    def modes(self, u):
        """Blended (a0, C, S) at each u: the coefficients blend linearly, so the radius function blends linearly."""
        j, t = self._weights(u)
        return tuple(self._lin(j, t, [k.modes[m] for k in self.keys]) for m in range(3))

    def outline(self, u):
        """Blended outline for each u: (len(u), M_PTS, 2) in unit section coordinates. Coefficients blend linearly in the key frame,
        roll blends as an angle and is baked in as a rotation of each coefficient pair by k * roll."""
        u = np.atleast_1d(np.asarray(u, float))
        j, t = self._weights(u)
        a0, Cc, Ss = self.modes(u)
        roll = np.radians(self._lin(j, t, [k.roll for k in self.keys]))[:, None] * _KT.T   # (n, K)
        cr, sr = np.cos(roll), np.sin(roll)
        Cr = Cc * cr - Ss * sr
        Sr = Cc * sr + Ss * cr
        r = a0[:, None] + (Cr[:, :, None] * np.cos(_KT[None, :, :] * _T[None, None, :]) +
                           Sr[:, :, None] * np.sin(_KT[None, :, :] * _T[None, None, :])).sum(1)
        return np.stack([r * np.cos(_T)[None], r * np.sin(_T)[None]], -1)

    def min_curvature_radius(self, ds=0.002):
        """Smallest radius of curvature along the spine, in metres. R = |P'|^3 / |P' x P''|."""
        P = np.asarray(C.spline(np.asarray(self.ctrl, float), ds=ds), float)
        d1 = np.gradient(P, axis=0)
        d2 = np.gradient(d1, axis=0)
        sp = np.linalg.norm(d1, axis=1)
        cr = np.linalg.norm(np.cross(d1, d2), axis=1)
        R = np.where(cr > 1e-12, sp ** 3 / np.maximum(cr, 1e-12), np.inf)
        return float(np.min(R))

    def feasibility(self):
        """Minimum curvature radius against the OUTLINE's real reach off the spine.

        A sweep whose section is wider than the rail's radius of curvature passes through itself on the
        inside of the bend at every resolution, so it is not a meshing problem and no h fixes it. The
        construction is refused rather than built and then reported as a self-intersection, for the same
        reason the rim radius and the coincident cap are refused: a construction that cannot be expressed
        cannot be got wrong.

        THE QUANTITY MEASURED IS THE OUTLINE'S REACH, NOT w AND h. A check that measures the nominal
        quantity instead of the real one passes inputs it was built to refuse: on the freeform mass the
        section half-extent is 0.0500 m and the check read 2.92 (a pass) while the outline reaches
        0.2238 m, a real ratio of 0.65, and the mesh came out with 1,727 crossing pairs.
        """
        u = np.linspace(0.0, 1.0, 129)
        w, h = self.wh(u)
        o = self.outline(u)
        half = float(np.max(np.maximum(np.abs(o[..., 0]).max(1) * w, np.abs(o[..., 1]).max(1) * h)))
        nominal = 0.5 * max(float(np.max(w)), float(np.max(h)))
        R = self.min_curvature_radius()
        self._feas = (R, half, nominal, R / half if half > 0 else np.inf)
        return R, half, R / half if half > 0 else np.inf

    def check_feasible(self):
        R, half, ratio = self.feasibility()
        nominal = self._feas[2]
        if ratio < 1.0:
            raise ValueError(
                'infeasible sweep: outline reach %.4f m (section half-extent %.4f m, which is NOT the reach) '
                'against a smallest curvature radius of %.4f m: feasible ratio %.2f < 1. Widen the bend, narrow '
                'the section, or lower the outline peaks; no cell size can fix this.'
                % (half, nominal, R, ratio))
        return R, half, ratio

    def field(self):
        def section(u):
            w, h = self.wh(u)
            j, t = self._weights(u)
            return w, h, np.full(np.shape(w), 2.0), self._lin(j, t, [k.dx for k in self.keys]), self._lin(j, t, [k.dy for k in self.keys])
        return C.sweep_field(self.ctrl, section, up=self.up, cap=self.cap, shape=self.outline)

    def mesh(self, h=0.005, k=0.01, feasible=True):
        if feasible:
            self.check_feasible()
        f = self.field()
        return C.fuse([f], k=k, h=h)
