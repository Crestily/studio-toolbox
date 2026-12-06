"""skin1: implicit skinning over a skeletal curve network. Numbers only, no object names.

A body is a skeleton: nodes joined by bones. A bone is a path plus a per-u section (w, h, n, dx, dy) - exactly what
sweep_field carries - so a limb is not a tube: it can flare, square, swell and shift along its length, and a joint
is a place on that path, not a new part.

The surface is ONE field, assembled from the bones:

  bone fields    each bone is a swept solid with round caps (core41.sweep_field): variable cross sections, any path.
  fillet union   two bones that share a joint are joined by a rounded union of radius r, solved in the CENTRE form:
                 the operator solves for the ball's centre C with a(C) = b(C) = r (K Newton steps, gradients at C),
                 then f = min(min(a, b), r - |P - C|) inside the cone and min(a, b) outside it. The ball is TANGENT
                 to both surfaces at a=0 and b=0 whatever the dihedral angle: the join is G1 with no crease, the
                 operator adds material ONLY inside the crease, and r is a real radius at every angle - the Euclidean
                 circle in (a, b) space that this replaced was a radius only at 90 degrees (24.88 at 59.5). A smooth min instead lifts both
                 surfaces by up to k/4 along the whole overlap, which is the measured joint inflation, and a plain
                 min leaves the crease as a sharp concave line, which is the seam.
  joint volume   a bend-driven mass at the joint (the flexor muscle), placed on the crook side and grown with the
                 bend angle, so a bent joint keeps its volume instead of pinching. Zero at rest.
  contact        a union of solids cannot self-intersect, so a fold can never pass through itself. Where a fold
                 closes, an optional rounded groove marks the fold line instead of leaving a featureless blob.

Nothing here knows an animal. A hoof is four knots on a section curve, a knee is a swell, an ear is a leaf section
with thickness: those are the caller's numbers. The engine only knows bones, sections, joints and blend radii.

  net = Network([Bone('trunk', ctrl, sec), Bone('limb', ctrl, sec, parent='trunk')], fillet=0.75, muscle=0.5)
  V, F = net.mesh(h=0.005)                 # rest surface
  net.pose({'limb': ((0, 1, 0), 60.0)})    # rotate the limb 60 deg about its own root joint
  V, F = net.mesh(h=0.005)                 # the posed surface, same call
  W = net.weights(V)                       # per-vertex bone weights, for the mesh-skinning baselines
  V2 = skin(V, W, net.transforms(), 'dq')  # dual quaternion baseline on the same mesh
"""
import math
import numpy as np
import core41 as C
import capplane1 as CP


# ------------------------------------------------------------------ the composition operator
DEFAULT_K = 3               # Newton steps in the centre solve
PHI_MAX_DEG = 165.0         # a near-tangential pair is a NAMED REFUSAL, not a clamp: the tangency point is not unique
_SOLVE_TOL = 1e-3           # residual of (a(C), b(C)) = (r, r), relative to r
# A SOLVE CAN CLOSE TO THE WRONG ROOT. The tangency equations a(C) = b(C) = r have MORE THAN ONE solution on real operands -
# a hub and a wall that are each large enough have several points at distance r from both - so a residual test on
# (a(C), b(C)) alone passes a centre that is 30 mm from the point being evaluated. Measured on the hub+arm junction: at
# s = 0.96 of the arc the solved centre sat 29.878 mm from a point 10.010 mm off the true arc, with the field returning
# -19.878 where the distance is -0.010. THE DISCRIMINATOR IS MEMBERSHIP, NOT CONVERGENCE: the ball that belongs to P is the
# one whose surface P is on, so |P - C| must be about r. A centre further than CENTRE_MAX_R r from P is a different root and
# is COUNTED as a false centre and refused, not returned.
CENTRE_MAX_R = 1.5
# THE TWO-START RULE, which replaced the withdrawn bound above. A bound on |P - C| cannot work: on an extended crease the centre is
# far from P along the crease (measured over plane pairs: |P - C| - r up to 33 mm at 150 degrees), while the false centre on hub+arm
# sat at 2.99 r. What separates them is not distance but STABILITY: solve the same equations from P and from P nudged slightly along
# the operand's own normal, and require the two centres to be the same root. A legitimate point converges to its centre from both
# starts however far along the crease it is; a false root is a different basin and the nudge leaves it. Cost: two solves per point,
# measured and stated in LOG_skinning.md beside this rule, not assumed.
CENTRE_PROBE_R = 0.05       # the nudge, as a fraction of r, along the operand A normal at P
CENTRE_AGREE_R = 0.25       # the two centres are the same root if they agree to this fraction of r


def _new_record():
    """A blend record with ZEROS, not missing keys: a caller reads it without asking whether a key exists."""
    return {'blend_form': None, 'blends': 0, 'fell_back': 0, 'solve_points': 0, 'fallback_points': 0,
            'worst_phi': 0.0, 'worst_resid': 0.0, 'domain_refusals': 0, 'K': 0, 'radius': 0.0}


def _unit(g):
    n = np.sqrt((g * g).sum(1))
    return g / np.where(n > 1e-12, n, 1.0)[:, None]


def _grad(f, P, eps):
    """central differences of a field callable at P: 6 evaluations, O(h^2) error, the operand's own band is what limits it"""
    g = np.empty((len(P), 3))
    for k in range(3):
        e = np.zeros(3)
        e[k] = eps
        g[:, k] = (np.asarray(f(P + e), float).ravel() - np.asarray(f(P - e), float).ravel()) / (2.0 * eps)
    return g


def _rowdot(g, n):
    return (g * n).sum(1)


def _fillet_euclid(a, b, r):
    """the form this file carried before 2026-12-05: a circle in (a, b) distance space, i.e. a radius ONLY at 90 degrees"""
    m = np.minimum(a, b)
    t = np.sqrt((np.minimum(a, r) - r) ** 2 + (np.minimum(b, r) - r) ** 2)
    return np.where(m >= r, m, np.minimum(m, r - t))


def _solve_centre(a, b, P, R, K, eps):
    """K Newton steps for the point C with a(C) = b(C) = R, searched in the plane spanned by the two gradients.

    Two equations, two unknowns (the coefficients of the two unit gradients), so the step is a 2x2 solve and the
    gradients are re-evaluated AT C at every step. That re-evaluation is the whole difference between exact and
    first-order: gradients taken at P realise 10.975 mm at nominal 10 on a curved operand, gradients at C realise 10.000.
    """
    C = P.copy()
    ok = np.ones(len(P), bool)
    for _ in range(max(int(K), 0)):
        A = np.asarray(a(C), float).ravel() - R
        B = np.asarray(b(C), float).ravel() - R
        ga, gb = _grad(a, C, eps), _grad(b, C, eps)
        na, nb = _unit(ga), _unit(gb)
        j11, j12 = _rowdot(ga, na), _rowdot(ga, nb)
        j21, j22 = _rowdot(gb, na), _rowdot(gb, nb)
        det = j11 * j22 - j12 * j21
        good = np.abs(det) > 1e-9
        dd = np.where(good, det, 1.0)
        ds = np.where(good, (-A * j22 + B * j12) / dd, 0.0)
        dt = np.where(good, (-B * j11 + A * j21) / dd, 0.0)
        C = C + ds[:, None] * na + dt[:, None] * nb
        ok &= good
    A = np.asarray(a(C), float).ravel() - R
    B = np.asarray(b(C), float).ravel() - R
    resid = np.sqrt(A * A + B * B)
    ga, gb = _grad(a, C, eps), _grad(b, C, eps)          # the normals AT C, which is what the cone test needs
    c = np.clip(_rowdot(_unit(ga), _unit(gb)), -1.0, 1.0)
    ok = ok & np.isfinite(resid) & (resid <= _SOLVE_TOL * R) & np.isfinite(C).all(1)
    return C, ok, resid, c


def _fillet_centre(a, b, r, K, report):
    """the centre form as a field callable: f(P) for arrays of P, radius r scalar or a callable P -> per-point radius"""
    rc = r if callable(r) else None
    rv = None if rc is not None else np.asarray(r, float)

    def f(P):
        P = np.atleast_2d(np.asarray(P, float))
        A = np.asarray(a(P), float).ravel()
        B = np.asarray(b(P), float).ravel()
        out = np.minimum(A, B)
        R = np.broadcast_to(np.asarray(rc(P), float), A.shape).astype(float) if rc is not None \
            else np.broadcast_to(rv, A.shape).astype(float)
        if report is not None:
            report['K'] = int(K)
            report['radius'] = float(np.max(R)) if R.size else 0.0
            report['blend_form'] = report['blend_form'] or 'centre-exact'
        if not np.any(R > 0.0):
            return out
        # THE GUARD: solve only OUTSIDE BOTH OPERANDS. Inside both the gradients are near-parallel and the 2x2 system
        # is singular; that is the state that diverged to 1e6 and produced an open non-manifold body.
        m = (R > 0.0) & (A >= 0.0) & (B >= 0.0) & (A < R) & (B < R)
        if not np.any(m):
            return out
        Ps, Rs = P[m], R[m]
        eps = max(1e-6, 1e-3 * float(np.mean(Rs)))
        C, ok, resid, c = _solve_centre(a, b, Ps, Rs, K, eps)
        d = np.sqrt(((Ps - C) ** 2).sum(1))
        ua, ub = A[m] - Rs, B[m] - Rs
        cone = (ua - c * ub <= 0.0) & (ub - c * ua <= 0.0)
        phi = np.degrees(np.arccos(c))
        refused = phi > PHI_MAX_DEG
        near = np.ones(len(Rs), bool)                 # WITHDRAWN 17:52: a bound on |P - C| cannot separate a false root
        good = ok & cone & ~refused                    # from a legitimate one on an extended crease; see LOG_skinning.md
        # THE TWO-START RULE: the same equations solved from P and from a nudged P must give the same root.
        ga_p = _grad(a, Ps, eps)
        probe = Ps + (CENTRE_PROBE_R * Rs)[:, None] * _unit(ga_p)
        C2s, ok2, resid2, c2 = _solve_centre(a, b, probe, Rs, K, eps)
        agree = np.sqrt(((C - C2s) ** 2).sum(1)) <= CENTRE_AGREE_R * Rs
        good = good & agree
        val = np.where(cone, np.minimum(out[m], Rs - d), out[m])
        out[m] = np.where(good, val, out[m])
        if report is not None:
            n_ok = int(good.sum())                       # points actually blended by the solved ball
            n_false = int((ok & ~agree).sum())           # the two starts landed on different roots: not this point's ball
            n_fail = int((~ok | refused | ~agree).sum())  # the solve failed, past PHI_MAX, or the root is not stable under a nudge
            report['solve_points'] += int((ok & ~refused).sum())
            report['fallback_points'] += n_fail
            report['false_centre_points'] = report.get('false_centre_points', 0) + n_false
            report['domain_refusals'] += int(refused.sum())
            report['blends'] = 1 if n_ok else report['blends']
            report['fell_back'] = 1 if n_fail else report['fell_back']
            if n_ok:
                report['worst_phi'] = max(report['worst_phi'], float(phi[good].max()))
                report['worst_resid'] = max(report['worst_resid'], float(resid[good].max()))
        return out

    if hasattr(a, 'bmin') and hasattr(b, 'bmin'):
        f.bmin = np.minimum(a.bmin, b.bmin)
        f.bmax = np.maximum(a.bmax, b.bmax)
    f.blend_K = int(K)
    return f


def fillet_union(a, b, r, K=DEFAULT_K, report=None):
    """min(a, b) with the concave crease replaced by a BALL OF RADIUS r tangent to both surfaces.

    THE OPERATOR IS THE CENTRE FORM (2026-12-05, measured). a and b are the two signed distance FUNCTIONS, so the
    operator solves for the ball's centre C - the point with a(C) = b(C) = r - and then the field is

        in the cone:   f = min( min(a, b), r - |P - C| )
        outside it:    f = min(a, b)

    with the cone test u_a - c u_b <= 0 and u_b - c u_a <= 0, u = (a(P) - r, b(P) - r), and c = the cosine between the
    two normals AT C. r - |P - C|, not |P - C| - r: the ball is the void and the material is the side away from its
    centre, so the crease is negative. Both signs share a zero set, which is why a contour test cannot tell them apart.

    C IS SOLVED, NOT INTERPOLATED. K = 3 Newton steps on (a(C), b(C)) = (r, r) in the plane spanned by the two
    gradients, re-evaluating a, b and both gradients AT C at every step. Gradients taken at P instead are a first-order
    approximation: 10.975 mm realised at nominal r = 10 on hub+arm (+9.75 per cent) against 10.000 for this form. The
    gradients are central differences of the callables (6 evaluations of each operand per step, O(h^2)), and they are
    paid only at points that need a solve. A solve that does not close to 1e-3 r (K = 1 does not on a curved operand)
    FALLS BACK to min(a, b) and is counted, rather than returning a wrong radius: the same discipline as the guard.

    THE GUARD IS PART OF THE CONTRACT: SOLVE ONLY OUTSIDE BOTH OPERANDS. Inside both, the gradients are near parallel
    and the 2x2 system is singular; a solve applied everywhere reached 1e6 on the centre and produced an OPEN
    NON-MANIFOLD body (956 boundary edges, 549 non-manifold, 700 flipped at h = 2). Guarded, the same body is 0/0/0 and
    the radius is unchanged. Inside both operands f is exactly min(a, b) and no solve is attempted.

    WHAT THIS IS EXACT FOR: the zero set (the two surfaces plus the arc) and the sign, given exact distances. The r is a
    rolling-ball radius at EVERY dihedral angle - 10.000 at 90/75/59.5/45/30 degrees on the plane control, where the
    Euclidean form realised 10.000 / 15.07 / 24.88 / 44.58 / 101.95, i.e. a radius only at 90. The depth is NOT a true
    signed distance and is DISCONTINUOUS IN VALUE (same sign) across an operand surface inside the crease: at a = -eps
    the guard returns min(a, b), at a = +eps in the cone it returns r - d (-3.4 at 90 degrees for r = 10). Only the zero
    set and the sign are used by the mesher, so meshing is unaffected. THE NAMED REFUSAL IS INWARD OFFSET AND SHELL OF A
    FILLETED BODY; outward offset is exact and ships. Cause: for a point inside operand A the foot of its perpendicular
    on plane A can lie in the part of the plane the fillet removed, so the nearest boundary is the arc or the tangent
    point, farther than |a|, and min(a, b) understates the depth (4.12 mm of interior error measured by the chair lane).
    The fix is the distance to the TRUNCATED plane clamped at the tangent point; it is built in the chair lane's harness
    and is not duplicated here. A near-tangential pair (phi above PHI_MAX_DEG = 165) is a NAMED REFUSAL, not a clamp,
    because the tangency point is not unique there. A curved operand is exact to its own distance band (1.6 per cent at
    the hub wall for the chair's analytic-grade operands).

    THE FALLBACK IS COUNTABLE. A caller that can only supply distances (arrays, not callables) gets the Euclidean form,
    the record reads "p-gradient-approx", and the joint is named in blend_report()'s fallback_ids. Nothing falls back
    silently and nothing is approximate without saying so. Pass report=<dict> to accumulate a record;
    Network.blend_report() aggregates it per joint.
    """
    if callable(a) and callable(b):
        return _fillet_centre(a, b, r, K, report)
    if report is not None and report['blend_form'] is None:
        report['blend_form'] = 'p-gradient-approx'
    if report is not None:
        report['fell_back'] = 1
        report['K'] = 0
    A = np.asarray(a, float)
    B = np.asarray(b, float)
    if r is None:
        return np.minimum(A, B)
    rr = np.asarray(r, float)
    if rr.ndim == 0 and float(rr) <= 0.0:
        return np.minimum(A, B)
    return _fillet_euclid(A, B, rr)

def smooth_min(a, b, k):
    """The operator the toolbox used before this file: polynomial smooth min. Kept for the A/B measurement."""
    if k <= 0:
        return np.minimum(a, b)
    t = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * t - k * t * (1.0 - t)


def _smoothstep(x):
    x = np.clip(np.asarray(x, float), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _sec(section, u):
    s = section(u) if callable(section) else section
    s = [np.broadcast_to(np.asarray(x, float), np.shape(u)) for x in s]
    while len(s) < 5:
        s.append(np.zeros_like(u, dtype=float) if len(s) >= 3 else np.full(np.shape(u), 2.0))
    return s


def _radius(section, u):
    w, h = _sec(section, np.array([float(u)]))[:2]
    return float(min(w[0], h[0]))


def _rot_about(p, axis, deg):
    a = np.asarray(axis, float)
    a = a / max(np.linalg.norm(a), 1e-12)
    t = math.radians(float(deg))
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    R = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * (K @ K)
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(p, float) - R @ np.asarray(p, float)
    return M


def _tangent(ctrl, u, ds=0.004):
    P = C.spline(np.asarray(ctrl, float), ds) if len(ctrl) > 2 else C._resample(np.asarray(ctrl, float), ds)[0]
    i = int(round(np.clip(u, 0, 1) * (len(P) - 1)))
    i0, i1 = max(0, i - 3), min(len(P) - 1, i + 3)
    t = P[i1] - P[i0]
    return t / max(np.linalg.norm(t), 1e-12)


# ------------------------------------------------------------------ the skeleton
class Bone:
    """A path with a per-u section, hung off a parent bone at its own first control point."""
    def __init__(self, name, ctrl, section, up=(0, 0, 1), parent=None, k=None, ds=0.004, cap=None, shape=None, cap_depth=None, roll=None, cap_len=None, cap_follow=None, cap_plane=None):
        self.name = name
        # cap_plane: None, or (point, outward normal) IN WORLD SPACE. A load-bearing face - a hoof's
        # sole, a boot, a shoe, a pad - has to lie on a plane you name, not on a plane derived from the
        # bone: the flat cap in core41 is always perpendicular to the path, so a foot on an oblique bone
        # stands on its rim. core/capplane1.py builds that cap; this is how a bone asks for it. Its other
        # value is the claw's: name no plane and the cap follows the curve as it always did.
        self.cap_plane = cap_plane
        self.ctrl = np.asarray(ctrl, float)
        self.section = section
        self.up = up
        self.parent = parent
        self.k = k                      # fillet radius at this bone's root joint; None = derive from the radii
        self.cap = cap                  # per-bone end cap ('flat' for a hoof sole); None = the network's
        self.ds = ds
        # asymmetric sections, forwarded unchanged to core41.sweep_field (None = the old superellipse behaviour):
        #   shape      a closed (m,2) outline, or a list of keys (u, outline) / (u, outline, w, h) interpolated along the path
        #   cap_depth  round-cap depth as a multiple of min(w, h); roll(u) twists the section about the path
        # With keys that carry w and h, sweep_field uses THEM for the field; `section` is still what joints, fillets and
        # nominal_area read, so keep it consistent with the keys.
        self.shape = shape
        self.cap_depth = cap_depth
        self.roll = roll
        self.cap_len = cap_len           # round-cap depth in metres (additive to cap_depth)
        # cap_follow: the cap's SHAPE, per bone - True builds it as the sweep's own section shrinking to the limit,
        # False the bounding ellipsoid dome, None the network's. core41 made this the authoritative per-call switch and
        # demoted SWEEP_CAP_LIMIT to a seed, so a scene that only assigned the global was asking for a cap that no
        # longer decided anything (measured: the horse's jaw-to-head slab went 21 -> 75 micrometres at that commit).
        self.cap_follow = cap_follow

    def _sweep_kw(self):
        kw = {}
        if getattr(self, 'shape', None) is not None: kw['shape'] = self.shape
        if getattr(self, 'cap_depth', None) is not None: kw['cap_depth'] = self.cap_depth
        if getattr(self, 'roll', None) is not None: kw['roll'] = self.roll
        if getattr(self, 'cap_len', None) is not None: kw['cap_len'] = self.cap_len
        if getattr(self, 'cap_follow', None) is not None: kw['cap_follow'] = self.cap_follow
        return kw

    def moved(self, M):
        b = Bone.__new__(Bone)
        b.name = self.name
        b.ctrl = (np.c_[self.ctrl, np.ones(len(self.ctrl))] @ M.T)[:, :3]
        b.section = self.section
        b.parent = self.parent
        b.k = self.k
        b.cap = self.cap
        b.ds = self.ds
        b.cap_plane = getattr(self, 'cap_plane', None)
        b.shape = getattr(self, 'shape', None); b.cap_depth = getattr(self, 'cap_depth', None); b.roll = getattr(self, 'roll', None); b.cap_len = getattr(self, 'cap_len', None); b.cap_follow = getattr(self, 'cap_follow', None)
        if isinstance(self.up, str):
            b.up = self.up
        else:
            b.up = np.asarray(self.up, float) @ M[:3, :3].T
        return b


class Network:
    """A skeleton, its rest and posed fields, and the one surface they define.

    fillet   fillet radius as a fraction of the smaller of the two radii at the joint (0.75 default; 0 = plain union)
    reach    the fillet is gated to a sphere of reach x the joint radius: a fillet belongs at a joint, not between
             two parts that happen to run close together
    muscle   bend-driven joint mass: 0 = off, 1 = a mass about one joint radius across at a 90 degree bend.
             AN ARTIST'S CONTROL WITH NO AUTOMATIC GATE, and its original justification is RETRACTED. It was
             added to close a 21 um slot at the horse's mouth corner; that slot turned out to be a chord in open
             outside space across a slot open at one end, in a mesh that is watertight with zero boundary edges,
             so it was never a defect and muscle was closing nothing. The surface dihedral was then proposed as a
             gate and does not work as one: it fires at the eagle's wing root and wrist (70-84 deg) and at nothing
             on the horse's limbs (12 deg), so it measures HOW a limb root was built, not WHETHER the junction
             needs mass. Measured, not assumed - LOG_skinning.md, 'second body (eagle)'. A knob is not a claim:
             set it because the shape wants it, never because a number says a junction needs it. At 0.5 on the
             horse it puts a visible ball on the shoulder and on the hip.
    groove   bend-driven fold line at the crook: 0 = off, 1 = a groove one half joint radius wide at 90 degrees
    """
    def __init__(self, bones, h=0.006, fillet=0.75, reach=4.0, muscle=0.0, groove=0.0, cap='round', pose=None,
                 blend='fillet', joint_k=None, cap_follow=None, blend_K=DEFAULT_K):
        self.bones0 = list(bones)
        self.h = float(h)
        self.fillet = float(fillet)
        self.reach = float(reach)
        self.muscle = float(muscle)
        self.groove = float(groove)
        self.cap = cap
        self.blend = blend
        self.blend_K = int(blend_K)     # Newton steps in the centre solve (K = 3 closes to 1e-4 mm, measured)
        self._blend_records = []        # one record per joint, reset by pose(), filled by field()
        self._extra_records = {}        # mass blends, which are handed distances rather than callables
        # joint_k: the blend radius the CALLER sets, {bone name: radius} or a scalar multiplier on the derived
        # default. Precedence is Bone.k (on the bone) > joint_k (on the network) > fillet x the smaller radius.
        # The default comes from the section radius at the joint and cannot know what the junction needs, so
        # anything that is not a plain limb-to-trunk joint should set this.
        self.joint_k = joint_k
        self.cap_follow = cap_follow    # the cap's shape for the whole network; a Bone's own value wins
        self.pose(pose or {})

    # -- forward kinematics -------------------------------------------------
    def transforms(self):
        """World 4x4 per bone for the current pose (bone-local: a joint rotation applies to the bone and its children)."""
        by = {b.name: b for b in self.bones0}
        M, out = {}, {}

        def get(name, depth=0):
            if name in out:
                return out[name]
            b = by[name]
            ax, deg = self._pose.get(name, (None, 0.0))
            R = np.eye(4) if ax is None else _rot_about(np.asarray(b.ctrl[0], float), ax, deg)
            if b.parent is None or depth > 64:
                Mx = R                      # a root bone's own rotation counts: a rig can be tilted as a whole
            else:
                Mx = get(b.parent, depth + 1) @ R
            out[name] = Mx
            return Mx
        for b in self.bones0:
            get(b.name)
        return out

    def pose(self, pose):
        """pose: {bone name: (axis, degrees)} - rotate that bone about the axis through its own root joint."""
        self._pose = dict(pose or {})
        self.build()
        return self

    # -- build --------------------------------------------------------------
    def build(self):
        M = self.transforms()
        self.bones = [b.moved(M[b.name]) for b in self.bones0]
        self.index = {b.name: i for i, b in enumerate(self.bones)}
        self.fields = []
        for b in self.bones:
            _cf = (b.cap_follow if getattr(b, 'cap_follow', None) is not None else self.cap_follow)
            _cp = getattr(b, 'cap_plane', None)
            if _cp is not None:
                # a named cap plane (core/capplane1.py). Every other bone takes the same call it always did,
                # so this branch cannot move a body that does not ask for a plane.
                self.fields.append(CP.sole_capped_sweep(b.ctrl, b.section, _cp[0], _cp[1], ds=b.ds, up=b.up,
                                                        cap=b.cap or self.cap, cap_follow=_cf, **b._sweep_kw()))
            else:
                self.fields.append(C.sweep_field(b.ctrl, b.section, ds=b.ds, up=b.up, cap=b.cap or self.cap,
                                                 cap_follow=_cf, **b._sweep_kw()))
        self.paths = [C.spline(b.ctrl, b.ds) if len(b.ctrl) > 2 else C._resample(b.ctrl, b.ds)[0] for b in self.bones]
        # THE THIN-FEATURE GUARD. h is a parameter whose effect is invisible until someone audits the output: a
        # feature 0.5 mm across extracted at a 13 mm cell comes out as FRAGMENTS, and the eagle's hallux claw tip did
        # exactly that - it appeared as a closed 36-face island floating inside the belly, found by an audit an hour
        # later, never by looking at a bird. So every implicit build says, up front, the thinnest feature it declares
        # and how many cells that is. If the count of features thinner than one cell is not zero, the component count
        # of this build is expected to be wrong for exactly those, and now the build says so itself.
        thin = []
        for b in self.bones:
            try:
                rr = [2.0 * _radius(b.section, u) for u in np.linspace(0.0, 1.0, 17)]
                d = float(min(rr))
            except Exception:
                continue
            thin.append((d, b.name))
        if thin:
            thin.sort()
            d0, n0 = thin[0]
            under = [(d, n) for (d, n) in thin if d < self.h]
            print('thin-feature guard: thinnest declared feature %.2f mm (%s) = %.1f cells at h %.2f mm; '
                  '%d of %d bones are thinner than one cell%s'
                  % (1000 * d0, n0, d0 / self.h, 1000 * self.h, len(under), len(thin),
                     (' - EXPECT FRAGMENTS: ' + ', '.join('%s %.2f mm' % (n, 1000 * d) for (d, n) in under[:6]))
                     if under else ''))
        self.joints = []      # (i, j, rho, centre, reach)
        self.masses = []      # (centre, radii(3), dir, k)
        self.cuts = []        # (centre, radii(3), k) - fold grooves
        for b in self.bones:
            if b.parent is None:
                continue
            i = self.index[b.parent]
            j = self.index[b.name]
            q = b.ctrl[0]
            Pp = self.paths[i]
            uj = float(np.argmin(np.linalg.norm(Pp - q, axis=1))) / max(len(Pp) - 1, 1)
            rp, rc = _radius(self.bones[i].section, uj), _radius(b.section, 0.0)
            if b.k is not None:
                rho = b.k
            elif self.joint_k is not None:
                if isinstance(self.joint_k, dict):
                    rho = self.joint_k.get(b.name, self.fillet * min(rp, rc))
                else:
                    rho = float(self.joint_k) * self.fillet * min(rp, rc)
            else:
                rho = self.fillet * min(rp, rc)
            tp = _tangent(self.bones[i].ctrl, uj)
            tc = _tangent(b.ctrl, 0.0)
            ang = math.degrees(math.acos(float(np.clip(tp @ tc, -1.0, 1.0))))
            # the crook: the side the two limbs close towards, i.e. along the child's direction MINUS the
            # parent's direction away from the joint. Zero when the joint is straight, which is also when there
            # is no crease to fill. (tp + tc points the other way: that is the elbow, the outside of the bend.)
            bis = tc - tp
            nb = np.linalg.norm(bis)
            bis = bis / nb if nb > 1e-6 else np.zeros(3)
            rm = 0.5 * (rp + rc)
            # Two kinds of joint, and the fillet is only valid on one side of each.
            #  branch: the child leaves the MIDDLE of the parent (a limb on a trunk). The two surfaces cross
            #          transversally all round the limb, so the fillet goes all the way round.
            #  chain:  the child continues from the END of the parent (an elbow, a knee). At rest the two round
            #          caps coincide, and on the outside of a bend the surfaces meet tangentially. A distance-space
            #          fillet there inflates the whole cap (measured 18% on a straight tube before this gate).
            #          The crease only exists on the crook side, so the fillet is gated to it, and switched off
            #          when the joint is nearly straight because there is no crease to fill.
            chain = uj > 0.97
            # The angle gate exists for ONE case: a chain joint whose two round caps coincide (rc ~ rp), where a
            # straight joint is already smooth and a distance-space fillet would inflate the whole cap (18% on a
            # straight tube, measured). But a thin child continuing from a fat parent does not sit on its cap: it
            # PIERCES the parent's surface, and that crossing is a hard circle at any angle - the sphere's normal
            # is radial, the tube's is across. Gating that case off by angle left a hard line across a throat.
            # So the gate is conditioned on whether the caps coincide, which is what it was always about.
            if chain:
                # A chain joint is only already-smooth in ONE case: the two round caps are the same size and
                # coincide, so the union is one sphere and a fillet would only inflate it (18% on a straight tube,
                # measured). At every other radius ratio the surfaces cross in a ring and the crease is 8 to 37
                # degrees even at a straight joint - worst near 0.9 and 1.2 - so the fillet belongs there at any
                # angle. Gate on cap equality, not on the bend: the bend is not what makes the crease.
                coincident = abs(rc - rp) <= 1e-6 * max(rp, rc, 1e-9)
                gate = 0.0 if coincident else 1.0
            else:
                gate = 1.0
            self.joints.append((i, j, float(rho), q, self.reach * max(rp, rc, rho), float(gate), bis if chain else None, rm))
            if self.muscle > 0 and ang > 1.0:
                g = self.muscle * min(ang / 90.0, 1.5)
                c = q + bis * rm * 0.55
                self.masses.append((c, np.array([rm * (1.0 + 0.9 * g)] * 3) * np.array([1.0, 1.0, 1.0]), bis, 0.6 * rho + 1e-6))
            if self.groove > 0 and ang > 8.0:
                g = self.groove * min(ang / 90.0, 1.5)
                c = q + bis * rm * 0.95
                self.cuts.append((c, np.array([rm * 0.75 * g] * 3), 0.5 * rho + 1e-6))

        self._blend_records = [_new_record() for _ in self.joints]
        self._extra_records = {}
        # -- THE BLEND GUARD: a blend radius is a declared feature like a bone's thickness, and it is resolved per
        # joint as `fillet` x the smaller of the two radii. 0.75 x a 14 mm humerus is 10.5 mm = 0.8 cells at h 13 mm,
        # which is below one cell - the same fault as a claw thinner than a cell, and the reason a joint can pinch.
        # It prints in cells so the next body inherits the rule rather than a number.
        if self.joints:
            _rows = [(self.bones[i].name, self.bones[j].name, float(rho), float(gate))
                     for (i, j, rho, q, reach, gate, bis, rm) in self.joints]
            _weak = [r for r in _rows if r[3] <= 1e-3 or (r[2] / self.h) < 0.5]
            print('blend guard: %d joints, fillet = %.2f x the smaller joint radius; %d of %d have a fillet below '
                  'half a cell or switched off by the gate at h %.2f mm%s'
                  % (len(_rows), self.fillet, len(_weak), len(_rows), 1000 * self.h,
                     (' - EXPECT A CREASE THERE: ' + ', '.join(
                         '%s-%s %.2f mm = %.2f cells%s' % (a, b, 1000 * r, r / self.h,
                                                           ' GATED OFF' if g <= 1e-3 else '')
                         for (a, b, r, g) in _weak[:6])) if _weak else ''))

    # -- the field ----------------------------------------------------------
    def dists(self, P):
        return [f(P) for f in self.fields]

    def field(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        D = self.dists(P)
        d = D[0].copy()
        for v in D[1:]:
            np.minimum(d, v, out=d)
        for n, (i, j, rho, q, reach, gate, bis, rm) in enumerate(self.joints):
            if rho <= 0 or gate <= 1e-3:
                continue
            if self.blend == 'smoothmin':
                np.minimum(d, smooth_min(D[i], D[j], 2.0 * rho), out=d)
            else:
                # THE CENTRE FORM on the two bone FIELDS (callables) so the operator can evaluate them at the ball
                # centre. The radius tapers with the gate: exactly min(a,b) where the gate is 0.
                fj = fillet_union(self.fields[i], self.fields[j],
                                  (lambda Q, rho=rho, q=q, reach=reach, gate=gate, bis=bis, rm=rm:
                                   rho * self._joint_gate(Q, q, reach, gate, bis, rm)),
                                  K=self.blend_K, report=self._blend_records[n])
                np.minimum(d, fj(P), out=d)
        for n, (c, radii, ax, k) in enumerate(self.masses):
            v = _ellip(P, c, radii, ax)
            # a mass is handed DISTANCES (an array, not a callable): Euclidean fallback, named in the record
            d = fillet_union(d, v, k, report=self._extra_records.setdefault('mass[%d]' % n, _new_record()))
        for (c, radii, k) in self.cuts:
            v = _ellip(P, c, radii, None)
            # d minus v, rounded. t must be 0 far from the cutter (leave d alone) and 1 inside it (return -v);
            # the sign of the (v + d) term is what decides which end of the blend is which, and it was inverted:
            # with 0.5 + 0.5 * (v + d) / k a point 0.09 m outside the body came back solid at -v.
            t = np.clip(0.5 - 0.5 * (v + d) / k, 0.0, 1.0) if k > 0 else (v > d).astype(float)
            d = d + (-v - d) * t + k * t * (1 - t)        # smooth subtraction: d minus v, rounded rim
        return d

    def _joint_gate(self, P, q, reach, gate, bis, rm):
        """the taper that switches the fillet off away from the joint, and on the crook side of a chain joint"""
        P = np.atleast_2d(np.asarray(P, float))
        m = _smoothstep((reach - np.linalg.norm(P - q, axis=1)) / max(reach * 0.35, 1e-9)) * gate
        if bis is not None:
            m = m * _smoothstep(((P - q) @ bis) / max(0.6 * rm, 1e-9) + 0.5)
        return m

    def blend_report(self):
        """How every joint was blended, with ZEROS rather than missing keys. Per joint: form (centre-exact with K,
        p-gradient-approx, off), blends, fell_back, worst dihedral angle, worst Newton residual, domain refusals
        (phi above 165 deg). Totals name the fallbacks by joint identity, so nothing falls back silently."""
        joints, blended, fell, worst = [], 0, 0, 0.0
        fb_ids, ref_ids, forms = [], [], set()
        for n, (i, j, rho, q, reach, gate, bis, rm) in enumerate(self.joints):
            rec = self._blend_records[n] if n < len(self._blend_records) else _new_record()
            jid = '%s-%s' % (self.bones[i].name, self.bones[j].name)
            if rho <= 0 or gate <= 1e-3:
                form = 'off'
            else:
                form = rec['blend_form'] or ('smoothmin' if self.blend == 'smoothmin' else 'unused')
            e = {'joint': jid, 'radius': float(rho), 'gate': float(gate), 'blend_form': form,
                 'blends': int(rec['blends']), 'fell_back': int(rec['fell_back']),
                 'solve_points': int(rec['solve_points']), 'fallback_points': int(rec['fallback_points']),
                 'worst_phi': float(rec['worst_phi']), 'worst_resid': float(rec['worst_resid']),
                 'domain_refusals': int(rec['domain_refusals']), 'K': int(rec['K'])}
            joints.append(e)
            blended += e['blends']; fell += e['fell_back']
            if e['fell_back']:
                fb_ids.append(jid)
            if e['domain_refusals']:
                ref_ids.append(jid)
            worst = max(worst, e['worst_phi'])
            if form not in ('off', 'unused', 'smoothmin'):
                forms.add(form)
        extra = []
        for key, rec in self._extra_records.items():
            extra.append({'joint': key, 'blend_form': rec['blend_form'] or 'unused', 'blends': int(rec['blends']),
                          'fell_back': int(rec['fell_back']), 'solve_points': int(rec['solve_points']),
                          'fallback_points': int(rec['fallback_points']), 'worst_phi': float(rec['worst_phi']),
                          'domain_refusals': int(rec['domain_refusals']), 'K': int(rec['K'])})
            if rec['fell_back']:
                fb_ids.append(key)
            if rec['blend_form']:
                forms.add(rec['blend_form'])
        form = ('centre-exact' if forms == {'centre-exact'} else 'p-gradient-approx' if forms == {'p-gradient-approx'}
                else 'mixed' if forms else 'none')
        return {'blend_form': form, 'K': self.blend_K, 'blends': blended, 'fell_back': fell,
                'fallback_ids': fb_ids, 'worst_phi': worst,
                'domain_refusals': sum(e['domain_refusals'] for e in joints) + sum(e['domain_refusals'] for e in extra),
                'refusal_ids': ref_ids, 'joints': joints, 'extra': extra}

    def bounds(self, pad=0.02):
        bmin = np.min([f.bmin for f in self.fields], 0) - pad
        bmax = np.max([f.bmax for f in self.fields], 0) + pad
        return bmin, bmax

    def mesh(self, h=None):
        from core12 import mesh_extract
        h = self.h if h is None else float(h)
        bmin, bmax = self.bounds()
        V, F, N = mesh_extract(self.field, bmin, bmax, h=h)
        return np.asarray(V, float), np.asarray(F, int)

    # -- weights for the mesh-skinning baselines ----------------------------
    def weights(self, V, sharp=3.0, floor=1e-4):
        """Per-vertex bone weights: inverse distance to each bone's medial axis, normalised. Independent of the
        blend operator, so LBS, DQ and the implicit surface can be compared on the same skeleton."""
        from scipy.spatial import cKDTree
        V = np.asarray(V, float)
        W = np.zeros((len(V), len(self.paths)))
        for i, P in enumerate(self.paths):
            dd, _ = cKDTree(P).query(V)
            W[:, i] = 1.0 / np.maximum(dd, floor) ** sharp
        W /= np.maximum(W.sum(1, keepdims=True), 1e-12)
        return W


def _ellip(P, c, radii, axis):
    q = np.asarray(P, float) - np.asarray(c, float)
    r = np.maximum(np.asarray(radii, float), 1e-9)
    if axis is not None:
        a = np.asarray(axis, float)
        a = a / max(np.linalg.norm(a), 1e-12)
        t = q @ a
        perp = q - t[:, None] * a
        k = np.sqrt((t / r[0]) ** 2 + (perp * perp).sum(1) / (r[1] * r[2]))
    else:
        k = np.sqrt(((q / r[None, :]) ** 2).sum(1))
    return (k - 1.0) * float(r.min())


# ------------------------------------------------------------------ mesh skinning baselines
def _quat_from_mat(R):
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    return np.array([w, x, y, z])


def _dq_from_mat(M):
    """Unit dual quaternion (real 4, dual 4) of a rigid 4x4."""
    q = _quat_from_mat(np.asarray(M, float)[:3, :3])
    t = np.asarray(M, float)[:3, 3]
    w, v = q[0], q[1:]
    qd = np.concatenate([[-0.5 * float(v @ t)], 0.5 * (w * t + np.cross(t, v))])
    return q, qd


def skin(V, W, Ms, method='lbs'):
    """Deform a mesh with per-bone transforms Ms (list of 4x4) and per-vertex weights W (nV, nBones)."""
    V = np.asarray(V, float)
    W = np.asarray(W, float)
    Ms = [np.asarray(M, float) for M in Ms]
    if method == 'lbs':
        out = np.zeros_like(V)
        for i, M in enumerate(Ms):
            out += W[:, i:i + 1] * (V @ M[:3, :3].T + M[:3, 3])
        return out
    if method == 'dq':
        Q = [_dq_from_mat(M) for M in Ms]
        n = len(V)
        qr = np.zeros((n, 4))
        qd = np.zeros((n, 4))
        ref = None
        for i in range(len(Ms)):
            w = W[:, i]
            m = w > 1e-8
            if not m.any():
                continue
            qi, qdi = Q[i]
            if ref is None:
                ref = qi
            sg = -1.0 if float(qi @ ref) < 0.0 else 1.0
            qr[m] += (w[m] * sg)[:, None] * qi[None, :]
            qd[m] += (w[m] * sg)[:, None] * qdi[None, :]
        ln = np.linalg.norm(qr, axis=1, keepdims=True)
        qr /= np.maximum(ln, 1e-12)
        qd /= np.maximum(ln, 1e-12)
        qd -= (qr * (qr * qd).sum(1, keepdims=True))          # keep the dual part orthogonal to the real part
        w, v = qr[:, 0], qr[:, 1:]
        wd, vd = qd[:, 0], qd[:, 1:]
        t = 2.0 * (w[:, None] * vd + np.cross(v, vd) - wd[:, None] * v)
        # rotate by qr
        out = V + 2.0 * np.cross(v, np.cross(v, V) + w[:, None] * V)
        return out + t
    raise ValueError(method)


# ------------------------------------------------------------------ measurement
def volume(V, F):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    return float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)


def section_area(V, F, origin, normal):
    """Area enclosed by a closed mesh's intersection with a plane, from the oriented intersection segments.
    Holes come out negative, so a ring section reads as its true annulus area."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    n = np.asarray(normal, float)
    n = n / max(np.linalg.norm(n), 1e-12)
    d = (V - np.asarray(origin, float)) @ n
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    fn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    P, Q = [], []
    for (a, b) in ((0, 1), (1, 2), (2, 0)):
        ia, ib = F[:, a], F[:, b]
        da, db = d[ia], d[ib]
        m = (da < 0) != (db < 0)
        if not m.any():
            continue
        t = (da[m] / (da[m] - db[m]))[:, None]
        p = V[ia[m]] + t * (V[ib[m]] - V[ia[m]])
        P.append((np.nonzero(m)[0], p))
    if not P:
        return 0.0
    # gather two crossings per face, in the order the three edges were visited
    hits = {}
    for k, (idx, p) in enumerate(P):
        for f, q in zip(idx, p):
            hits.setdefault(int(f), []).append((k, q))
    segs = [v for v in hits.values() if len(v) == 2]
    if not segs:
        return 0.0
    A = np.array([s[0][1] for s in segs])
    B = np.array([s[1][1] for s in segs])
    faceid = np.array([int(f) for f, v in hits.items() if len(v) == 2])
    dirv = np.cross(fn[faceid], n[None, :])
    flip = ((B - A) * dirv).sum(1) > 0
    A2 = np.where(flip[:, None], B, A)
    B2 = np.where(flip[:, None], A, B)
    # 2D basis in the plane
    e1 = np.cross(n, [1.0, 0, 0])
    if np.linalg.norm(e1) < 1e-6:
        e1 = np.cross(n, [0, 1.0, 0])
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    a2 = np.stack([(A2 - origin) @ e1, (A2 - origin) @ e2], 1)
    b2 = np.stack([(B2 - origin) @ e1, (B2 - origin) @ e2], 1)
    return float(0.5 * (a2[:, 0] * b2[:, 1] - a2[:, 1] * b2[:, 0]).sum())


def area_profile(V, F, origin, axis, s, n=None):
    """Enclosed area of the mesh on planes perpendicular to `axis` at offsets s from `origin`."""
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    return np.array([section_area(V, F, np.asarray(origin, float) + a * t, a) for t in np.asarray(s, float)])


def edge_dihedral(V, F, min_area=1e-14):
    """(angle, signed angle, midpoint) per interior edge between two well-formed faces: positive is a crease
    (concave), negative is a ridge. Degenerate faces are dropped rather than reported as 90 degree creases - surface nets
    makes slivers, and a zero normal has no angle, which would otherwise read as a hard edge."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    area2 = np.linalg.norm(fn, axis=1)
    good = area2 > min_area
    fn = fn / np.maximum(area2, 1e-30)[:, None]
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    FID = np.tile(np.arange(len(F)), 3)
    key = np.sort(E, 1)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    order = np.argsort(inv)
    inv_s = inv[order]
    starts = np.nonzero(np.r_[True, inv_s[1:] != inv_s[:-1]])[0]
    counts = np.diff(np.r_[starts, len(inv_s)])
    two = starts[counts == 2]
    e0, e1 = order[two], order[two + 1]
    f0, f1 = FID[e0], FID[e1]
    keep = good[f0] & good[f1]
    f0, f1 = f0[keep], f1[keep]
    cosang = np.clip((fn[f0] * fn[f1]).sum(1), -1.0, 1.0)
    ang = np.degrees(np.arccos(cosang))
    cen = V[F].mean(1)
    conc = ((cen[f1] - cen[f0]) * fn[f0]).sum(1)
    mid = 0.5 * (V[F[f0, 0]] + V[F[f1, 0]])
    return ang, np.sign(conc) * ang, mid


def nominal_area(section, u):
    """Exact area of a superellipse section |x/w|^n + |y/h|^n = 1 at path position u."""
    w, h, n = _sec(section, np.array([float(u)]))[:3]
    w, h, nn = float(w[0]), float(h[0]), float(n[0])
    return 4.0 * w * h * math.gamma(1.0 + 1.0 / nn) ** 2 / math.gamma(1.0 + 2.0 / nn)
