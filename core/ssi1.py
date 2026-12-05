"""ssi1 - surface-surface intersection between two NurbsSurface patches (capability 2).

METHOD, STATED PLAINLY: SAMPLED THEN REFINED, NOT MARCHED FROM A SEED.
  1. Both patches are tessellated on a grid (n x n) with the parameter pair carried on every vertex.
  2. EVERY triangle pair whose boxes overlap is intersected exactly (plane clip), giving segments with parameter pairs.
  3. Segment endpoints are merged by 3D proximity and chained into components: closed loops, open curves, and junctions
     (a node of degree 3 or more is reported as a junction, never silently walked through).
  4. Every curve point is refined by Newton on S1(u,v) - S2(s,t) = 0 (minimum-norm step, domain-clamped), and each polyline is
     densified until the chord error, measured at refined midpoints, is under tol.
  Because step 2 looks at ALL pairs, a second loop is found for the same reason the first one is: nothing is seeded, so nothing
  can stop after the first. The price of that is the thing this method cannot do: ANYTHING SMALLER THAN A MESH CELL IS INVISIBLE
  TO STEP 2 (a loop whose diameter is under about one cell, a tangential contact, a sliver). The engine does not know what it
  missed. `intersect(..., verify=True)` reruns at twice the resolution and reports whether the branch count or total length
  moved; that catches a feature that appears between two resolutions, and it does NOT catch one smaller than both. The caller's
  independent count (see scenes/ssi1_bodies.py) is the only thing that can.

Nothing here knows an object. A scene supplies two surfaces.
"""
import time
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import freeform1 as ff

SAFETY = 2.0     # multiplier on the estimated mesh deviation; an estimate times two, not a proof

# THE LOOP CERTIFICATE (check 1 of the 2026-12-05 near-saddle work): s = min over a loop's samples of |n_a x n_b|, the sin
# of the crossing angle. A loop below S_LOOP_REFUSE is UNCERTIFIED and REFUSED by kind 'uncertified-loop', so a trim or
# boolean cannot consume it.
S_LOOP_REFUSE = 0.1206  # MEASURED, not chosen: the largest s among the five rows the engine refused on the 2026-12-05
                        # saddle sweep (the c-saddle +0.05 row; LOG_ssi1.md). What it buys: every row the engine actually
                        # refused falls below it, so no refused loop is ever certified. What it costs: four of the ten
                        # correct rows also fall below it (all single-loop side, s 0.0105-0.0579) - the certificate
                        # over-refuses good loops. s does not separate refused rows from correct ones on that body; it is
                        # insurance against the both-levels-agree-wrong case, not a predictor of refusal.
                        # Replaces the provisional 0.30, which is retired (0.30 would have refused 13 of the 15 sweep rows,
                        # 8 of them measured correct - a blanket).
S_LOOP_CERT = 0.50      # PROVISIONAL, never swept: the CERTIFIED / CERTIFIED-WITH-REVIEW edge is an unmeasured number,
                        # not a measurement, and must not read as one.

def _band(s):
    return 'CERTIFIED' if s >= S_LOOP_CERT else ('CERTIFIED WITH REVIEW' if s >= S_LOOP_REFUSE else 'UNCERTIFIED')

def cert_legend():
    return ('loop certificate: s = min |n_a x n_b| along the loop; UNCERTIFIED below %.4f (MEASURED on the 2026-12-05 '
            'saddle sweep, replaces the retired provisional 0.30), CERTIFIED WITH REVIEW up to %.2f, CERTIFIED at or above '
            '%.2f (the %.2f edge is provisional, never swept)' % (S_LOOP_REFUSE, S_LOOP_CERT, S_LOOP_CERT, S_LOOP_CERT))

def _loop_s(S1, S2, branch):
    """min over the loop's refined samples of |n_a x n_b|. One cross product per sample; the surfaces' own derivs."""
    smin = 1e9
    for x in branch['params']:
        a = S1.derivs(x[0], x[1]); b = S2.derivs(x[2], x[3])
        na = np.cross(a[1], a[2]); nb = np.cross(b[1], b[2])
        la, lb = np.linalg.norm(na), np.linalg.norm(nb)
        if la < 1e-300 or lb < 1e-300:
            return 0.0                    # a degenerate normal is as far from certified as it gets
        smin = min(smin, float(np.linalg.norm(np.cross(na / la, nb / lb))))
    return smin


# ---------------------------------------------------------------- distance helpers (vectorised over pairs)
def _pt_seg(p, a, b):
    ab = b - a; t = np.einsum('ij,ij->i', p - a, ab) / np.maximum(np.einsum('ij,ij->i', ab, ab), 1e-300)
    t = np.clip(t, 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


def _pt_tri(p, T):
    """Distance from points p (m,3) to triangles T (m,3,3)."""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    n = np.cross(b - a, c - a); nn = np.maximum(np.einsum('ij,ij->i', n, n), 1e-300)
    w = p - a
    u = np.einsum('ij,ij->i', np.cross(b - a, w), n) / nn      # barycentric of the projection (weights of c, b via cross products)
    v = np.einsum('ij,ij->i', np.cross(w, c - a), n) / nn
    inside = (u >= 0) & (v >= 0) & (u + v <= 1)
    plane = np.abs(np.einsum('ij,ij->i', w, n)) / np.sqrt(nn)
    edge = np.minimum(np.minimum(_pt_seg(p, a, b), _pt_seg(p, b, c)), _pt_seg(p, c, a))
    return np.where(inside, plane, edge)


def _seg_seg(p1, q1, p2, q2):
    """Min distance between segments p1q1 and p2q2, vectorised (Ericson, clamped)."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a = np.einsum('ij,ij->i', d1, d1); e = np.einsum('ij,ij->i', d2, d2); f = np.einsum('ij,ij->i', d2, r)
    c = np.einsum('ij,ij->i', d1, r); b = np.einsum('ij,ij->i', d1, d2)
    den = a * e - b * b
    s = np.where(den > 1e-18, np.clip((b * f - c * e) / np.where(den > 1e-18, den, 1), 0, 1), 0.0)
    t = (b * s + f) / np.maximum(e, 1e-300)
    s = np.where(t < 0, np.clip(-c / np.maximum(a, 1e-300), 0, 1), np.where(t > 1, np.clip((b - c) / np.maximum(a, 1e-300), 0, 1), s))
    t = np.clip(t, 0, 1)
    return np.linalg.norm((p1 + s[:, None] * d1) - (p2 + t[:, None] * d2), axis=1)


def _tri_tri_dist(P, Q):
    """Min distance between triangles P (m,3,3) and Q (m,3,3), 0 is NOT returned for crossing pairs (caller marks those)."""
    ds = []
    for k in range(3):
        ds.append(_pt_tri(P[:, k], Q)); ds.append(_pt_tri(Q[:, k], P))
    for i in range(3):
        for j in range(3):
            ds.append(_seg_seg(P[:, i], P[:, (i + 1) % 3], Q[:, j], Q[:, (j + 1) % 3]))
    return np.min(ds, axis=0)


def _deviation(S, n):
    """ESTIMATE (not a bound) of how far the n x n mesh sits from the true surface: the true surface at cell centres and edge
    midpoints against the cell's two triangles. Doubled by the caller as a safety factor."""
    us, vs, X = S.grid_fast(n, n)
    us2, vs2, Y = S.grid_fast(2 * n - 1, 2 * n - 1)
    worst = 0.0
    for di, dj in ((1, 1), (1, 0), (0, 1)):
        ii = np.arange(n - 1); jj = np.arange(n - 1)
        I, J = np.meshgrid(ii, jj, indexing='ij'); I = I.ravel(); J = J.ravel()
        pts = Y[2 * I + di, 2 * J + dj]
        a, b, c, d = X[I, J], X[I + 1, J], X[I + 1, J + 1], X[I, J + 1]
        t1 = np.stack([a, b, c], 1); t2 = np.stack([a, c, d], 1)
        worst = max(worst, float(np.minimum(_pt_tri(pts, t1), _pt_tri(pts, t2)).max()))
    return worst


def _tess(S, n):
    us, vs, X = S.grid_fast(n, n)
    idx = np.arange(n * n).reshape(n, n)
    f1 = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:]], -1).reshape(-1, 3)
    f2 = np.stack([idx[:-1, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 3)
    UV = np.stack(np.meshgrid(us, vs, indexing='ij'), -1).reshape(-1, 2)
    return X.reshape(-1, 3), np.vstack([f1, f2]), UV


def _bary(p, tri):
    a, b, c = tri
    m = np.stack([b - a, c - a], 1)
    x = np.linalg.lstsq(m, p - a, rcond=None)[0]
    return np.array([1 - x.sum(), x[0], x[1]])


def _seg(P, Q, eps):
    """Intersection segment of triangles P and Q (3x3 each), or None. Coplanar pairs return 'coplanar'."""
    nq = np.cross(Q[1] - Q[0], Q[2] - Q[0]); ln = np.linalg.norm(nq)
    if ln < 1e-18:
        return None
    nq = nq / ln
    d = (P - Q[0]) @ nq
    if np.all(d > eps) or np.all(d < -eps):
        return None
    if np.all(np.abs(d) <= eps):
        return 'coplanar'
    pts = []
    for i in range(3):
        j = (i + 1) % 3
        if abs(d[i]) <= eps:
            pts.append(P[i])
        if d[i] * d[j] < -eps * eps:
            t = d[i] / (d[i] - d[j]); pts.append(P[i] + t * (P[j] - P[i]))
    if len(pts) < 2:
        return None
    # two farthest points of the candidate list
    best = (0, 0, -1)
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            l = np.linalg.norm(pts[i] - pts[j])
            if l > best[2]:
                best = (i, j, l)
    p0, p1 = pts[best[0]].copy(), pts[best[1]].copy()
    t0, t1 = 0.0, 1.0; dvec = p1 - p0
    for k in range(3):                                  # clip to Q: inside each edge half-plane within Q's plane
        a, b = Q[k], Q[(k + 1) % 3]; c = Q[(k + 2) % 3]
        inn = np.cross(nq, b - a); inn = inn / np.linalg.norm(inn)
        if (c - a) @ inn < 0:
            inn = -inn
        s0 = (p0 - a) @ inn; sd = dvec @ inn
        if abs(sd) < 1e-18:
            if s0 < -eps:
                return None
            continue
        t = -s0 / sd
        if sd > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1 + 1e-12:
            return None
    q0, q1 = p0 + t0 * dvec, p0 + t1 * dvec
    if np.linalg.norm(q1 - q0) < 1e-12:
        return None
    return q0, q1


def _newton(S1, S2, x, dom1, dom2, tol=1e-12, it=40):
    x = np.array(x, float)
    for k in range(it):
        a = S1.derivs(x[0], x[1]); b = S2.derivs(x[2], x[3])
        F = a[0] - b[0]
        if np.linalg.norm(F) < tol:
            return x, np.linalg.norm(F), True
        J = np.column_stack([a[1], a[2], -b[1], -b[2]])
        dx = -np.linalg.pinv(J, rcond=1e-10) @ F
        x = x + dx
        x[0] = np.clip(x[0], *dom1[0]); x[1] = np.clip(x[1], *dom1[1]); x[2] = np.clip(x[2], *dom2[0]); x[3] = np.clip(x[3], *dom2[1])
    a = S1.point(x[0], x[1]); b = S2.point(x[2], x[3])
    r = np.linalg.norm(a - b)
    return x, r, r < 1e-9


def _run(S1, S2, n, tol, merge, max_depth=6):
    t0 = time.time()
    X1, F1, UV1 = _tess(S1, n); X2, F2, UV2 = _tess(S2, n)
    scale = float(max(np.ptp(X1, 0).max(), np.ptp(X2, 0).max()))
    eps = 1e-10 * scale
    lo1, hi1 = X1[F1].min(1), X1[F1].max(1); lo2, hi2 = X2[F2].min(1), X2[F2].max(1)
    segs = []; coplanar = 0; pairs = 0; hit = set()
    pad = 1e-9 * scale
    c1, c2 = (lo1 + hi1) / 2, (lo2 + hi2) / 2
    rad = float(np.linalg.norm(hi1 - lo1, axis=1).max() + np.linalg.norm(hi2 - lo2, axis=1).max()) / 2 + pad
    cand = cKDTree(c1).query_ball_tree(cKDTree(c2), rad)          # superset by centroid distance, then exact box test
    for i, js in enumerate(cand):
        if not js:
            continue
        js = np.array(js)
        m = np.all((lo2[js] <= hi1[i] + pad) & (hi2[js] >= lo1[i] - pad), axis=1)
        for j in js[m]:
            pairs += 1
            r = _seg(X1[F1[i]], X2[F2[j]], eps)
            if r is None:
                continue
            if isinstance(r, str):
                coplanar += 1; continue
            hit.add((int(i), int(j)))
            q0, q1 = r
            uv = []
            for q in (q0, q1):
                b1 = _bary(q, X1[F1[i]]); b2 = _bary(q, X2[F2[j]])
                uv.append(np.r_[b1 @ UV1[F1[i]], b2 @ UV2[F2[j]]])
            segs.append((q0, q1, uv[0], uv[1]))
    # ---- near-miss test: nearest-partner pairs that do NOT cross and sit closer than the mesh can resolve
    e1 = _deviation(S1, n); e2 = _deviation(S2, n)
    thresh = SAFETY * (e1 + e2)
    cell = float(max(np.linalg.norm(X1[F1][:, 0] - X1[F1][:, 1], axis=1).max(), np.linalg.norm(X2[F2][:, 0] - X2[F2][:, 1], axis=1).max()))
    I_, J_ = [], []
    for i in range(len(F1)):
        m = np.all((lo2 <= hi1[i] + thresh + pad) & (hi2 >= lo1[i] - thresh - pad), axis=1)
        js = np.nonzero(m)[0]
        I_.append(np.full(len(js), i)); J_.append(js)
    I_ = np.concatenate(I_) if I_ else np.zeros(0, int); J_ = np.concatenate(J_) if J_ else np.zeros(0, int)
    near = []; cell_rule = 0
    if len(I_):
        dd = _tri_tri_dist(X1[F1[I_]], X2[F2[J_]])
        isHit = np.array([(int(a), int(b)) in hit for a, b in zip(I_, J_)])
        dd = np.where(isHit, 0.0, dd)
        bi = np.full(len(F1), np.inf); bj = np.full(len(F2), np.inf)
        np.minimum.at(bi, I_, dd); np.minimum.at(bj, J_, dd)
        tol0 = 1e-12 * scale
        mut = (dd <= bi[I_] + tol0) & (dd <= bj[J_] + tol0) & (dd > tol0) & (dd <= thresh)
        for k in np.nonzero(mut)[0]:
            ci = X1[F1[I_[k]]].mean(0)
            near.append(dict(distance=float(dd[k]), xyz=ci, tri1=int(I_[k]), tri2=int(J_[k]), uv1=UV1[F1[I_[k]]].mean(0), uv2=UV2[F2[J_[k]]].mean(0)))
        cell_rule = int(((dd > tol0) & (dd <= cell) & (dd <= bi[I_] + tol0) & (dd <= bj[J_] + tol0)).sum())
    near.sort(key=lambda r: r['distance'])
    nm = dict(near_miss=near, deviation=(e1, e2), threshold=thresh, cell=cell, cell_rule_pairs=cell_rule)
    t_tri = time.time() - t0
    if not segs:
        return dict(branches=[], coplanar_pairs=coplanar, pairs=pairs, segments=0, t_tri=t_tri, t_refine=0.0, scale=scale, **nm)
    pts = np.array([[s[0], s[1]] for s in segs]).reshape(-1, 3)
    prm = np.array([[s[2], s[3]] for s in segs]).reshape(-1, 4)
    tree = cKDTree(pts); pr = tree.query_pairs(merge * scale, output_type='ndarray')
    N = len(pts)
    g = coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(N, N)) if len(pr) else coo_matrix((N, N))
    nc, lab = connected_components(g, directed=False)
    node_xyz = np.zeros((nc, 3)); node_prm = np.zeros((nc, 4)); cnt = np.zeros(nc)
    for k in range(N):
        node_xyz[lab[k]] += pts[k]; cnt[lab[k]] += 1
    node_xyz /= cnt[:, None]
    first = {}
    for k in range(N):
        first.setdefault(lab[k], k)
    for c, k in first.items():
        node_prm[c] = prm[k]
    edges = set()
    for s in range(len(segs)):
        a, b = lab[2 * s], lab[2 * s + 1]
        if a != b:
            edges.add((min(a, b), max(a, b)))
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    seen = set(); comps = []
    for start in adj:
        if start in seen:
            continue
        stack = [start]; comp = []
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x); comp.append(x); stack.extend(adj[x])
        comps.append(comp)
    dom1 = ((S1.U[S1.p], S1.U[-S1.p - 1]), (S1.V[S1.q], S1.V[-S1.q - 1])); dom2 = ((S2.U[S2.p], S2.U[-S2.p - 1]), (S2.V[S2.q], S2.V[-S2.q - 1]))
    branches = []; t1 = time.time(); refine_fail = 0; nref = 0; seam = 0
    for comp in comps:
        deg = {x: len(adj[x]) for x in comp}
        junction = any(d >= 3 for d in deg.values())
        ends = [x for x in comp if deg[x] == 1]
        kind = 'junction' if junction else ('open' if ends else 'closed')
        start = ends[0] if ends else comp[0]
        order = [start]; prev = None; cur = start
        while True:
            nxt = [y for y in adj[cur] if y != prev and (y not in order or (kind == 'closed' and y == start and len(order) > 2))]
            nxt = [y for y in nxt if y not in order]
            if not nxt:
                break
            prev, cur = cur, nxt[0]; order.append(cur)
            if len(order) > len(comp):
                break
        P = [node_prm[x] for x in order]
        pts3 = []; prms = []
        for x0 in P:
            x, r, ok = _newton(S1, S2, x0, dom1, dom2); nref += 1
            if not ok:
                refine_fail += 1
            prms.append(x); pts3.append(S1.point(x[0], x[1]))
        if kind == 'closed':
            prms.append(prms[0]); pts3.append(pts3[0])
        # densify by refined midpoints until chord error < tol
        skipped = 0
        def dens(p0, p1, x0, x1, depth):
            nonlocal skipped, nref
            if np.abs(x0 - x1).max() > 0.5:           # parameter jump across a seam: midpoint in parameter space is meaningless
                skipped += 1; return [], []
            xm, r, ok = _newton(S1, S2, 0.5 * (x0 + x1), dom1, dom2); nref += 1
            pm = S1.point(xm[0], xm[1])
            chord = np.linalg.norm(pm - 0.5 * (p0 + p1))
            if chord <= tol or depth >= max_depth or not ok:
                return [], []
            la, lb = dens(p0, pm, x0, xm, depth + 1); ra, rb = dens(pm, p1, xm, x1, depth + 1)
            return la + [pm] + ra, lb + [xm] + rb
        outp = [pts3[0]]; outx = [prms[0]]
        for i in range(len(pts3) - 1):
            a, b = dens(pts3[i], pts3[i + 1], prms[i], prms[i + 1], 0)
            outp += a + [pts3[i + 1]]; outx += b + [prms[i + 1]]
        seam += skipped
        outp = np.array(outp); outx = np.array(outx)
        res = np.array([np.linalg.norm(S1.point(x[0], x[1]) - S2.point(x[2], x[3])) for x in outx])
        L = float(np.linalg.norm(np.diff(outp, axis=0), axis=1).sum())
        closure = float(np.linalg.norm(outp[0] - outp[-1])) if kind == 'closed' else None
        branches.append(dict(kind=kind, xyz=outp, params=outx, residual_max=float(res.max()), length=L, closure_gap=closure,
                             n_points=len(outp), unrefined_seam_pairs=skipped, junction_nodes=int(sum(d >= 3 for d in deg.values()))))
    return dict(branches=branches, coplanar_pairs=coplanar, pairs=pairs, segments=len(segs), t_tri=t_tri, t_refine=time.time() - t1,
                scale=scale, refine_fail=refine_fail, newton_calls=nref, **nm)


def _counts(r):
    return {k: sum(1 for b in r['branches'] if b['kind'] == k) for k in ('closed', 'open', 'junction')}


def _on_boundary(S, u, v, rel=1e-6):
    u0, u1 = S.U[S.p], S.U[-S.p - 1]; v0, v1 = S.V[S.q], S.V[-S.q - 1]
    return (abs(u - u0) < rel * (u1 - u0) or abs(u - u1) < rel * (u1 - u0) or abs(v - v0) < rel * (v1 - v0) or abs(v - v1) < rel * (v1 - v0))


def _refusals(S1, S2, r, level):
    out = []
    for nmr in r['near_miss'][:5]:
        out.append(dict(kind='near-miss', level=level, msg='two mesh triangles that do not cross sit %.4g apart, under the %.4g the mesh cannot resolve (deviation estimates %.3g and %.3g, x%g): a loop could hide here or two loops could be about to merge' %
                        (nmr['distance'], r['threshold'], r['deviation'][0], r['deviation'][1], SAFETY), xyz=nmr['xyz'], uv1=nmr['uv1'], uv2=nmr['uv2']))
    if len(r['near_miss']) > 5:
        out.append(dict(kind='near-miss', level=level, msg='... and %d more near-miss pairs' % (len(r['near_miss']) - 5)))
    for b in r['branches']:
        if b['kind'] == 'junction':
            out.append(dict(kind='junction', level=level, msg='a curve component has a node where 3 or more segments meet (branch point or tangential contact)', xyz=b['xyz'][0]))
        if b['kind'] == 'open':
            for end in (b['params'][0], b['params'][-1]):
                if not (_on_boundary(S1, end[0], end[1]) or _on_boundary(S2, end[2], end[3])):
                    out.append(dict(kind='open-interior-end', level=level, msg='an open curve ends in the interior of both patches (it neither closes nor leaves through an edge)', xyz=S1.point(end[0], end[1])))
                    break
    if r['coplanar_pairs']:
        out.append(dict(kind='coplanar', level=level, msg='%d triangle pairs are coplanar: overlapping surface regions are not handled' % r['coplanar_pairs']))
    if r.get('refine_fail'):
        out.append(dict(kind='refine', level=level, msg='%d curve points did not converge in Newton' % r['refine_fail']))
    return out


def intersect(S1, S2, n=40, tol=0.05, merge=1e-6, levels=(1, 2, 3), len_rel=5e-3):
    """Status-first intersection. Returns a dict with status 'OK' or 'REFUSED'.
    OK means: at every level n*levels, (a) no near-miss pair (a non-crossing triangle pair that is the nearest partner of both
    and closer than the mesh's estimated deviation x SAFETY), (b) no junction, no open curve ending in the interior of both
    patches, no coplanar pairs, every Newton converged, AND (c) all levels give the same closed/open counts and total length
    within len_rel. Any failure is REFUSED, with the reasons and their locations; counts are then withheld
    (counts=None, counts_ignored_refusal keeps them for diagnosis). The guarantee in one sentence: when this says OK, no
    non-crossing pair of the n-mesh is nearer than the mesh can resolve and the finer meshes agree.
    THE LOOP CERTIFICATE: every branch carries 's' (min |n_a x n_b| over its refined samples) and 'band' (CERTIFIED /
    CERTIFIED WITH REVIEW / UNCERTIFIED; see cert_legend()). A closed loop with s below S_LOOP_REFUSE is refused by kind
    'uncertified-loop': near tangency the levels can agree on a wrong topology, so the loop is withheld from any trim or
    boolean that would consume it. out['loop_certs'] lists (kind, s, band) per branch.
    THE BRIDGE TEST: every closed branch carries 'bridge', the minimum 3D distance between its own arcs a quarter-loop or
    more apart (and 'pair_bridge', the nearest other closed loop, with 'bridge_step' the local step). Either distance
    under the local mesh step at the approach - the quad diagonal hypot(|S_u| du, |S_v| dv) on the mesh with the larger
    deviation estimate, at that point - is refused by kind 'arc-bridge': a bridge and a genuine thin neck look the same
    at this resolution, so it refuses rather than corrects."""
    lv = []; reasons = []; t0 = time.time()
    for k, m in enumerate(levels):
        r = _run(S1, S2, n * m, tol, merge); lv.append(r)
        rs = _refusals(S1, S2, r, n * m); reasons += rs
        if k == 0 and rs:
            break                                   # refused at the base mesh: no point paying for finer ones
    base = lv[0]
    out = dict(base); out['n'] = n; out['levels_run'] = [n * m for m in levels[:len(lv)]]
    cs = [_counts(r) for r in lv]; Ls = [sum(b['length'] for b in r['branches']) for r in lv]
    if len(lv) == len(levels):
        if any(c != cs[0] for c in cs):
            reasons.append(dict(kind='levels-disagree-count', level=0, msg='branch counts differ across mesh levels %s: %s' % (out['levels_run'], cs)))
        if max(Ls) - min(Ls) > len_rel * max(max(Ls), 1e-12):
            reasons.append(dict(kind='levels-disagree-length', level=0, msg='total curve length differs across levels by more than %.2g relative: %s' % (len_rel, [round(x, 6) for x in Ls])))
    # THE LOOP CERTIFICATE: every branch carries its s (min |n_a x n_b| over its refined samples) and its band.
    # A closed loop below S_LOOP_REFUSE is UNCERTIFIED and refused by name, so no trim or boolean can consume a loop the
    # levels could have agreed on wrongly. One cross product per sample; the cost is nothing next to the triangulation.
    for bi, b in enumerate(out['branches']):
        b['s'] = _loop_s(S1, S2, b); b['band'] = _band(b['s'])
        if b['kind'] == 'closed' and b['s'] < S_LOOP_REFUSE:
            reasons.append(dict(kind='uncertified-loop', level=0,
                                msg='loop %d is UNCERTIFIED: s = min |n_a x n_b| = %.6f along it, below the measured %.4f (2026-12-05 saddle sweep). Near tangency the levels can agree on a wrong topology, so the loop is refused rather than consumed' % (bi, b['s'], S_LOOP_REFUSE),
                                s=b['s'], xyz=b['xyz'][0]))
    out['loop_certs'] = [(b['kind'], b['s'], b['band']) for b in out['branches']]
    # CHECK 2, THE BRIDGE TEST: independent of the marcher. For each closed loop, the minimum 3D distance between arcs
    # separated by at least a quarter of the loop's own arclength (non-adjacent arcs); for each pair of closed loops, the
    # minimum 3D distance between them. A distance under the LOCAL mesh step at the approach means a bridge and a
    # genuine thin neck look the same at this resolution, so it REFUSES by kind 'arc-bridge' rather than corrects.
    # The step is local on purpose: a global worst-cell measure is set by the tallest triangle anywhere on the mesh,
    # which says nothing about the resolution at the loop. The local step at a point is the quad diagonal of the mesh
    # with the LARGER deviation estimate (the inexact mesh - an exact mesh's triangles sit on it and hide nothing):
    # hypot(|S_u| du, |S_v| dv) from the surface's own derivs at that point. Geometric criterion, not a tuned tolerance.
    e1, e2 = out.get('deviation', (0.0, 0.0))
    dom = 0 if e1 >= e2 else 1
    Sd = (S1, S2)[dom]
    nbase = out['levels_run'][0]
    du_ = (Sd.U[-Sd.p - 1] - Sd.U[Sd.p]) / max(nbase - 1, 1); dv_ = (Sd.V[-Sd.q - 1] - Sd.V[Sd.q]) / max(nbase - 1, 1)
    def _step_at(prm):
        d = Sd.derivs(prm[2 * dom], prm[2 * dom + 1])
        return float(np.hypot(np.linalg.norm(d[1]) * du_, np.linalg.norm(d[2]) * dv_))
    closed = [b for b in out['branches'] if b['kind'] == 'closed' and len(b.get('xyz', [])) >= 8]
    for b in closed:
        P = np.asarray(b['xyz'])[:-1]                 # the loop's last point repeats its first
        prm = np.asarray(b['params'])[:-1]
        seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
        a = np.concatenate([[0.0], np.cumsum(seg)])[:-1]; L = float(seg.sum())
        if L <= 0:
            continue
        d2 = np.linalg.norm(P[None, :, :] - P[:, None, :], axis=2)
        arc = np.abs(a[None, :] - a[:, None]); arc = np.minimum(arc, L - arc)
        mask = arc >= 0.25 * L
        np.fill_diagonal(d2, np.inf)
        if not mask.any():
            continue
        dmin = float(d2[mask].min()); ii, jj = np.unravel_index(np.argmin(np.where(mask, d2, np.inf)), d2.shape)
        step_loc = max(_step_at(prm[ii]), _step_at(prm[jj]))
        b['bridge'] = dmin; b['bridge_step'] = step_loc
        if dmin < step_loc:
            reasons.append(dict(kind='arc-bridge', level=0,
                                msg='two arcs of one closed loop, a quarter-loop or more apart along it, pass %.4f mm apart in 3D - under the local mesh step %.4f mm at the approach. A bridge and a genuine thin neck look the same at this resolution, so the loop is refused rather than corrected' % (dmin, step_loc),
                                distance=dmin, step=step_loc, xyz=b['xyz'][0]))
    for i in range(len(closed)):
        for j in range(i + 1, len(closed)):
            Pa, Pb = np.asarray(closed[i]['xyz']), np.asarray(closed[j]['xyz'])
            dmat = np.linalg.norm(Pa[:, None, :] - Pb[None, :, :], axis=2)
            ia, jb = np.unravel_index(np.argmin(dmat), dmat.shape)
            d = float(dmat[ia, jb])
            closed[i]['pair_bridge'] = min(closed[i].get('pair_bridge', 1e300), d)
            closed[j]['pair_bridge'] = min(closed[j].get('pair_bridge', 1e300), d)
            step_loc = max(_step_at(closed[i]['params'][ia]), _step_at(closed[j]['params'][jb]))
            if d < step_loc:
                reasons.append(dict(kind='arc-bridge', level=0,
                                    msg='two closed loops pass %.4f mm apart - under the local mesh step %.4f mm at the approach. Two loops this close and one bridged loop look the same at this resolution, so the pair is refused rather than corrected' % (d, step_loc),
                                    distance=d, step=step_loc, xyz=closed[i]['xyz'][0]))
    out['counts_ignored_refusal'] = cs[0]
    out['lengths'] = Ls; out['per_level_counts'] = cs
    out['status'] = 'REFUSED' if reasons else 'OK'
    out['refusals'] = reasons
    out['counts'] = None if reasons else cs[0]
    out['t_total'] = time.time() - t0
    return out
