"""kernel1 - the universal field-driven geometry kernel: ONE data system for domains, frames, fields and distribution.

Stage 1 of the work order (domains + frames), plus the field and distribution layer the two cross-object proofs need.

WHY THIS IS NOT A SECOND KERNEL. The pieces already exist in this repo and this module adapts them rather than replacing
them, because a second copy of a frame is a second place for a flip to hide:

  frames        surf1.frames is the canonical rotation-minimising implementation (double reflection) and is IMPORTED here,
                not re-derived. kernel1 adds the Frenet frame beside it, so "RMF does not twist where Frenet does" is a
                measurement and not a claim, and a twist metric, which only rail1 had.
  skinning      surf1.loft skins rings. sweep_profile and ribbon build the rings in a frame the caller supplies and hand
                them to that loft; surf1.sweep cannot take frames, it invents them from an up vector.
  fields        engine/fields.py owns the field algebra (16 types, one object whatever the role). kernel1 keeps no copy:
                it names the seven roles and validates them, and raises if that module is not importable rather than
                quietly growing a second field system.
  distribution  layout1.along_curve already places instances by inverting a density integral over a path. kernel1 keeps
                that mechanism and makes the density a SPATIAL field evaluated on the domain, so the same call runs along
                a curve's arclength axis and across a surface's cross axis.

WHAT WAS MISSING, AND IS HERE. One Domain type that carries its own parameter space, its own local frames and its own
measured numbers; a Frenet frame next to the RMF one; a twist metric; a distribution whose density is a field; and a
resolved parameter table, so a build prints what it used and where each number came from.

NOTHING HERE KNOWS AN OBJECT. There is no eagle tail and no arch in this file. There is a point set, a curve, a surface,
a volume, frames on all of them, one distribution, one ribbon and one variable profile sweep. The bodies are a parameter
table in a scene; if a body needs a new function here, that function is general or it is not written.
"""
import numpy as np

import surf1
import sweep1

try:                                                    # the field algebra lives in engine/, and it stays there
    from engine.fields import Fields as _EngineFields
    _FIELD_IMPORT_ERROR = None
except Exception as _e:                                 # noqa: BLE001 - any import failure must be visible, not silent
    _EngineFields = None
    _FIELD_IMPORT_ERROR = _e

ROLES = ('direction', 'orientation', 'density', 'scale', 'radius', 'curvature', 'influence')

# ---------------------------------------------------------------- call ledger
# Which kernel functions a build actually used, and how often. A claim that "the same code built both bodies" is worth
# nothing as a sentence; it is worth something as a printed table of the calls each body made.
_LEDGER = {}


def _use(name):
    _LEDGER[name] = _LEDGER.get(name, 0) + 1


def ledger(reset=False):
    d = dict(sorted(_LEDGER.items()))
    if reset:
        _LEDGER.clear()
    return d


# ---------------------------------------------------------------- small maths
def _unit(a, eps=1e-12):
    a = np.asarray(a, float)
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), eps)


def _perp(t):
    """A unit vector perpendicular to t, chosen by the world axis it is least aligned with."""
    t = _unit(np.asarray(t, float))
    a = np.array([0.0, 0.0, 1.0]) if abs(t[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    return _unit(a - (a @ t) * t)


def _call(v, i, n, default=0.0):
    """A parameter that may be a number, an array over stations, or a function of (i, s) - the same rule everywhere,
    so a caller never has to know which form an operator wants."""
    if v is None:
        return default
    if callable(v):
        return v(i, i / max(n - 1, 1))
    if np.ndim(v) == 0:
        return float(v)
    a = np.asarray(v, float)
    return a[i] if a.ndim == 1 else a[i]


# ---------------------------------------------------------------- frames
def rmf(P, up=None, diag=None, tangents=None):
    """Rotation-minimising frames by the DOUBLE REFLECTION METHOD (Wang, Juttler, Zheng and Liu, ACM TOG 2008) along a
    sampled path. The implementation is surf1.frames: one canonical RMF in this repo, so a fix reaches every caller at
    once. `diag` collects the degenerate-tangent fallbacks that fired."""
    _use('frames.rmf')
    return surf1.frames(np.asarray(P, float), up, diag=diag, tangents=tangents)


def frenet(P, tol=1e-7, diag=None):
    """Frenet frames: T, N = unit(dT/ds), B = T x N.

    The Frenet normal is UNDEFINED wherever the curvature is zero, and that is the whole problem with it: an S-bend or
    any curve that straightens has a point where dT/ds vanishes, and the normal on one side of that point is the
    negative of the normal on the other. This implementation is the honest one - it carries the last defined normal
    across the undefined samples instead of dividing by 1e-12 - so the flip shows up as a 180 deg step in `twist`
    rather than as a NaN.
    """
    _use('frames.frenet')
    P = np.asarray(P, float)
    T = _unit(np.gradient(P, axis=0))
    D = np.gradient(T, axis=0)
    k = np.linalg.norm(D, axis=1)
    undef = k <= tol * max(float(k.max()), 1e-30)
    N = np.zeros_like(P)
    prev = None
    for i in range(len(P)):
        if undef[i]:
            N[i] = _perp(T[i]) if prev is None else prev
            continue
        n = D[i] - (D[i] @ T[i]) * T[i]
        N[i] = _unit(n) if np.linalg.norm(n) > 1e-18 else (_perp(T[i]) if prev is None else prev)
        prev = N[i]
    N = _unit(N - (N * T).sum(1, keepdims=True) * T)
    B = _unit(np.cross(T, N))
    if diag is not None:
        diag['n_undefined_normal'] = int(undef.sum())
    return T, N, B


def _rot(axis, ang, v):
    """Rodrigues: rotate v about the unit axis by ang radians."""
    axis = np.asarray(axis, float); v = np.asarray(v, float)
    c, s = np.cos(ang), np.sin(ang)
    return v * c + np.cross(axis, v) * s + axis * (axis @ v) * (1 - c)


def _min_rotation(T0, T1):
    """The minimal rotation taking unit T0 onto unit T1: (axis, angle). A zero cross product means no rotation."""
    ax = np.cross(T0, T1)
    s = float(np.linalg.norm(ax))
    if s < 1e-12:
        return None, 0.0
    return ax / s, float(np.arctan2(s, float(np.dot(T0, T1))))


def _frame_rot(T, N, B, i):
    return np.stack([T[i], N[i], B[i]], 1)


def frame_metrics(P, T, N, B, Tref=None):
    """The five frame measurements, plus the counts that make a flip visible. Every one is computed here; none is a
    restatement of an input.

    max_frame_rotation   the largest angle of the frame's own rotation between consecutive samples (degrees). This is the
                         frame turning, which it must do along a curve; it is not twist.
    incremental_roll     per step, the roll that remains ABOUT THE TANGENT after the minimal rotation that aligns T[i] to
                         T[i+1] has been applied to N[i]. This is the quantity a rotation-minimising frame minimises.
    accumulated_roll     the signed sum of incremental_roll (degrees). abs_roll is the total variation, which does not
                         cancel when a frame rolls out and back.
    orthogonality_error  max |T.N|, |T.B|, |N.B| and max | |N|-1 |, | |B|-1 |. A frame that is not three unit vectors at
                         right angles is not a frame.
    tangent_alignment    max angle between the frame's tangent and a reference tangent (degrees). The reference is stated
                         by the caller; in this kernel it is Curve.derivative, a 5-point stencil on the curve's own
                         parameter, which agrees with the exact derivative of every analytic path here to ~1e-6 deg.

    A closed path additionally needs closure(T, N, B): the residual roll after one loop against the expected holonomy.
    """
    _use('frame_metrics')
    P, T, N, B = (np.asarray(a, float) for a in (P, T, N, B))
    n = len(P)
    roll = np.zeros(max(n - 1, 0))
    rot = np.zeros(max(n - 1, 0))
    for i in range(n - 1):
        ax, ang = _min_rotation(T[i], T[i + 1])
        Np = N[i] if ax is None else _rot(ax, ang, N[i])
        roll[i] = np.degrees(np.arctan2(float(np.dot(np.cross(Np, N[i + 1]), T[i + 1])),
                                        float(np.dot(Np, N[i + 1]))))
        R0, R1 = _frame_rot(T, N, B, i), _frame_rot(T, N, B, i + 1)
        tr = float(np.trace(R0.T @ R1))
        rot[i] = np.degrees(np.arccos(np.clip((tr - 1) / 2, -1.0, 1.0)))
    o = orthonormality(T, N, B)
    out = dict(n=int(n),
               max_frame_rotation=float(rot.max()) if len(rot) else 0.0,
               incremental_roll=roll,
               max_incremental_roll=float(np.abs(roll).max()) if len(roll) else 0.0,
               accumulated_roll=float(roll.sum()),
               abs_roll=float(np.abs(roll).sum()),
               n_roll_over_30=int((np.abs(roll) > 30).sum()),
               n_roll_over_90=int((np.abs(roll) > 90).sum()),
               orthogonality_error=o['max_dot'],
               norm_error=o['max_norm_err'])
    if Tref is not None:
        Tref = _unit(np.asarray(Tref, float))
        err = np.degrees(np.arccos(np.clip((T * Tref).sum(1), -1.0, 1.0)))
        out['tangent_alignment'] = float(err.max())
        # THE TWO ENDS ARE ONE-SIDED DIFFERENCES and are reported apart from the interior: on an arc the interior error is
        # a discretisation of order h^2 and the ends are of order h, so a single number over the whole path describes
        # neither. Measured on the arch: 0.369 deg overall, 0.000 interior, i.e. all of it at the two ends.
        out['tangent_alignment_interior'] = float(err[1:-1].max()) if n > 2 else float(err.max())
        out['tangent_alignment_ends'] = float(max(err[0], err[-1]))
    else:
        out['tangent_alignment'] = float('nan')
        out['tangent_alignment_interior'] = float('nan')
        out['tangent_alignment_ends'] = float('nan')
    return out


def reference_tangents(curve, n, u0=0.0, u1=1.0):
    """A tangent to measure a frame's tangent against, computed INDEPENDENTLY of the frame: `Curve.derivative`, a
    5-point stencil on the curve's own parameter, so neither the frame's sampling nor the arclength reparameterisation
    can enter it. On every path here it agrees with the exact analytic derivative to about 1e-12 deg."""
    return curve.derivative(np.linspace(u0, u1, n))


def solid_angle(a, b, c):
    """The signed solid angle of the spherical triangle (a,b,c) by Van Oosterom and Strackee."""
    a, b, c = _unit(np.asarray(a, float)), _unit(np.asarray(b, float)), _unit(np.asarray(c, float))
    return 2.0 * np.arctan2(float(a @ np.cross(b, c)), 1.0 + float(a @ b + b @ c + c @ a))


def holonomy(T):
    """The roll a parallel-transported frame MUST accumulate going once round a closed curve: the solid angle enclosed
    by the tangent indicatrix on the unit sphere.

    This is geometry, not error. A closed loop whose tangents sweep out a region of the sphere comes back with its frame
    rotated by that area, and a test that calls a non-zero closure a failure is testing the sphere. Computed from the
    tangents only - it never looks at the frame - so comparing it with the frame's own closure is a real check.
    """
    T = _unit(np.asarray(T, float))
    c = _unit(T.mean(0))
    om = 0.0
    for i in range(len(T) - 1):
        om += solid_angle(c, T[i], T[i + 1])
    deg = float(np.degrees(om))
    # The sign was settled by measurement, not by convention: on a 2,3 torus knot and on a lifted loop the measured
    # closure is +Omega to within 0.06 deg (scripts/kernel_frames.py prints both). A planar loop is the control: its
    # indicatrix is a great circle, Omega = +-360, and the closure is 0 either way.
    return dict(solid_angle_deg=deg, expected_closure_deg=deg, expected_mod360=((deg + 180.0) % 360.0) - 180.0)


def closure(T, N, B):
    """The frame's own closure on a closed curve: the roll of the frame at the end about its tangent relative to the
    frame at the start, and that residual against the expected holonomy. The residual is what is reported, because the
    closure itself is geometry."""
    ax, ang = _min_rotation(T[0], T[-1])
    Np = N[0] if ax is None else _rot(ax, ang, N[0])
    got = np.degrees(np.arctan2(float(np.dot(np.cross(Np, N[-1]), T[-1])), float(np.dot(Np, N[-1]))))
    h = holonomy(T)
    exp = h['expected_mod360']
    res = got - exp
    res = (res + 180.0) % 360.0 - 180.0
    return dict(closure_deg=float(got), expected_deg=float(h['expected_closure_deg']),
                expected_mod360_deg=float(exp), residual_deg=float(res),
                tangent_gap_deg=float(np.degrees(np.arccos(np.clip(float(T[0] @ T[-1]), -1.0, 1.0)))))


def orthonormality(T, N, B):
    """How far a frame field is from three unit vectors at right angles. A frame that is not orthonormal is not a frame,
    and a skin built on it is skewed by an amount nobody printed."""
    T, N, B = np.asarray(T, float), np.asarray(N, float), np.asarray(B, float)
    dots = np.abs(np.stack([(T * N).sum(1), (T * B).sum(1), (N * B).sum(1)], 1))
    norms = np.stack([np.linalg.norm(T, axis=1), np.linalg.norm(N, axis=1), np.linalg.norm(B, axis=1)], 1)
    return dict(max_dot=float(dots.max()), max_norm_err=float(np.abs(norms - 1).max()))


def frame_matrices(P, T, N, B):
    """(n,4,4) transforms whose columns are the frame: local x = T, y = N, z = B."""
    P, T, N, B = (np.asarray(a, float) for a in (P, T, N, B))
    M = np.tile(np.eye(4), (len(P), 1, 1))
    M[:, :3, 0], M[:, :3, 1], M[:, :3, 2], M[:, :3, 3] = T, N, B, P
    return M


def roll(N, B, T, angle):
    """Frame transformation: rotate the frame about its own tangent by `angle` radians (Module 2, Twist Control).
    A number, an array over stations, or a function of (i, s)."""
    _use('roll')
    N, B, T = np.asarray(N, float), np.asarray(B, float), np.asarray(T, float)
    n = len(N)
    out_n, out_b = np.zeros_like(N), np.zeros_like(B)
    for i in range(n):
        a = _call(angle, i, n)
        c, s = np.cos(a), np.sin(a)
        out_n[i] = c * N[i] + s * B[i]
        out_b[i] = -s * N[i] + c * B[i]
    return out_n, out_b


# ---------------------------------------------------------------- axis and distribution
class Axis:
    """A one-dimensional parameter axis with its measured arc length: the thing a distribution runs along.

    A curve gives one (its arclength axis), a surface gives one per cross-section (its v axis at fixed u). The same
    distribution code then runs on either, which is the point: nothing in `distribute` knows what it is running on.
    """

    def __init__(self, at, n=2048, name='axis'):
        self.name = name
        self.at = at
        self.t = np.linspace(0.0, 1.0, n)
        self.P = np.array([np.asarray(at(t), float) for t in self.t])
        self.s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(self.P, axis=0), axis=1))]

    @property
    def length(self):
        return float(self.s[-1])

    def points(self, ts):
        ts = np.atleast_1d(np.asarray(ts, float))
        return np.stack([np.interp(ts, self.t, self.P[:, k]) for k in range(3)], 1)

    def at_ts(self, ts):
        return self.points(ts)


def distribute(axis, density=None, count=None, spacing=None):
    """Positions along an axis by inverting the integral of (density x arc length).

    density: None (uniform), a number, or a callable taking points (N,3) and returning (N,) - so a spatial field drops
    straight in, and a density of 1/(vane width + gap) spaces elements so their GAPS are constant rather than their
    centres. count and spacing are mutually exclusive; count keeps the endpoints, spacing keeps the ends free.

    Returns dict(ts, P, s, spacing_m, measure_total, uniform_spacing_m). Nothing here is a guess: the spacing reported
    is measured between the placed points, not the spacing that was asked for.
    """
    _use('distribute')
    if (count is None) == (spacing is None):
        raise ValueError('distribute: give exactly one of count or spacing (count=%r spacing=%r)' % (count, spacing))
    n = len(axis.t)
    if density is None:
        rho = np.ones(n)
    elif callable(density):
        rho = np.asarray(density(axis.P), float).reshape(-1)
    elif np.ndim(density) == 0:
        rho = np.full(n, float(density))
    else:
        rho = np.asarray(density, float).reshape(-1)
        if len(rho) != n:
            raise ValueError('distribute: density returned %d values for %d samples' % (len(rho), n))
    if not np.all(np.isfinite(rho)):
        raise ValueError('distribute: the density field is not finite on this axis')
    if np.any(rho < 0):
        raise ValueError('distribute: the density field goes negative (%g) - a negative density has no meaning here'
                         % float(rho.min()))
    w = rho * np.gradient(axis.s)
    Cum = np.r_[0.0, np.cumsum(0.5 * (w[1:] + w[:-1]))]
    total = float(Cum[-1])
    if total <= 0:
        raise ValueError('distribute: the density integrates to zero along this axis; nothing can be placed')
    if count is not None:
        if int(count) < 1:
            raise ValueError('distribute: count must be at least 1')
        targets = np.linspace(0.0, total, int(count))
    else:
        k = max(int(np.floor(total / float(spacing) + 1e-9)) + 1, 1)
        targets = np.arange(k) * float(spacing)
        targets = targets[targets <= total * (1 + 1e-9)]      # a spacing that divides the axis exactly reaches the end
    ts = np.interp(targets, Cum, axis.t)
    P = axis.points(ts)
    s = np.interp(ts, axis.t, axis.s)
    ds = np.diff(s)
    return dict(ts=ts, P=P, s=s, spacing_m=ds, measure_total=total,
                uniform_spacing_m=(float(axis.length / max(len(ts) - 1, 1))))


# ---------------------------------------------------------------- domains
class Domain:
    """A geometry domain: a parameter space, a map from it into space, and local frames on that map.

    Five kinds are in the specification. Four are here and exercised; the hierarchical graph domain is the last item of
    the work order and is NOT stubbed out here, because an empty type is a promise the engine has not made yet.
    """
    kind = 'domain'
    dim = 0
    param = ()

    def __init__(self, name=''):
        self.name = name or self.kind

    def at(self, *u):
        raise NotImplementedError

    def bounds(self):
        raise NotImplementedError

    def rows(self):
        """Parameter table rows for this domain: (name, value, unit, source)."""
        return []


class Points(Domain):
    """A point domain: positions, and a frame at each one. A normal makes it an oriented point set."""
    kind = 'points'
    dim = 0
    param = ('i',)

    def __init__(self, P, normals=None, name='points'):
        super().__init__(name)
        self.P = np.asarray(P, float).reshape(-1, 3)
        self.normals = None if normals is None else _unit(np.asarray(normals, float).reshape(-1, 3))

    def at(self, i):
        return self.P[int(i)]

    def frames(self, up=(0.0, 0.0, 1.0)):
        _use('Points.frames')
        n = len(self.P)
        T = _unit(np.tile(np.asarray(up, float), (n, 1)))
        if self.normals is not None:
            B = self.normals
            T = _unit(T - (T * B).sum(1, keepdims=True) * B)
        else:
            B = _unit(np.tile(np.asarray(up, float), (n, 1)))
            T = np.tile(np.array([1.0, 0.0, 0.0]), (n, 1))
            T = _unit(T - (T * B).sum(1, keepdims=True) * B)
        N = _unit(np.cross(B, T))
        return self.P.copy(), T, N, B

    def bounds(self):
        return self.P.min(0), self.P.max(0)

    def rows(self):
        if len(self.P) > 1:
            d = np.linalg.norm(np.diff(self.P, axis=0), axis=1)
            sp = (float(d.min()), float(d.max()))
        else:
            sp = (0.0, 0.0)
        lo, hi = self.bounds()
        return [(self.name + '.kind', self.kind, '', 'declared'),
                (self.name + '.count', len(self.P), 'points', 'measured'),
                (self.name + '.spacing', sp, 'm', 'measured'),
                (self.name + '.extent', float(np.max(hi - lo)), 'm', 'measured')]


class Curve(Domain):
    """A curve domain, parameterised by ARC-LENGTH FRACTION u in [0,1], so u = 0.5 is halfway along it whatever the
    control points do. Built from control points (Catmull-Rom through them) or from an analytic map u -> (3,)."""
    kind = 'curve'
    dim = 1
    param = ('u',)

    def __init__(self, ctrl, closed=False, dense=600, name='curve'):
        super().__init__(name)
        self.closed = bool(closed)
        self.dense = int(dense)
        if callable(ctrl):
            self.analytic = True
            self.fn = ctrl
            self.ctrl = None
            self._t = np.linspace(0.0, 1.0, self.dense, endpoint=not self.closed)
            self.Pd = np.array([np.asarray(ctrl(t), float) for t in self._t])
        else:
            self.analytic = False
            self.fn = None
            self.ctrl = np.asarray(ctrl, float).reshape(-1, 3)
            self._t = np.linspace(0.0, len(self.ctrl) - 1, self.dense)
            self.Pd = np.array([surf1.catmull(self.ctrl, np.array([t]), self.closed)[0] for t in self._t])
        seg = np.linalg.norm(np.diff(self.Pd, axis=0), axis=1)
        self.s = np.r_[0.0, np.cumsum(seg)]
        # the parameter period of a closed curve: 1 for an analytic map, the span of the control points for Catmull-Rom
        self._period = (1.0 if self.analytic else float(len(self.ctrl) - 1)) if self.closed else None

    @property
    def length(self):
        return float(self.s[-1])

    def at(self, u):
        u = np.atleast_1d(np.asarray(u, float))
        s = u * self.s[-1]
        return np.stack([np.interp(s, self.s, self.Pd[:, k]) for k in range(3)], 1)

    def _eval(self, t):
        """The curve's own map, at its own parameter (not the arclength fraction)."""
        if self.analytic:
            return np.asarray(self.fn(t), float)
        return surf1.catmull(self.ctrl, np.array([t], float), self.closed)[0]

    def param_of(self, u):
        """The curve's own parameter at an arclength fraction u."""
        return np.interp(np.atleast_1d(np.asarray(u, float)) * self.s[-1], self.s, self._t)

    def tangent(self, u, h=None):
        """Unit tangent at arclength fraction u, by a central difference on the curve's OWN parameter. Independent of
        any frame: this is the reference a frame's tangent is measured against."""
        u = np.atleast_1d(np.asarray(u, float))
        t = self.param_of(u)
        h = (self._t[-1] - self._t[0]) / max(self.dense - 1, 1) * 0.25 if h is None else h
        t0, t1 = self._t[0], self._t[-1]
        if self.closed:
            per = self._period
            out = np.array([self._eval((a + h) % per) - self._eval((a - h) % per) for a in t])
        else:
            out = np.array([self._eval(min(a + h, t1)) - self._eval(max(a - h, t0)) for a in t])
        return _unit(out)

    def derivative(self, u, h=None):
        """Unit tangent at arclength fraction u from the curve's OWN map, with a 5-point stencil on its own parameter.

        This is the measurement reference, so it must not share a discretisation with the thing it measures: the frame
        gets its tangents from `tangent` (a 3-point difference one sample apart), and this uses a 5-point stencil with
        h a thousandth of the parameter span, which is accurate to ~1e-12 on every path here. Measured against it, the
        frame's own tangent error is a property of the frame rather than of a shared step.
        """
        u = np.atleast_1d(np.asarray(u, float))
        t = self.param_of(u)
        t0, t1 = float(self._t[0]), float(self._t[-1])
        h = (t1 - t0) * 1e-3 if h is None else float(h)
        out = []
        for a in t:
            if self.closed:
                per = self._period
                out.append((self._eval((a - 2 * h) % per) - 8 * self._eval((a - h) % per)
                            + 8 * self._eval((a + h) % per) - self._eval((a + 2 * h) % per)) / (12 * h))
            elif a - 2 * h < t0:
                g = [self._eval(min(a + k * h, t1)) for k in range(5)]
                out.append((-25 * g[0] + 48 * g[1] - 36 * g[2] + 16 * g[3] - 3 * g[4]) / (12 * h))
            elif a + 2 * h > t1:
                g = [self._eval(max(a - k * h, t0)) for k in range(5)]
                out.append((25 * g[0] - 48 * g[1] + 36 * g[2] - 16 * g[3] + 3 * g[4]) / (12 * h))
            else:
                g = [self._eval(a + k * h) for k in (-2, -1, 1, 2)]
                out.append((g[0] - 8 * g[1] + 8 * g[2] - g[3]) / (12 * h))
        return _unit(np.array(out))

    def stations(self, n, u0=0.0, u1=1.0):
        """n points evenly spaced BY ARCLENGTH between u0 and u1."""
        u = np.linspace(u0, u1, n)
        return u, self.at(u)

    def frames(self, n=240, kind='rmf', up=None, u0=0.0, u1=1.0, diag=None, chord_tangents=False):
        """Frames along the curve: (u, P, T, N, B). kind is 'rmf' (Wang double reflection, the default) or 'frenet'.
        `diag`, when a dict is passed, receives the fallbacks that fired."""
        _use('Curve.frames')
        u, P = self.stations(n, u0, u1)
        if kind == 'rmf':
            # the curve knows its own tangent; the frame must not difference its samples to guess one. A one-sided
            # chord at the first and last sample is off by 20.1 deg where curvature is concentrated at an end (measured
            # on the near-reversal path), and a frame that is wrong at its own ends cannot orient anything there.
            T, N, B = rmf(P, up, diag=diag,
                          tangents=None if chord_tangents else self.tangent(u))
        elif kind == 'frenet':
            T, N, B = frenet(P, diag=diag)
        else:
            raise ValueError('Curve.frames: kind must be rmf or frenet, not %r' % (kind,))
        return dict(u=u, P=P, T=T, N=N, B=B)

    def axis(self, n=2048):
        return Axis(lambda t: self.at(t)[0], n=n, name=self.name + '.axis')

    def bounds(self):
        return self.Pd.min(0), self.Pd.max(0)

    def rows(self):
        lo, hi = self.bounds()
        return [(self.name + '.kind', self.kind, '', 'declared'),
                (self.name + '.length', self.length, 'm', 'measured'),
                (self.name + '.controls', 0 if self.analytic else len(self.ctrl), 'points', 'declared'),
                (self.name + '.extent', float(np.max(hi - lo)), 'm', 'measured')]


class Surface(Domain):
    """A surface domain: a map (u,v) -> (3,). The local frame at (u,v) is T = along u, N = along v, B = the normal,
    which is the frame a ribbon lying IN the surface needs: it runs along u, its width is across v, its thickness is
    along the normal."""
    kind = 'surface'
    dim = 2
    param = ('u', 'v')

    def __init__(self, fn, nu=48, nv=48, name='surface', h=1e-4):
        super().__init__(name)
        self.fn = fn
        self.nu, self.nv, self.h = int(nu), int(nv), float(h)

    def at(self, u, v):
        u = np.atleast_1d(np.asarray(u, float)); v = np.atleast_1d(np.asarray(v, float))
        u, v = np.broadcast_arrays(u, v)
        return np.stack([np.asarray(self.fn(a, b), float) for a, b in zip(u.ravel(), v.ravel())], 0)

    def partials(self, u, v):
        h = self.h
        Pu = (np.asarray(self.fn(u + h, v), float) - np.asarray(self.fn(u - h, v), float)) / (2 * h)
        Pv = (np.asarray(self.fn(u, v + h), float) - np.asarray(self.fn(u, v - h), float)) / (2 * h)
        return Pu, Pv

    def param_bounds(self):
        """The parameter box a seam point has to fall inside. The unit square by default; a patch with another parameter
        range overrides it, and continuity() refuses a seam point outside whatever this returns."""
        return ((0.0, 1.0), (0.0, 1.0))

    def second_partials(self, u, v):
        """(Puu, Puv, Pvv) by central differences OF THE FIRST PARTIALS, so there is one differentiation rule in this
        file and not two. A patch that cannot supply these refuses a G2 question instead of answering a G1 one."""
        h = self.h
        Pu_p, Pv_p = self.partials(u + h, v)
        Pu_m, Pv_m = self.partials(u - h, v)
        _, Pv_u = self.partials(u, v + h)
        _, Pv_d = self.partials(u, v - h)
        return (Pu_p - Pu_m) / (2.0 * h), (Pv_p - Pv_m) / (2.0 * h), (Pv_u - Pv_d) / (2.0 * h)

    def frame_at(self, u, v):
        _use('Surface.frame_at')
        O = np.asarray(self.fn(u, v), float)
        Pu, Pv = self.partials(u, v)
        T = _unit(Pu)
        N = _unit(Pv - (Pv @ T) * T)
        B = _unit(np.cross(T, N))
        return O, T, N, B

    def frames(self, us, vs):
        us = np.atleast_1d(np.asarray(us, float)); vs = np.atleast_1d(np.asarray(vs, float))
        us, vs = np.broadcast_arrays(us, vs)
        O, T, N, B = [], [], [], []
        for a, b in zip(us.ravel(), vs.ravel()):
            o, t, n, bb = self.frame_at(float(a), float(b))
            O.append(o); T.append(t); N.append(n); B.append(bb)
        return np.array(O), np.array(T), np.array(N), np.array(B)

    def grid(self, nu=None, nv=None):
        nu = self.nu if nu is None else int(nu); nv = self.nv if nv is None else int(nv)
        u = np.linspace(0.0, 1.0, nu); v = np.linspace(0.0, 1.0, nv)
        U, V = np.meshgrid(u, v, indexing='ij')
        return self.at(U.ravel(), V.ravel()).reshape(nu, nv, 3)

    def area(self, nu=None, nv=None):
        G = self.grid(nu, nv)
        a = G[:-1, :-1]; b = G[1:, :-1]; c = G[1:, 1:]; d = G[:-1, 1:]
        return float((np.linalg.norm(np.cross(b - a, c - a), axis=2) +
                      np.linalg.norm(np.cross(c - a, d - a), axis=2)).sum() / 2)

    def v_axis(self, u=1.0, n=2048):
        return Axis(lambda t: np.asarray(self.fn(u, t), float), n=n, name=self.name + '.v_axis')

    def u_axis(self, v=0.5, n=2048):
        return Axis(lambda t: np.asarray(self.fn(t, v), float), n=n, name=self.name + '.u_axis')

    def bounds(self):
        G = self.grid().reshape(-1, 3)
        return G.min(0), G.max(0)

    def rows(self):
        lo, hi = self.bounds()
        return [(self.name + '.kind', self.kind, '', 'declared'),
                (self.name + '.area', self.area(), 'm2', 'measured'),
                (self.name + '.extent', float(np.max(hi - lo)), 'm', 'measured')]


class Volume(Domain):
    """A volume domain: a signed-distance map plus a box. A frame at a point is the level-set normal for B, with the
    caller's up projected for T, so an element can be placed ON a volume's boundary or inside it."""
    kind = 'volume'
    dim = 3
    param = ('x', 'y', 'z')

    def __init__(self, sdf, lo, hi, name='volume', h=1e-4):
        super().__init__(name)
        self.sdf = sdf
        self.lo = np.asarray(lo, float); self.hi = np.asarray(hi, float)
        self.h = float(h)

    def at(self, x, y, z):
        return np.array([x, y, z], float)

    def contains(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        return np.array([float(self.sdf(p)) for p in P]) <= 0.0

    def grad(self, p):
        h = self.h
        g = np.zeros(3)
        for k in range(3):
            e = np.zeros(3); e[k] = h
            g[k] = (float(self.sdf(p + e)) - float(self.sdf(p - e))) / (2 * h)
        return g

    def frame_at(self, p, up=(0.0, 0.0, 1.0)):
        _use('Volume.frame_at')
        B = _unit(self.grad(np.asarray(p, float)))
        a = np.asarray(up, float)
        T = _unit(a - (a @ B) * B)
        if np.linalg.norm(T) < 1e-9:
            T = _perp(B)
        N = _unit(np.cross(B, T))
        return np.asarray(p, float), T, N, B

    def sample(self, n, seed=0):
        """Rejection sampling inside the volume. Deterministic for a seed, and it says so by returning its own
        acceptance rate rather than pretending every draw was inside."""
        rng = np.random.default_rng(seed)
        out = []
        tries = 0
        while len(out) < n and tries < 200 * n:
            p = self.lo + rng.random(3) * (self.hi - self.lo)
            tries += 1
            if float(self.sdf(p)) <= 0:
                out.append(p)
        return np.array(out), (len(out) / max(tries, 1))

    def bounds(self):
        return self.lo, self.hi

    def rows(self):
        return [(self.name + '.kind', self.kind, '', 'declared'),
                (self.name + '.box', tuple(np.round(self.hi - self.lo, 6)), 'm', 'declared')]


# ---------------------------------------------------------------- fields
class FieldSet:
    """The seven field roles, each a field over space. The algebra is engine/fields.py's; this only names the roles,
    checks them, and measures each one's range on the body it was used on so the parameter table can print it."""

    ROLES = ROLES

    def __init__(self, specs=None, points=None):
        if _EngineFields is None:
            raise RuntimeError('kernel1.FieldSet: engine/fields.py is not importable (%r). The field algebra lives there; '
                               'kernel1 does not keep a second copy of it.' % (_FIELD_IMPORT_ERROR,))
        self._f = _EngineFields(dict(specs or {}), points)

    def define(self, role, spec):
        if role not in ROLES:
            raise ValueError('kernel1.FieldSet: %r is not one of the seven roles %s' % (role, ROLES))
        self._f.define(role, spec)
        return self

    def __call__(self, role, P):
        if role not in ROLES:
            raise ValueError('kernel1.FieldSet: %r is not one of the seven roles %s' % (role, ROLES))
        _use('FieldSet.' + role)
        return self._f(role, np.atleast_2d(np.asarray(P, float)))

    def spec(self, role):
        return self._f.specs[role]

    def resolved(self, role, P):
        """Parameter table rows for one role: its type, and its measured range over the points it was evaluated on."""
        v = np.asarray(self(role, P), float)
        sp = self.spec(role)
        if v.ndim == 2:
            mag = np.linalg.norm(v, axis=1)
            rng = '|v| %.4g..%.4g' % (float(mag.min()), float(mag.max()))
        else:
            rng = '%.4g..%.4g' % (float(v.min()), float(v.max()))
        return [(self.role_name(role) + '.type', sp.get('type', '?'), '', 'declared'),
                (self.role_name(role) + '.range', rng, '', 'measured')]

    @staticmethod
    def role_name(role):
        return 'field.' + role


# ---------------------------------------------------------------- generators
# ---------------------------------------------------------------- module 3, the adapter
def tube(curve, radius, ry=None, n=24, e=2.0, stations=240, closed=False):
    """A closed solid swept along a Curve, BY core/sweep1.sweep_tube. This is the module 3 adapter and it is deliberately
    thin: the kernel supplies the STATIONS (from the curve domain, arclength-parameterised) and the RADIUS FIELD, and
    sweep1 supplies the frames, the section, the caps and the endpoint.

    WHY SWEEP1 OWNS THE ENDPOINT, measured 2026-12-05: tapering this kernel's own section by scale to zero leaves 24
    coincident-but-distinct vertices at the tip and 48 faces of exactly zero area, while sweep1 turns a zero-radius
    station into ONE vertex met by a fan, with four pinned cases closed at chi +2 and volumes within 1.14 per cent of
    analytic. Two implementations of one endpoint is the fault this kernel exists to prevent, so there is exactly one,
    and it is not this one.

    radius  a number, an array over stations, or a FieldSet with the 'radius' role. A terminal radius of 0 is legal here
            and is a real point, because sweep1 makes it one.
    e       the section's superellipse exponent, passed straight through (2.0 is an ellipse).
    """
    _use('adapter.tube')
    if curve.closed and not closed:
        raise ValueError('kernel1.tube: the curve is closed; pass closed=True so the caller has said which end joins')
    m = int(stations)
    u, P = curve.stations(m)
    if isinstance(radius, FieldSet):
        R = np.asarray(radius('radius', P), float).ravel()
    elif callable(radius):
        R = np.array([float(radius(i, u[i])) for i in range(m)], float)
    else:
        R = np.broadcast_to(np.asarray(radius, float), (m,)).astype(float)
    if R.shape != (m,):
        raise ValueError('kernel1.tube: radius gave %r values for %d stations' % (R.shape, m))
    if ry is None:
        RY = R.copy()
    elif isinstance(ry, FieldSet):
        RY = np.asarray(ry('radius', P), float).ravel()
    elif callable(ry):
        RY = np.array([float(ry(i, u[i])) for i in range(m)], float)
    else:
        RY = np.broadcast_to(np.asarray(ry, float), (m,)).astype(float)
    if not np.isfinite(R).all() or not np.isfinite(RY).all():
        raise ValueError('kernel1.tube: a non-finite radius at some station; refusing rather than building a nan body')
    if (R < 0).any() or (RY < 0).any():
        raise ValueError('kernel1.tube: a negative radius; sweep1 takes a magnitude, so a sign here is a caller error')
    _use('sweep1.sweep_tube')
    return sweep1.sweep_tube(P, R, ry=RY, n=int(n), e=float(e))


def sweep_profile(P, N, B, section, scale=None, twist=None, samples=1, caps='both'):
    """Carry a 2-D section along a path IN THE FRAMES THE CALLER SUPPLIES, and skin it.

    section: (m,2) loop in the (N,B) plane; scale: number, array over stations, or (n,2) per axis; twist: radians.
    surf1.sweep cannot do this - it invents its frames from an up vector - so the rings are built here and the skinning
    is still surf1.loft's. That is the whole of "adapt, do not duplicate".

    IT REFUSES A TERMINAL ZERO SCALE. Scaling a loop to zero collapses it to m coincident vertices and gives the skin
    between that ring and the previous one faces of exactly zero area (measured: 48 of them on a 24-point section). A
    body that ends in a POINT is `tube()`, which is sweep1's fan; this function is for a section carried along a path
    that keeps a section at both ends.
    """
    _use('sweep_profile')
    P, N, B = (np.asarray(a, float) for a in (P, N, B))
    S = np.asarray(section, float)
    n = len(P)
    for i in (0, n - 1):
        sc = _call(scale, i, n, 1.0)
        if np.ndim(sc) == 0 and float(sc) == 0.0:
            raise ValueError('kernel1.sweep_profile: the scale is 0 at station %d. Measured, not a style rule: that '
                             'collapses a 24-point section into 24 coincident-but-distinct vertices and the skin to the '
                             'previous ring into 48 faces of exactly zero area. A body that ends in a POINT is '
                             'kernel1.tube() (core/sweep1.sweep_tube), which makes the tip ONE vertex met by a fan.' % i)
    rings = []
    for i in range(n):
        sc = _call(scale, i, n, 1.0)
        sc = np.array([sc, sc]) if np.ndim(sc) == 0 else np.asarray(sc, float)
        a = _call(twist, i, n, 0.0)
        c, s = np.cos(a), np.sin(a)
        x = S[:, 0] * c - S[:, 1] * s
        y = S[:, 0] * s + S[:, 1] * c
        rings.append(P[i] + (x * sc[0])[:, None] * N[i] + (y * sc[1])[:, None] * B[i])
    return surf1.loft(rings, samples=samples, caps=caps)


def ribbon(P, N, B, width, thick, caps='both', samples=1):
    """A band along a path: width across N, thickness along B. A ribbon whose N is the surface's cross direction and
    whose B is the surface normal lies IN the surface, which is what a feather vane and an arch's soffit band both are."""
    _use('ribbon')
    sec = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]])
    n = len(np.asarray(P))
    scale = np.stack([np.array([_call(width, i, n), _call(thick, i, n)]) for i in range(n)], 0)
    return sweep_profile(P, N, B, sec, scale=scale, samples=samples, caps=caps)


# ---------------------------------------------------------------- parameter table
def _fmt(v):
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, float):
        if v != v:
            return 'nan'
        a = abs(v)
        return ('%.6g' % v) if (a == 0 or 1e-3 <= a < 1e6) else ('%.4e' % v)
    if isinstance(v, tuple):
        return '%.6g..%.6g' % v if len(v) == 2 else str(v)
    return str(v)


def param_table(rows, title=''):
    """Print the resolved parameter table. Every row is (name, value, unit, source); `source` is 'declared' for a number
    the scene chose, 'measured' for one something computed, 'derived' for one computed from the others. A build prints
    this, so the numbers a picture rests on are on the page with it."""
    w0 = max([len(r[0]) for r in rows] + [4])
    w1 = max([len(_fmt(r[1])) for r in rows] + [5])
    w2 = max([len(str(r[2])) for r in rows] + [4])
    out = []
    if title:
        out.append(title)
    out.append('  %-*s  %-*s  %-*s  %s' % (w0, 'PARAMETER', w1, 'VALUE', w2, 'UNIT', 'SOURCE'))
    out.append('  ' + '-' * (w0 + w1 + w2 + 12))
    for name, val, unit, src in rows:
        out.append('  %-*s  %-*s  %-*s  %s' % (w0, name, w1, _fmt(val), w2, unit, src))
    txt = '\n'.join(out)
    print(txt)
    return txt


# ---------------------------------------------------------------- operation 7: curve to surface
class SweptSurface(Surface):
    """OPERATION 7, CURVE TO SURFACE: a curve plus a section is a SURFACE you can use as a domain.

    This is the operation the operations audit found missing - nothing in the repo took a curve and returned a surface
    through it that could then be distributed on, projected onto, trimmed or offset. The frames come from the curve, the
    section is expressed in them, and the result is a SurfaceDomain like any other, so everything downstream that works
    on a surface works on it.

    The frame at (u,v) is the curve's frame at u: a sweep is ruled in the section plane, so v changes the point inside
    the section and not the frame. Between stations the frame is interpolated and re-orthonormalised; the interpolation
    error is measured and printed by `frame_error`.
    """

    def __init__(self, curve, section, n=240, kind='rmf', up=None, name=None, closed_section=True, diag=None):
        self.curve = curve
        self.section = section
        self.n = int(n)
        self.kind = kind
        self.up = up                       # KEPT: the reference in frame_error must start from the same normal, or the
        self.closed_section = bool(closed_section)   # "error" it measures is the difference between two up vectors
        self.frame_diag = {}
        f = curve.frames(self.n, kind=kind, up=up, diag=self.frame_diag if diag is None else diag)
        self._u, self._O, self._T, self._N, self._B = f['u'], f['P'], f['T'], f['N'], f['B']
        super().__init__(self._fn, nu=self.n, nv=48, name=name or (curve.name + '.surface'))
        self._use('curve_to_surface')

    def _use(self, name):
        _use(name)

    def frame_at_u(self, u):
        """The frame at arclength fraction u, interpolated between stations and re-orthonormalised."""
        _use('SweptSurface.frame_at_u')
        u = float(np.clip(u, 0.0, 1.0))
        x = u * (self.n - 1)
        i = min(int(np.floor(x)), self.n - 2)
        t = x - i
        O = (1 - t) * self._O[i] + t * self._O[i + 1]
        N = _unit((1 - t) * self._N[i] + t * self._N[i + 1])
        B = _unit((1 - t) * self._B[i] + t * self._B[i + 1])
        T = _unit(np.cross(N, B))
        N = _unit(np.cross(B, T))
        return O, T, N, B

    def frame_at(self, u, v):
        O, T, N, B = self.frame_at_u(u)
        x, y = self.section(float(u), float(v))
        return O + x * N + y * B, T, N, B

    def _fn(self, u, v):
        O, T, N, B = self.frame_at_u(u)
        x, y = self.section(float(u), float(v))
        return O + x * N + y * B

    def frame_error(self, factor=4):
        """The real interpolation error: the frame this surface uses at u, against the frame the same curve gives at the
        same u with `factor` times the stations. Measured, not bounded - a ruled surface built on an interpolated frame
        is wrong by exactly this much, so the number belongs on the sheet."""
        fine = SweptSurface(self.curve, self.section, n=self.n * int(factor), kind=self.kind, up=self.up,
                            name=self.name + '.ref', closed_section=self.closed_section)
        worst = 0.0
        for u in (np.arange(self.n - 1) + 0.5) / (self.n - 1):
            O, T, N, B = self.frame_at_u(u)
            O2, T2, N2, B2 = fine.frame_at_u(u)
            worst = max(worst, float(np.degrees(np.arccos(np.clip(N @ N2, -1.0, 1.0)))),
                        float(np.degrees(np.arccos(np.clip(T @ T2, -1.0, 1.0)))))
        return worst

    def rings(self, u0=0.0, u1=1.0, nu=None, nv=48):
        nu = self.n if nu is None else int(nu)
        us = np.linspace(u0, u1, nu)
        vs = np.linspace(0.0, 1.0, nv, endpoint=not self.closed_section)
        R = np.array([[self._fn(u, v) for v in vs] for u in us])
        # A COLLAPSED SECTION IS REFUSED HERE TOO. curve_to_surface is the other path that carries a section along a
        # curve, so a section that closes to a point must fail the same way sweep_profile does rather than quietly
        # producing a row of coincident vertices and zero-area faces. A body that ends in a point is tube().
        spread = np.linalg.norm(R - R.mean(axis=1, keepdims=True), axis=2).max(axis=1)
        big = float(spread.max()) if len(spread) else 0.0
        if big > 0.0 and float(spread.min()) <= 1e-12 * big:
            i = int(np.argmin(spread))
            raise ValueError('SweptSurface.rings: the section collapses to a point at u=%.6g (extent %.3e against %.3e '
                             'elsewhere). A body that ends in a POINT is kernel1.tube() (core/sweep1.sweep_tube), whose '
                             'zero-radius station is ONE vertex met by a fan.' % (us[i], float(spread.min()), big))
        return R

    def mesh(self, u0=0.0, u1=1.0, nu=None, nv=48, caps='auto'):
        """Skin a u-range of the surface. A closed section with caps at both ends is a solid; an open section is a sheet
        and refuses caps, because a cap on a sheet is a lid on nothing."""
        _use('SweptSurface.mesh')
        if caps == 'auto':
            caps = 'both' if self.closed_section else None
        if not self.closed_section and caps not in (None, 'none'):
            raise ValueError('SweptSurface.mesh: the section is open, so there is no volume to cap (caps=%r)' % (caps,))
        R = self.rings(u0, u1, nu, nv)
        return surf1.loft(R, samples=1, caps=None if not self.closed_section else caps)


def section_band(width):
    """An OPEN section: a flat sheet of the given width along the frame's N, no thickness. `width` may be a number or a
    function of u, which is how a fan widens from its root to its tip."""
    def sec(u, v):
        w = float(width(u)) if callable(width) else float(width)
        return (v - 0.5) * w, 0.0
    return sec


def section_polygon(pts):
    """A CLOSED section given as a polygon in the frame plane: pts is (m,2), or a function of u returning (m,2) so the
    section can change along the path. v walks the perimeter, so v = 0 and v = 1 are the same point."""
    def poly(u):
        P = pts(u) if callable(pts) else pts
        return np.asarray(P, float)

    def sec(u, v):
        P = poly(u)
        m = len(P)
        x = np.clip(float(v), 0.0, 1.0) * m
        i = min(int(np.floor(x)), m - 1)
        t = x - i
        a = P[i % m]
        b = P[(i + 1) % m]
        return float((1 - t) * a[0] + t * b[0]), float((1 - t) * a[1] + t * b[1])
    return sec


def section_rect(width, thick):
    """A rectangle in the frame plane: width along N, thickness along B, starting at B = 0 and growing to +thick."""
    def pts(u):
        w = float(width(u)) if callable(width) else float(width)
        t = float(thick(u)) if callable(thick) else float(thick)
        return [(-w / 2, 0.0), (w / 2, 0.0), (w / 2, t), (-w / 2, t)]
    return section_polygon(pts)


def curve_to_surface(curve, section, n=240, kind='rmf', up=None, name=None, closed_section=True):
    """Operation 7 in one call."""
    return SweptSurface(curve, section, n=n, kind=kind, up=up, name=name, closed_section=closed_section)


# ---------------------------------------------------------------- module 5: continuity across a seam
# WHAT THIS MEASURES, AND WHAT IT REFUSES TO ANSWER. Two patches meeting along a seam at a DECLARED order, with the
# correspondence the CALLER supplies in each patch's own parameter space. It measures and it does not move anything: the
# solver half of module 5 is a separate design, because solving against an instrument nobody has broken deliberately is
# the expensive version of the mistakes this kernel has already made. Three numbers, each defined once:
#   gap        max |P_A - P_B| over the seam, in model units and in mm. The mm reading ASSUMES the model unit is the
#              metre and prints that assumption; it is not silently made.
#   tangent    the angle between the two unit normals at the same sample, arccos(nA . nB) in [0, 180] deg, ORIENTED.
#              Never |nA . nB|: a fold is positionally perfect and reads 180 deg, and the sign-blind form reads 0.0 deg on
#              the same geometry. That is the whole reason the zero-gap control exists.
#   curvature  normal curvature ACROSS the seam in each patch (k = II/I for the in-patch direction perpendicular to the
#              seam), then |kA - kB| / max(|kA|, |kB|) as a percentage. None WITH A REASON when the seam is not G1
#              (curvature across a crease is undefined, not small) or when both curvatures are under the floor, which is
#              0/0 on the most common G2 seam there is: a flat panel joined to a flat panel. Below the floor the ABSOLUTE
#              difference is reported instead - not a clamped 0.0, which would read like a measurement and not be one.
CONTINUITY_FLOOR = 0.01          # normal curvature, per model unit: radius 100 model units, which is flat at studio scale
CONTINUITY_TOL = {'gap_mm': 0.01, 'tangent_deg': 0.5, 'curvature_pct': 2.0, 'curvature_abs': 1e-3}
_REASON_FLOOR = 'below floor'
_REASON_MEASURE = 'not measurable'


class ContinuityError(ValueError):
    """A continuity question that cannot be answered at the order asked. Raised rather than answered weakly: an order
    this function cannot evaluate must never come back as a pass at a lower one."""


def _seam_dirs(P):
    """The seam's own direction at each sample, in that patch's parameter space (central difference, one-sided at the
    ends). Normalised; a repeated seam sample is refused rather than divided by."""
    d = np.zeros_like(P)
    d[1:-1] = P[2:] - P[:-2]
    d[0] = P[1] - P[0]
    d[-1] = P[-1] - P[-2]
    ln = np.linalg.norm(d, axis=1)
    if not np.all(ln > 1e-14):
        raise ContinuityError('continuity: seam samples %s are coincident in the parameter space, so the seam has no '
                              'direction there' % (np.where(~(ln > 1e-14))[0].tolist(),))
    return d / ln[:, None]


def _surface_normal(S, u, v):
    Pu, Pv = S.partials(u, v)
    n = np.cross(Pu, Pv)
    ln = float(np.linalg.norm(n))
    if not np.isfinite(ln) or ln < 1e-14:
        raise ContinuityError('continuity: the normal at (%r, %r) is undefined (|Pu x Pv| = %.3e); a seam point on a '
                              'degenerate parameter line cannot be measured' % (u, v, ln))
    return n / ln


def _normal_curvature(S, u, v, w):
    """Normal curvature of S at (u, v) in the tangent direction w: II(w, w) / I(w, w). w is carried into the (Pu, Pv)
    basis exactly, not projected onto one axis, so a seam that runs diagonally in parameter space is measured in the
    direction the caller's seam actually goes."""
    Pu, Pv = S.partials(u, v)
    Puu, Puv, Pvv = S.second_partials(u, v)
    n = _surface_normal(S, u, v)
    E, F, G = float(Pu @ Pu), float(Pu @ Pv), float(Pv @ Pv)
    try:
        a, b = np.linalg.solve(np.array([[E, F], [F, G]]), np.array([float(w @ Pu), float(w @ Pv)]))
    except np.linalg.LinAlgError:
        raise ContinuityError('continuity: the parameter basis at (%r, %r) is singular, so the in-patch direction of the '
                              'seam has no coordinates there' % (u, v))
    L, M, N = float(Puu @ n), float(Puv @ n), float(Pvv @ n)
    den = E * a * a + 2 * F * a * b + G * b * b
    if abs(den) < 1e-18:
        raise ContinuityError('continuity: the first fundamental form vanishes at (%r, %r)' % (u, v))
    return (L * a * a + 2 * M * a * b + N * b * b) / den


def _inside(S, u, v):
    (u0, u1), (v0, v1) = S.param_bounds()
    return (u0 - 1e-12) <= u <= (u1 + 1e-12) and (v0 - 1e-12) <= v <= (v1 + 1e-12)


def continuity(A, B, seam, order='G2', tol=None, sign_aware=True):
    """Measure continuity between two Surface patches along a caller-supplied seam, at a declared order.

    seam = {'A': (n, 2) of (u, v) in A, 'B': (n, 2) of (u, v) in B}, corresponding points at the same index. n >= 3.
    order = 'G0' | 'G1' | 'G2'. THE DECLARED ORDER IS NEVER LOWERED: an order this function cannot evaluate raises.

    Returns order, measured, ok (each number against its OWN tolerance), meets (cumulative: G1 requires G0, G2 requires
    G1), worst, tol, units, reason, and the per-sample rows. ok and meets are both returned on purpose and case 1 is why:
    a 0.5 mm translation leaves the tangents IDENTICAL, so ok['G1'] is True while meets['G1'] is False. One flag would
    either blame the tangents for a translation or let a translated body pass.

    sign_aware=False exists ONLY to demonstrate the fold failure in the pin. Nothing should call it: it turns the one
    measurement that catches a folded body into the one that cannot.
    """
    _use('continuity')
    if order not in ('G0', 'G1', 'G2'):
        raise ContinuityError('continuity: order=%r is not one of G0, G1, G2. The declared order is an argument and is '
                              'never lowered, so there is no answer here at a weaker one.' % (order,))
    if not isinstance(seam, dict) or 'A' not in seam or 'B' not in seam:
        raise ContinuityError("continuity: seam must be {'A': (n,2), 'B': (n,2)}; got %r" % (type(seam).__name__,))
    SA = np.asarray(seam['A'], float)
    SB = np.asarray(seam['B'], float)
    for nm, S in (('A', SA), ('B', SB)):
        if S.ndim != 2 or S.shape[1] != 2:
            raise ContinuityError('continuity: seam[%r] must be (n, 2); got shape %r' % (nm, S.shape))
        if not np.all(np.isfinite(S)):
            raise ContinuityError('continuity: seam[%r] carries a non-finite sample' % (nm,))
    n = len(SA)
    if len(SB) != n:
        raise ContinuityError('continuity: seam A has %d samples and seam B has %d; a correspondence needs one per sample'
                              % (n, len(SB)))
    if n < 3:
        raise ContinuityError('continuity: %d seam samples is not a seam (n >= 3); two points give a chord, and the '
                              'seam direction at either end would be the chord itself' % n)
    for nm, S, patch in (('A', SA, A), ('B', SB, B)):
        for i, (u, v) in enumerate(S):
            if not _inside(patch, float(u), float(v)):
                raise ContinuityError('continuity: seam[%r][%d] = (%r, %r) is outside that patch\'s parameter box %r'
                                      % (nm, i, float(u), float(v), patch.param_bounds()))
    if order == 'G2':
        for nm, patch in (('A', A), ('B', B)):
            if not hasattr(patch, 'second_partials'):
                raise ContinuityError('continuity: patch %r cannot supply second derivatives, so G2 cannot be answered '
                                      'there. G1 is a different question; ask it as G1.' % (nm,))
    t = dict(CONTINUITY_TOL)
    if tol:
        for k, v in dict(tol).items():
            if k not in t:
                raise ContinuityError('continuity: tol key %r is not one of %r' % (k, tuple(sorted(t))))
            t[k] = float(v)

    dA = _seam_dirs(SA)
    dB = _seam_dirs(SB)
    rows = []
    worst = {'gap_mm': (-1.0, None, None), 'tangent_deg': (-1.0, None, None), 'curvature': (-1.0, None, None)}
    curv_can = (order == 'G2')
    reason = {}
    for i in range(n):
        uA, vA = float(SA[i, 0]), float(SA[i, 1])
        uB, vB = float(SB[i, 0]), float(SB[i, 1])
        PA = np.asarray(A.fn(uA, vA), float)
        PB = np.asarray(B.fn(uB, vB), float)
        if not (np.all(np.isfinite(PA)) and np.all(np.isfinite(PB))):
            raise ContinuityError('continuity: sample %d is non-finite (A %r, B %r)' % (i, PA, PB))
        gap_mm = float(np.linalg.norm(PA - PB)) * 1000.0
        nA = _surface_normal(A, uA, vA)
        nB = _surface_normal(B, uB, vB)
        dot = float(np.clip(nA @ nB, -1.0, 1.0))
        tang = float(np.degrees(np.arccos(abs(dot) if not sign_aware else dot)))
        row = {'i': i, 'param_A': (uA, vA), 'param_B': (uB, vB), 'gap_mm': gap_mm, 'tangent_deg': tang,
               'curvature_pct': None, 'curvature_abs': None}
        if curv_can and tang <= t['tangent_deg']:
            PuA, PvA = A.partials(uA, vA)
            PuB, PvB = B.partials(uB, vB)
            d3A = PuA * dA[i, 0] + PvA * dA[i, 1]
            d3B = PuB * dB[i, 0] + PvB * dB[i, 1]
            wA = np.cross(nA, d3A)
            wB = np.cross(nB, d3B)
            for nm, w in (('A', wA), ('B', wB)):
                if float(np.linalg.norm(w)) < 1e-14:
                    raise ContinuityError('continuity: the seam direction at sample %d is degenerate in patch %s, so '
                                          'there is no in-patch direction across it' % (i, nm))
            kA = _normal_curvature(A, uA, vA, wA / np.linalg.norm(wA))
            kB = _normal_curvature(B, uB, vB, wB / np.linalg.norm(wB))
            cabs = abs(kA - kB)
            row['curvature_abs'] = cabs
            big = max(abs(kA), abs(kB))
            if big >= CONTINUITY_FLOOR:
                row['curvature_pct'] = 100.0 * cabs / big
            else:
                reason.setdefault('G2', _REASON_FLOOR)
        elif curv_can:
            reason.setdefault('G2', _REASON_MEASURE)
        else:
            reason.setdefault('G2', 'not measured at order %s' % order)
        for key, val in (('gap_mm', gap_mm), ('tangent_deg', tang), ('curvature', row['curvature_pct'] if
                                                                      row['curvature_pct'] is not None else
                                                                      (row['curvature_abs'] or 0.0))):
            if val > worst[key][0]:
                worst[key] = (val, row['param_A'], row['param_B'])
        rows.append(row)

    gap_mm = max(r['gap_mm'] for r in rows)
    tang = max(r['tangent_deg'] for r in rows)
    pcts = [r['curvature_pct'] for r in rows if r['curvature_pct'] is not None]
    abss = [r['curvature_abs'] for r in rows if r['curvature_abs'] is not None]
    if pcts:
        pct, cabs = max(pcts), max(abss) if abss else None
        worst['curvature'] = (pct, worst['curvature'][1], worst['curvature'][2])
    elif abss:
        pct, cabs = None, max(abss)
    else:
        pct, cabs = None, None
    if pct is None and cabs is None:
        worst.pop('curvature')

    ok = {'G0': bool(gap_mm <= t['gap_mm']), 'G1': bool(tang <= t['tangent_deg']), 'G2': None}
    if pct is not None:
        ok['G2'] = bool(pct <= t['curvature_pct'])
    elif cabs is not None:
        ok['G2'] = bool(cabs <= t['curvature_abs'])
    meets = {'G0': ok['G0'], 'G1': bool(ok['G0'] and ok['G1'])}
    meets['G2'] = (None if meets['G1'] else False) if ok['G2'] is None else bool(meets['G1'] and ok['G2'])

    return {'order': order,
            'measured': {'gap_mm': gap_mm, 'tangent_deg': tang, 'curvature_pct': pct, 'curvature_abs': cabs},
            'ok': ok, 'meets': meets, 'worst': worst, 'tol': t,
            'curvature_floor': CONTINUITY_FLOOR,
            'units': {'gap': 'model unit / mm (mm assumes the model unit is the metre)',
                      'tangent': 'deg', 'curvature_pct': 'per cent', 'curvature_abs': '1/model unit'},
            'reason': reason, 'sign_aware': bool(sign_aware),
            'seam': {'n': n, 'correspondence': 'index i in A corresponds to index i in B'},
            'samples': rows}


def continuity_table(rep):
    """The report as a printed table. A row per seam sample plus the verdict: a number that is only in a dict is a
    number nobody reads, and the gap at EVERY sample is what makes a reversed correspondence look like a caller error
    instead of a subtle tangent problem."""
    lines = ['continuity at declared order %s, %d seam samples, sign_aware=%s'
             % (rep['order'], rep['seam']['n'], rep['sign_aware'])]
    lines.append('  %3s  %-22s %-22s %10s %10s %10s %10s'
                 % ('i', 'param A', 'param B', 'gap mm', 'tangent', 'k pct', 'k abs'))
    for r in rep['samples']:
        lines.append('  %3d  %-22s %-22s %10.6f %10.6f %10s %10.3e'
                     % (r['i'], '(%.6f, %.6f)' % r['param_A'], '(%.6f, %.6f)' % r['param_B'], r['gap_mm'],
                        r['tangent_deg'], '-' if r['curvature_pct'] is None else '%.4f' % r['curvature_pct'],
                        r['curvature_abs'] if r['curvature_abs'] is not None else 0.0))
    m = rep['measured']
    lines.append('  measured  gap %.6f mm   tangent %.6f deg   curvature %s   abs %s'
                 % (m['gap_mm'], m['tangent_deg'],
                    '-' if m['curvature_pct'] is None else '%.4f per cent' % m['curvature_pct'],
                    '-' if m['curvature_abs'] is None else '%.3e per unit' % m['curvature_abs']))
    lines.append('  ok        %s' % rep['ok'])
    lines.append('  meets     %s' % rep['meets'])
    if rep['reason']:
        lines.append('  reason    %s' % rep['reason'])
    return '\n'.join(lines)
