"""freeform1 - freeform surface construction with MEASURED continuity (capability 1 of the six).

FAMILY CHOSEN FIRST: tensor-product NURBS with exact derivatives. Why this one and not Coons or Gordon first: Coons, Gordon
and multi-rail loft all END as a tensor-product surface (or are evaluated against one), and G1/G2 is a statement about
first and second derivatives at a shared boundary. A surface that can only be sampled, never differentiated, cannot be
measured for continuity, so the evaluator with analytic derivatives (and the fundamental forms on top of it) is the layer
everything else stands on. surf1.nurbs_point is point-only; this module does not replace it, it adds what it lacks.

WHAT IS HERE
  NurbsSurface            net, weights, knots, degrees; point, derivatives to order 2 (rational quotient rule), fundamental
                          forms, normal, shape operator, principal curvatures, grid mesh, a kernel1.Surface adapter
  interpolate_grid        global interpolation of a point grid (chord-length parameters, averaged knots)
  coons_patch             bilinearly blended Coons patch from four boundary curves, fitted to a NurbsSurface WITH the fit
                          error reported (a Coons patch is a rule, not a net)
  continue_surface        build a neighbour whose first rows are CONSTRAINED by an edge of an existing surface:
                          order 0 (G0), 1 (G1, free scale alpha), 2 (G2, same alpha) - the join is built, not hoped for
  measure_join            the instrument: G0 gap, normal angle (G1) and shape-operator difference (G2) along a shared edge,
                          at stations the caller does not choose the constraint rows for
  curvature_report        principal curvatures and Gaussian curvature on a grid: "two-directional curvature" as a number

NOTHING HERE KNOWS AN OBJECT. A scene supplies control nets; no function names a chair.

HONEST LIMITS (in code, not in prose): continue_surface uses ONE scalar alpha per join (constant cross-scale along the
edge) and the neighbour must share the edge's u-knots and degree. Variable-scale G1/G2 gluing (alpha(u)), G2 between
patches of different u-parameterisation, and T-junction / multi-patch vertex continuity are NOT implemented. Rows past the
constrained ones are free control points the caller supplies.
"""
import numpy as np

_LEDGER = {}


def _use(name):
    _LEDGER[name] = _LEDGER.get(name, 0) + 1


def ledger(reset=False):
    d = dict(sorted(_LEDGER.items()))
    if reset:
        _LEDGER.clear()
    return d


# ------------------------------------------------------------------ basis
def clamped_uniform(n_ctrl, p):
    if n_ctrl < p + 1:
        raise ValueError('freeform1: %d control points cannot carry degree %d' % (n_ctrl, p))
    return np.r_[np.zeros(p + 1), np.linspace(0, 1, n_ctrl - p + 1)[1:-1], np.ones(p + 1)]


def averaged_knots(params, p):
    n = len(params)
    inner = [np.mean(params[j:j + p]) for j in range(1, n - p)]
    return np.r_[np.zeros(p + 1), inner, np.ones(p + 1)]


def find_span(n, p, u, U):
    if u >= U[n + 1]:
        return n
    if u <= U[p]:
        return p
    return int(np.searchsorted(U, u, side='right') - 1)


def basis_ders(i, u, p, U, nd):
    """Piegl and Tiller A2.3: ders[k][j] = k-th derivative of N_{i-p+j,p} at u, k<=nd."""
    nd = min(nd, p)
    ndu = np.zeros((p + 1, p + 1)); ndu[0, 0] = 1.0
    left = np.zeros(p + 1); right = np.zeros(p + 1)
    for j in range(1, p + 1):
        left[j] = u - U[i + 1 - j]; right[j] = U[i + j] - u; saved = 0.0
        for r in range(j):
            ndu[j, r] = right[r + 1] + left[j - r]
            t = ndu[r, j - 1] / ndu[j, r]
            ndu[r, j] = saved + right[r + 1] * t
            saved = left[j - r] * t
        ndu[j, j] = saved
    ders = np.zeros((nd + 1, p + 1))
    for j in range(p + 1):
        ders[0, j] = ndu[j, p]
    a = np.zeros((2, p + 1))
    for r in range(p + 1):
        s1, s2 = 0, 1; a[0, 0] = 1.0
        for k in range(1, nd + 1):
            d = 0.0; rk = r - k; pk = p - k
            if r >= k:
                a[s2, 0] = a[s1, 0] / ndu[pk + 1, rk]
                d = a[s2, 0] * ndu[rk, pk]
            j1 = 1 if rk >= -1 else -rk
            j2 = k - 1 if r - 1 <= pk else p - r
            for j in range(j1, j2 + 1):
                a[s2, j] = (a[s1, j] - a[s1, j - 1]) / ndu[pk + 1, rk + j]
                d += a[s2, j] * ndu[rk + j, pk]
            if r <= pk:
                a[s2, k] = -a[s1, k - 1] / ndu[pk + 1, r]
                d += a[s2, k] * ndu[r, pk]
            ders[k, r] = d
            s1, s2 = s2, s1
    f = float(p)
    for k in range(1, nd + 1):
        ders[k] *= f
        f *= (p - k)
    return ders


def basis_matrix(params, n_ctrl, p, U):
    """Collocation matrix N[k, j] = N_{j,p}(params[k])."""
    N = np.zeros((len(params), n_ctrl))
    for k, t in enumerate(params):
        i = find_span(n_ctrl - 1, p, t, U)
        N[k, i - p:i + 1] = basis_ders(i, t, p, U, 0)[0]
    return N


# ------------------------------------------------------------------ surface
class NurbsSurface:
    """Tensor-product NURBS. P is (nu_ctrl, nv_ctrl, 3), W (nu_ctrl, nv_ctrl). u runs along axis 0 of P, v along axis 1."""

    def __init__(self, P, W=None, U=None, V=None, p=3, q=3, name='nurbs'):
        self.P = np.asarray(P, float)
        if self.P.ndim != 3 or self.P.shape[2] != 3:
            raise ValueError('freeform1: control net must be (nu, nv, 3)')
        self.W = np.ones(self.P.shape[:2]) if W is None else np.asarray(W, float)
        self.p, self.q = int(p), int(q)
        self.U = clamped_uniform(self.P.shape[0], self.p) if U is None else np.asarray(U, float)
        self.V = clamped_uniform(self.P.shape[1], self.q) if V is None else np.asarray(V, float)
        if len(self.U) != self.P.shape[0] + self.p + 1 or len(self.V) != self.P.shape[1] + self.q + 1:
            raise ValueError('freeform1: knot vector length does not match net and degree')
        if np.any(self.W <= 0):
            raise ValueError('freeform1: weights must be positive')
        self.name = name

    # -- evaluation
    def derivs(self, u, v):
        """S, Su, Sv, Suu, Suv, Svv at (u, v). Rational quotient rule on the homogeneous derivatives."""
        _use('NurbsSurface.derivs')
        p, q = self.p, self.q
        n, m = self.P.shape[0] - 1, self.P.shape[1] - 1
        iu, iv = find_span(n, p, u, self.U), find_span(m, q, v, self.V)
        Du = basis_ders(iu, u, p, self.U, 2); Dv = basis_ders(iv, v, q, self.V, 2)
        if Du.shape[0] < 3:
            Du = np.vstack([Du, np.zeros((3 - Du.shape[0], p + 1))])
        if Dv.shape[0] < 3:
            Dv = np.vstack([Dv, np.zeros((3 - Dv.shape[0], q + 1))])
        Pb = self.P[iu - p:iu + 1, iv - q:iv + 1]; Wb = self.W[iu - p:iu + 1, iv - q:iv + 1]
        PW = Pb * Wb[..., None]
        A = {}; w = {}
        for (a, b) in ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2)):
            c = Du[a][:, None] * Dv[b][None, :]
            A[(a, b)] = np.einsum('ij,ijk->k', c, PW)
            w[(a, b)] = float(np.sum(c * Wb))
        w00 = w[(0, 0)]
        S = A[(0, 0)] / w00
        Su = (A[(1, 0)] - w[(1, 0)] * S) / w00
        Sv = (A[(0, 1)] - w[(0, 1)] * S) / w00
        Suu = (A[(2, 0)] - 2 * w[(1, 0)] * Su - w[(2, 0)] * S) / w00
        Suv = (A[(1, 1)] - w[(1, 0)] * Sv - w[(0, 1)] * Su - w[(1, 1)] * S) / w00
        Svv = (A[(0, 2)] - 2 * w[(0, 1)] * Sv - w[(0, 2)] * S) / w00
        return S, Su, Sv, Suu, Suv, Svv

    def point(self, u, v):
        return self.derivs(u, v)[0]

    def forms(self, u, v):
        """First and second fundamental forms and the unit normal n = Su x Sv / |.|."""
        S, Su, Sv, Suu, Suv, Svv = self.derivs(u, v)
        c = np.cross(Su, Sv); nc = np.linalg.norm(c)
        if nc < 1e-12:
            raise ValueError('freeform1: degenerate point (Su x Sv = 0) at u=%.4f v=%.4f on %s' % (u, v, self.name))
        n = c / nc
        I = np.array([[Su @ Su, Su @ Sv], [Su @ Sv, Sv @ Sv]])
        II = np.array([[Suu @ n, Suv @ n], [Suv @ n, Svv @ n]])
        return S, Su, Sv, n, I, II

    def principal(self, u, v):
        """Principal curvatures (k1 >= k2), Gaussian K, mean H. Sign follows n = Su x Sv."""
        S, Su, Sv, n, I, II = self.forms(u, v)
        Sh = np.linalg.solve(I, II)
        ev = np.sort(np.linalg.eigvals(Sh).real)[::-1]
        return float(ev[0]), float(ev[1]), float(np.linalg.det(Sh)), float(np.trace(Sh) / 2)

    def shape_operator_frame(self, u, v, e1):
        """2x2 symmetric shape operator in the orthonormal tangent basis (e1, n x e1), e1 a unit tangent vector."""
        S, Su, Sv, n, I, II = self.forms(u, v)
        T = np.stack([Su, Sv], 1)
        e2 = np.cross(n, e1)
        cs = [np.linalg.lstsq(T, e, rcond=None)[0] for e in (e1, e2)]
        return np.array([[cs[i] @ II @ cs[j] for j in range(2)] for i in range(2)]), n

    def grid(self, nu=40, nv=40):
        us = np.linspace(self.U[self.p], self.U[-self.p - 1], nu)
        vs = np.linspace(self.V[self.q], self.V[-self.q - 1], nv)
        G = np.array([[self.point(a, b) for b in vs] for a in us])
        return G

    def grid_fast(self, nu, nv):
        """Vectorised tensor grid on the full domain: returns (us, vs, X[nu, nv, 3]). Same values as grid() to rounding."""
        us = np.linspace(self.U[self.p], self.U[-self.p - 1], nu); vs = np.linspace(self.V[self.q], self.V[-self.q - 1], nv)
        Nu = basis_matrix(us, self.P.shape[0], self.p, self.U); Nv = basis_matrix(vs, self.P.shape[1], self.q, self.V)
        PW = np.concatenate([self.P * self.W[..., None], self.W[..., None]], axis=2)
        H = np.einsum('ai,ijk,bj->abk', Nu, PW, Nv)
        return us, vs, H[..., :3] / H[..., 3:4]

    def mesh(self, nu=40, nv=40):
        G = self.grid(nu, nv); a, b = G.shape[:2]
        idx = np.arange(a * b).reshape(a, b)
        f1 = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:]], -1).reshape(-1, 3)
        f2 = np.stack([idx[:-1, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 3)
        return G.reshape(-1, 3), np.vstack([f1, f2])

    def edge(self, which, n=65):
        """Points along an iso-edge. which in 'v0','v1','u0','u1'."""
        t = np.linspace(0, 1, n)
        if which == 'v0': return np.array([self.point(a, self.V[self.q]) for a in t])
        if which == 'v1': return np.array([self.point(a, self.V[-self.q - 1]) for a in t])
        if which == 'u0': return np.array([self.point(self.U[self.p], a) for a in t])
        if which == 'u1': return np.array([self.point(self.U[-self.p - 1], a) for a in t])
        raise ValueError(which)

    def reversed_v(self):
        """Same surface, v running the other way. Needed to continue off a v0 edge."""
        V = 1.0 - self.V[::-1]
        return NurbsSurface(self.P[:, ::-1], self.W[:, ::-1], self.U, V, self.p, self.q, self.name + '~v')

    def swap_uv(self):
        """Same surface with u and v exchanged (normal flips). Lets a u-edge be treated as a v-edge by continue_surface and
        measure_join, which only know v-edges."""
        return NurbsSurface(self.P.transpose(1, 0, 2), self.W.T, self.V, self.U, self.q, self.p, self.name + '~T')

    def as_kernel_surface(self, nu=48, nv=48):
        """Adapter to kernel1.Surface on [0,1]^2 so frames, ribbons and sweeps can use it."""
        import kernel1
        u0, u1 = self.U[self.p], self.U[-self.p - 1]; v0, v1 = self.V[self.q], self.V[-self.q - 1]
        return kernel1.Surface(lambda u, v: self.point(u0 + (u1 - u0) * np.clip(u, 0, 1), v0 + (v1 - v0) * np.clip(v, 0, 1)),
                               nu=nu, nv=nv, name=self.name)


# ------------------------------------------------------------------ construction
def interpolate_grid(Q, p=3, q=3, name='interp', uniform=False):
    """Global tensor-product interpolation of an (r, s, 3) point grid. Chord-length parameters, averaged knots."""
    _use('interpolate_grid')
    Q = np.asarray(Q, float); r, s = Q.shape[:2]
    def chord(axis):
        d = np.linalg.norm(np.diff(Q, axis=axis), axis=2)
        cum = np.cumsum(d, axis=axis)
        tot = cum.take([-1], axis=axis)
        with np.errstate(invalid='ignore', divide='ignore'):
            t = np.where(tot > 0, cum / tot, 0.0)
        t = np.mean(t, axis=1 if axis == 0 else 0)
        return np.r_[0.0, t]
    ub = np.linspace(0, 1, r) if uniform else chord(0); vb = np.linspace(0, 1, s) if uniform else chord(1)
    ub[-1] = 1.0; vb[-1] = 1.0
    U = averaged_knots(ub, p); V = averaged_knots(vb, q)
    Nu = basis_matrix(ub, r, p, U); Nv = basis_matrix(vb, s, q, V)
    R = np.linalg.solve(Nu, Q.reshape(r, -1)).reshape(r, s, 3)
    Pn = np.linalg.solve(Nv, R.transpose(1, 0, 2).reshape(s, -1)).reshape(s, r, 3).transpose(1, 0, 2)
    S = NurbsSurface(Pn, None, U, V, p, q, name); S.params = (ub, vb)
    return S


def coons_patch(c0, c1, d0, d1, n=33, p=3, q=3, name='coons'):
    """Bilinearly blended Coons patch. Callables on [0,1]: c0(u)=S(u,0), c1(u)=S(u,1), d0(v)=S(0,v), d1(v)=S(1,v).
    Corners must agree. Returns (NurbsSurface fitted through an n x n grid of the Coons rule, fit report).
    The report measures the fit against the rule at points NOT used to build it."""
    _use('coons_patch')
    for a, b, nm in ((c0(0), d0(0), '00'), (c0(1), d1(0), '10'), (c1(0), d0(1), '01'), (c1(1), d1(1), '11')):
        if np.linalg.norm(np.asarray(a) - np.asarray(b)) > 1e-9:
            raise ValueError('freeform1.coons_patch: boundary curves disagree at corner %s by %.3g' % (nm, np.linalg.norm(np.asarray(a) - np.asarray(b))))
    def rule(u, v):
        c0u, c1u, d0v, d1v = map(np.asarray, (c0(u), c1(u), d0(v), d1(v)))
        P00, P10, P01, P11 = map(np.asarray, (c0(0), c0(1), c1(0), c1(1)))
        return ((1 - v) * c0u + v * c1u + (1 - u) * d0v + u * d1v
                - ((1 - u) * (1 - v) * P00 + u * (1 - v) * P10 + (1 - u) * v * P01 + u * v * P11))
    t = np.linspace(0, 1, n)
    Q = np.array([[rule(a, b) for b in t] for a in t])
    S = interpolate_grid(Q, p, q, name, uniform=True)
    rng = np.random.default_rng(7)
    pts = rng.uniform(0.02, 0.98, (200, 2))      # unseen: the grid is on multiples of 1/(n-1), uniform parameters
    d = np.array([np.linalg.norm(S.point(a, b) - rule(a, b)) for a, b in pts])
    rep = dict(n=n, off_surface_max=float(d.max()), off_surface_mean=float(d.mean()), probes=len(pts))
    return S, rep


def _end_row_derivs(Prow, V, q):
    """First and second v-derivative of a clamped curve-of-rows at v=0, from control rows Prow[0..2] and knots V."""
    d1 = q / (V[q + 1] - V[1]) * (Prow[1] - Prow[0])
    d1b = q / (V[q + 2] - V[2]) * (Prow[2] - Prow[1])
    d2 = (q - 1) / (V[q + 1] - V[2]) * (d1b - d1)
    return d1, d2


def continue_surface(A, edge, alpha, order, far_rows, q=3, V=None, name='cont'):
    """Build a neighbour B of A across an A edge, with the continuity BUILT IN.

    edge   'v1' (A's v=1 end) or 'v0' (A's start; internally A is reversed, B is built off the reversed copy's end).
    alpha  cross-scale: B's v-derivative at the join = alpha * A's outward v-derivative (alpha is the parameter-speed ratio;
           alpha = 1 with equal knot spans is parametric C1/C2, other values are still G1/G2 and NOT parametric).
    order  0, 1 or 2: how many rows are constrained. 0: shared edge only. 1: row 1 fixed by alpha (G1). 2: rows 1 and 2
           fixed by alpha and alpha^2 (G2). Rows not fixed are placed as a straight continuation (zero second difference),
           which is deliberately NOT G2: an order-1 join must show a curvature jump when measured.
    far_rows  (k, nu_ctrl, 3) free control rows after the constrained ones; B has 3 + k rows.
    Returns B whose first row IS A's edge row (control points copied, not re-solved)."""
    _use('continue_surface')
    if edge == 'v0':
        A = A.reversed_v()
    elif edge != 'v1':
        raise ValueError("freeform1.continue_surface: edge must be 'v0' or 'v1' (u edges: transpose the net first)")
    if A.q < 2 and order == 2:
        raise ValueError('freeform1.continue_surface: G2 needs degree >= 2 across the join')
    Pa = A.P; Wa = A.W
    if np.any(np.abs(Wa - Wa[:, :1]) > 1e-12):
        raise ValueError('freeform1.continue_surface: rational neighbours with non-constant weights are not supported')
    Aend = A.P[:, ::-1]                        # reversed rows: Aend[:,0] is the edge row, then 1, 2 inward
    Va = 1.0 - A.V[::-1]
    d1a, d2a = _end_row_derivs(np.stack([Aend[:, 0], Aend[:, 1], Aend[:, 2]]), Va, A.q)
    # outward derivative of A at the edge = negative of the derivative of the reversed copy
    d1a = -d1a                                   # A's own outward (increasing v) derivative
    d2a = d2a                                    # second derivative is sign-invariant under reversal
    far_rows = np.asarray(far_rows, float)
    k = far_rows.shape[0]
    rows = 3 + k
    V = clamped_uniform(rows, q) if V is None else np.asarray(V, float)
    if len(V) != rows + q + 1:
        raise ValueError('freeform1.continue_surface: knot vector does not match %d rows at degree %d' % (rows, q))
    B0 = Pa[:, -1].copy()
    d1b = alpha * d1a
    B1 = B0 + d1b * (V[q + 1] - V[1]) / q
    if order >= 2:
        d2b = alpha * alpha * d2a
        d1b2 = d1b + d2b * (V[q + 1] - V[2]) / (q - 1)
        B2 = B1 + d1b2 * (V[q + 2] - V[2]) / q
    else:
        B2 = B1 + (B1 - B0) * (V[q + 2] - V[2]) / (V[q + 1] - V[1])
    if order == 0:
        B1 = B0 + (far_rows[0] - B0) * 0.5; B2 = B0 + (far_rows[0] - B0) * 0.8
    P = np.concatenate([B0[:, None], B1[:, None], B2[:, None], far_rows.transpose(1, 0, 2)], axis=1)
    return NurbsSurface(P, None, A.U.copy(), V, A.p, q, name)


# ------------------------------------------------------------------ the instrument
def measure_join(A, ea, B, eb, n=129, include_knots=True, flip_b=False):
    """Measure continuity along a shared edge. ea/eb in 'v0','v1'. Stations: n uniform in u plus every interior knot of A,
    so a join that is right between knots and wrong at one is still caught. Returns a dict, no pass/fail: the caller owns
    thresholds. Normals are used as the surfaces define them (Su x Sv); a reversed neighbour shows up as a ~180 degree
    angle, it is not silently flipped.
      g0_gap_max      max |A(u) - B(u)| at equal u
      g1_deg_max/mean angle between the two unit normals, degrees
      g2_dS_max       max Frobenius norm of (S_A - S_B), shape operators in the shared orthonormal tangent basis, 1/length
      g2_rel          that over the largest |S| seen (dimensionless)
      kappa_cross_*   normal curvature across the edge on each side, for reading"""
    _use('measure_join')
    ua = np.linspace(A.U[A.p], A.U[-A.p - 1], n)
    if include_knots:
        kn = np.unique(A.U[A.p + 1:-A.p - 1])
        ua = np.unique(np.r_[ua, kn])
    va = A.V[A.q] if ea == 'v0' else A.V[-A.q - 1]
    vb = B.V[B.q] if eb == 'v0' else B.V[-B.q - 1]
    ub = B.U[B.p] + (ua - A.U[A.p]) / (A.U[-A.p - 1] - A.U[A.p]) * (B.U[-B.p - 1] - B.U[B.p])
    gap = []; ang = []; dS = []; smax = 0.0; kA = []; kB = []
    for a, b in zip(ua, ub):
        Pa_, Sua, *_ = A.derivs(a, va)
        Pb_, Sub, *_ = B.derivs(b, vb)
        gap.append(np.linalg.norm(Pa_ - Pb_))
        e1 = Sua / np.linalg.norm(Sua)
        SA, nA = A.shape_operator_frame(a, va, e1)
        SB, nB = B.shape_operator_frame(b, vb, e1)
        if flip_b:
            nB = -nB; SB = -SB                  # explicit and recorded: B's side is oriented opposite by construction
        ang.append(np.degrees(np.arctan2(np.linalg.norm(np.cross(nA, nB)), nA @ nB)))   # arccos loses ~1e-6 deg near 0
        dS.append(np.linalg.norm(SA - SB)); smax = max(smax, np.linalg.norm(SA), np.linalg.norm(SB))
        kA.append(SA[1, 1]); kB.append(SB[1, 1])
    dS = np.array(dS)
    return dict(b_normal_flipped=bool(flip_b), stations=len(ua), g0_gap_max=float(max(gap)), g1_deg_max=float(max(ang)), g1_deg_mean=float(np.mean(ang)),
                g2_dS_max=float(dS.max()), g2_rel=float(dS.max() / smax) if smax > 0 else 0.0, s_scale=float(smax),
                kappa_cross_A=(float(min(kA)), float(max(kA))), kappa_cross_B=(float(min(kB)), float(max(kB))))


def curvature_report(S, nu=9, nv=9):
    """Principal curvatures and Gaussian curvature on a grid of interior parameters (not the clamped extremes)."""
    _use('curvature_report')
    us = np.linspace(S.U[S.p], S.U[-S.p - 1], nu + 2)[1:-1]
    vs = np.linspace(S.V[S.q], S.V[-S.q - 1], nv + 2)[1:-1]
    k1 = np.zeros((nu, nv)); k2 = np.zeros((nu, nv)); K = np.zeros((nu, nv))
    for i, a in enumerate(us):
        for j, b in enumerate(vs):
            k1[i, j], k2[i, j], K[i, j], _ = S.principal(a, b)
    return dict(k1=k1, k2=k2, K=K, us=us, vs=vs)
