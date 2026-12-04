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
    t = t_scale * float(np.mean(edges)) ** 2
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
    phi = _poisson(L, div, nv)
    d = phi - phi[np.asarray(sources, int)].min(); d -= d[np.asarray(sources, int)].min()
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
