"""kinem1: kinematic assembly and continuous collision detection (capability 6).

numpy + scipy.spatial.cKDTree only. Meshes are (V, F) triangle meshes in the REST pose, in world coordinates, as everywhere else in
core/. Nothing here repairs or guesses: bad input raises KinemError naming the fault.

WRITTEN CLAIM (what this module says, and what it does not)

  KINEMATICS. An Assembly is a TREE of rigid bodies joined by fixed / revolute / continuous / prismatic joints. Each joint owns a
  joint-local frame (origin, axis, and two perpendicular directions, all given in the rest pose, carried rigidly by its parent
  body), a range, and an optional coupling (q_i = f(q_j)). dof() is the sum of the joint freedoms that are not fixed and not
  coupled (Grubler-Kutzbach for a tree, which has no loops; a loop is refused, not approximated). pose(q) returns one 4x4 per
  body, mapping the rest pose to the posed one, by forward kinematics: P_child = P_parent @ M_joint(q), M_joint a rotation about
  the joint axis line or a translation along it. Out-of-range q is refused (stop='raise') or held at the limit (stop='clamp'),
  and the clamp is reported, never silent. drive() moves the assembly through a range of motion as a list of q-vectors.

  CCD. ccd(asm, pairs, q0, q1) takes the straight joint-space motion q0 -> q1 and returns, for each body pair, either the FIRST
  time of contact t* in [0, 1] or a CLEARANCE CERTIFICATE: the minimum distance between the two meshes is at least `tol` at every
  t in [0, 1], not at the sampled poses. The method is conservative advancement: at time t the exact mesh-mesh distance d(t) is
  computed, and t advances by (d - tol) / S, S a RIGOROUS bound on the relative speed of any two points (one on each body), so the
  step cannot jump over a contact. S is built from the joint chain: a revolute joint j moves a point of its subtree by at most
  |dq_j| times that point's distance to the axis, which is at most the subtree's reach about the joint origin; a prismatic joint
  moves it by |dq_j|; joints shared by both bodies cancel (the pair moves as a group under them). Reach includes the travel of
  every downstream joint, so the bound holds for the whole motion, not at the start.
  What a certificate does NOT cover: the motion is the straight line in joint space (a non-straight driver is several segments,
  one ccd call each); bodies are rigid; contact within `tol` (to 0.1 per cent, SETTLE) is reported as contact; a pair that starts in contact is reported at
  t = 0, and a pair that starts with one mesh wholly inside the other is reported at t = 0 as 'contained'.

REFERENCE. core/test_kinem1.py judges nothing with this module until its OWN reference has been checked against closed forms:
the reference shares none of this code - it samples the motion densely and asks bool1.inside (parity) about points on the
surfaces - and is first validated against exact times of impact (translation, hinge rotation, prismatic stroke) and against a
case where coarse sampling is KNOWN to tunnel.
"""
import numpy as np
from scipy.spatial import cKDTree


class KinemError(ValueError):
    pass


class KinemPenetration(KinemError):
    """two meshes cross (or one lies inside the other) where a distance was asked for. `lower_bound` is a LOWER bound on the
    penetration depth, in model units: the true depth is AT LEAST this. Never print it as the depth."""
    def __init__(self, msg, lower_bound=0.0, pair=None):
        ValueError.__init__(self, msg)
        self.lower_bound = lower_bound
        self.pair = pair


# ------------------------------------------------------------------------------------------------ rigid helpers
def _unit(a):
    a = np.asarray(a, float)
    n = np.linalg.norm(a)
    if not np.isfinite(n) or n < 1e-12:
        raise KinemError('zero-length axis')
    return a / n


def rot_about(origin, axis, ang):
    """4x4 rotation by ang (radians) about the line through origin along axis (Rodrigues)."""
    k = _unit(axis)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    R = np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * (K @ K)
    o = np.asarray(origin, float)
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = o - R @ o
    return T


def trans_along(axis, d):
    T = np.eye(4)
    T[:3, 3] = _unit(axis) * d
    return T


def apply(T, V):
    return np.asarray(V, float) @ T[:3, :3].T + T[:3, 3]


KINDS = ('fixed', 'revolute', 'continuous', 'prismatic')


class Joint:
    """A joint-local frame: origin o, axis z (the motion axis), and x, y completing a right-handed basis. All in the REST pose,
    owned by the parent body (it rides with the parent)."""

    def __init__(self, name, parent, child, kind, origin, axis, lo=None, hi=None, couple=None):
        if kind not in KINDS:
            raise KinemError('joint %s: unknown kind %r' % (name, kind))
        self.name, self.parent, self.child, self.kind = name, parent, child, kind
        self.origin = np.asarray(origin, float)
        if self.origin.shape != (3,):
            raise KinemError('joint %s: origin must be 3 numbers' % name)
        self.axis = _unit(axis) if kind != 'fixed' else np.array([0.0, 0.0, 1.0])
        a = self.axis
        h = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0.0, 1, 0])
        x = _unit(np.cross(h, a))
        self.frame = np.stack([x, np.cross(a, x), a], 1)       # columns x, y, z=axis
        if kind == 'continuous':
            lo, hi = -np.inf, np.inf
        elif kind in ('revolute', 'prismatic'):
            if lo is None or hi is None or not lo <= hi:
                raise KinemError('joint %s: %s needs lo <= hi' % (name, kind))
        else:
            lo = hi = 0.0
        self.lo, self.hi = float(lo), float(hi)
        self.couple = couple            # (master joint name, fn) : q = fn(q_master)

    def motion(self, q):
        if self.kind == 'fixed':
            return np.eye(4)
        if self.kind == 'prismatic':
            return trans_along(self.axis, q)
        return rot_about(self.origin, self.axis, q)

    @property
    def free(self):
        return self.kind != 'fixed' and self.couple is None


class Assembly:
    def __init__(self):
        self.bodies, self.joints, self._order = {}, {}, []
        self.root = None

    def add_body(self, name, M):
        V, F = M
        V = np.asarray(V, float)
        F = np.asarray(F, np.int64)
        if name in self.bodies:
            raise KinemError('body %s already exists' % name)
        if V.ndim != 2 or V.shape[1] != 3 or F.ndim != 2 or F.shape[1] != 3 or len(F) == 0:
            raise KinemError('body %s: need (V (n,3), F (m,3)) triangles' % name)
        if F.min() < 0 or F.max() >= len(V):
            raise KinemError('body %s: face index out of range' % name)
        self.bodies[name] = (V, F)
        if self.root is None:
            self.root = name
        return self

    def add_joint(self, name, parent, child, kind, origin=(0, 0, 0), axis=(0, 0, 1), lo=None, hi=None, couple=None):
        if name in self.joints:
            raise KinemError('joint %s already exists' % name)
        for b in (parent, child):
            if b not in self.bodies:
                raise KinemError('joint %s: no body %s' % (name, b))
        if any(j.child == child for j in self.joints.values()) or child == self.root:
            raise KinemError('joint %s closes a loop (body %s already has a parent): loops are refused, not approximated' % (name, child))
        if couple is not None and couple[0] not in self.joints:
            raise KinemError('joint %s: coupling master %s must be added first' % (name, couple[0]))
        self.joints[name] = Joint(name, parent, child, kind, origin, axis, lo, hi, couple)
        self._order.append(name)
        return self

    # ---------------------------------------------------------------- structure
    def dof(self):
        return sum(1 for j in self.joints.values() if j.free)

    def free_joints(self):
        return [n for n in self._order if self.joints[n].free]

    def chain(self, body):
        """joint names from the root to body"""
        out = []
        while body != self.root:
            j = [j for j in self.joints.values() if j.child == body]
            if not j:
                raise KinemError('body %s is not connected to the root %s' % (body, self.root))
            out.append(j[0].name)
            body = j[0].parent
        return out[::-1]

    def check_connected(self):
        for b in self.bodies:
            self.chain(b)

    def q_full(self, q):
        """q: dict name -> value (free joints; missing = 0) -> full dict including coupled joints"""
        for k in q:
            if k not in self.joints:
                raise KinemError('no joint %s' % k)
            if not self.joints[k].free:
                raise KinemError('joint %s is fixed or coupled: it has no freedom to set' % k)
        out = {}
        for n in self._order:
            j = self.joints[n]
            out[n] = float(j.couple[1](out[j.couple[0]])) if j.couple else float(q.get(n, 0.0))
        return out

    def limit_check(self, q, stop='raise'):
        """returns (q_after, list of clamped joint names)"""
        qf = self.q_full(q)
        clamped = []
        for n, v in qf.items():
            j = self.joints[n]
            if v < j.lo - 1e-12 or v > j.hi + 1e-12:
                if stop == 'raise':
                    raise KinemError('joint %s: q=%g outside [%g, %g]' % (n, v, j.lo, j.hi))
                clamped.append(n)
        if clamped:
            q = {n: float(np.clip(qf[n], self.joints[n].lo, self.joints[n].hi)) for n in self.free_joints()}
            return q, clamped
        return {n: qf[n] for n in self.free_joints()}, clamped

    def pose(self, q, stop='raise'):
        """dict body -> 4x4 (rest -> posed). q is a dict of free-joint values. Returns (poses, clamped)"""
        q, clamped = self.limit_check(q, stop)
        qf = self.q_full(q)
        P = {self.root: np.eye(4)}
        for n in self._order:
            j = self.joints[n]
            if j.parent not in P:
                raise KinemError('joint %s was added before its parent %s was attached' % (n, j.parent))
            P[j.child] = P[j.parent] @ j.motion(qf[n])
        return P, clamped

    def tree(self, body):
        if not hasattr(self, '_trees'):
            self._trees = {}
        if body not in self._trees:
            self._trees[body] = SphereTree(*self.bodies[body])
        return self._trees[body]

    def mesh(self, body, P):
        V, F = self.bodies[body]
        return apply(P[body], V), F

    def drive(self, joint, lo, hi, n, base=None):
        """a range of motion: n+1 q-dicts sweeping one free joint from lo to hi (others from `base`)"""
        if joint not in self.free_joints():
            raise KinemError('%s is not a free joint' % joint)
        out = []
        for v in np.linspace(lo, hi, n + 1):
            q = dict(base or {})
            q[joint] = float(v)
            out.append(q)
        return out

    # ---------------------------------------------------------------- reach (for the CCD speed bound)
    def _subtree_bodies(self, body):
        out, stack = [], [body]
        while stack:
            b = stack.pop()
            out.append(b)
            stack += [j.child for j in self.joints.values() if j.parent == b]
        return out

    def reach_body(self, jname, body):
        """upper bound on |x - o_j| for any point x of ONE body, over the whole motion of every joint downstream of j. By the triangle
        inequality along the chain j = k0, k1, ..., km (the joints between j and the body): |x - o_j| <= sum |o_k(i+1) - o_k(i)| +
        |x - o_km| + the travel of every prismatic joint on the chain. A rotation preserves the distance of a point to its OWN
        origin and of that origin to the previous one, so each term is a rest-pose number. (Taking the rest distance of x to o_j
        directly is NOT a bound once a joint between them swings x outward.)"""
        ch = self.chain(body)
        if jname not in ch:
            return 0.0
        ch = ch[ch.index(jname):]
        O = [self.joints[n].origin for n in ch]
        V, _ = self.bodies[body]
        tot = sum(float(np.linalg.norm(O[i + 1] - O[i])) for i in range(len(O) - 1))
        tot += float(np.linalg.norm(V - O[-1], axis=1).max())
        tot += sum(max(abs(self.joints[n].lo), abs(self.joints[n].hi)) for n in ch if self.joints[n].kind == 'prismatic')
        return tot

    def reach(self, jname):
        """the same bound over every body downstream of joint jname"""
        return max(self.reach_body(jname, b) for b in self.bodies if jname in self.chain(b))

    def speed_bound(self, a, b, dq):
        """bound on |d/dt (x_a - x_b)| for any point x_a on a and x_b on b, motion q(t) = q0 + t dq (dq: full dict)"""
        ca, cb = set(self.chain(a)), set(self.chain(b))
        s = 0.0
        for n in ca ^ cb:
            j = self.joints[n]
            d = abs(dq[n])
            if d == 0.0:
                continue
            if j.kind == 'prismatic':
                s += d
            else:
                # only the points of the body that is downstream of j can move because of j (the other body is rigid under j)
                body = a if n in ca else b
                s += d * self.reach_body(n, body)
        return s


# ------------------------------------------------------------------------------------------------ exact mesh distance
def _closest_pt_tri(P, A, B, C):
    """Ericson, vectorised: closest point on triangle ABC to P, all (n,3)"""
    ab, ac, ap = B - A, C - A, P - A
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = P - B
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = P - C
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    vc, vb, va = d1 * d4 - d3 * d2, d5 * d2 - d1 * d6, d3 * d6 - d5 * d4
    out = np.empty_like(P)
    done = np.zeros(len(P), bool)

    def put(mask, val):
        m = mask & ~done
        out[m] = val[m]
        done[m] = True
    put((d1 <= 0) & (d2 <= 0), A)
    put((d3 >= 0) & (d4 <= d3), B)
    put((d6 >= 0) & (d5 <= d6), C)
    with np.errstate(all='ignore'):
        v = d1 / (d1 - d3)
        put((vc <= 0) & (d1 >= 0) & (d3 <= 0), A + v[:, None] * ab)
        w = d2 / (d2 - d6)
        put((vb <= 0) & (d2 >= 0) & (d6 <= 0), A + w[:, None] * ac)
        u = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        put((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), B + u[:, None] * (C - B))
        den = va + vb + vc
        v2, w2 = vb / den, vc / den
        put(np.ones(len(P), bool), A + ab * v2[:, None] + ac * w2[:, None])
    return out


def _pt_seg_dist(p, a, b):
    d = b - a
    with np.errstate(all='ignore'):
        t = np.clip(((p - a) * d).sum(1) / (d * d).sum(1), 0, 1)
    t = np.nan_to_num(t)
    return np.linalg.norm(p - (a + d * t[:, None]), axis=1)


def _seg_seg_dist(p1, q1, p2, q2):
    """distance between segments, vectorised: the four endpoint-to-segment distances, and the interior-interior closest
    approach when the unconstrained solution lies inside both segments. That is the whole minimum for two segments."""
    best = np.minimum(np.minimum(_pt_seg_dist(p1, p2, q2), _pt_seg_dist(q1, p2, q2)),
                      np.minimum(_pt_seg_dist(p2, p1, q1), _pt_seg_dist(q2, p1, q1)))
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = (d1 * d1).sum(1), (d2 * d2).sum(1), (d2 * r).sum(1)
    c, b = (d1 * r).sum(1), (d1 * d2).sum(1)
    den = a * e - b * b
    with np.errstate(all='ignore'):
        s = (b * f - c * e) / den
        t = (b * s + f) / e
    ok = (den > 1e-12 * a * e) & (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)
    if ok.any():
        dd = np.linalg.norm((p1 + d1 * s[:, None]) - (p2 + d2 * t[:, None]), axis=1)
        best = np.where(ok, np.minimum(best, dd), best)
    return best


def _seg_hits_tri(p, q, A, B, C):
    """does segment pq cross the interior of triangle ABC (proper crossing), vectorised"""
    n = np.cross(B - A, C - A)
    dp, dq = ((p - A) * n).sum(1), ((q - A) * n).sum(1)
    opp = dp * dq < 0
    with np.errstate(all='ignore'):
        t = dp / (dp - dq)
    x = p + (q - p) * t[:, None]
    nn = (n * n).sum(1)

    def side(U, W):
        return (np.cross(W - U, x - U) * n).sum(1)
    inside = (side(A, B) >= 0) & (side(B, C) >= 0) & (side(C, A) >= 0) & (nn > 0)
    return opp & inside


def _exact_pairs(a, b, best):
    """exact distance over aligned triangle pairs a[i], b[i] (n,3,3): (crossed, min(best, min distance)).
    Edge-triangle crossings both ways, then vertex-triangle and edge-edge minima."""
    for (X, Y) in ((a, b), (b, a)):
        for e in ((0, 1), (1, 2), (2, 0)):
            if _seg_hits_tri(X[:, e[0]], X[:, e[1]], Y[:, 0], Y[:, 1], Y[:, 2]).any():
                return True, 0.0
    for (X, Y) in ((a, b), (b, a)):
        for k in range(3):
            cp = _closest_pt_tri(X[:, k], Y[:, 0], Y[:, 1], Y[:, 2])
            best = min(best, float(np.linalg.norm(cp - X[:, k], axis=1).min()))
    for e1 in ((0, 1), (1, 2), (2, 0)):
        for e2 in ((0, 1), (1, 2), (2, 0)):
            d = _seg_seg_dist(a[:, e1[0]], a[:, e1[1]], b[:, e2[0]], b[:, e2[1]])
            best = min(best, float(d.min()))
    return False, best


DEPTH_VERTICES = 64     # at most this many vertices per mesh are tested for depth; any subset still gives a valid LOWER bound


def mesh_distance(M1, M2, upper=None, on_cross='raise', pair=None):
    """minimum distance between two triangle surfaces, >= 0. If the surfaces CROSS the distance is not defined as a non-negative
    number, and this function no longer pretends: on_cross='raise' (default) raises KinemPenetration naming `pair` and giving a LOWER
    bound on the depth; on_cross='zero' returns 0.0 and is for a caller that has written down why a crossing only needs to read as
    "not clear" (CCD: a crossing is contact and the decision is d <= tol). A 0.0 therefore never means "interpenetrating" unless the
    caller asked for it. Use mesh_signed_distance to read the depth. One mesh wholly INSIDE the other has no surface crossing, but it
    is the same failure and is treated the same way (raise, or 0.0 under on_cross='zero')."""
    if on_cross not in ('raise', 'zero'):
        raise KinemError("on_cross must be 'raise' or 'zero', not %r" % (on_cross,))
    with np.errstate(all='ignore'):
        d, crossed = _mesh_dist_x(M1, M2, upper)
        contained = (not crossed) and _contained(M1, M2)     # containment is a crossing-class event with no crossing: same refusal
        if contained:
            d, crossed = 0.0, True
    if crossed and on_cross == 'raise':
        lb = _depth_lower_bound(M1, M2)
        raise KinemPenetration('meshes %s%s: penetration depth is AT LEAST %.6g (a lower bound, not the depth); '
                               "pass on_cross='zero' to read 0.0 on purpose, or use mesh_signed_distance"
                               % ('lie one inside the other' if contained else 'cross', '' if pair is None else ' for pair %r' % (pair,), lb), lb, pair)
    return d


def mesh_signed_distance(M1, M2, upper=None):
    """(d, crossed). Clear: crossed False, d > 0 the exact minimum distance. Penetrating (surfaces cross, or one mesh wholly inside
    the other): crossed True and d = -L where L is a LOWER bound on the penetration depth, so the true depth is AT LEAST |d|.
    Why a lower bound: L is the largest distance, over tested vertices of one mesh lying inside the other, from that vertex to the
    other surface; a vertex must travel at least that far to leave, so any translation that separates the bodies is at least L. It is
    NOT the depth (the true minimum separating translation can be larger) and must be printed as 'at least'. L = 0 is possible
    when the crossing only touches (no vertex is strictly inside); crossed still says so."""
    with np.errstate(all='ignore'):
        d, crossed = _mesh_dist_x(M1, M2, upper)
        if not crossed and _contained(M1, M2):
            crossed = True
        if not crossed:
            return d, False
        return -_depth_lower_bound(M1, M2), True


def _depth_lower_bound(M1, M2):
    best = 0.0
    for (A, B) in ((M1, M2), (M2, M1)):
        V = A[0]
        idx = np.unique(np.linspace(0, len(V) - 1, min(len(V), DEPTH_VERTICES)).astype(int))
        T = B[0][B[1]]
        for i in idx:
            p = V[i]
            if not _inside_vote(B, p):
                continue
            step = 200000
            m = np.inf
            for s0 in range(0, len(T), step):
                t = T[s0:s0 + step]
                P = np.repeat(p[None], len(t), 0)
                cp = _closest_pt_tri(P, t[:, 0], t[:, 1], t[:, 2])
                m = min(m, float(np.linalg.norm(cp - P, axis=1).min()))
            best = max(best, m)
    return best


def _mesh_dist_x(M1, M2, upper=None):
    """(distance, crossed): minimum distance between two triangle surfaces, 0.0 with crossed True when they cross. Exact (vertex-triangle and edge-edge minima, plus
    edge-triangle crossing). Candidate triangle pairs are culled by bounding box gap against an upper bound from vertex pairs,
    so the cull cannot discard the pair that holds the minimum."""
    V1, F1 = M1
    V2, F2 = M2
    ub = cKDTree(V2).query(V1)[0].min()
    ub = min(ub, cKDTree(V1).query(V2)[0].min())
    if upper is not None:
        ub = min(ub, upper)
    ub = ub * (1 + 1e-9) + 1e-12
    T1, T2 = V1[F1], V2[F2]
    lo1, hi1 = T1.min(1), T1.max(1)
    lo2, hi2 = T2.min(1), T2.max(1)
    # candidate pairs by a box-gap grid hash would be faster; chunked broadcast is enough at these sizes
    best = ub
    crossed = False
    step = max(1, int(2_000_000 // max(len(F2), 1)))
    for s in range(0, len(F1), step):
        sl = slice(s, s + step)
        gap = np.maximum(np.maximum(lo2[None] - hi1[sl][:, None], lo1[sl][:, None] - hi2[None]), 0)
        g = np.linalg.norm(gap, axis=2)
        ii, jj = np.nonzero(g <= best)
        if len(ii) == 0:
            continue
        ii = ii + s
        a, b = T1[ii], T2[jj]
        crossed, best = _exact_pairs(a, b, best)
        if crossed:
            return 0.0, True
    return float(best), False


# ------------------------------------------------------------------------------------------------ sphere tree (rigid-invariant)
LEAF = 12


class SphereTree:
    """Median-split hierarchy over the triangles of a body in its REST frame. A node is a bounding sphere (centre, radius); a rigid
    motion moves the centre and leaves the radius, so the tree is built ONCE per body and posed by transforming centres only."""

    def __init__(self, V, F, leaf=LEAF):
        V = np.asarray(V, float)
        T = V[F]
        cen = T.mean(1)
        order = np.arange(len(F))
        C, R, Lc, Rc, S, E = [], [], [], [], [], []
        stack = [(0, len(F), -1, 0)]
        self.order = order
        while stack:
            s0, s1, parent, side = stack.pop()
            idx = order[s0:s1]
            pts = T[idx].reshape(-1, 3)
            lo, hi = pts.min(0), pts.max(0)
            c = (lo + hi) / 2
            r = float(np.linalg.norm(pts - c, axis=1).max())
            me = len(C)
            C.append(c); R.append(r); Lc.append(-1); Rc.append(-1); S.append(s0); E.append(s1)
            if parent >= 0:
                (Lc if side == 0 else Rc)[parent] = me
            if s1 - s0 > leaf:
                ax = int(np.argmax(cen[idx].max(0) - cen[idx].min(0)))
                o = np.argsort(cen[idx][:, ax], kind='stable')
                order[s0:s1] = idx[o]
                m = (s0 + s1) // 2
                stack.append((s0, m, me, 0))
                stack.append((m, s1, me, 1))
        self.c, self.r = np.array(C), np.array(R)
        self.l, self.rt = np.array(Lc), np.array(Rc)
        self.s, self.e = np.array(S), np.array(E)
        self.V, self.F = V, np.asarray(F)

    def leaf_tris(self, nodes):
        return np.concatenate([self.order[s:e] for s, e in zip(self.s[nodes], self.e[nodes])]) if len(nodes) else np.zeros(0, int)


def tree_distance(t1, P1, t2, P2, upper=None, batch=400000, rel=0.0, on_cross='raise', pair=None):
    """minimum distance between posed bodies via dual traversal of their sphere trees. A crossing is refused, not clamped: on_cross=
    'raise' (default) raises KinemPenetration with a lower bound on the depth (and also refuses one body wholly inside the other);
    on_cross='zero' returns 0.0 on a SURFACE crossing and is for the CCD hot loop, where a crossing is contact and the decision is
    d <= tol (containment is not tested there: ccd_pair tests it once at t = 0). A node pair is discarded
    only when its sphere lower bound exceeds the best exact distance found, so the minimum cannot be discarded. rel = 0 is exact.
    rel > 0 discards pairs whose bound times (1 + rel) exceeds the best, and returns best / (1 + rel): a LOWER bound on the true
    distance (the true value lies in [that, best]). Far pairs get cheap; a caller that needs the exact value near contact asks again."""
    if on_cross not in ('raise', 'zero'):
        raise KinemError("on_cross must be 'raise' or 'zero', not %r" % (on_cross,))
    with np.errstate(all='ignore'):
        d, crossed = _tree_distance(t1, P1, t2, P2, upper, batch, rel)
        if on_cross == 'zero':
            return d
        M1 = (t1.V @ P1[:3, :3].T + P1[:3, 3], t1.F)
        M2 = (t2.V @ P2[:3, :3].T + P2[:3, 3], t2.F)
        contained = (not crossed) and _contained(M1, M2)
    if crossed or contained:
        lb = _depth_lower_bound(M1, M2)
        raise KinemPenetration('meshes %s%s: penetration depth is AT LEAST %.6g (a lower bound, not the depth); '
                               "pass on_cross='zero' to read 0.0 on purpose"
                               % ('lie one inside the other' if contained else 'cross', '' if pair is None else ' for pair %r' % (pair,), lb), lb, pair)
    return d


def _tree_distance(t1, P1, t2, P2, upper, batch, rel):
    c1 = t1.c @ P1[:3, :3].T + P1[:3, 3]
    c2 = t2.c @ P2[:3, :3].T + P2[:3, 3]
    # triangle soups, posed lazily per leaf pair batch
    def tris(t, P, ids):
        return t.V[t.F[ids]] @ P[:3, :3].T + P[:3, 3]
    best = np.inf if upper is None else float(upper)
    # vertex-sample upper bound: vertices lie ON the surfaces, so any vertex-vertex distance bounds the surface distance from above
    sa = t1.V[::max(1, len(t1.V) // 4000)] @ P1[:3, :3].T + P1[:3, 3]
    sb = t2.V[::max(1, len(t2.V) // 4000)] @ P2[:3, :3].T + P2[:3, 3]
    best = min(best, float(cKDTree(sb).query(sa)[0].min()) * (1 + 1e-9) + 1e-12)
    # greedy descent for a first upper bound
    i = j = 0
    while t1.l[i] >= 0 or t2.l[j] >= 0:
        cand = []
        for a in ([t1.l[i], t1.rt[i]] if t1.l[i] >= 0 else [i]):
            for b in ([t2.l[j], t2.rt[j]] if t2.l[j] >= 0 else [j]):
                cand.append((np.linalg.norm(c1[a] - c2[b]), a, b))
        _, i, j = min(cand)
    ia, ib = t1.order[t1.s[i]:t1.e[i]], t2.order[t2.s[j]:t2.e[j]]
    A, B = tris(t1, P1, ia), tris(t2, P2, ib)
    ga, gb = np.repeat(np.arange(len(ia)), len(ib)), np.tile(np.arange(len(ib)), len(ia))
    crossed, best = _exact_pairs(A[ga], B[gb], best)
    if crossed:
        return 0.0, True
    pi, pj = np.array([0]), np.array([0])
    while len(pi):
        lb = np.linalg.norm(c1[pi] - c2[pj], axis=1) - t1.r[pi] - t2.r[pj]
        keep = lb * (1 + rel) <= best
        pi, pj, lb = pi[keep], pj[keep], lb[keep]
        if not len(pi):
            break
        leaf1, leaf2 = t1.l[pi] < 0, t2.l[pj] < 0
        both = leaf1 & leaf2
        if both.any():
            li, lj = pi[both], pj[both]
            o = np.argsort(lb[both])
            li, lj = li[o], lj[o]
            for k0 in range(0, len(li), 2000):
                # re-prune with the improving best before each batch
                bb = np.linalg.norm(c1[li[k0:k0 + 2000]] - c2[lj[k0:k0 + 2000]], axis=1) - t1.r[li[k0:k0 + 2000]] - t2.r[lj[k0:k0 + 2000]]
                sel = bb * (1 + rel) <= best
                if not sel.any():
                    break
                ci, cj = li[k0:k0 + 2000][sel], lj[k0:k0 + 2000][sel]
                ta = [np.arange(t1.s[x], t1.e[x]) for x in ci]
                tb = [np.arange(t2.s[x], t2.e[x]) for x in cj]
                ra = np.concatenate([np.repeat(x, len(y)) for x, y in zip(ta, tb)])
                rb = np.concatenate([np.tile(y, len(x)) for x, y in zip(ta, tb)])
                A, B = tris(t1, P1, t1.order[ra]), tris(t2, P2, t2.order[rb])
                crossed, best = _exact_pairs(A, B, best)
                if crossed:
                    return 0.0, True
        rest = ~both
        pi, pj = pi[rest], pj[rest]
        if not len(pi):
            break
        # split the node with the larger radius that is not a leaf
        l1, l2 = t1.l[pi] < 0, t2.l[pj] < 0
        split1 = (~l1) & (l2 | (t1.r[pi] >= t2.r[pj]))
        ni, nj = [], []
        a = pi[split1]; b = pj[split1]
        ni += [t1.l[a], t1.rt[a]]; nj += [b, b]
        a = pi[~split1]; b = pj[~split1]
        ni += [a, a]; nj += [t2.l[b], t2.rt[b]]
        pi, pj = np.concatenate(ni), np.concatenate(nj)
    return float(best) / (1 + rel), False



def _inside_vote(M, p):
    """is point p inside the closed mesh M? parity ray cast, own implementation, 3 directions voted"""
    V, F = M
    T = V[F]
    votes = 0
    for d in (np.array([0.5773, 0.4811, 0.6561]), np.array([-0.3, 0.9, 0.31]), np.array([0.2, -0.35, 0.91])):
        d = d / np.linalg.norm(d)
        A, B, C = T[:, 0], T[:, 1], T[:, 2]
        e1, e2 = B - A, C - A
        h = np.cross(d, e2)
        a = (e1 * h).sum(1)
        with np.errstate(all='ignore'):
            f = 1 / a
            s = p - A
            u = f * (s * h).sum(1)
            qv = np.cross(s, e1)
            v = f * (d * qv).sum(1)
            t = f * (e2 * qv).sum(1)
        hit = (np.abs(a) > 1e-14) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
        votes += int(hit.sum() % 2 == 1)
    return votes >= 2


def _contained(M1, M2):
    """one vertex of M1 inside closed M2, or one of M2 inside M1"""
    return _inside_vote(M2, M1[0][0]) or _inside_vote(M1, M2[0][0])


# ------------------------------------------------------------------------------------------------ profile certificate
PROFILE_PAIRS = 60_000_000      # triangle-pair budget for the detailed profile bound; above it the bound is not attempted


def _tri_boxes_rot(T, o, a):
    """per-triangle box in (rho, z) about the axis line (o, a): rho = distance to the axis, z = height along it. rho_min is a LOWER
    bound (0 if the projected triangle covers the axis, else the distance from the axis to the projected triangle's edges)."""
    a = np.asarray(a, float)
    h = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0.0, 1, 0])
    u = np.cross(h, a); u /= np.linalg.norm(u)
    v = np.cross(a, u)
    X = T - o
    z = X @ a
    x2, y2 = X @ u, X @ v
    rho = np.hypot(x2, y2)
    zmin, zmax = z.min(1), z.max(1)
    rmax = rho.max(1)
    # distance from the origin to the 2D triangle (x2, y2)
    P = np.stack([x2, y2], -1)
    rmin = np.full(len(T), np.inf)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        A_, B_ = P[:, i], P[:, j]
        d = B_ - A_
        with np.errstate(all='ignore'):
            t = np.clip(-(A_ * d).sum(1) / (d * d).sum(1), 0, 1)
        t = np.nan_to_num(t)
        rmin = np.minimum(rmin, np.linalg.norm(A_ + d * t[:, None], axis=1))
    c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    s0 = (P[:, 1, 0] - P[:, 0, 0]) * (0 - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (0 - P[:, 0, 0])
    s1 = (P[:, 2, 0] - P[:, 1, 0]) * (0 - P[:, 1, 1]) - (P[:, 2, 1] - P[:, 1, 1]) * (0 - P[:, 1, 0])
    s2 = (P[:, 0, 0] - P[:, 2, 0]) * (0 - P[:, 2, 1]) - (P[:, 0, 1] - P[:, 2, 1]) * (0 - P[:, 2, 0])
    cover = ((s0 >= 0) & (s1 >= 0) & (s2 >= 0)) | ((s0 <= 0) & (s1 <= 0) & (s2 <= 0))
    rmin = np.where(cover, 0.0, rmin)
    return np.stack([rmin, zmin], 1), np.stack([rmax, zmax], 1)


def _tri_boxes_perp(T, a):
    """per-triangle box of the projection onto the plane perpendicular to axis a"""
    a = np.asarray(a, float)
    h = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0.0, 1, 0])
    u = np.cross(h, a); u /= np.linalg.norm(u)
    v = np.cross(a, u)
    x2, y2 = T @ u, T @ v
    return np.stack([x2.min(1), y2.min(1)], 1), np.stack([x2.max(1), y2.max(1)], 1)


def _box_gap_min(lo1, hi1, lo2, hi2, stop_below=None):
    """minimum over all box pairs of the Euclidean gap between boxes; a lower bound of the distance between the point sets"""
    best = np.inf
    # whole-body boxes first: one comparison settles a far pair
    g = np.maximum(np.maximum(lo2.min(0) - hi1.max(0), lo1.min(0) - hi2.max(0)), 0)
    whole = float(np.linalg.norm(g))
    if stop_below is not None and whole >= stop_below:
        return whole
    if len(lo1) * len(lo2) > PROFILE_PAIRS:
        return whole
    step = max(1, int(3_000_000 // max(len(lo2), 1)))
    for s0 in range(0, len(lo1), step):
        gp = np.maximum(np.maximum(lo2[None] - hi1[s0:s0 + step][:, None], lo1[s0:s0 + step][:, None] - hi2[None]), 0)
        best = min(best, float(np.sqrt((gp * gp).sum(2)).min()))
        if stop_below is not None and best < stop_below:
            return best                  # cannot certify; the caller falls back to advancement
    return max(best, whole)


def profile_bound(asm, a, b, q0, q1, stop_below=None):
    """A lower bound on the distance between bodies a and b at EVERY pose of the segment q0 -> q1, in one shot, or None when the
    segment is not of the one case this covers: the relative motion is a single rotation about one fixed axis (or a single
    translation along one fixed axis).
      rotation: a point at (rho, z) about the axis, turned by any angle, stays at the same (rho, z), and its distance to a point
        (rho', z') is sqrt(dz^2 + rho^2 + rho'^2 - 2 rho rho' cos(dphi)) >= sqrt(dz^2 + (rho - rho')^2). So the distance in the
        (rho, z) half-plane bounds the distance at ANY angle, however large the turn. Per-triangle (rho, z) boxes, never smaller than
        the triangle's true extent, give the bound.
      translation: the distance is at least the distance between the projections on the plane perpendicular to the axis.
    This is why a swivel seat over a column rod, or a wheel on its axle, certifies in one step instead of 640: the gap those pairs keep is
    exactly the gap in the profile."""
    Fa, Fb = asm.q_full(asm.limit_check(q0)[0]), asm.q_full(asm.limit_check(q1)[0])
    ca, cb = set(asm.chain(a)), set(asm.chain(b))
    moving = [n for n in (ca ^ cb) if abs(Fb[n] - Fa[n]) > 0.0]
    if len(moving) != 1:
        return None
    jn = moving[0]
    j = asm.joints[jn]
    # world poses at the start of the segment; the axis is fixed in the parent of j, which does not move relative to either body but a
    P = {asm.root: np.eye(4)}
    for n in asm._order:
        jj = asm.joints[n]
        P[jj.child] = P[jj.parent] @ jj.motion(Fa[n])
    o = apply(P[j.parent], j.origin[None])[0]
    ax = P[j.parent][:3, :3] @ j.axis
    ta = apply(P[a], asm.bodies[a][0])[asm.bodies[a][1]]
    tb = apply(P[b], asm.bodies[b][0])[asm.bodies[b][1]]
    if j.kind in ('revolute', 'continuous'):
        l1, h1 = _tri_boxes_rot(ta, o, ax)
        l2, h2 = _tri_boxes_rot(tb, o, ax)
    elif j.kind == 'prismatic':
        l1, h1 = _tri_boxes_perp(ta, ax)
        l2, h2 = _tri_boxes_perp(tb, ax)
    else:
        return None
    return _box_gap_min(l1, h1, l2, h2, stop_below)



# ------------------------------------------------------------------------------------------------ CCD
FAR_REL, NEAR = 0.25, 8.0    # relative slack for far pairs; exact below NEAR x tol
BRUTE_PAIRS = 60000   # triangle-pair count below which brute force is used
SETTLE = 1e-3     # contact means distance <= tol * (1 + SETTLE): a pair grazing at exactly tol would otherwise advance forever in steps of ~0


def ccd_pair(asm, a, b, q0, q1, tol=1e-4, max_iter=100000, stop='raise', use_profile=True):
    """first contact of bodies a and b along q0 -> q1 (dicts of free joints). Returns a dict:
       hit (bool), t (first time with distance <= tol, or None), distance (at t if hit; certified lower bound on the min
       distance over [0,1] if not), iterations, status in {'contact', 'clear', 'start_contact', 'contained'}."""
    qa, ca = asm.limit_check(q0, stop)
    qb, cb = asm.limit_check(q1, stop)
    Fa, Fb = asm.q_full(qa), asm.q_full(qb)
    dq = {n: Fb[n] - Fa[n] for n in Fa}
    S = asm.speed_bound(a, b, dq)

    def poses(t):
        q = {n: Fa[n] + t * dq[n] for n in Fa}
        P = {asm.root: np.eye(4)}
        for n in asm._order:
            j = asm.joints[n]
            P[j.child] = P[j.parent] @ j.motion(q[n])
        return P[a], P[b]

    ta, tb = asm.tree(a), asm.tree(b)

    small = len(asm.bodies[a][1]) * len(asm.bodies[b][1]) <= BRUTE_PAIRS

    def dist(t):
        Pa, Pb = poses(t)
        if small:      # the tree's per-call overhead loses to brute force on tiny bodies; both are exact and agree (test_kinem1 G)
            # on_cross='zero' ON PURPOSE: in CCD a crossing is contact, and the decision is d <= tol, so 0.0 is the right reading here
            return mesh_distance((apply(Pa, asm.bodies[a][0]), asm.bodies[a][1]), (apply(Pb, asm.bodies[b][0]), asm.bodies[b][1]), on_cross='zero')
        d = tree_distance(ta, Pa, tb, Pb, rel=FAR_REL, on_cross='zero')      # on_cross='zero' on purpose (see ccd_pair small path); a lower bound: sound for the advancement step
        if d <= NEAR * tol:
            d = tree_distance(ta, Pa, tb, Pb, on_cross='zero')               # near contact the decision needs the exact value
        return d

    if use_profile:
        pb = profile_bound(asm, a, b, q0, q1, stop_below=tol * (1 + SETTLE) * 1.0000001)
        if pb is not None and pb >= tol * (1 + SETTLE) * 1.0000001:
            Pa, Pb = poses(0.0)
            M1, M2 = (apply(Pa, asm.bodies[a][0]), asm.bodies[a][1]), (apply(Pb, asm.bodies[b][0]), asm.bodies[b][1])
            if _contained(M1, M2):          # surfaces never touch, so containment cannot change along the segment
                return dict(hit=True, t=0.0, distance=0.0, iterations=0, status='contained', speed_bound=S)
            return dict(hit=False, t=None, distance=pb, iterations=0, status='clear', speed_bound=S, certificate='profile')
    t, it = 0.0, 0
    Pa, Pb = poses(0.0)
    M1, M2 = (apply(Pa, asm.bodies[a][0]), asm.bodies[a][1]), (apply(Pb, asm.bodies[b][0]), asm.bodies[b][1])
    if dist(0.0) > 0 and _contained(M1, M2):
        return dict(hit=True, t=0.0, distance=0.0, iterations=0, status='contained', speed_bound=S)
    mind = np.inf
    while True:
        it += 1
        d = dist(t)
        if it == 1:
            if d <= tol:
                return dict(hit=True, t=0.0, distance=d, iterations=1, status='start_contact', speed_bound=S)
        if d <= tol * (1 + SETTLE):
            return dict(hit=True, t=t, distance=d, iterations=it, status='contact', speed_bound=S)
        if S <= 0:
            return dict(hit=False, t=None, distance=d, iterations=it, status='clear', speed_bound=S)
        # over the remaining motion the gap cannot close faster than S per unit t
        mind = min(mind, d)
        dt = (d - tol) / S
        t += dt
        if t >= 1.0:
            # last interval: certified gap >= d - S*(1 - t_prev) >= tol, so the end is never reached with a closing gap
            return dict(hit=False, t=None, distance=max(tol, d - S * dt), iterations=it, status='clear', speed_bound=S)
        if it >= max_iter:
            raise KinemError('ccd did not finish in %d iterations (pair %s,%s, t=%g, d=%g): refusing to call it clear' % (it, a, b, t, d))


def ccd(asm, pairs, q0, q1, tol=1e-4, stop='raise', use_profile=True):
    """first contact per pair along one straight joint-space segment. pairs: list of (a, b). Returns {(a,b): result}"""
    asm.check_connected()
    return {(a, b): ccd_pair(asm, a, b, q0, q1, tol=tol, stop=stop, use_profile=use_profile) for (a, b) in pairs}


def ccd_path(asm, pairs, qs, tol=1e-4, stop='raise', use_profile=True):
    """a driver path (list of q-dicts, e.g. from drive()) = several segments. A pair is clear only if every segment is clear."""
    out = {p: dict(hit=False, t=None, segment=None, distance=np.inf, status='clear', iterations=0, certificate=None) for p in pairs}
    for s in range(len(qs) - 1):
        todo = [p for p in pairs if not out[p]['hit']]
        if s > 0:
            # a pair with no relative motion on this segment keeps the gap it had at the start of the path (checked on segment 0)
            Fa_, Fb_ = asm.q_full(asm.limit_check(qs[s])[0]), asm.q_full(asm.limit_check(qs[s + 1])[0])
            dq_ = {n: Fb_[n] - Fa_[n] for n in Fa_}
            todo = [p for p in todo if asm.speed_bound(p[0], p[1], dq_) > 0.0]
        r = ccd(asm, todo, qs[s], qs[s + 1], tol=tol, stop=stop, use_profile=use_profile)
        for p, v in r.items():
            if v['hit']:
                out[p] = dict(v, segment=s, t_global=(s + v['t']) / (len(qs) - 1))
            else:
                out[p]['distance'] = min(out[p]['distance'], v['distance'])
                # additive only: carry the diagnostic from the segment that actually evaluated the pair. A pair with no relative
                # motion on a later segment is skipped, so its count comes from segment 0 alone - not the same claim as a bound.
                out[p]['iterations'] = out[p]['iterations'] + int(v.get('iterations', 0))
                if out[p]['certificate'] is None:
                    out[p]['certificate'] = v.get('certificate')
    return out
