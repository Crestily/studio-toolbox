"""inherit1: a sheet that inherits its surface from the sheet beneath it. numpy + scipy.spatial only.

A stack of thin sheets that must not cross - feathers, scales, petals, roof tiles, leaf layers, cladding plates - has a
property no per-sheet placement can express: the upper sheet's surface is a FUNCTION OF the lower sheet's surface. Give
each sheet its own bow and cup in its own frame and two neighbours tilt relative to each other, so they cross somewhere
along the sheet no matter how far apart the roots are lifted. Lift is a stand-in for a relation the toolbox cannot say.

Here the relation is said directly: the upper sheet's control grid is EVALUATED ON THE OFFSET SURFACE of the lower one.
Each upper point is cast onto the lower sheet's mid-surface along the lower sheet's normal and placed at
half the two thicknesses plus a declared clearance above it. Two neighbours then cannot cross, because the upper sheet
is a function of the lower one by construction, and a stack clears at a clearance the thickness sets instead of at
whatever lift the crossing happened to need.

Nothing here knows the object. Callers supply two grids (mid-surface, thickness, optional normals) and a clearance.

    base, upper   dict(P=(nu,nv,3) mid-surface, T=(nu,nv) or float thickness, U=(nu,nv), V=(nu,nv), N=(nu,nv,3) optional)
    ride(base, upper, gap=0.0002, reach=None, band=0.12)
        -> (P_new, report)   the upper grid placed on the base's offset surface; report says how many points rode,
                             how far they moved, and how many kept their own frame (outside the base's footprint)

    chain(sheets, gap=..., order=None)  applies ride down a stack: each sheet rides on the one below it.
        -> (P_list, report)  `order` runs from the BOTTOM sheet to the TOP sheet; each later sheet inherits from the
                             one before it, so the whole stack inherits from the bottom one in one pass.

    normals(P)        grid normals from cross(du, dv)
    offset(P, N, T, gap)  the offset mid-surface the upper sheet is placed on
    self_check(base, P_new, T_base, T_upper, gap)  measures the realised gap: min, p50, max over the ridden points
"""
import numpy as np
from scipy.spatial import cKDTree


def normals(P):
    """Grid normals from cross(du, dv), unit length. Sign follows the grid's own (u, v) order, as everywhere else here."""
    P = np.asarray(P, float)
    du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    N = np.cross(du, dv)
    return N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)


def _grid(d):
    P = np.asarray(d['P'], float)
    nu, nv = P.shape[:2]
    T = np.full((nu, nv), float(d['T'])) if np.ndim(d['T']) == 0 else np.asarray(d['T'], float)
    N = np.asarray(d['N'], float) if d.get('N') is not None else normals(P)
    U = np.repeat(np.linspace(0, 1, nu)[:, None], nv, 1) if d.get('U') is None else np.asarray(d['U'], float)
    V = np.repeat(np.linspace(-1, 1, nv)[None, :], nu, 0) if d.get('V') is None else np.asarray(d['V'], float)
    return P, T, N, U, V



def offset(P, N, T, gap):
    """The surface the upper sheet is placed on: the base mid-surface pushed out along its own normal by half the base
    thickness plus the declared clearance. The upper sheet's own half thickness is added per point in `ride`, because
    the two sheets may differ in thickness."""
    return P + (0.5 * T + gap)[..., None] * N


def ride(base, upper, gap=0.0002, reach=None, band=0.12, extend=True):
    """Place the upper grid on the base's offset surface.

    Every upper point is measured against the base's mid-surface along the base's normal at the nearest base point, then
    moved so the gap equals half the two thicknesses plus `gap`. Near the base's rim the move fades over `band` of the
    base's own u/v coordinates, and with `extend` the part of the upper sheet that lies outside the base's footprint
    carries the displacement of the nearest point that did ride. So the upper sheet is a function of the lower one over
    its WHOLE extent, not only where the two overlap: a sheet that falls back to its own frame outside the overlap
    re-enters its neighbour's surface further along and crosses it there.

    Returns (P_new, report). report: n_points, n_ridden, n_extended, n_kept, move_max, move_p50, gap_min, gap_max.
    """
    Pb, Tb, Nb, Ub, Vb = _grid(base)
    Pu, Tu, Nu, Uu, Vu = _grid(upper)
    nu, nv = Pb.shape[:2]
    flat = Pb.reshape(-1, 3)
    tree = cKDTree(flat)
    nbf = Nb.reshape(-1, 3)
    tbf = Tb.reshape(-1)
    ub = Ub.reshape(-1)
    vb = Vb.reshape(-1)
    band = max(float(band), 1e-6)
    w_rim = np.clip(np.minimum(np.minimum(ub, 1.0 - ub) / band, (1.0 - np.abs(vb)) / band), 0.0, 1.0)
    w_rim = w_rim * w_rim * (3.0 - 2.0 * w_rim)
    reach = float(reach) if reach else 6.0 * float(np.linalg.norm(np.diff(Pb, axis=0), axis=2).mean()) + 1e-6
    Q = Pu.reshape(-1, 3)
    d, i = tree.query(Q, k=1, distance_upper_bound=reach)
    hit = np.isfinite(d)
    ii = np.minimum(i, len(flat) - 1)
    nrm = nbf[ii]
    sd = ((Q - flat[ii]) * nrm).sum(1)
    target = 0.5 * (tbf[ii] + Tu.reshape(-1)) + gap
    ridden = hit & (w_rim > 0.5)
    move = np.where(hit, (target - sd) * w_rim, np.nan)
    if extend and ridden.any():
        tree_u = cKDTree(Q[ridden])
        far = ~ridden
        if far.any():
            _, j = tree_u.query(Q[far], k=1)
            move[far] = move[ridden][j]
    move = np.where(np.isfinite(move), move, 0.0)
    P_new = Q + move[:, None] * nrm
    sd_new = ((P_new - flat[ii]) * nrm).sum(1)
    achieved = sd_new - 0.5 * (tbf[ii] + Tu.reshape(-1))
    rep = dict(n_points=int(len(Q)), n_ridden=int(ridden.sum()), n_extended=int(((~ridden) & hit).sum()),
               n_kept=int((~hit).sum()), move_max=float(np.abs(move).max()) if len(move) else 0.0,
               move_p50=float(np.median(np.abs(move[ridden]))) if ridden.any() else 0.0,
               gap_min=float(achieved[ridden].min()) if ridden.any() else float('nan'),
               gap_max=float(achieved[ridden].max()) if ridden.any() else float('nan'))
    return P_new.reshape(Pu.shape), rep


def chain(sheets, gap=0.0002, order=None, band=0.12):
    """Down a stack: `order` runs from the bottom sheet to the top sheet; each sheet inherits from the one before it.
    Returns (list of P grids in the input order, list of reports in stack order)."""
    n = len(sheets)
    order = list(range(n)) if order is None else list(order)
    P = {k: np.asarray(sheets[k]['P'], float) for k in range(n)}
    reps = []
    for a, b in zip(order[:-1], order[1:]):                    # a below, b above
        base = dict(sheets[a], P=P[a])
        upper = dict(sheets[b], P=P[b])
        P[b], rep = ride(base, upper, gap=gap, band=band)
        rep.update(below=a, above=b)
        reps.append(rep)
    return [P[k] for k in range(n)], reps


def self_check(base, upper, gap=0.0002):
    """Realised gap between two grids: distance along the base's normal minus half the two thicknesses, over every
    upper point that finds a base point. Returns dict(min, p50, max, n)."""
    Pb, Tb, Nb, _, _ = _grid(base)
    Pu, Tu, _, _, _ = _grid(upper)
    flat = Pb.reshape(-1, 3)
    tree = cKDTree(flat)
    d, i = tree.query(Pu.reshape(-1, 3), k=1, distance_upper_bound=0.05)
    hit = np.isfinite(d)
    ii = np.minimum(i, len(flat) - 1)
    sd = ((Pu.reshape(-1, 3)[hit] - flat[ii][hit]) * Nb.reshape(-1, 3)[ii][hit]).sum(1)
    g = sd - 0.5 * (Tb.reshape(-1)[ii][hit] + Tu.reshape(-1)[hit])
    return dict(n=int(hit.sum()), min=float(g.min()) if len(g) else float('nan'),
                p50=float(np.median(g)) if len(g) else float('nan'), max=float(g.max()) if len(g) else float('nan'))


def _bilinear(P, u, v):
    """Sample a (nu,nv,3) grid at parameter coords u,v in [0,1] (arrays of the same shape)."""
    nu, nv = P.shape[:2]
    x = np.clip(u, 0.0, 1.0) * (nu - 1)
    y = np.clip(v, 0.0, 1.0) * (nv - 1)
    i0 = np.clip(np.floor(x).astype(int), 0, nu - 2)
    j0 = np.clip(np.floor(y).astype(int), 0, nv - 2)
    fx = (x - i0)[..., None]
    fy = (y - j0)[..., None]
    a = P[i0, j0] * (1 - fx) + P[i0 + 1, j0] * fx
    b = P[i0, j0 + 1] * (1 - fx) + P[i0 + 1, j0 + 1] * fx
    return a * (1 - fy) + b * fy


def from_carrier(carrier, rects, gap=0.0002, nu=28, nv=10):
    """A ROW of sheets that inherit one carrier surface, each sitting on the offset of the one beneath it.

    The general case the pairwise `ride` cannot express: a fan or a stack whose sheets all lie on ONE surface (a wing's
    surface, a shingle course, a petal whorl, a scale row). Each sheet is a rectangle in the carrier's own parameter
    domain; sheet k is the carrier's surface over its rectangle, offset along the carrier's normal by
    k * (thickness + gap). Two sheets cannot cross because every sheet is a slice of the same offset family, and the
    stack's height is set by the thickness, not by how far apart the roots had to be pushed.

    carrier  dict(P=(nu,nv,3) mid-surface, N=(nu,nv,3) optional, T=thickness)
    rects    one (u0, u1, v0, v1) per sheet, in carrier parameter coordinates, BOTTOM sheet first.
             A rect may instead be (u0, u1, band) with band(u) -> (v0(u), v1(u)): THE BAND MOVES WITH u, which is what a
             FAN needs. Parallel slices express a shingle course, a scale row or a petal whorl, but a fan is a set of
             WEDGES - the vanes overlap at the tips and not at the root, and a fixed v band cannot say that. Without this
             a fan could only be built as parallel slices, which is a different object.
    Returns (grids, report): grids are dict(P, T, U, V, N, lift) ready for nest1.
    """
    P = np.asarray(carrier['P'], float)
    N = np.asarray(carrier['N'], float) if carrier.get('N') is not None else normals(P)
    T = float(carrier['T'])
    uu = np.linspace(0, 1, nu)
    vv = np.linspace(-1, 1, nv)
    U, V = np.meshgrid(uu, vv, indexing='ij')
    grids = []
    for k, rect in enumerate(rects):
        u0, u1 = rect[0], rect[1]
        uc = u0 + (u1 - u0) * U
        if len(rect) == 3 and callable(rect[2]):
            v0, v1 = rect[2](uc)          # a moving band: v0 and v1 as functions of the carrier's u
        else:
            v0, v1 = rect[2], rect[3]
        vc = v0 + (v1 - v0) * (0.5 * (V + 1.0))
        Pc = _bilinear(P, uc, vc)
        Nc = _bilinear(N, uc, vc)
        Nc /= np.maximum(np.linalg.norm(Nc, axis=2, keepdims=True), 1e-12)
        lift = k * (T + gap)
        grids.append(dict(P=Pc + lift * Nc, T=np.full(Pc.shape[:2], T), U=U, V=V, N=Nc, lift=lift))
    rep = dict(n=len(grids), thickness=T, gap=gap, lift_last=float(grids[-1]['lift']) if grids else 0.0,
               height=float(grids[-1]['lift'] + T) if grids else 0.0)
    return grids, rep


def sheet_from_grid(P, T, N=None):
    """A CLOSED THIN SOLID from a mid-surface grid: two offset surfaces and four rim strips.

    `from_carrier` returns grids; this is the missing step that turns one into a solid a boolean can be asked about.
    It lives here because every scene in this repo wrote its own copy of these twenty lines and both copies were
    wrong - one had two of the four rim loops backwards AND wound every rim quad with the surface instead of against
    it, which left 46 of 642 edges with both faces traversing them the same way; the other never closed two of the
    four sides at all and shipped an open sleeve it called a closed shell. Neither was visible as an error: the first
    only showed up when bool1.cut_plane refused the part, and the second only when bool1.inside refused to answer.

    THE RULE, so nobody has to rediscover it: with N = du x dv the CCW boundary of the (u,v) square seen from +N is
    j=0 with i increasing, i=nu-1 with j increasing, j=nv-1 with i DECREASING, i=0 with j DECREASING; and a rim quad
    on a boundary edge a->b is wound b, a, o+a, o+b - the OPPOSITE way to the surface it sits on, because the two
    faces share that edge.

    P  (nu, nv, 3) mid-surface. T scalar or (nu, nv) thickness. N (nu, nv, 3) optional unit normals; default is
    normals(P), which follows the grid's own (u, v) order.
    Returns (V, F) for bool1, ready for validate / cut_plane / inside / volume.

    THE TEST THAT CATCHES A MISTAKE IN ONE LINE is the signed volume: a closed, consistently wound sheet of area A and
    thickness T has volume A*T. A 1 m x 1 m x 1.2 mm sheet reads 1.2e6 mm3 when it is right and 4.0e5 when two rim
    loops are backwards. core/test_sheet_solid.py asserts it, plus zero inconsistent-winding edges.
    """
    P = np.asarray(P, float)
    nu, nv = P.shape[:2]
    if nu < 2 or nv < 2:
        raise ValueError('sheet_from_grid: a grid needs at least 2 x 2 points, got %d x %d' % (nu, nv))
    N = normals(P) if N is None else np.asarray(N, float)
    if N.shape != P.shape:
        raise ValueError('sheet_from_grid: N must be the same shape as P, got %s against %s' % (N.shape, P.shape))
    T = np.broadcast_to(np.asarray(T, float), (nu, nv)) if np.ndim(T) else np.full((nu, nv), float(T))
    if T.shape != (nu, nv):
        raise ValueError('sheet_from_grid: T must be a scalar or (nu, nv), got %s against %s' % (T.shape, (nu, nv)))
    top = P + 0.5 * T[..., None] * N
    bot = P - 0.5 * T[..., None] * N
    V = np.concatenate([top.reshape(-1, 3), bot.reshape(-1, 3)])
    o = nu * nv
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            F += [[a, a + nv, a + nv + 1], [a, a + nv + 1, a + 1],
                  [o + a, o + a + nv + 1, o + a + nv], [o + a, o + a + 1, o + a + nv + 1]]
    rim = [np.arange(0, nu * nv, nv),                       # j = 0, i increasing
           np.arange(nv) + (nu - 1) * nv,                   # i = nu-1, j increasing
           np.arange((nu - 1) * nv + (nv - 1), -1, -nv),    # j = nv-1, i decreasing
           np.arange(nv - 1, -1, -1)]                       # i = 0, j decreasing
    for r in rim:
        for k in range(len(r) - 1):
            a, b = r[k], r[k + 1]
            F += [[b, a, o + a], [b, o + a, o + b]]
    return V, np.asarray(F, int)
