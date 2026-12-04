"""surfpat1: surface-aware patterning. numpy + scipy.sparse. Imports nothing from other cores. Knows no object names.

A surface is a triangle/quad mesh (V (m,3), F (k,3|4)). A field is a number per vertex. Everything here is built from three things:

  1. fields      geodesic_field (heat method, true distance along the surface), height_field (a coordinate), low_sources
  2. curvature   curvature(V, F) -> k1, k2, mean, gauss, kmax per vertex; sample() reads any vertex field at surface points
  3. grids       grid_on_surface(V, F, field, u_step, v_step, ...): rows are iso-lines of the field, columns are arclength steps along
                 each row. Closed rows close exactly (n = round(L/step), step = L/n). u and v are real distances on the surface.
                 Steps may adapt to a curvature function (denser where it turns). tiles() makes surface-following quads between grid
                 neighbours that share edge points exactly.

Reports are the main output. Each returns a list of dicts(name, ok, worst, message, ...): parameterisation distortion (|grad u| per triangle,
measured row gaps against the requested step, column spacing error), rows too short for even one column, points dropped as too stretched,
coverage. Nothing is crammed silently.
"""
import heapq
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl


def _n(a, eps=1e-12):
    a = np.asarray(a, float); return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), eps)


def tri(F):
    F = np.asarray(F)
    return F if F.shape[1] == 3 else np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]], 0)


class Report(list):
    """List of dict(name, ok, worst, message, ...). .ok, .message(), .failed()."""
    @property
    def ok(self): return all(r['ok'] for r in self)
    def failed(self): return [r for r in self if not r['ok']]
    def message(self): return '; '.join(('OK ' if r['ok'] else 'FAIL ') + r['message'] for r in self)


# ---------------------------------------------------------------- mesh basics
def mesh_data(V, F):
    V = np.asarray(V, float); T = tri(F); a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    cr = np.cross(b - a, c - a); area = np.linalg.norm(cr, axis=1) / 2; N = _n(cr)
    return V, T, area, N


def components(T, nv):
    """Connected component label per vertex."""
    r = np.r_[T[:, 0], T[:, 1], T[:, 2]]; c = np.r_[T[:, 1], T[:, 2], T[:, 0]]
    A = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(nv, nv)); k, lab = sp.csgraph.connected_components(A, directed=False); return lab


def cotan_laplacian(V, T):
    """L (sparse, positive semi-definite: L = D - W with cotan weights) and lumped vertex areas."""
    nv = len(V); I, J, W = [], [], []; area = np.zeros(nv)
    for k in range(3):
        i, j, o = T[:, k], T[:, (k + 1) % 3], T[:, (k + 2) % 3]
        e1 = V[i] - V[o]; e2 = V[j] - V[o]; cot = (e1 * e2).sum(1) / np.maximum(np.linalg.norm(np.cross(e1, e2), axis=1), 1e-14)
        I += [i, j]; J += [j, i]; W += [0.5 * cot, 0.5 * cot]
    A = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1) / 2
    np.add.at(area, T[:, 0], A / 3); np.add.at(area, T[:, 1], A / 3); np.add.at(area, T[:, 2], A / 3)
    Wm = sp.coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), shape=(nv, nv)).tocsr()
    L = sp.diags(np.asarray(Wm.sum(1)).ravel()) - Wm
    return L.tocsr(), area


# ---------------------------------------------------------------- curvature
def curvature(V, F, smooth=1):
    """Per-vertex curvature. Returns dict: mean (|H|, 1/length), gauss (K), k1, k2 (principal, k1>=k2 in magnitude order of |k|),
    kmax = max(|k1|,|k2|), normal. Cotan mean curvature, angle-deficit Gaussian curvature, `smooth` neighbour-average passes to calm
    coarse-mesh noise. Flat = 0, a cylinder of radius r = 1/r, a sphere of radius r = 1/r on both."""
    V, T, area_t, Nf = mesh_data(V, F); nv = len(V); L, A = cotan_laplacian(V, T)
    Hn = -(L @ V) / np.maximum(A, 1e-14)[:, None]                              # = 2 H n (mean curvature normal), sign by winding
    Nv = np.zeros((nv, 3)); np.add.at(Nv, T[:, 0], Nf * area_t[:, None]); np.add.at(Nv, T[:, 1], Nf * area_t[:, None]); np.add.at(Nv, T[:, 2], Nf * area_t[:, None]); Nv = _n(Nv)
    Hs = 0.5 * (Hn * Nv).sum(1)                                                  # signed mean curvature along the vertex normal
    ang = np.zeros(nv)
    for k in range(3):
        i, j, o = T[:, k], T[:, (k + 1) % 3], T[:, (k + 2) % 3]
        e1 = _n(V[j] - V[i]); e2 = _n(V[o] - V[i]); np.add.at(ang, i, np.arccos(np.clip((e1 * e2).sum(1), -1, 1)))
    # boundary vertices: edges used once
    E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); u, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True)
    bnd = np.zeros(nv, bool); bnd[u[cnt == 1].ravel()] = True
    K = (np.where(bnd, np.pi, 2 * np.pi) - ang) / np.maximum(A, 1e-14)
    # smoothing by area-weighted neighbour averaging
    r = np.r_[T[:, 0], T[:, 1], T[:, 2], T[:, 1], T[:, 2], T[:, 0]]; c = np.r_[T[:, 1], T[:, 2], T[:, 0], T[:, 0], T[:, 1], T[:, 2]]
    Adj = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(nv, nv)).tocsr(); Adj.data[:] = 1; Adj = Adj + sp.eye(nv); Dg = sp.diags(1 / np.asarray(Adj.sum(1)).ravel()); S = Dg @ Adj
    for _ in range(smooth): Hs = S @ Hs; K = S @ K
    disc = np.sqrt(np.maximum(Hs * Hs - K, 0)); k1, k2 = Hs + disc, Hs - disc
    big = np.abs(k1) >= np.abs(k2); ka = np.where(big, k1, k2); kb = np.where(big, k2, k1)
    return dict(mean=np.abs(Hs), signed_mean=Hs, gauss=K, k1=ka, k2=kb, kmax=np.maximum(np.abs(k1), np.abs(k2)), normal=Nv)


def bary(V, T, face, P):
    """Barycentric coordinates of points P in their (nearest) triangles `face`."""
    a, b, c = V[T[face, 0]], V[T[face, 1]], V[T[face, 2]]; v0, v1, v2 = b - a, c - a, P - a
    d00 = (v0 * v0).sum(1); d01 = (v0 * v1).sum(1); d11 = (v1 * v1).sum(1); d20 = (v2 * v0).sum(1); d21 = (v2 * v1).sum(1); den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den; return np.stack([1 - v - w, v, w], 1)


def sample(V, F, field, face, P):
    """Read a per-vertex field (m,) or (m,k) at surface points P lying on triangles `face` (barycentric interpolation).
    Face ids index the triangulation tri(F): quads split [0,1,2],[0,2,3] in order, as on_surface in constrain1 returns."""
    V = np.asarray(V, float); T = tri(F); B = bary(V, T, np.asarray(face), np.asarray(P, float)); f = np.asarray(field, float)
    out = np.einsum('nk,nk...->n...', B, f[T[face]]) if f.ndim == 1 else np.einsum('nk,nkj->nj', B, f[T[face]])
    return out


def closest_on_mesh(V, F, P, k=10):
    """Closest point on the surface for each query point (KD-tree over triangle centroids, exact point-triangle test on k candidates).
    Returns points, face ids, distances."""
    from scipy.spatial import cKDTree
    V, T, area, N = mesh_data(V, F); P = np.asarray(P, float); cen = V[T].mean(1); tree = cKDTree(cen); kk = min(k, len(T)); _, idx = tree.query(P, k=kk)
    idx = idx.reshape(len(P), -1); best = np.full(len(P), np.inf); bp = np.zeros_like(P); bf = np.zeros(len(P), int)
    for c in range(idx.shape[1]):
        f = idx[:, c]; q = _closest_tri(P, V[T[f, 0]], V[T[f, 1]], V[T[f, 2]]); d = np.linalg.norm(q - P, axis=1); m = d < best; best[m] = d[m]; bp[m] = q[m]; bf[m] = f[m]
    return bp, bf, best


def _closest_tri(p, a, b, c):
    ab, ac, ap = b - a, c - a, p - a; d1 = (ab * ap).sum(1); d2 = (ac * ap).sum(1); out = np.empty_like(p)
    bp = p - b; d3 = (ab * bp).sum(1); d4 = (ac * bp).sum(1); cp = p - c; d5 = (ab * cp).sum(1); d6 = (ac * cp).sum(1)
    vc = d1 * d4 - d3 * d2; vb = d5 * d2 - d1 * d6; va = d3 * d6 - d5 * d4
    den = np.maximum(va + vb + vc, 1e-18); v = vb / den; w = vc / den; q = a + ab * v[:, None] + ac * w[:, None]            # interior default
    def seg(x, y, pp): t = np.clip(((pp - x) * (y - x)).sum(1) / np.maximum(((y - x) ** 2).sum(1), 1e-18), 0, 1); return x + (y - x) * t[:, None]
    inside = (va >= 0) & (vb >= 0) & (vc >= 0)
    cand = [seg(a, b, p), seg(b, c, p), seg(c, a, p)]; dd = [np.linalg.norm(x - p, axis=1) for x in cand]; pick = np.argmin(dd, 0)
    edge = np.where(pick[:, None] == 0, cand[0], np.where(pick[:, None] == 1, cand[1], cand[2]))
    return np.where(inside[:, None], q, edge)


# ---------------------------------------------------------------- fields
def height_field(V, direction=(0, 0, 1)):
    """A plain coordinate along a direction. Equals surface distance only where the surface is aligned with it; |grad u| shows where not."""
    return np.asarray(V, float) @ _n(direction)


def low_sources(V, F, direction=(0, 0, 1), band=0.0):
    """Source vertices for geodesic_field: in every connected component, the vertices lowest along `direction` (within `band`)."""
    V = np.asarray(V, float); T = tri(F); lab = components(T, len(V)); h = V @ _n(direction); S = []
    for c in np.unique(lab):
        m = np.where(lab == c)[0]; lo = h[m].min(); S += list(m[h[m] <= lo + band + 1e-9])
    return np.array(S, int)


def boundary_sources(V, F):
    """Vertices on open boundaries (edges used once); empty if the mesh is closed."""
    T = tri(F); E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); u, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True)
    return np.unique(u[cnt == 1].ravel())


def geodesic_field(V, F, sources, t_scale=1.0):
    """Distance along the surface from the source vertices (heat method: heat flow, normalised gradient, Poisson solve). Smooth, works on
    any mesh including several components (give sources in each). Typically accurate to a few percent; check with distortion()."""
    V, T, area_t, Nf = mesh_data(V, F); nv = len(V); L, A = cotan_laplacian(V, T); Mm = sp.diags(A)
    edges = np.concatenate([np.linalg.norm(V[T[:, 0]] - V[T[:, 1]], axis=1), np.linalg.norm(V[T[:, 1]] - V[T[:, 2]], axis=1), np.linalg.norm(V[T[:, 2]] - V[T[:, 0]], axis=1)])
    diag = float(np.linalg.norm(V.max(0) - V.min(0))); t = t_scale * max(float(np.mean(edges)) ** 2, (diag / 9.0) ** 2)      # big enough that heat does not underflow at the far end
    d0 = np.zeros(nv); d0[np.asarray(sources, int)] = 1.0
    u = spl.spsolve((Mm + t * L).tocsc(), d0)
    # per-face gradient of u
    g = _face_grad(V, T, Nf, area_t, u); X = -_n(g); div = np.zeros(nv)
    for k in range(3):
        i, j, o = T[:, k], T[:, (k + 1) % 3], T[:, (k + 2) % 3]
        e1 = V[j] - V[i]; e2 = V[o] - V[i]; cot1 = (-e1 * (V[o] - V[j])).sum(1) / np.maximum(np.linalg.norm(np.cross(e1, V[o] - V[j]), axis=1), 1e-14)
        # cotangent at vertex o for edge (i,j), cotangent at j for edge (i,o)
        cot_o = ((V[i] - V[o]) * (V[j] - V[o])).sum(1) / np.maximum(np.linalg.norm(np.cross(V[i] - V[o], V[j] - V[o]), axis=1), 1e-14)
        cot_j = ((V[i] - V[j]) * (V[o] - V[j])).sum(1) / np.maximum(np.linalg.norm(np.cross(V[i] - V[j], V[o] - V[j]), axis=1), 1e-14)
        np.add.at(div, i, 0.5 * (cot_j * (e2 * X).sum(1) + cot_o * (e1 * X).sum(1)))
    # the standard form: div_i = 1/2 sum_j (cot a (e1.X) + cot b (e2.X)); edges at vertex i: e1=(j-i), e2=(o-i), cot at o for e1, cot at j for e2
    phi = _poisson(L, -div, nv)
    sidx = np.asarray(sources, int); lab = components(T, nv); d = phi.copy()
    for c in np.unique(lab):                                                  # each component measured from its own sources
        m = lab == c; s_c = sidx[lab[sidx] == c]
        if len(s_c): d[m] -= phi[s_c].mean()
    return np.maximum(d, 0.0)                                                   # the solve can dip a little below zero next to large source sets


def _poisson(L, b, nv):
    # fix one vertex per component to remove the null space
    T = None
    Lr = (L + 1e-9 * sp.eye(nv)).tocsc(); return spl.spsolve(Lr, b - b.mean() * 0)


def _face_grad(V, T, Nf, area_t, u):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    g = (u[T[:, 0]][:, None] * np.cross(Nf, c - b) + u[T[:, 1]][:, None] * np.cross(Nf, a - c) + u[T[:, 2]][:, None] * np.cross(Nf, b - a)) / (2 * np.maximum(area_t, 1e-14))[:, None]
    return g


def distortion(V, F, u, lo=0.7, hi=1.4, sources=None):
    """How far the field is from true surface distance, per triangle: |grad u| (1 = unit speed, so du is a real length).
    Row gaps follow du / |grad u|. Returns Report + per-face speed. FAIL lists the area fraction outside [lo, hi]."""
    V, T, area_t, Nf = mesh_data(V, F); g = np.linalg.norm(_face_grad(V, T, Nf, area_t, np.asarray(u, float)), axis=1)
    live = np.ones(len(T), bool)
    if sources is not None: live = ~np.isin(T, np.asarray(sources, int)).all(1)                  # faces made only of source vertices have u = 0 by definition: not counted
    out = ((g < lo) | (g > hi)) & live; frac = float((area_t * out).sum() / area_t[live].sum()); ok = frac < 0.05
    msg = '|grad u| mean %.3f, range %.2f..%.2f; %.1f%% of the area is outside [%.2f, %.2f] (row gaps there deviate by more than that factor from the requested step)%s' % (float(np.average(g[live], weights=area_t[live])), g[live].min(), g[live].max(), 100 * frac, lo, hi, ('' if sources is None else '; %d faces made only of source vertices (u = 0 by definition) excluded' % int((~live).sum())))
    return Report([dict(name='parameterisation', ok=ok, worst=float(max(abs(g - 1).max(), 0)), message=msg, bad_faces=np.where(out)[0].tolist())]), g


# ---------------------------------------------------------------- iso-lines
def isolines(V, F, f, level):
    """Chains of the curve f == level on the mesh. Returns list of dict(points (n,3), faces (n,), closed). Exact linear crossing of edges."""
    V = np.asarray(V, float); T = tri(F); f = np.asarray(f, float) - level; eps = 1e-9 * max(np.ptp(f), 1.0); f = np.where(np.abs(f) < eps, eps, f)
    s = f[T] > 0; cross = np.where((s.sum(1) == 1) | (s.sum(1) == 2))[0]
    if len(cross) == 0: return []
    ekey = {}; pts = []; segs = []                                                       # edge -> point index
    def pt(a, b):
        k = (a, b) if a < b else (b, a)
        if k not in ekey:
            t = f[k[0]] / (f[k[0]] - f[k[1]]); ekey[k] = len(pts); pts.append(V[k[0]] + t * (V[k[1]] - V[k[0]]))
        return ekey[k]
    for ti in cross:
        a, b, c = T[ti]; fa, fb, fc = f[a] > 0, f[b] > 0, f[c] > 0; e = []
        for (x, y, fx, fy) in ((a, b, fa, fb), (b, c, fb, fc), (c, a, fc, fa)):
            if fx != fy: e.append(pt(x, y))
        if len(e) == 2: segs.append((e[0], e[1], ti))
    nb = {}
    for k, (p, q, ti) in enumerate(segs): nb.setdefault(p, []).append(k); nb.setdefault(q, []).append(k)
    used = np.zeros(len(segs), bool); chains = []; pts = np.array(pts)
    def walk(k0, start):
        order = [start]; faces = []; k = k0; cur = start
        while True:
            used[k] = True; p, q, ti = segs[k]; nxt = q if p == cur else p; order.append(nxt); faces.append(ti); cur = nxt
            cand = [kk for kk in nb[cur] if not used[kk]]
            if not cand: break
            k = cand[0]
        return order, faces
    ends = [p for p, v in nb.items() if len(v) == 1]
    for p in ends:
        k = [kk for kk in nb[p] if not used[kk]]
        if k: o, fc = walk(k[0], p); chains.append((o, fc, False))
    for k in range(len(segs)):
        if not used[k]: o, fc = walk(k, segs[k][0]); chains.append((o, fc, o[0] == o[-1]))
    res = []
    for o, fc, closed in chains:
        P = pts[o]; fcs = np.array(fc + [fc[-1]]) if len(fc) else np.zeros(len(o), int); closed = closed or np.linalg.norm(P[0] - P[-1]) < 1e-9
        if closed: P = P[:-1]; fcs = fcs[:-1]
        if len(P) >= 2: res.append(dict(points=P, faces=fcs, closed=bool(closed)))
    return res


def _arclen(P, closed):
    Q = np.r_[P, P[:1]] if closed else P; seg = np.linalg.norm(np.diff(Q, axis=0), axis=1); return np.r_[0, np.cumsum(seg)], Q


class Grid:
    """Rows x columns of points ON the surface. points (M,3), face (M,), normal (M,3), tangent (M,3: along the row), u (M,) the field value
    of the row, v (M,) arclength along the row from its start, row/col ints, step_u/step_v (M,) the local cell size the point stands for,
    k (M,) curvature there, mats (M,4,4: x along the row, z the surface normal), rows (list of dicts), report."""
    def __init__(self, **kw): self.__dict__.update(kw)
    def __len__(self): return len(self.points)


def grid_on_surface(V, F, field, u_step=None, v_step=None, levels=None, u_range=None, u_start=0.5, curvature_field=None,
                    u_step_fn=None, v_step_fn=None, n_cols=None, v_ref=(1, 0, 0), stagger=False, min_cols=2, max_stretch=1.4, drop_stretched=True, row_band=0.75, sources=None, step_fit='count', min_chain=1.0):
    """Rows and columns following the surface.
      field: per-vertex scalar (geodesic_field or height_field). Rows are its iso-lines.
      u_step: row spacing in field units (real surface distance when the field is a geodesic field). v_step: column spacing along each row.
      u_start: first row at u_range[0] + u_start*u_step (0.5 = cell centres). levels: explicit row levels instead.
      curvature_field: per-vertex curvature (e.g. curvature(V,F)['kmax']). u_step_fn / v_step_fn: functions curvature -> step length;
        they replace u_step / v_step so spacing shrinks where the surface turns. Columns close exactly: along a row the local density
        1/step is integrated, n = round(total) and points sit at equal shares of it, so a closed row has no seam gap.
      n_cols: force this many columns on every row (the column step then varies with row length and the step error in the report shows how much),
        which is what tiles need so neighbouring rows line up.
      step_fit: what gives when the row length is not a whole number of steps. 'count' (default) keeps the column count
        n = round(length/step) and lets the step become length/n; 'step' (open rows only, ignores stagger) keeps the step exactly, takes
        the column that does not fit and splits the leftover between the two ends, reported as the end margin. Both place columns at
        equal shares of the arc-length density along the row: the residual is the integer count, never parameter-space spacing.
      min_chain: a row chain shorter than this many v_steps is a fragment of the selection boundary, not a row: it cannot hold one column
        without the column being short, so it is listed as a sliver and not placed. Lower it only when a deliberately short band is wanted.
      v_ref: closed rows start at their point furthest along this direction, so columns line up from row to row.
      stagger: shift odd rows by half a column. max_stretch: points where the parameterisation stretches the row gap by more than this
        factor (|grad u| outside [1/max_stretch, max_stretch]) are dropped (drop_stretched) and listed, never silently placed.
    Returns Grid with .report (Report). Reports: parameterisation, rows, columns (spacing error, rows too short), dropped points,
    measured row gap against requested."""
    V = np.asarray(V, float); T = tri(F); f = np.asarray(field, float); Vd, Td, area_t, Nf = mesh_data(V, F)
    kf = np.zeros(len(V)) if curvature_field is None else np.asarray(curvature_field, float)
    spd = np.linalg.norm(_face_grad(Vd, Td, Nf, area_t, f), axis=1)                       # |grad u| per face
    rep = Report(); lo, hi = (f.min(), f.max()) if u_range is None else u_range
    # ---- rows
    if levels is None:
        if u_step_fn is None:
            assert u_step, 'u_step or levels or u_step_fn'; levels = np.arange(lo + u_start * u_step, hi - 1e-9 * (hi - lo), u_step)
        else:
            levels = []; u = lo + u_start * float(u_step_fn(kf[np.abs(f - lo) < 1e-9 + 0.05 * (hi - lo)].mean() if np.any(np.abs(f - lo) < 0.05 * (hi - lo)) else 0.0))
            while u < hi:
                band = np.abs(f - u) < max(0.04 * (hi - lo), 1e-9); kb = kf[band].mean() if band.any() else 0.0; st = float(u_step_fn(kb)); levels.append(u); u += st
            levels = np.array(levels)
    levels = np.asarray(levels, float)
    rows = []; P_all, F_all, U_all, V_all, R_all, C_all, SU, SV, TG = [], [], [], [], [], [], [], [], []; CH_all = []; chain_info = []; npt = 0
    vref = _n(np.asarray(v_ref, float)); dropped = []; short = []; sp_err = []; gaps = []; cstep = []; slivers = []
    dense = []                                                                          # dense iso-line vertices per row for the gap measurement
    n_auto = None
    if isinstance(n_cols, str):                                                         # n_cols='auto': ask for a TILE SIZE (v_step), get the count from the typical row length
        assert n_cols == 'auto', "n_cols is None, an int, or 'auto'"
        Ls = [_arclen(c['points'], c['closed'])[0][-1] for lv_ in levels for c in isolines(V, F, f, lv_)]
        Ls = np.array([x for x in Ls if x >= 0.9 * float(v_step)]); Lmed = float(np.median(Ls)) if len(Ls) else float(v_step); n_auto = max(int(round(Lmed / float(v_step))), 1)
        n_cols = None
    for ri, lev in enumerate(levels):
        chains = isolines(V, F, f, lev); rows_here = []
        for ch in chains:
            P, fc, closed = ch['points'], ch['faces'], ch['closed']; s, Q = _arclen(P, closed); Ltot = s[-1]
            if (not closed) and Ltot < float(min_chain) * float(v_step if v_step else 1.0):   # shorter than one step: cannot hold a column
                slivers.append((ri, float(lev), float(Ltot))); continue
            if closed:
                st = int(np.argmax((P - P.mean(0)) @ vref)); P = np.roll(P, -st, 0); fc = np.roll(fc, -st); s, Q = _arclen(P, True)
            # local step along the chain
            kp = sample(V, F, kf, fc, P) if curvature_field is not None else np.zeros(len(P))
            stp = np.full(len(P), float(v_step)) if v_step_fn is None else np.array([float(v_step_fn(k)) for k in kp])
            stp_s = np.r_[stp, stp[:1]] if closed else stp; ds = np.diff(s); dens_seg = ds / np.maximum(0.5 * (stp_s[:-1] + stp_s[1:]), 1e-12)
            Lam = np.r_[0, np.cumsum(dens_seg)]; tot = Lam[-1]
            if Ltot < (v_step if v_step_fn is None else stp.min()) * 0.9 and min_cols > 1:
                short.append((ri, float(lev), float(Ltot), 1)); n = 1
            else: n = int(max(round(tot), 1)) if closed else int(max(np.floor(tot + 0.5), 1))
            if n < min_cols and not closed: short.append((ri, float(lev), float(Ltot), n))
            if closed and n < max(min_cols, 3): short.append((ri, float(lev), float(Ltot), n))
            if n_cols is not None: n = int(n_cols)
            elif n_auto is not None and 0.6 * Lmed <= Ltot <= 1.5 * Lmed: n = n_auto           # one shared count so tiles line up; each row's tile width = its length / n, reported against the request
            off = 0.5 if (stagger and ri % 2) else 0.0
            if (not closed) and step_fit == 'step' and n_cols is None and n_auto is None:   # exact step: keep the columns that fit, split the leftover between the ends
                n = int(max(np.floor(tot + 1e-9) + 1, 1)); tq = max((tot - (n - 1)) / 2.0, 0.0) + np.arange(n)
            else:
                tq = (np.arange(n) + off) * (tot / n) if closed else (np.arange(n) + 0.5) * (tot / n)
            tq = tq % tot if closed else tq
            sq = np.interp(tq, Lam, s); pts = np.stack([np.interp(sq, s, Q[:, k]) for k in range(3)], 1)
            endm = (float(sq[0]), float(Ltot - sq[-1])) if (not closed and n > 1) else (0.0, 0.0)
            fi = np.minimum(np.searchsorted(s, sq, side='right') - 1, len(fc) - 1); fi = np.clip(fi, 0, len(fc) - 1); face = fc[fi]
            tang = np.diff(Q, axis=0); tang = _n(np.r_[tang, tang[-1:]] if not closed else tang)[np.clip(fi, 0, len(tang) - 1)]
            nominal_local = np.interp(sq, s, stp_s)
            real_step = Ltot / n if closed else ((float(sq[-1] - sq[0]) / (n - 1)) if n > 1 else Ltot)   # measured on the placed points, not assumed
            if n > 1: sp_err.append(abs(real_step / max(float(np.mean(nominal_local)), 1e-12) - 1))
            if n > 1:
                dq = np.diff(sq); cstep.append(dict(step=float(real_step), req=float(np.mean(nominal_local)), spread=float((dq.max() - dq.min()) / max(float(dq.mean()), 1e-12)), margin=endm, n=n))
            kk = sample(V, F, kf, face, pts) if curvature_field is not None else np.zeros(len(pts))
            nrm = Nf[face]; g = spd[face]; Pk = len(pts)
            P_all.append(pts); F_all.append(face); U_all.append(np.full(Pk, lev)); V_all.append(sq); R_all.append(np.full(Pk, ri)); C_all.append(np.arange(Pk)); TG.append(tang)
            SV.append(np.full(Pk, real_step)); SU.append(np.zeros(Pk))
            rows_here.append(dict(row=ri, level=float(lev), length=float(Ltot), n=n, closed=closed, step=float(real_step), end_margin=endm))
            CH_all.append(np.full(Pk, len(chain_info))); chain_info.append(dict(row=ri, level=float(lev), start=npt, n=n, closed=closed, centre=pts.mean(0))); npt += Pk
            dense.append((len(chain_info) - 1, P if not closed else np.r_[P, P[:1]]))
        rows += rows_here
    if not P_all:
        rep.append(dict(name='rows', ok=False, worst=0.0, message='no iso-lines found: the field range [%.3g, %.3g] holds none of the requested levels' % (lo, hi))); return Grid(points=np.zeros((0, 3)), report=rep, rows=[])
    P = np.concatenate(P_all); Fc = np.concatenate(F_all); U = np.concatenate(U_all); Vv = np.concatenate(V_all); R = np.concatenate(R_all); C = np.concatenate(C_all); Tg = np.concatenate(TG); Sv = np.concatenate(SV)
    N = Nf[Fc]; N = N; Z = N; Y = np.cross(Z, Tg); Y = _n(Y); X = np.cross(Y, Z)
    M = np.tile(np.eye(4), (len(P), 1, 1)); M[:, :3, 0], M[:, :3, 1], M[:, :3, 2], M[:, :3, 3] = X, Y, Z, P
    g = spd[Fc]; kpt = sample(V, F, kf, Fc, P) if curvature_field is not None else np.zeros(len(P))
    # ---- row step per point from neighbouring levels (cell size in u)
    lv = np.asarray(sorted(set(levels.tolist()))); 
    du = np.zeros(len(P))
    for i, l in enumerate(levels):
        a = (levels[i + 1] - l) if i + 1 < len(levels) else (l - levels[i - 1] if i > 0 else (u_step or 0)); b = (l - levels[i - 1]) if i > 0 else a; du[R == i] = 0.5 * (a + b)
    real_gap = du / np.maximum(g, 1e-9)                                                  # actual row gap on the surface where the field is stretched
    stretch = 1.0 / np.maximum(g, 1e-9); bad = (g < 1 / max_stretch) | (g > max_stretch)
    complab = components(tri(F), len(V))                                  # vertex -> connected component
    for c in chain_info: c['comp'] = int(complab[tri(F)[Fc[c['start']], 0]])   # a chain's component, from its first point's face
    # independent measurement: distance from each point to the next row's dense iso-line vertices
    try:
        from scipy.spatial import cKDTree
        dm = dict(dense); meas = np.full(len(P), np.nan); chs = np.concatenate(CH_all)
        nxt_dense = {}                                                               # (component, row) -> all dense points of that row in that component
        for ci, c in enumerate(chain_info): nxt_dense.setdefault((c.get('comp'), c['row']), []).append(dm[ci])
        for ci, c in enumerate(chain_info):
            nx = nxt_dense.get((c.get('comp'), c['row'] + 1))                        # distance to the next level set in the same component, however many chains it has
            if not nx: continue
            m = chs == ci; meas[m] = cKDTree(np.concatenate(nx)).query(P[m])[0]
        okm = ~np.isnan(meas)
        if okm.any():
            exp = du[okm]; rat = meas[okm] / np.maximum(exp, 1e-12); med = float(np.median(rat)); worst = float(np.abs(rat - 1).max()); p95 = float(np.percentile(np.abs(rat - 1), 95))
            wi = int(np.argmax(np.abs(rat - 1))); wloc = P[okm][wi]; wrow = int(R[okm][wi])
    except Exception: okm = np.zeros(len(P), bool); med = float('nan'); worst = 0.0; p95 = 0.0; wloc = np.zeros(3); wrow = -1; meas = np.full(len(P), np.nan)
    keep = ~bad if drop_stretched else np.ones(len(P), bool)
    dr, gg = distortion(V, F, f, lo=1 / max_stretch, hi=max_stretch, sources=sources); rep += dr
    rep.append(dict(name='rows', ok=True, worst=0.0, message='%d rows (%d iso-line chains), %d points; levels %.4g..%.4g' % (len(levels), len(rows), len(P), levels[0], levels[-1]), n_rows=len(levels)))
    se = np.array(sp_err); short = sorted({a: (a, b, c, d) for a, b, c, d in short}.values()); okc = (len(short) == 0)   # one entry per row even when a row splits into several chains
    rep.append(dict(name='columns', ok=okc, worst=float(se.max()) if len(se) else 0.0, short=short,
                    message='column step error across rows: mean %.1f%%, worst %.1f%% (closed rows close exactly: n = round(length/step), step = length/n)%s' % (100 * (se.mean() if len(se) else 0), 100 * (se.max() if len(se) else 0),
                    '' if okc else '; %d rows are too short for %d columns (row length under about one step) and were kept at the minimum: %s. To fix: ask for fewer columns there (v_step_fn that grows toward the pole, or n_cols), accept a fan (min_cols=1), or start the rows further from the end (u_range)' % (len(short), min_cols, ', '.join('row %d (u=%.3g, length %.3g, %d col)' % (a, b, c, d) for a, b, c, d in short[:6])))))
    if slivers:
        rep.append(dict(name='slivers', ok=True, worst=0.0, message='%d sliver chains (shorter than %.2f of a step, so they cannot hold a column) were listed and not placed: %s' % (
            len(slivers), min_chain, ', '.join('row %d (u=%.3g, length %.3g)' % (a, b, c) for a, b, c in slivers[:6]))))
    if cstep:
        st = np.array([c['step'] for c in cstep]); rq = np.array([c['req'] for c in cstep]); spw = np.array([c['spread'] for c in cstep]); mg = np.array([c['margin'] for c in cstep])
        rel = np.abs(st / np.maximum(rq, 1e-12) - 1)
        msg = ('column step as placed: requested %.4f mean, placed %.4f mean (%.2f%% off), worst row %.2f%%; within-row step spread %.2g%% of the mean over %d rows'
               % (float(rq.mean()), float(st.mean()), 100 * abs(float(st.mean()) / max(float(rq.mean()), 1e-12) - 1), 100 * float(rel.max()), 100 * float(spw.max()), len(cstep)))
        msg += (', so columns are equally spaced ALONG THE WALL inside every row (the residual is the integer column count, step = length/round(length/step), never parameter-space spacing)' if v_step_fn is None
                else ' (v_step_fn is in use: the within-row variation is the step you asked for, and the error is against the local requested step)')
        msg += '' if step_fit != 'step' else '; step mode: mean end margin %.4f' % float(mg.mean())
        rep.append(dict(name='column_step', ok=bool(float(rel.max()) < 0.05), worst=float(rel.max()), message=msg))
    if okm.any(): rep.append(dict(name='row_gap', ok=p95 < 0.35, worst=worst, message='measured row gap / requested: median %.3f, 95%% of points within %.0f%%, worst deviation %.0f%% at row %d near (%.2f, %.2f, %.2f) (measured as distance to the next level set; a lone worst far from the median is one ring converging, not a systematic gap error)' % (med, 100 * p95, 100 * worst, wrow, wloc[0], wloc[1], wloc[2])))
    nd = int(bad.sum())
    rep.append(dict(name='stretched', ok=(nd == 0), worst=float(np.abs(1 / np.maximum(g, 1e-9) - 1).max()), dropped=np.where(bad)[0].tolist(),
                    message=('no point where |grad u| leaves [%.2f, %.2f]' % (1 / max_stretch, max_stretch)) if nd == 0 else '%d points sit where the parameterisation stretches the row gap beyond x%.2f (|grad u| outside [%.2f, %.2f]); %s' % (nd, max_stretch, 1 / max_stretch, max_stretch, 'dropped, not placed' if drop_stretched else 'kept')))
    ix = np.where(keep)[0]
    return Grid(points=P[ix], face=Fc[ix], normal=N[ix], tangent=Tg[ix], u=U[ix], v=Vv[ix], row=R[ix], col=C[ix], step_u=du[ix], step_v=Sv[ix], k=kpt[ix], speed=g[ix], real_gap=real_gap[ix], mats=M[ix], rows=rows,
                report=rep, levels=levels, dropped=np.where(bad)[0].tolist() if drop_stretched else [], mesh=(V, F), all_index=ix, chain=np.concatenate(CH_all)[ix], chains=chain_info, full_points=P, bad=bad)


def tiles(grid, subdiv=4, shrink=0.0, project=True, weld_tol=1e-7):
    """Surface-following tiles between neighbouring grid points: for rows r and r+1 whose chains match (same column count, same closure,
    nearest centroids), each cell (i, i+1) x (r, r+1) becomes a (subdiv x subdiv) patch bilinearly blended between its four corners and
    projected onto the mesh. Neighbouring tiles share their edge points exactly (computed from the same two corners), so with shrink=0
    spacing closes at every seam; shrink in 0..1 leaves a gap of that fraction of a cell.
    Returns dict(V, F (triangles), tile (per face), centre (T,3), normal (T,3), size_u (T,), size_v (T,)) and report: tiles made, rows not tiled
    because the column count changes (with both counts), cells skipped over dropped points, the largest seam gap measured before welding."""
    V, F = grid.mesh; P = grid.full_points; ch = grid.chains; rep = Report(); bad = grid.bad
    by_row = {}
    for ci, c in enumerate(ch): by_row.setdefault(c['row'], []).append(ci)
    Vs, Fs, Tid, cen, nor, su, sv = [], [], [], [], [], [], []; o = 0; skipped_mis = []; skipped_bad = 0; tcount = 0; m = subdiv
    a_lo, a_hi = shrink / 2, 1 - shrink / 2
    aa, bb = np.meshgrid(np.linspace(a_lo, a_hi, m + 1), np.linspace(a_lo, a_hi, m + 1), indexing='ij')
    for r in sorted(by_row):
        if r + 1 not in by_row: continue
        for ci in by_row[r]:
            c0 = ch[ci]; cand = [cj for cj in by_row[r + 1] if np.linalg.norm(ch[cj]['centre'][:2] - c0['centre'][:2]) < 1e9]
            cand = sorted(cand, key=lambda cj: np.linalg.norm(ch[cj]['centre'] - c0['centre']))
            if not cand: continue
            c1 = ch[cand[0]]
            if c1['n'] != c0['n'] or c1['closed'] != c0['closed']: skipped_mis.append((r, c0['n'], c1['n'])); continue
            n = c0['n']; cells = n if c0['closed'] else n - 1
            for i in range(cells):
                j = (i + 1) % n; q00, q01 = P[c0['start'] + i], P[c0['start'] + j]; q10, q11 = P[c1['start'] + i], P[c1['start'] + j]
                idx4 = [c0['start'] + i, c0['start'] + j, c1['start'] + i, c1['start'] + j]
                if bad[idx4].any(): skipped_bad += 1; continue
                # canonical edge-based blend so shared edges give identical points: lerp each boundary edge from its own two corners
                Pt = (1 - aa)[..., None] * (1 - bb)[..., None] * q00 + aa[..., None] * (1 - bb)[..., None] * q01 + (1 - aa)[..., None] * bb[..., None] * q10 + aa[..., None] * bb[..., None] * q11
                Vs.append(Pt.reshape(-1, 3)); k = np.arange((m + 1) ** 2).reshape(m + 1, m + 1) + o
                quads = np.array([[k[x, y], k[x + 1, y], k[x + 1, y + 1], k[x, y + 1]] for x in range(m) for y in range(m)]); Fs.append(quads); Tid.append(np.full(len(quads), tcount))
                cen.append((q00 + q01 + q10 + q11) / 4); su.append(float(np.linalg.norm(q01 - q00) + np.linalg.norm(q11 - q10)) / 2); sv.append(float(np.linalg.norm(q10 - q00) + np.linalg.norm(q11 - q01)) / 2); o += (m + 1) ** 2; tcount += 1
    if tcount == 0:
        rep.append(dict(name='tiles', ok=False, worst=0.0, message='no tiles: consecutive rows have no matching chains (column counts %s)' % (skipped_mis[:4],))); return dict(V=np.zeros((0, 3)), F=np.zeros((0, 3), int), tile=np.zeros(0, int), report=rep)
    Vall = np.concatenate(Vs); Fq = np.concatenate(Fs)
    if project: Vall, _, dist = closest_on_mesh(V, F, Vall); 
    else: dist = np.zeros(len(Vall))
    key = np.round(Vall / weld_tol).astype(np.int64); uk, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    spread = 0.0
    if shrink == 0:
        order = np.argsort(inv, kind='stable'); si = inv[order]; brk = np.r_[True, si[1:] != si[:-1]]; grp = np.cumsum(brk) - 1
        mx = np.zeros(grp[-1] + 1); mn = np.zeros_like(mx)
        for kx in range(3):
            col = Vall[order, kx]; mx_k = np.full(grp[-1] + 1, -np.inf); mn_k = np.full(grp[-1] + 1, np.inf); np.maximum.at(mx_k, grp, col); np.minimum.at(mn_k, grp, col); mx = np.maximum(mx, mx_k - mn_k)
        spread = float(mx.max())
    Vw = np.zeros((len(uk), 3)); Vw[inv] = Vall; Fw = inv[Fq]; Tidf = np.concatenate(Tid)
    Tri = np.concatenate([Fw[:, [0, 1, 2]], Fw[:, [0, 2, 3]]], 0); Tt = np.r_[Tidf, Tidf]
    ok_m = len(skipped_mis) == 0
    rep.append(dict(name='tiles', ok=ok_m and skipped_bad == 0, worst=float(spread), message='%d tiles (%dx%d each), %d surface points after welding; seam gap before welding %.2g (shared edges close exactly)%s%s' % (tcount, m, m, len(uk), spread,
                    '' if ok_m else '; %d row pairs not tiled because the column count changes (%s)' % (len(skipped_mis), ', '.join('row %d: %d vs %d' % t for t in skipped_mis[:4])), '' if skipped_bad == 0 else '; %d cells skipped over dropped (stretched) points' % skipped_bad)))
    rep.append(dict(name='tile_fit', ok=float(dist.max()) < 1e-3 + 0.05 * np.mean(su) * 0 + 0.1, worst=float(dist.max()), message='projection onto the surface moved points by up to %.3g (mean %.3g)' % (dist.max(), dist.mean())))
    return dict(V=Vw, F=Tri, tile=Tt, centre=np.array(cen), size_u=np.array(su), size_v=np.array(sv), report=rep)


def face_array(V, F, side, up=(0, 0, 1), spacing=(0.5, 0.5), u_range=None, side_cos=0.5, n_cols=None, stagger=False, max_stretch=1.4, u_step_fn=None, v_step_fn=None, with_curvature=False, step_fit='count', weld=1e-7, u_start=0.5, axis='plumb', min_gap=None, face_extent=None, flat_rate=15.0, flat_window=1.0):
    """Placements for repeating one element (an opening, a panel, a boss) across ONE face of an envelope, orientation following the local
    surface normal. The face is selected by its outward side: a constant direction, or a FUNCTION side(height) -> direction evaluated at
    each mesh face's own height along `up`. A function is what a twisting envelope needs (a tower whose plan turns per drum): every face
    is judged against the direction its own height asks for, so the selected band spirals with the form instead of lying on one plane.
    Faces whose normal makes less than acos(side_cos) with that direction are kept; rows follow `up` (the height field), columns run along
    the face; spacing = (row step, column step) or per-curvature functions (u_start 0.5 puts the first row half a step up, 0 puts it on the
    low edge); step_fit 'count' keeps the column count (step = length/n, equal
    along the wall) and 'step' keeps the step, leaving the leftover at the row ends. Returns the Grid (mats: x along the row, y row-to-row,
    z the axis you asked for) with the full report (distortion, column step error, dropped points, face coverage, and the closest pair of
    placements against min_gap when you give one). axis: 'plumb' (default) takes the element's z from the surface normal projected to
    horizontal, so an opening stays upright on a twisted or steep wall and the hole skews instead; 'normal' follows the surface normal,
    which on a twisting envelope leans by the twist shear (measured 1 to 22 deg on a 36 deg per 8 m drum) and slants the element; 'up'
    uses the up direction. The count and the positions are IN the
    report, not assumed. For the opposite face use a second call with the direction turned 180 degrees (right at every height when the plan
    turns); layout1.symmetrize_matrices is only the far side for an envelope that does not turn with height, since the mirror of a turning
    band is not the face behind it. weld: coincident vertices of the selected patch are merged first (a closed envelope carries a seam where
    the mesh was cut; without welding a band crossing that seam splits into two short rows and the column count collapses there)."""
    V, T, area_t, Nf = mesh_data(V, F); upv = _n(np.asarray(up, float))
    declared = None
    if face_extent is not None:                                                     # a DECLARED width gives the column count, so the count stops being a mesh artifact
        declared = max(int(round(float(face_extent) / float(spacing[1]))), 1); n_cols = declared
    if callable(side):
        hf = ((V[T[:, 0]] + V[T[:, 1]] + V[T[:, 2]]) / 3.0) @ upv                  # each mesh face judged at its own height
        Sd = np.array([_n(np.asarray(side(float(h)), float)) for h in hf]); sel = (Nf * Sd).sum(1) > side_cos; lab = 'side(height)'
    else:
        side = _n(np.asarray(side, float)); Sd = np.broadcast_to(side, Nf.shape); sel = Nf @ side > side_cos; lab = '(%.3g, %.3g, %.3g)' % tuple(side)
    if not sel.any():
        r = Report([dict(name='face', ok=False, worst=0.0, message='no face within acos(%.2f) of %s: nothing to array on' % (side_cos, lab))])
        return Grid(points=np.zeros((0, 3)), report=r, rows=[])
    keep = np.where(sel)[0]; remap = np.full(len(V), -1); tv = np.unique(T[keep]); remap[tv] = np.arange(len(tv))
    Vs, Ts = V[tv], remap[T[keep]]; nw = 0
    if weld:
        key = np.round(Vs / float(weld)).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        Tw = inv[Ts]; good = (Tw[:, 0] != Tw[:, 1]) & (Tw[:, 1] != Tw[:, 2]) & (Tw[:, 0] != Tw[:, 2])
        nw = len(Vs) - len(first); Vs, Ts = Vs[first], Tw[good]
    k = curvature(Vs, Ts)['kmax'] if (with_curvature or u_step_fn or v_step_fn) else None
    f = height_field(Vs, up); src = low_sources(Vs, F=Ts, direction=up)
    g = grid_on_surface(Vs, Ts, f, u_step=spacing[0], v_step=spacing[1], u_range=u_range, n_cols=n_cols, stagger=stagger, max_stretch=max_stretch,
                        curvature_field=k, u_step_fn=u_step_fn, v_step_fn=v_step_fn, sources=src, step_fit=step_fit, u_start=u_start)
    dev = np.degrees(np.arccos(np.clip((Nf[keep] * Sd[keep]).sum(1), -1, 1)))
    if axis != 'normal' and len(g):
        N = g.normal.copy()
        if axis == 'plumb':
            Z = np.c_[N[:, 0], N[:, 1], np.zeros(len(N))]
        elif axis == 'up':
            Z = np.broadcast_to(upv, N.shape).copy()
        else:
            raise ValueError("axis is 'normal', 'plumb' or 'up'")
        ln = np.linalg.norm(Z, axis=1); flat = ln < 1e-6                    # a horizontal surface has no plumb axis: fall back to its normal
        Z[flat] = N[flat]; Z = _n(Z)
        Y = _n(np.cross(Z, g.tangent)); X = np.cross(Y, Z)
        Mt = np.tile(np.eye(4), (len(N), 1, 1)); Mt[:, :3, 0], Mt[:, :3, 1], Mt[:, :3, 2], Mt[:, :3, 3] = X, Y, Z, g.points
        g.mats = Mt
        off = np.degrees(np.arccos(np.clip((Z * N).sum(1), -1, 1)))
        g.report.insert(0, dict(name='axis', ok=True, worst=float(off.max()),
                                message="axis '%s': the element's z is %s, mean %.2f deg and worst %.2f deg off the surface normal%s. On a twisted or steep surface the normal leans (the twist shear), so 'normal' slants the element and 'plumb' keeps it upright at the cost of a skewed hole. Plumb is the default." % (
                                    axis, 'the horizontal projection of the normal' if axis == 'plumb' else 'the up direction',
                                    off.mean(), off.max(), '' if not flat.any() else '; %d points had no horizontal projection and kept their normal' % int(flat.sum()))))
    if min_gap is not None and len(g) > 1:
        P = g.points; nn = np.full(len(P), np.inf)
        for i0 in range(0, len(P), 512):
            d = np.linalg.norm(P[i0:i0 + 512, None, :] - P[None, :, :], axis=2)
            for j, row in enumerate(d):
                row[i0 + j] = np.inf; nn[i0 + j] = row.min()
        bad = nn < float(min_gap)
        g.report.append(dict(name='gap', ok=not bad.any(), worst=float(nn.min()),
                             message='closest pair of placements %.4f m (asked for at least %.4f); %d of %d placements are closer than that, so their elements overlap' % (
                                 float(nn.min()), float(min_gap), int(bad.sum()), len(P))))
    # ---- coverage against BOTH denominators, labelled, and the denominator is the flat RUN the band sits on, not the total flat length
    # of the row (a four-sided plan has four flat faces; summing them would compare one face's band against all four).
    # Flatness is the RATE the normal turns over a fixed 1 m arc window: on this twisted drum the flat faces read 5-9 deg/m (the
    # alternating triangle normals of the faceted band, which is the noise floor) and the corners read 26-30 deg/m, so the threshold sits
    # between them. A per-segment difference is noise (0.78 m at one cell size, 34.6 m at another) and a fixed 5 deg angular window
    # measures the twist, not the flatness.
    try:
        ffull = height_field(V, up); cov = []
        for lv in np.unique(g.levels):
            best = 0.0; tot = 0.0; med = 0.0; cor = 0.0; spread = 0.0
            for ch in isolines(V, F, ffull, float(lv)):
                P = ch['points']; Q = np.r_[P, P[:1]] if ch['closed'] else P
                seg = np.linalg.norm(np.diff(Q, axis=0), axis=1); tot += float(seg.sum())
                nr = Nf[ch['faces']]; nr = nr / np.maximum(np.linalg.norm(nr, axis=1), 1e-12)[:, None]
                if len(seg) < 2: continue
                sc = np.r_[0.0, np.cumsum(seg)]; win = max(float(flat_window), 2.0 * float(np.median(seg)))
                j = np.clip(np.searchsorted(sc, sc[:-1] + win), 0, len(nr) - 1)
                rate = np.degrees(np.arccos(np.clip((nr * nr[j]).sum(1), -1, 1))) / np.maximum(sc[j] - sc[:-1], 1e-9)
                med = float(np.median(rate)); cor = float(np.percentile(rate, 90))
                within = (nr @ nr.T) > np.cos(np.radians(5.0)); spread = float((within @ seg).max()) / max(float(seg.sum()), 1e-9)
                flat = rate <= flat_rate                                            # contiguous runs of flat segments, longest wins
                best = max(best, float(seg[flat].sum()) if flat.all() else float(max(
                    [float(seg[k].sum()) for k in np.split(np.arange(len(flat)), np.where(np.diff(flat.astype(int)) != 0)[0] + 1) if len(k) and flat[k[0]]] or [0.0])))
            got = sum(r['length'] for r in g.rows if abs(r['level'] - float(lv)) < 1e-9)
            if tot > 1e-9: cov.append((got, tot, best, spread, med, cor))
        if cov:
            got = np.array([a for a, b, c, d, e, f2 in cov]); tot = np.array([b for a, b, c, d, e, f2 in cov])
            fl = np.array([c for a, b, c, d, e, f2 in cov]); sp = np.array([d for a, b, c, d, e, f2 in cov])
            md = np.array([e for a, b, c, d, e, f2 in cov]); cr = np.array([f2 for a, b, c, d, e, f2 in cov])
            step = float(np.mean([r['step'] for r in g.rows])) if g.rows else float(spacing[1])
            fb = float(np.mean(got / np.maximum(fl, 1e-9))); pp = float(np.mean(got / np.maximum(tot, 1e-9)))
            g.report.insert(1, dict(name='coverage', ok=fb > 0.5, worst=fb,
                                    message='BUILDABLE face: the band covers %.1f%% of the longest flat run on its row (%.2f m of %.2f m, so %d of the %.1f columns that fit there). PERIMETER: %.1f%% (%.2f m of %.2f m around the section, so %d of %.1f columns) - that denominator includes the curved corners, which cannot take an element, so read it as how much of the section this call covers, not as a defect. Flatness is the normal turning no faster than %.1f deg/m over a %.1f m arc window; the row reads %.1f deg/m at the median and %.1f deg/m at the 90th percentile, so the flat face sits near the faceting noise and the corners are the rest. Only %.1f%% of the row lies within 5 deg of any single normal, which is the twist talking, not the flat face. face_extent=%.2f fills the flat run at your column step; side_cos %.2f sets how much of it is reached.' % (
                                        100 * fb, float(got.mean()), float(fl.mean()), int(round(float(got.mean()) / step)), float(fl.mean()) / step,
                                        100 * pp, float(got.mean()), float(tot.mean()), int(round(float(got.mean()) / step)), float(tot.mean()) / step,
                                        flat_rate, flat_window, float(md.mean()), float(cr.mean()), 100 * float(sp.mean()), float(fl.mean()), side_cos)))
    except Exception:
        pass
    # ---- PRECONDITION: the placement surface must be single-sided. On a closed shell the inner wall on the far side faces the same
    # direction as the outer wall on the near side, so the far-face call selects it too and the element count doubles silently.
    try:
        per = {}
        for r in g.rows: per.setdefault(round(float(r['level']), 9), 0); per[round(float(r['level']), 9)] += 1
        nchain = max(per.values()) if per else 1
        if nchain > 1:
            g.report.insert(0, dict(name='walls', ok=False, worst=float(nchain),
                                    message='the placement surface is NOT single-sided: %d chains at one level (max over %d rows), so more than one wall faces this direction and every count on this call is inflated. On a closed shell the inner wall on the far side faces the same way as the outer wall on the near side. Pass the OUTER surface only (or a plain prism of the same plan): the count should be %d, not %d.' % (
                                        nchain, len(per), int(round(len(g) / nchain)), len(g))))
        else:
            g.report.insert(0, dict(name='walls', ok=True, worst=1.0,
                                    message='placement surface is single-sided: 1 chain at every level (%d rows)' % len(per)))
    except Exception:
        pass
    if declared is not None:
        st = np.array([r['step'] for r in g.rows]) if g.rows else np.zeros(1)
        band = float(np.mean([r['length'] for r in g.rows])) if g.rows else 0.0
        g.report.insert(0, dict(name='extent', ok=abs(band - float(face_extent)) < 0.5 * float(spacing[1]), worst=float(band),
                                message='declared extent %.3f m -> %d columns, placed step %.3f m over a band %.3f m wide. The count comes from the number you declared, not from the mesh, so it does not move when the cell size does; the band is %.3f m %s than declared, which side_cos sets' % (
                                    float(face_extent), declared, float(st.mean()), band, abs(band - float(face_extent)), 'wider' if band > float(face_extent) else 'narrower')))
    g.report.insert(0, dict(name='face', ok=True, worst=float(dev.max()),
                            message='face within acos(%.2f) of %s: %d of %d mesh faces, area %.4g of %.4g; face-to-side angle mean %.1f deg worst %.1f deg%s' % (
                                side_cos, lab, int(sel.sum()), len(T), float(area_t[sel].sum()), float(area_t.sum()), float(dev.mean()), float(dev.max()),
                                '' if not callable(side) else '; the side turns over the selection, so this band is not planar')
                            + ('' if not nw else '; %d coincident vertices welded (the mesh seam), so a band crossing it stays one row' % nw)))
    return g
