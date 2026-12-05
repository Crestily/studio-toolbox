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
    segs = []; coplanar = 0; pairs = 0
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
            q0, q1 = r
            uv = []
            for q in (q0, q1):
                b1 = _bary(q, X1[F1[i]]); b2 = _bary(q, X2[F2[j]])
                uv.append(np.r_[b1 @ UV1[F1[i]], b2 @ UV2[F2[j]]])
            segs.append((q0, q1, uv[0], uv[1]))
    t_tri = time.time() - t0
    if not segs:
        return dict(branches=[], coplanar_pairs=coplanar, pairs=pairs, segments=0, t_tri=t_tri, t_refine=0.0, scale=scale)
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
                scale=scale, refine_fail=refine_fail, newton_calls=nref)


def intersect(S1, S2, n=40, tol=0.05, merge=1e-6, verify=True):
    """Returns dict: branches (list of dict kind/xyz/params/residual_max/length/closure_gap), counts by kind, timings, and when
    verify=True a rerun at 2n whose branch count and length are compared. tol is the chord error in model units."""
    r = _run(S1, S2, n, tol, merge)
    out = dict(r)
    out['counts'] = {k: sum(1 for b in r['branches'] if b['kind'] == k) for k in ('closed', 'open', 'junction')}
    out['n'] = n
    if verify:
        r2 = _run(S1, S2, 2 * n, tol, merge)
        c2 = {k: sum(1 for b in r2['branches'] if b['kind'] == k) for k in ('closed', 'open', 'junction')}
        L1 = sum(b['length'] for b in r['branches']); L2 = sum(b['length'] for b in r2['branches'])
        out['verify'] = dict(counts_2n=c2, length_n=L1, length_2n=L2, stable=(c2 == out['counts'] and abs(L1 - L2) <= 0.01 * max(L2, 1e-12)),
                             t_2n=r2['t_tri'] + r2['t_refine'])
    return out
