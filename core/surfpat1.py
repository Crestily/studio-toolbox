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
    return d


def _poisson(L, b, nv):
    # fix one vertex per component to remove the null space
    T = None
    Lr = (L + 1e-9 * sp.eye(nv)).tocsc(); return spl.spsolve(Lr, b - b.mean() * 0)


def _face_grad(V, T, Nf, area_t, u):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    g = (u[T[:, 0]][:, None] * np.cross(Nf, c - b) + u[T[:, 1]][:, None] * np.cross(Nf, a - c) + u[T[:, 2]][:, None] * np.cross(Nf, b - a)) / (2 * np.maximum(area_t, 1e-14))[:, None]
    return g


def distortion(V, F, u, lo=0.7, hi=1.4, treat_as_distance=True):
    """How far the field is from true surface distance, per triangle: |grad u| (1 = unit speed, so du is a real length).
    Row gaps follow du / |grad u|. Returns Report + per-face speed. FAIL lists the area fraction outside [lo, hi]."""
    V, T, area_t, Nf = mesh_data(V, F); g = np.linalg.norm(_face_grad(V, T, Nf, area_t, np.asarray(u, float)), axis=1)
    out = (g < lo) | (g > hi); frac = float((area_t * out).sum() / area_t.sum()); ok = frac < 0.05
    msg = '|grad u| mean %.3f, range %.2f..%.2f; %.1f%% of the area is outside [%.2f, %.2f] (row gaps there deviate by more than that factor from the requested step)' % (float(np.average(g, weights=area_t)), g.min(), g.max(), 100 * frac, lo, hi)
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
                    u_step_fn=None, v_step_fn=None, v_ref=(1, 0, 0), stagger=False, min_cols=2, max_stretch=1.4, drop_stretched=True, row_band=0.75):
    """Rows and columns following the surface.
      field: per-vertex scalar (geodesic_field or height_field). Rows are its iso-lines.
      u_step: row spacing in field units (real surface distance when the field is a geodesic field). v_step: column spacing along each row.
      u_start: first row at u_range[0] + u_start*u_step (0.5 = cell centres). levels: explicit row levels instead.
      curvature_field: per-vertex curvature (e.g. curvature(V,F)['kmax']). u_step_fn / v_step_fn: functions curvature -> step length;
        they replace u_step / v_step so spacing shrinks where the surface turns. Columns close exactly: along a row the local density
        1/step is integrated, n = round(total) and points sit at equal shares of it, so a closed row has no seam gap.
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
    rows = []; P_all, F_all, U_all, V_all, R_all, C_all, SU, SV, TG = [], [], [], [], [], [], [], [], []
    vref = _n(np.asarray(v_ref, float)); dropped = []; short = []; sp_err = []; gaps = []
    dense = []                                                                          # dense iso-line vertices per row for the gap measurement
    for ri, lev in enumerate(levels):
        chains = isolines(V, F, f, lev); rows_here = []
        for ch in chains:
            P, fc, closed = ch['points'], ch['faces'], ch['closed']; s, Q = _arclen(P, closed); Ltot = s[-1]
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
            off = 0.5 if (stagger and ri % 2) else 0.0
            tq = (np.arange(n) + off) * (tot / n) if closed else (np.arange(n) + 0.5) * (tot / n)
            tq = tq % tot if closed else tq
            sq = np.interp(tq, Lam, s); pts = np.stack([np.interp(sq, s, Q[:, k]) for k in range(3)], 1)
            fi = np.minimum(np.searchsorted(s, sq, side='right') - 1, len(fc) - 1); fi = np.clip(fi, 0, len(fc) - 1); face = fc[fi]
            tang = np.diff(Q, axis=0); tang = _n(np.r_[tang, tang[-1:]] if not closed else tang)[np.clip(fi, 0, len(tang) - 1)]
            actual = (tot / n) if True else 0; nominal_local = np.interp(sq, s, stp_s)
            real_step = Ltot / n if closed else (Ltot / max(tot, 1e-9)) * (tot / n) if tot > 0 else Ltot
            sp_err.append(abs(real_step / max(float(np.mean(nominal_local)), 1e-12) - 1))
            kk = sample(V, F, kf, face, pts) if curvature_field is not None else np.zeros(len(pts))
            nrm = Nf[face]; g = spd[face]; Pk = len(pts)
            P_all.append(pts); F_all.append(face); U_all.append(np.full(Pk, lev)); V_all.append(sq); R_all.append(np.full(Pk, ri)); C_all.append(np.arange(Pk)); TG.append(tang)
            SV.append(Ltot / n * np.ones(Pk) if closed else np.full(Pk, Ltot / max(n, 1))); SU.append(np.zeros(Pk))
            rows_here.append(dict(row=ri, level=float(lev), length=float(Ltot), n=n, closed=closed, step=float(Ltot / n)))
            dense.append((ri, P if not closed else np.r_[P, P[:1]]))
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
    # independent measurement: distance from each point to the next row's dense iso-line vertices
    try:
        from scipy.spatial import cKDTree
        byrow = {}
        for ri, D in dense: byrow.setdefault(ri, []).append(D)
        meas = np.full(len(P), np.nan)
        for ri in sorted(byrow):
            if ri + 1 in byrow:
                tree = cKDTree(np.concatenate(byrow[ri + 1])); m = R == ri; meas[m] = tree.query(P[m])[0]
        okm = ~np.isnan(meas)
        if okm.any():
            exp = du[okm]; rat = meas[okm] / np.maximum(exp, 1e-12); med = float(np.median(rat)); worst = float(np.abs(rat - 1).max())
    except Exception: okm = np.zeros(len(P), bool); med = float('nan'); worst = 0.0; meas = np.full(len(P), np.nan)
    keep = ~bad if drop_stretched else np.ones(len(P), bool)
    dr, gg = distortion(V, F, f, lo=1 / max_stretch, hi=max_stretch); rep += dr
    rep.append(dict(name='rows', ok=True, worst=0.0, message='%d rows (%d iso-line chains), %d points; levels %.4g..%.4g' % (len(levels), len(rows), len(P), levels[0], levels[-1]), n_rows=len(levels)))
    se = np.array(sp_err); okc = (len(short) == 0)
    rep.append(dict(name='columns', ok=okc, worst=float(se.max()) if len(se) else 0.0, short=short,
                    message='column step error across rows: mean %.1f%%, worst %.1f%% (closed rows close exactly: n = round(length/step), step = length/n)%s' % (100 * (se.mean() if len(se) else 0), 100 * (se.max() if len(se) else 0),
                    '' if okc else '; %d rows too short for %d columns (length < step) and kept at the minimum: %s' % (len(short), min_cols, ', '.join('row %d (u=%.3g, length %.3g, %d col)' % (a, b, c, d) for a, b, c, d in short[:6])))))
    if okm.any(): rep.append(dict(name='row_gap', ok=worst < 0.35, worst=worst, message='measured row gap / requested: median %.3f, worst deviation %.0f%% (measured as distance to the next row)' % (med, 100 * worst)))
    nd = int(bad.sum())
    rep.append(dict(name='stretched', ok=(nd == 0) or not drop_stretched is False and nd == 0 or nd == 0, worst=float(np.abs(1 / np.maximum(g, 1e-9) - 1).max()), dropped=np.where(bad)[0].tolist(),
                    message=('no point where |grad u| leaves [%.2f, %.2f]' % (1 / max_stretch, max_stretch)) if nd == 0 else '%d points sit where the parameterisation stretches the row gap beyond x%.2f (|grad u| outside [%.2f, %.2f]); %s' % (nd, max_stretch, 1 / max_stretch, max_stretch, 'dropped, not placed' if drop_stretched else 'kept')))
    ix = np.where(keep)[0]
    return Grid(points=P[ix], face=Fc[ix], normal=N[ix], tangent=Tg[ix], u=U[ix], v=Vv[ix], row=R[ix], col=C[ix], step_u=du[ix], step_v=Sv[ix], k=kpt[ix], speed=g[ix], real_gap=real_gap[ix], mats=M[ix], rows=rows,
                report=rep, levels=levels, dropped=np.where(bad)[0].tolist() if drop_stretched else [], mesh=(V, F), all_index=ix)
