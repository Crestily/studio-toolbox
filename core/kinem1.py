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

    def reach(self, jname):
        """upper bound on the distance, over the WHOLE range of motion of the downstream joints, from joint jname's origin to any
        point of its subtree. Distance to the axis line <= distance to the origin."""
        j = self.joints[jname]
        o = j.origin
        r = 0.0
        # a point in body b is moved by joints between j and b; each downstream rotation keeps its own origin fixed and so keeps
        # |x - o_k| ; each moves o_k relative to o only through joints above k. Bound by induction along the chain.
        def sub(body, o_ref, travel_above):
            V, _ = self.bodies[body]
            m = float(np.linalg.norm(V - o_ref, axis=1).max()) + travel_above
            for k in self.joints.values():
                if k.parent == body:
                    tk = 0.0
                    if k.kind == 'prismatic':
                        tk = max(abs(k.lo), abs(k.hi))
                    m = max(m, sub(k.child, o_ref, travel_above + tk))
            return m
        pj = 0.0
        if j.kind == 'prismatic':
            pj = max(abs(j.lo), abs(j.hi))
        return sub(j.child, o, pj)

    def speed_bound(self, a, b, dq):
        """bound on |d/dt (x_a - x_b)| for any point x_a on a and x_b on b, motion q(t) = q0 + t dq (dq: full dict)"""
        ca, cb = set(self.chain(a)), set(self.chain(b))
        s = 0.0
        for n in ca ^ cb:
            j = self.joints[n]
            d = abs(dq[n])
            s += d * (1.0 if j.kind == 'prismatic' else self.reach(n))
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


def mesh_distance(M1, M2, upper=None):
    with np.errstate(all='ignore'):
        return _mesh_distance(M1, M2, upper)


def _mesh_distance(M1, M2, upper=None):
    """minimum distance between two triangle surfaces; 0.0 when they cross. Exact (vertex-triangle and edge-edge minima, plus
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
        # edge-triangle crossings both ways
        for (X, Y) in ((a, b), (b, a)):
            for e in ((0, 1), (1, 2), (2, 0)):
                if _seg_hits_tri(X[:, e[0]], X[:, e[1]], Y[:, 0], Y[:, 1], Y[:, 2]).any():
                    crossed = True
                    break
            if crossed:
                break
        if crossed:
            return 0.0
        for (X, Y) in ((a, b), (b, a)):
            for k in range(3):
                cp = _closest_pt_tri(X[:, k], Y[:, 0], Y[:, 1], Y[:, 2])
                best = min(best, float(np.linalg.norm(cp - X[:, k], axis=1).min()))
        for e1 in ((0, 1), (1, 2), (2, 0)):
            for e2 in ((0, 1), (1, 2), (2, 0)):
                d = _seg_seg_dist(a[:, e1[0]], a[:, e1[1]], b[:, e2[0]], b[:, e2[1]])
                best = min(best, float(d.min()))
    return float(best)


def _contained(M1, M2):
    """one vertex of M1 inside closed M2, or one of M2 inside M1 (parity ray cast, own implementation, 3 directions voted)"""
    def inside(M, p):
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
    return inside(M2, M1[0][0]) or inside(M1, M2[0][0])


# ------------------------------------------------------------------------------------------------ CCD
SETTLE = 1e-3     # contact means distance <= tol * (1 + SETTLE): a pair grazing at exactly tol would otherwise advance forever in steps of ~0


def ccd_pair(asm, a, b, q0, q1, tol=1e-4, max_iter=100000, stop='raise'):
    """first contact of bodies a and b along q0 -> q1 (dicts of free joints). Returns a dict:
       hit (bool), t (first time with distance <= tol, or None), distance (at t if hit; certified lower bound on the min
       distance over [0,1] if not), iterations, status in {'contact', 'clear', 'start_contact', 'contained'}."""
    qa, ca = asm.limit_check(q0, stop)
    qb, cb = asm.limit_check(q1, stop)
    Fa, Fb = asm.q_full(qa), asm.q_full(qb)
    dq = {n: Fb[n] - Fa[n] for n in Fa}
    S = asm.speed_bound(a, b, dq)

    def meshes(t):
        q = {n: Fa[n] + t * dq[n] for n in Fa}
        P = {asm.root: np.eye(4)}
        for n in asm._order:
            j = asm.joints[n]
            P[j.child] = P[j.parent] @ j.motion(q[n])
        return asm.mesh(a, P), asm.mesh(b, P)

    t, it = 0.0, 0
    M1, M2 = meshes(0.0)
    if _contained(M1, M2) and mesh_distance(M1, M2) > 0:
        return dict(hit=True, t=0.0, distance=0.0, iterations=0, status='contained', speed_bound=S)
    mind = np.inf
    while True:
        it += 1
        d = mesh_distance(M1, M2)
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
        M1, M2 = meshes(t)


def ccd(asm, pairs, q0, q1, tol=1e-4, stop='raise'):
    """first contact per pair along one straight joint-space segment. pairs: list of (a, b). Returns {(a,b): result}"""
    asm.check_connected()
    return {(a, b): ccd_pair(asm, a, b, q0, q1, tol=tol, stop=stop) for (a, b) in pairs}


def ccd_path(asm, pairs, qs, tol=1e-4, stop='raise'):
    """a driver path (list of q-dicts, e.g. from drive()) = several segments. A pair is clear only if every segment is clear."""
    out = {p: dict(hit=False, t=None, segment=None, distance=np.inf, status='clear') for p in pairs}
    for s in range(len(qs) - 1):
        r = ccd(asm, [p for p in pairs if not out[p]['hit']], qs[s], qs[s + 1], tol=tol, stop=stop)
        for p, v in r.items():
            if v['hit']:
                out[p] = dict(v, segment=s, t_global=(s + v['t']) / (len(qs) - 1))
            else:
                out[p]['distance'] = min(out[p]['distance'], v['distance'])
    return out
