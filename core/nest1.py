"""nest1: nest layered thin sheets with no crossing, solving POSE and SHAPE together. numpy + scipy.spatial.
For any set of thin oriented sheets that must stack without passing through each other: petals, scales, feathers, roof tiles, leaf layers,
cladding panels, shell plates. Nothing here knows the object. The caller supplies:
  make(i, p) -> dict(P (nu,nv,3) local mid-surface, T (nu,nv) thickness, U (nu,nv) length coord 0..1, V (nu,nv) -1..1)   shape of sheet i for shape values p
  M[i]       4x4 placement; hinge = local origin, axis = local x, length along local +y, face normal local +z
  shape      dict name -> dict(lo, hi, init (number or per-sheet array), weight)       the shape numbers the solver may change (curl, cup, width, ...)
  pose       dict(tilt=dict(max_deg, weight), slide=dict(max, weight))                    rotation about the hinge, slide along the length (fraction)
  order      earliest/innermost first; a sheet moves only to clear the sheets before it, so settled sheets never change
  side       -1: a sheet lies on the BACK (-N) face side of every sheet inside it (wrapping); +1 the front; per pair dict allowed
  clearance  gap needed between faces on top of half the two thicknesses; u_free: length coords below it are hub, exempt (counted)
Search: for each sheet, candidates are spread over (pose + shape) space and tried CHEAPEST FIRST (weighted normalised change from the start); the first that
clears the neighbours at both the coarse and the fine sample wins. Nothing clears -> the least-violating candidate is kept and the sheet is reported with its
blocking neighbours, the depth, and what each single parameter does ALONE with its range doubled (a limit, or the geometry?).
Final check is independent of the search: every geometrically overlapping pair, full-resolution sample, and EXACT surface crossings (grid edges of one sheet
against the triangles of the other), so a sign test fooled at an edge cannot pass a crossing.
hub_radius(widths, fill) gives the attach-ring radius that lets the sheet bases sit side by side around the axis.
"""
import itertools
import numpy as np
from scipy.spatial import cKDTree
from constrain1 import _Sh, _sheet_xf, _unit, Result


def hub_radius(widths, fill=1.0):
    """Radius of a ring on which sheet bases of the given full widths sit side by side: sum(widths) / (2 pi fill). fill < 1 lets bases overlap."""
    return float(np.sum(widths) / (2 * np.pi * fill))


def _halton(n, d, skip=20):
    pr = [2, 3, 5, 7, 11, 13, 17, 19][:d]; out = np.zeros((n, d))
    for k, b in enumerate(pr):
        for i in range(n):
            f, r, x = 1.0, 0.0, i + skip
            while x > 0: f /= b; r += f * (x % b); x //= b
            out[i, k] = r
    return out


def _crossings(Pa, shape_a, Pb, shape_b, Ua, u_free, tol=1e-12):
    """Exact count of grid edges of A that pass through triangles of B (Moller-Trumbore, segment test). Pa, Pb: (nu,nv,3) world grids."""
    def edges(P, U):
        nu, nv = P.shape[:2]; e0 = P[:-1, :].reshape(-1, 3); e1 = P[1:, :].reshape(-1, 3); u0 = U[:-1, :].reshape(-1)
        f0 = P[:, :-1].reshape(-1, 3); f1 = P[:, 1:].reshape(-1, 3); u1 = U[:, :-1].reshape(-1)
        return np.concatenate([e0, f0]), np.concatenate([e1, f1]), np.concatenate([u0, u1])
    def tris(P):
        nu, nv = P.shape[:2]; a = P[:-1, :-1].reshape(-1, 3); b = P[1:, :-1].reshape(-1, 3); c = P[1:, 1:].reshape(-1, 3); d = P[:-1, 1:].reshape(-1, 3)
        return np.concatenate([a, a]), np.concatenate([b, c]), np.concatenate([c, d])
    s0, s1, su = edges(Pa, Ua); A, B, C = tris(Pb)
    keep = su >= u_free; s0, s1 = s0[keep], s1[keep]
    lo = np.minimum(A, np.minimum(B, C)).min(0) - 1e-6; hi = np.maximum(A, np.maximum(B, C)).max(0) + 1e-6
    m = ~((np.maximum(s0, s1) < lo).any(1) | (np.minimum(s0, s1) > hi).any(1)); s0, s1 = s0[m], s1[m]
    if len(s0) == 0: return 0
    tl = np.minimum(A, np.minimum(B, C)); th = np.maximum(A, np.maximum(B, C)); cnt = 0
    for k in range(0, len(s0), 400):                                     # chunk the edges
        a0, a1 = s0[k:k + 400], s1[k:k + 400]; dvec = a1 - a0
        ov = ~((np.maximum(a0, a1)[:, None, :] < tl[None]).any(2) | (np.minimum(a0, a1)[:, None, :] > th[None]).any(2))
        ei, ti = np.where(ov)
        if len(ei) == 0: continue
        e1_, e2_ = (B - A)[ti], (C - A)[ti]; h = np.cross(dvec[ei], e2_); a_ = (e1_ * h).sum(1); ok = np.abs(a_) > tol
        f = 1.0 / np.where(ok, a_, 1.0); sv = a0[ei] - A[ti]; u = f * (sv * h).sum(1); q = np.cross(sv, e1_); v = f * (dvec[ei] * q).sum(1); t = f * (e2_ * q).sum(1)
        cnt += int((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)).sum())
    return cnt


def nest(n, make, M, shape=None, pose=None, order=None, clearance=0.008, side=-1, u_free=0.3, reach=None, candidates=900, verbose=False, seed_shape=None, solve=True):
    """solve=False: measure only (no sheet changes) - the search is skipped and the independent final check reports the arrangement as given."""
    order = list(range(n)) if order is None else list(order); rank = {s: r for r, s in enumerate(order)}
    shape = {} if shape is None else shape; pose = dict(tilt=dict(max_deg=10.0, weight=1.0), slide=dict(max=0.05, weight=1.0)) if pose is None else pose
    names = [('shape', k) for k in shape] + [('pose', k) for k in pose]
    def init_of(k, i):
        v = shape[k].get('init', 0.0); return float(v[i]) if np.ndim(v) else float(v)
    cur = [dict(shape={k: init_of(k, i) for k in shape}, pose=dict(tilt=0.0, slide=0.0)) for i in range(n)]
    def side_of(i, j): return side[(i, j)] if isinstance(side, dict) else (1 if side >= 0 else -1)
    def build(i, st):
        d = make(i, st['shape']); d = dict(d); d['M'] = M[i]; sh = _Sh(d, (3, 3), (2, 2)); L = float(np.linalg.norm(np.asarray(d['P'], float)[-1].mean(0) - np.asarray(d['P'], float)[0].mean(0)))
        xf = _sheet_xf(st['pose']['tilt'], 1.0, 1.0, st['pose']['slide'] * L); return sh, xf, d
    def pts(sh, xf, ix): return sh.world(xf, ix)
    geo = [None] * n; cen = np.zeros((n, 3)); rad = np.zeros(n)
    def refresh(i):
        sh, xf, d = build(i, cur[i]); P, N, T, U, V = pts(sh, xf, sh.ix_ref); rim = (np.abs(V) > 0.96) | (U > 0.985) | (U < 0.015)
        geo[i] = dict(sh=sh, xf=xf, d=d, P=P, N=N, T=T, rim=rim); cen[i] = P.mean(0); rad[i] = np.linalg.norm(P - cen[i], axis=1).max()
    for i in range(n): refresh(i)
    reach = float(reach) if reach else 8 * clearance + 0.03
    def near(i, st_c=None):
        sh, xf, _ = build(i, st_c or cur[i]) if st_c else (geo[i]['sh'], geo[i]['xf'], None); P = pts(sh, xf, sh.ix_pts)[0]; c = P.mean(0); r = np.linalg.norm(P - c, axis=1).max()
        return [j for j in order if rank[j] < rank[i] and np.linalg.norm(cen[j] - c) < rad[j] + r + reach]
    def evaluator(i, nb, fine):
        Q = np.concatenate([geo[j]['P'] for j in nb]); Nq = np.concatenate([geo[j]['N'] for j in nb]); Tq = np.concatenate([geo[j]['T'] for j in nb]); rq = np.concatenate([geo[j]['rim'] for j in nb])
        sd = np.concatenate([np.full(len(geo[j]['P']), side_of(i, j)) for j in nb]); tree = cKDTree(Q)
        def f(st):
            sh, xf, _ = build(i, st); P, _, T, U, _ = pts(sh, xf, sh.ix_pts if fine else sh.ix_c); d, ix = tree.query(P, k=3, distance_upper_bound=reach)
            ok = np.isfinite(d) & (U >= u_free)[:, None]
            if not ok.any(): return -1.0
            ix = np.minimum(ix, len(Q) - 1); need = 0.5 * (T[:, None] + Tq[ix]) + clearance; sg = ((P[:, None, :] - Q[ix]) * Nq[ix]).sum(2); sg = np.where(rq[ix], d, sd[ix] * sg)
            return float(np.where(ok, need - sg, -np.inf).max())
        return f
    failed = []; used = []; before = np.full(n, -np.inf); after = np.full(n, -np.inf); pair_checks = 0; overlapped = 0
    for i in order:
        nb = near(i); pair_checks += len(nb)
        if not nb: refresh(i); continue
        fine = evaluator(i, nb, True); coarse = evaluator(i, nb, False); v0 = fine(cur[i]); before[i] = v0
        if v0 > 0 and not solve:
            overlapped += 1
        if v0 > 0 and solve:
            overlapped += 1
            dims = len(names); x0 = np.zeros(dims); lim = []
            for kind, k in names:
                if kind == 'shape': lim.append((shape[k]['lo'] - init_of(k, i), shape[k]['hi'] - init_of(k, i), shape[k].get('weight', 1.0)))
                elif k == 'tilt': a = np.radians(pose['tilt']['max_deg']); lim.append((-a, a, pose['tilt'].get('weight', 1.0)))
                else: a = pose['slide']['max']; lim.append((-a, a, pose['slide'].get('weight', 1.0)))
            def mk(u):                                                                 # u in [-1, 1]^d -> state
                st = dict(shape=dict(cur[i]['shape']), pose=dict(cur[i]['pose']))
                for (kind, k), uu, (lo, hi, w) in zip(names, u, lim):
                    val = uu * (hi if uu >= 0 else -lo)
                    if kind == 'shape': st['shape'][k] = init_of(k, i) + val
                    else: st['pose'][k] = val
                return st
            cands = [np.zeros(dims)]
            for dd in range(dims):                                                      # 1-D scans first
                for a in np.linspace(-1, 1, 17):
                    u = np.zeros(dims); u[dd] = a; cands.append(u)
            if dims > 1: cands += list(2 * _halton(candidates, dims) - 1)
            cost = lambda u: sum(w * abs(uu) for uu, (lo, hi, w) in zip(u, lim))
            cands = sorted(cands, key=cost); best = (v0, cur[i], 0.0); chosen = None
            for u in cands:
                st = mk(u); vc = coarse(st)
                if vc > 0.25 * clearance: continue
                vf = fine(st)
                if vf < best[0]: best = (vf, st, cost(u))
                if vf <= 0: chosen = (st, cost(u), u); break
            if chosen is None:
                for u in cands[::max(len(cands) // 200, 1)]:
                    st = mk(u); vf = fine(st)
                    if vf < best[0]: best = (vf, st, cost(u))
                cur[i] = best[1]
            else:
                cur[i] = chosen[0]; used.append((i, chosen[1], [names[k][1] for k, uu in enumerate(chosen[2]) if abs(uu) > 1e-9]))
            refresh(i)
        else: refresh(i)
        fine2 = evaluator(i, nb, True); vend = fine2(cur[i]); after[i] = vend
        if vend > 0:
            info = dict(sheet=i, before=float(v0), after=float(vend), applied=dict(cur[i]), alone={})
            for kind, k in names:                                                       # each parameter alone, range doubled
                got = None
                for a in np.linspace(-2, 2, 33):
                    st = dict(shape=dict(cur[i]['shape']), pose=dict(cur[i]['pose']))
                    st = dict(shape={kk: init_of(kk, i) for kk in shape}, pose=dict(tilt=0.0, slide=0.0))
                    if kind == 'shape': lo, hi = shape[k]['lo'] - init_of(k, i), shape[k]['hi'] - init_of(k, i); st['shape'][k] = init_of(k, i) + (a * hi if a >= 0 else -a * lo)
                    elif k == 'tilt': st['pose']['tilt'] = a * np.radians(pose['tilt']['max_deg'])
                    else: st['pose']['slide'] = a * pose['slide']['max']
                    if fine2(st) <= 0 and got is None: got = float(st['shape'][k] if kind == 'shape' else np.degrees(st['pose'][k]) if k == 'tilt' else st['pose'][k])
                info['alone'][k] = got
            failed.append(info)
        if verbose: print(i, 'before %.4f after %.4f' % (v0, vend), flush=True)
    # ---- independent final check
    chk = dict(pairs=0, bad_pairs=0, crossing_edges=0, points=0, worst=-np.inf); bad = []
    full = []
    for i in range(n):
        d = geo[i]['d']; sh = geo[i]['sh']; ix = np.arange(len(sh.full[0])); P, N, T, U, V = sh.world(geo[i]['xf'], ix); nu, nv = sh.nu, sh.nv
        full.append(dict(P=P, N=N, T=T, U=U, V=V, grid=P.reshape(nu, nv, 3), Ug=U.reshape(nu, nv), tree=cKDTree(P), rim=(np.abs(V) > 0.96) | (U > 0.985) | (U < 0.015)))
    c2 = np.array([f['P'].mean(0) for f in full]); r2 = np.array([np.linalg.norm(f['P'] - c, axis=1).max() for f, c in zip(full, c2)])
    for i in order:
        for j in order:
            if rank[j] >= rank[i] or np.linalg.norm(c2[i] - c2[j]) > r2[i] + r2[j] + reach: continue
            fi, fj = full[i], full[j]; d, ix = fj['tree'].query(fi['P'], distance_upper_bound=reach); ok = np.isfinite(d) & (fi['U'] >= u_free); chk['pairs'] += 1
            nviol = 0; w = -np.inf
            if ok.any():
                k = np.where(ok)[0]; ixk = ix[k]; need = 0.5 * (fi['T'][k] + fj['T'][ixk]) + clearance; sg = ((fi['P'][k] - fj['P'][ixk]) * fj['N'][ixk]).sum(1)
                sg = np.where(fj['rim'][ixk], d[k], side_of(i, j) * sg); vv = need - sg; nviol = int((vv > 0).sum()); w = float(vv.max())
            cr = _crossings(fi['grid'][::2, ::2], None, fj['grid'][::2, ::2], None, fi['Ug'][::2, ::2], u_free)
            if nviol or cr: chk['bad_pairs'] += 1; chk['points'] += nviol; chk['crossing_edges'] += cr; chk['worst'] = max(chk['worst'], w); bad.append((i, j, w, cr))
    chk['worst'] = float(chk['worst']) if np.isfinite(chk['worst']) else 0.0
    nfail = len(failed); mu = {}
    for _, _, ms in used: key = '+'.join(ms) or 'none'; mu[key] = mu.get(key, 0) + 1
    rep = [dict(name='nest_pairs', ok=True, worst=0.0, message='%d sheets, %d sheet-vs-earlier checks found by geometry, %d sheets overlapped before the solve; face gap needed = half thicknesses + %.4g; hub exempt below length coord %.2f' % (n, pair_checks, overlapped, clearance, u_free)),
           dict(name='nest_cleared', ok=nfail == 0, worst=float(after.max()) if n else 0.0, failed=[f['sheet'] for f in failed],
                message='%d of %d overlapping sheets cleared; changes used (cheapest first): %s%s' % (overlapped - nfail, overlapped, ', '.join('%s x%d' % kv for kv in sorted(mu.items())) or 'none',
                        '' if nfail == 0 else '; %d NOT cleared: %s' % (nfail, '; '.join('sheet %d from %.4f to %.4f too close/crossed (alone, range doubled: %s)' % (f['sheet'], f['before'], f['after'], ', '.join('%s %s' % (k, ('%.3g' % v) if v is not None else 'cannot') for k, v in f['alone'].items())) for f in failed[:8])))),
           dict(name='nest_final_check', ok=chk['bad_pairs'] == 0, worst=chk['worst'], pairs=bad,
                message='independent check, full resolution, every overlapping pair: %d pairs, %d violating (%d points inside the needed gap, %d crossing edges, worst %.4f)%s' % (chk['pairs'], chk['bad_pairs'], chk['points'], chk['crossing_edges'], chk['worst'], '' if not bad else '; worst (outer, inner, depth, crossings): ' + ', '.join('(%d,%d,%.4f,%d)' % b for b in sorted(bad, key=lambda b: -b[2])[:5])))]
    if not solve:                                                       # a check that cannot pass is worse than no check
        rep[1] = dict(name='nest_measured', ok=True, worst=0.0,
                      message='solve=False: no sheet was moved, so there is nothing to clear; %d sheets overlap as given and the arrangement is what nest_final_check measures' % overlapped)
    return Result(nfail == 0 and chk['bad_pairs'] == 0, rep, mats=np.stack([M[i] @ geo[i]['xf'] for i in range(n)]), state=cur, failed_sheets=failed, final=chk, before=before, after=after, grids=[g['d'] for g in geo])


def self_clearance(P, T=None, U=None, clearance=0.008, rows=12, skip=2, sep=None):
    """Signed per-row self-clearance of ONE sheet that overlaps itself (a rolled sheet, a spiral, a funnel, a folded panel): layer A against layer B of the same grid.
    P (nu,nv,3) world mid-surface grid, T (nu,nv) thickness, U (nu,nv) length coord (default 0..1 along axis 0).
    Layers are told apart by SURFACE separation, not by distance: two points are different layers when their arclength apart along the grid exceeds `sep`
    (default 3 x the largest thickness + clearance), so a spiral's next turn counts and a point's own neighbours do not.
    Per row band (the grid split into `rows` bands along u) it reports: the smallest FACE GAP to another layer (distance minus half the two thicknesses; negative = inside
    the faces' thickness), the number of points closer than the needed gap, and the number of grid edges that EXACTLY cross another layer's triangles (a surface crossing,
    the case a distance test only approximates). Returns Result with .table (list of dict(u0, u1, min_gap, n_close, n_cross, ok)); report names every failing band."""
    P = np.asarray(P, float); nu, nv = P.shape[:2]; T = np.full((nu, nv), 0.01) if T is None else np.asarray(T, float)
    U = np.repeat(np.linspace(0, 1, nu)[:, None], nv, 1) if U is None else np.asarray(U, float)
    X = P.reshape(-1, 3); Tt = T.reshape(-1); Ur = U.reshape(-1); iu = np.repeat(np.arange(nu), nv); iv = np.tile(np.arange(nv), nu)
    du_row = np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1)                       # row spacing per u step (local, so a width change across rows cannot inflate it)
    sv = np.concatenate([np.zeros((nu, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), axis=1)], 1)   # per-row arclength: only ever compared WITHIN one row
    dvc = np.linalg.norm(np.diff(P, axis=1), axis=2)                                  # per-cell across spacing (local; a row of growing width is not one mean)
    dv_pt = np.concatenate([dvc[:, :1], 0.5 * (dvc[:, 1:] + dvc[:, :-1]), dvc[:, -1:]], 1)
    sep = float(sep) if sep else 3 * float(Tt.max()) + clearance
    def _sdist(ia, ja, ib, jb):                                                     # surface separation along the grid. Same row: exact arclength within that row.
        same = ia == ib                                                             # Different rows: the across-rows term is the local row spacing x steps,
        du = 0.5 * (du_row[np.minimum(ia, nu - 2)] + du_row[np.minimum(ib, nu - 2)])  # never the arclength difference (a width change is not a distance).
        dv = 0.5 * (dv_pt[ia, ja] + dv_pt[ib, jb])
        return np.where(same, np.abs(sv[ia, ja] - sv[ib, jb]), np.maximum(np.abs(ia - ib) * du, np.abs(ja - jb) * dv))
    R = 4 * (float(Tt.max()) + clearance) + 2 * float(np.linalg.norm(np.diff(P, axis=1), axis=2).max())            # search radius: a few thicknesses, so the gap is a number and not just a flag
    tree = cKDTree(X); A_ = []; B_ = []                                            # chunked k-nearest pair collection, bounded memory
    for c0 in range(0, len(X), 1500):
        d_, i_ = tree.query(X[c0:c0 + 1500], k=min(160, len(X)), distance_upper_bound=R)
        for r_ in range(len(d_)):
            row = i_[r_][np.isfinite(d_[r_])]; row = row[row > c0 + r_]
            A_.append(np.full(len(row), c0 + r_)); B_.append(row)
    pairs = np.stack([np.concatenate(A_), np.concatenate(B_)], 1) if A_ else np.zeros((0, 2), int)
    a, b = pairs[:, 0], pairs[:, 1]; dsep = _sdist(iu[a], iv[a], iu[b], iv[b]); m = dsep > sep; a, b = a[m], b[m]
    d = np.linalg.norm(X[a] - X[b], axis=1); gap = d - 0.5 * (Tt[a] + Tt[b]); close_pt = np.zeros(nu * nv, bool); mingap = np.full(nu * nv, np.inf)
    for idx in (a, b): np.minimum.at(mingap, idx, gap)
    need_hit = gap < clearance; close_pt[a[need_hit]] = True; close_pt[b[need_hit]] = True
    # exact crossings: grid edges against triangles of a different layer (candidates from triangle centres)
    tri_c = []; tri_ij = []
    A = P[:-1, :-1]; B = P[1:, :-1]; C = P[1:, 1:]; D = P[:-1, 1:]
    TA = np.concatenate([A.reshape(-1, 3), A.reshape(-1, 3)]); TB = np.concatenate([B.reshape(-1, 3), C.reshape(-1, 3)]); TC = np.concatenate([C.reshape(-1, 3), D.reshape(-1, 3)])
    cu, cv = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing='ij'); tiu = np.tile(cu.ravel(), 2); tiv = np.tile(cv.ravel(), 2)
    e0 = np.concatenate([P[:-1, :].reshape(-1, 3), P[:, :-1].reshape(-1, 3)]); e1 = np.concatenate([P[1:, :].reshape(-1, 3), P[:, 1:].reshape(-1, 3)])
    eu = np.concatenate([np.repeat(np.arange(nu - 1), nv), np.repeat(np.arange(nu), nv - 1)]); ev = np.concatenate([np.tile(np.arange(nv), nu - 1), np.tile(np.arange(nv - 1), nu)])
    tc = (TA + TB + TC) / 3; ttree = cKDTree(tc); mid = 0.5 * (e0 + e1); rr = float(np.linalg.norm(e1 - e0, axis=1).max()) + float(np.linalg.norm(TB - TA, axis=1).max()) + 1e-6
    cross_row = np.zeros(nu, int)
    for c0 in range(0, len(mid), 1000):                                     # chunk: ball lists for a few edges at a time, memory bounded
        nbrs = ttree.query_ball_point(mid[c0:c0 + 1000], rr)
        ei = np.concatenate([np.full(len(l), c0 + k) for k, l in enumerate(nbrs)]).astype(int) if len(nbrs) else np.zeros(0, int); ti = np.concatenate([np.array(l, int) for l in nbrs]) if len(nbrs) else np.zeros(0, int)
        if len(ei) == 0: continue
        keepm = (np.abs(eu[ei] - tiu[ti]) > skip) | (np.abs(ev[ei] - tiv[ti]) > skip)
        keepm &= _sdist(eu[ei], ev[ei], tiu[ti], tiv[ti]) > sep
        ei_, ti_ = ei[keepm], ti[keepm]
        if len(ei_) == 0: continue
        dv = e1[ei_] - e0[ei_]; E1 = (TB - TA)[ti_]; E2 = (TC - TA)[ti_]; h = np.cross(dv, E2); a_ = (E1 * h).sum(1); ok = np.abs(a_) > 1e-14; f = 1.0 / np.where(ok, a_, 1.0)
        sv_ = e0[ei_] - TA[ti_]; uu = f * (sv_ * h).sum(1); q = np.cross(sv_, E1); vv = f * (dv * q).sum(1); tt = f * (E2 * q).sum(1)
        hit = ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (tt >= 0) & (tt <= 1)
        for k in np.unique(ei_[hit]): cross_row[eu[k]] += 1
    edges = np.linspace(0, nu, rows + 1).astype(int); table = []; rep = []
    for r in range(rows):
        lo, hi = edges[r], max(edges[r + 1], edges[r] + 1); sel = (iu >= lo) & (iu < hi); mg = float(mingap[sel].min()) if sel.any() else np.inf; nc = int(close_pt[sel].sum()); nx = int(cross_row[lo:hi].sum())
        table.append(dict(u0=float(Ur.reshape(nu, nv)[lo, 0]), u1=float(Ur.reshape(nu, nv)[min(hi, nu) - 1, 0]), min_gap=mg if np.isfinite(mg) else None, n_close=nc, n_cross=nx, ok=(nc == 0 and nx == 0)))
    bad = [t_ for t_ in table if not t_['ok']]
    rep.append(dict(name='self_clearance', ok=not bad, worst=float(-min([t_['min_gap'] for t_ in table if t_['min_gap'] is not None] or [0])), table=table,
                    message='%d row bands, layers told apart by surface separation > %.4g; needed face gap %.4g; %s' % (rows, sep, clearance, 'all bands clear' if not bad else '; '.join('u %.2f..%.2f: min face gap %s, %d points inside the needed gap, %d crossing edges' % (t_['u0'], t_['u1'], ('%.4f' % t_['min_gap']) if t_['min_gap'] is not None else 'none', t_['n_close'], t_['n_cross']) for t_ in bad[:6]))))
    return Result(not bad, rep, table=table)


def stack_capacity(tilts_deg, lengths, thickness_fn, clearance=0.008, u_free=0.3):
    """Angular room of layers that share a hinge axis and differ by tilt (cones nested like a rose, scales, a fan of leaves).
    Two adjacent layers separated by dtheta (radians) are dtheta * d apart at distance d along the sheet, so they can only clear where
    dtheta * d >= half the two thicknesses + clearance. Per adjacent pair (sorted by tilt) this gives the length coordinate u* where that first holds
    (d = u * length of the shorter) and flags the pairs where it never does (u* > 1): those cannot be cleared by pose, whatever the solver does.
    tilts_deg (n,), lengths (n,), thickness_fn(u) -> thickness at length coordinate u. Returns Result with .u_star (n-1,) and a report naming the pairs
    that clear only beyond the hub (u* > u_free) and the pairs that never clear (u* > 1). Rule, not a guess: it is the arithmetic of the stack."""
    tilts = np.radians(np.asarray(tilts_deg, float)); o = np.argsort(tilts); th = tilts[o]; L = np.asarray(lengths, float)[o]; us = np.linspace(0.02, 1.0, 99); ustar = np.full(len(o) - 1, np.inf)
    for k in range(len(o) - 1):
        dth = th[k + 1] - th[k]; Lk = min(L[k], L[k + 1]); need = thickness_fn(us) + clearance; ok = dth * us * Lk >= need
        if ok.any(): ustar[k] = float(us[np.argmax(ok)])
    never = np.where(~np.isfinite(ustar))[0]; late = np.where(np.isfinite(ustar) & (ustar > u_free))[0]
    rep = [dict(name='stack_capacity', ok=len(never) == 0 and len(late) == 0, worst=float(np.nanmax(np.where(np.isfinite(ustar), ustar, 9.0))) if len(ustar) else 0.0, never=never.tolist(), late=late.tolist(),
                message='%d adjacent layer pairs by tilt order: %d clear inside the hub (u* <= %.2f), %d only beyond it (u* %.2f..%.2f), %d NEVER clear by tilt spacing (the step in tilt times the length is under the needed gap everywhere)%s' % (
                    len(ustar), len(ustar) - len(never) - len(late), u_free, len(late), float(np.min(ustar[late])) if len(late) else 0.0, float(np.max(ustar[late])) if len(late) else 0.0, len(never),
                    '' if not len(never) else '; first never-clearing tilt steps (deg): ' + ', '.join('%.2f->%.2f' % (np.degrees(th[k]), np.degrees(th[k + 1])) for k in never[:6])))]
    return Result(len(never) == 0 and len(late) == 0, rep, u_star=ustar)


def stack_offsets(tilts_deg, lengths, thickness_fn, clearance=0.008, u_free=0.3):
    """The per-layer RADIAL offset that clears a stack on a shared hinge from u_free onward, when tilt spacing alone cannot.
    Layers attached at radii r_k (sorted by tilt, outer last): at distance d along the sheets the gap between adjacent layers is
    (r_{k+1} - r_k) + d * dtheta, so choosing r_{k+1} - r_k = needed_gap - u_free * L * dtheta (floored at 0) clears the pair from u_free on.
    Returns Result with .radii (n, attachment radius per layer, sorted by tilt) and .per_layer (the offset each layer needs). The total span
    (radii[-1] - radii[0]) is what the receptacle must be: a real flower's receptacle has a span, which is exactly why its petals can overlap in
    projection without colliding. This is the fix when stack_capacity says pairs never clear by tilt."""
    tilts = np.radians(np.asarray(tilts_deg, float)); o = np.argsort(tilts); th = tilts[o]; L = np.asarray(lengths, float)[o]; need = float(thickness_fn(u_free)) + clearance
    dth = np.diff(th); Lk = np.minimum(L[:-1], L[1:]); dr = np.maximum(0.0, need - u_free * Lk * dth); radii = np.concatenate([[0.0], np.cumsum(dr)])
    worst = float(dr.max()); rep = [dict(name='stack_offsets', ok=True, worst=worst, per_layer=dr, radii=radii,
                message='radial offset per layer (tilt order, inner to outer): %.4f..%.4f, total receptacle span %.3f over %d layers; pairs needing no offset (tilt alone already clears from u %.2f): %d of %d. With these radii the stack clears from u %.2f at every layer; tilt alone cleared %d of %d pairs there' % (
                    float(dr.min()), worst, float(radii[-1]), len(radii), u_free, int((dr == 0).sum()), len(dr), u_free, int((dr == 0).sum()), len(dr)))]
    return Result(True, rep, radii=radii, per_layer=dr)


def sector_clearance(azimuths_deg, radii, half_widths, clearance=0.008, thickness=0.0, pairs='azimuth', radial_gate=True):
    """Lateral (azimuth) clearance of sheets arranged around an axis: petals, scales, blades, fins, cladding fins on a drum.
    Sheets i and j adjacent in AZIMUTH (circular order, both sides) cross laterally when a sheet's half-width exceeds what the gap
    between their azimuths leaves: at radius r, a flat upright sheet of half-width w fits beside a gap of angle dphi only while
    w <= r * tan(dphi / 2); the angular form of the same rule is w <= r * dphi / 2 (they agree for narrow gaps; BOTH are reported).
    azimuths_deg (n,), radii (n,) or (n, bands), half_widths (n,) or (n, bands): radius and half-width per sheet, optionally per band
    (columns = bands along the sheet, e.g. distance from the hinge, so a flaring sheet is checked where it flares).
    Returns Result with .table: per failing (sheet, band, side): the neighbour, the gap angle, the half-width limit and the actual half-width.
    Lateral clearance reported = r * tan(dphi/2) - w (negative = crossing by that much). A sheet needs clearance on BOTH sides."""
    az = np.asarray(azimuths_deg, float); n = len(az)
    r = np.asarray(radii, float); w = np.asarray(half_widths, float)
    if r.ndim == 1: r = np.repeat(r[:, None], w.shape[1] if w.ndim > 1 else 1, 1)
    if w.ndim == 1: w = np.repeat(w[:, None], r.shape[1] if r.ndim > 1 else 1, 1)
    bands = r.shape[1]; need = clearance + thickness
    if isinstance(pairs, str) and pairs == 'all': pair_list = [(i, j) for i in range(n) for j in range(i + 1, n)]
    elif isinstance(pairs, str) and pairs == 'sequence': pair_list = [(i, i + 1) for i in range(n - 1)]
    elif isinstance(pairs, str) and pairs == 'azimuth':
        o = np.argsort(az); pair_list = [(o[k], o[(k + 1) % n]) for k in range(n)]
    else: pair_list = [tuple(x) for x in pairs]
    def agap(i, j):
        g = abs(az[i] - az[j]) % 360.0; return min(g, 360.0 - g)
    table = []; worst = np.inf
    for i, j in pair_list:
        g = agap(i, j); half = np.radians(g) / 2
        for b in range(bands):
            if radial_gate and abs(r[i, b] - r[j, b]) >= need: continue              # stacked apart in radius: they pass over each other, no lateral conflict
            rb = 0.5 * (r[i, b] + r[j, b])
            sep = 2 * rb * np.sin(half); sep_flat = 2 * rb * np.tan(half)            # centreline distance of two blades dphi apart at radius r (chord; flat-sheet form)
            margin = sep - w[i, b] - w[j, b]
            if margin < need:
                table.append(dict(sheets=(int(i), int(j)), band=b, gap_deg=float(g), radius=float(rb), centreline_sep=float(sep),
                                  centreline_sep_flat=float(sep_flat), half_widths=(float(w[i, b]), float(w[j, b])), clearance=float(margin - need)))
                worst = min(worst, margin - need)
    worst = float(worst) if np.isfinite(worst) else 0.0
    bad_sheets = sorted(set(x for t in table for x in t['sheets']))
    rep = [dict(name='sector_clearance', ok=len(table) == 0, worst=worst, table=table,
                message='%d sheets, %d azimuth pairs (%s); the rule: two blades dphi apart at radius r have centrelines 2 r sin(dphi/2) apart; they cross laterally when w_i + w_j exceeds that (need %.4g more); pairs stacked >= %.4g apart in radius pass over each other and are exempt; %s' % (
                    n, len(pair_list), pairs if isinstance(pairs, str) else 'given', need, need,
                    'all pairs clear at every band' if not table else '%d sheets in failing pairs: %s' % (len(bad_sheets), '; '.join(
                        'sheets %d-%d band %d (gap %.1f deg, r %.3f): widths %.3f+%.3f vs separation %.3f, short %.4f' % (
                            t['sheets'][0], t['sheets'][1], t['band'], t['gap_deg'], t['radius'], t['half_widths'][0], t['half_widths'][1], t['centreline_sep'], -t['clearance']) for t in table[:8]))))]
    return Result(len(table) == 0, rep, table=table)
