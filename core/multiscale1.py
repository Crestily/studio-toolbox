"""Multi-scale surface engine: macro / meso / micro as independent layers over one base surface, adaptive tessellation.

Nothing here knows an object. A base mesh (V,F, triangles) is split edge by edge where a LAYER asks for more resolution,
so folds get triangles and the smooth parts stay coarse. Each layer is a function of position only, so the three layers
are independent: switch one off and the other two are untouched, and the displaced surface is crack free by construction.

Layer(name, scale, apply(V,N,F)->V', activity(P)->[0,1], feature)
  macro  deforms the base (shape of body, head, limbs); typically aniso1.deform
  meso   displacement from fields below section scale: folds, wrinkles, muscle bulges (aniso1 ridge / fold / expand)
  micro  band limited noise displacement: amplitude is scale relative (amp * wavelength), so pores, grain, fur skin
         stay a fixed fraction of their own size. band_noise(P, lam_min, lam_max, amp_rel)
refine(V, F, size_fn, max_tris)   edge splits with Bezier-corrected midpoints, 1/2/3 marked edge patterns, conforming
build(base, layers, h_coarse, ...)  -> Result(.V .F .stats, .without(name))
The warning from the brief holds: micro and meso cannot repair a wrong macro shape; they are added on top of it only.
"""
import numpy as np
import aniso1 as A


def _n(a, eps=1e-12): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), eps)


def icosphere(level=3, radius=1.0):
    t = (1 + 5 ** 0.5) / 2
    V = np.array([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], float)
    F = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
                  [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    V = _n(V)
    for _ in range(level): V, F = _split_all(V, F, None)
    return _n(V) * radius, F


def _split_all(V, F, N):
    mark = np.ones((len(F), 3), bool)
    return _split(V, F, mark, N, project=lambda M: _n(M))


def _split(V, F, mark_edge, N, project=None, extra=None):
    """mark_edge: (m,3) bool for edges (0-1,1-2,2-0) of each face, must be consistent across shared edges.
    Returns V2, F2 (and midpoint-extended N, extra attribute arrays are interpolated linearly)."""
    cache = {}; newV = []; nv = len(V); newN = []
    def mid(a, b):
        k = (a, b) if a < b else (b, a)
        if k not in cache:
            p = 0.5 * (V[a] + V[b])
            if N is not None:                       # cubic Bezier midpoint along the edge using end normals
                e = V[b] - V[a]; na, nb = N[a], N[b]
                p = p + 0.125 * (np.dot(e, nb) * nb - np.dot(e, na) * na)
                nn = na + nb; newN.append(nn / max(np.linalg.norm(nn), 1e-12))
            else: newN.append(None)
            cache[k] = nv + len(newV); newV.append(p)
        return cache[k]
    out = []
    for f, mk in zip(F, mark_edge):
        a, b, c = f; e = [mid(a, b) if mk[0] else -1, mid(b, c) if mk[1] else -1, mid(c, a) if mk[2] else -1]
        n = sum(x >= 0 for x in e)
        if n == 0: out.append((a, b, c))
        elif n == 3:
            out += [(a, e[0], e[2]), (e[0], b, e[1]), (e[2], e[1], c), (e[0], e[1], e[2])]
        elif n == 1:
            if e[0] >= 0: out += [(a, e[0], c), (e[0], b, c)]
            elif e[1] >= 0: out += [(b, e[1], a), (e[1], c, a)]
            else: out += [(c, e[2], b), (e[2], a, b)]
        else:
            # two marked edges: the corner shared by them is cut off, the quad left is split on its shorter diagonal
            if e[0] < 0: v, p, q, m1, m2 = a, b, c, e[1], e[2]          # corner c: edges bc(e1) and ca(e2) ... rotate to common form
            rot = [(a, b, c, e[0], e[1], e[2]), (b, c, a, e[1], e[2], e[0]), (c, a, b, e[2], e[0], e[1])]
            for (p0, p1, p2, q0, q1, q2) in rot:                         # q0 on p0p1, q1 on p1p2, q2 on p2p0
                if q0 < 0 and q1 >= 0 and q2 >= 0:                       # missing edge p0p1: corner p2 is cut
                    out.append((q1, p2, q2))
                    Vp = lambda i: (V[i] if i < nv else newV[i - nv])
                    if np.linalg.norm(Vp(p0) - Vp(q1)) < np.linalg.norm(Vp(p1) - Vp(q2)):
                        out += [(p0, p1, q1), (p0, q1, q2)]
                    else:
                        out += [(p0, p1, q2), (p1, q1, q2)]
                    break
    V2 = np.concatenate([V, np.array(newV).reshape(-1, 3)])
    if project is not None: V2[nv:] = project(V2[nv:])
    return V2, np.array(out, int)


def refine(V, F, size_fn, max_tris=400000, max_iter=8, curved=True):
    """split every edge longer than size_fn(midpoint). Conforming: an edge is split for both its faces or neither."""
    V = np.asarray(V, float); F = np.asarray(F, int)
    for it in range(max_iter):
        N = A.normals(V, F) if curved else None
        a, b = V[F[:, [0, 1, 2]]], V[F[:, [1, 2, 0]]]
        mid = 0.5 * (a + b); L = np.linalg.norm(a - b, axis=2)
        h = size_fn(mid.reshape(-1, 3)).reshape(L.shape)
        mark = L > h * 1.0
        if not mark.any() or len(F) > max_tris: break
        # make the mark consistent across shared edges (same geometry gives the same decision since the key is the midpoint
        # up to the order of its endpoints; enforce through an explicit edge table)
        ek = np.sort(np.stack([F[:, [0, 1, 2]], F[:, [1, 2, 0]]], -1), axis=-1).reshape(-1, 2)
        key = ek[:, 0].astype(np.int64) * (len(V) + 1) + ek[:, 1]
        u, inv = np.unique(key, return_inverse=True)
        any_m = np.zeros(len(u), bool); np.logical_or.at(any_m, inv, mark.ravel())
        mark = any_m[inv].reshape(mark.shape)
        room = len(F) + 4 * mark.any(1).sum()
        if room > max_tris * 1.5: break
        V, F = _split(V, F, mark, N if curved else None)
    return V, F


# ---------------------------------------------------------------- micro layer noise
def _hash(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0 * 2 - 1

def value_noise(P, lam, seed=0):
    q = np.asarray(P) / lam; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * (3 - 2 * f)
    acc = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                acc = acc + w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return acc

def band_noise(P, lam_min, lam_max, amp_rel=0.12, octaves=None, seed=0):
    """band-limited scalar noise: octaves between lam_max and lam_min, each amplitude = amp_rel * its wavelength (scale relative)."""
    n = octaves or max(1, int(round(np.log2(lam_max / lam_min))) + 1)
    out = 0.0
    for k in range(n):
        lam = lam_max / 2 ** k
        out = out + amp_rel * lam * value_noise(P, lam, seed + k)
    return out


# ---------------------------------------------------------------- layers
class Layer:
    def __init__(self, name, scale, apply, activity=None, feature=None):
        self.name, self.scale, self.apply, self.activity, self.feature = name, scale, apply, activity, feature


class Result:
    def __init__(self, V, F, stats, layers, base, kw):
        self.V, self.F, self.stats, self._layers, self._base, self._kw = V, F, stats, layers, base, kw
    def without(self, name):
        return build(self._base, [l for l in self._layers if l.name != name], **self._kw, _keep_mesh=(self.V0, self.F0))
    V0 = None; F0 = None


def build(base, layers, h_coarse, ppf=3.0, max_tris=600000, _keep_mesh=None, h_min=None):
    """base=(V,F). Resolution field: h_coarse everywhere, and where a layer is active (activity>0) edges shrink to
    layer.feature / ppf (ppf = edges per feature). Layers are applied in the order macro, meso, micro; each sees the
    normals of the surface the previous layers produced."""
    V, F = base
    kw = dict(h_coarse=h_coarse, ppf=ppf, max_tris=max_tris, h_min=h_min)
    act = [l for l in layers if l.activity is not None and l.feature]
    def size(P):
        h = np.full(len(P), h_coarse)
        for l in act:
            a = np.clip(l.activity(P), 0, 1); hl = max(l.feature / ppf, h_min or 0)
            h = np.minimum(h, h_coarse + (hl - h_coarse) * a * (a > 0.02))
        return h
    if _keep_mesh is not None: V1, F1 = _keep_mesh
    else:
        V1, F1 = refine(V, F, size, max_tris=max_tris)
        V1, F1 = weld_short(V1, F1, 0.12 * (h_min or 0.0008))      # slivers from the 2-edge split pattern
    order = {'macro': 0, 'meso': 1, 'micro': 2}
    cur = V1; per = {}
    for l in sorted(layers, key=lambda l: order.get(l.scale, 3)):
        N = A.normals(cur, F1); new = l.apply(cur, N, F1)
        per[l.name] = float(np.abs(new - cur).max()); cur = new
    stats = dict(tris=len(F1), verts=len(V1), base_tris=len(F), layer_max_move=per, h_coarse=h_coarse,
                 edge_min=float(_edge(V1, F1).min()), edge_max=float(_edge(V1, F1).max()))
    R = Result(cur, F1, stats, layers, base, kw); R.V0, R.F0 = V1, F1
    return R


def _edge(V, F):
    return np.linalg.norm(V[F[:, [0, 1, 2]]] - V[F[:, [1, 2, 0]]], axis=2).ravel()


def uniform_equivalent(V, F, h):
    """triangle count of the same surface refined everywhere to edge length h (the cost the adaptive build avoids)."""
    area = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1).sum()
    return int(area / (0.433 * h * h))


def sample_points(V, F, spacing, seed=0):
    """area-uniform point samples on the mesh at ~spacing (m): positions and interpolated unit normals. The point renderer
    needs even density, so coarse triangles must not be drawn as their corners only."""
    rng = np.random.RandomState(seed); N = A.normals(V, F)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    k = area / (spacing * spacing); n = np.floor(k).astype(int) + (rng.rand(len(F)) < (k - np.floor(k)))
    idx = np.repeat(np.arange(len(F)), n); u = rng.rand(len(idx), 1); v = rng.rand(len(idx), 1)
    f = u + v > 1; u[f] = 1 - u[f]; v[f] = 1 - v[f]; w = 1 - u - v
    P = w * a[idx] + u * b[idx] + v * c[idx]
    Nn = _n(w * N[F[idx, 0]] + u * N[F[idx, 1]] + v * N[F[idx, 2]])
    return np.concatenate([V, P]), np.concatenate([N, Nn])


def density_report(V, F):
    """vertex density in vertices per m^2 at the finest and coarsest parts (robust 2nd / 98th percentile of the area each
    vertex owns), their ratio, the vertex count, and what uniform density at the finest level would have cost."""
    a = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    own = np.zeros(len(V))
    for k in range(3): np.add.at(own, F[:, k], a / 3)
    own = own[own > 0]; fine = 1 / np.percentile(own, 2); coarse = 1 / np.percentile(own, 98)
    area = a.sum()
    return dict(area_m2=float(area), verts=int(len(V)), fine_per_m2=float(fine), coarse_per_m2=float(coarse),
                ratio=float(fine / coarse), uniform_fine_verts=int(area * fine), saving=float(area * fine / len(V)))


def weld_short(V, F, tol):
    """Collapse every edge shorter than tol (union-find, merged vertex at the mean) and drop faces that degenerate or duplicate.
    Removes the zero-length-edge slivers that surface nets leaves, so edge_min and density percentiles describe real triangles."""
    V = np.asarray(V, float); F = np.asarray(F, int)
    for _ in range(4):
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); L = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
        s = e[L < tol]
        if not len(s): break
        par = np.arange(len(V))
        def find(x):
            while par[x] != x: par[x] = par[par[x]]; x = par[x]
            return x
        for a, b in s:
            ra, rb = find(a), find(b)
            if ra != rb: par[rb] = ra
        root = np.array([find(i) for i in range(len(V))])
        cnt = np.bincount(root, minlength=len(V)); S = np.zeros_like(V); np.add.at(S, root, V)
        keep = cnt > 0; newV = V.copy(); newV[keep] = S[keep] / cnt[keep, None]
        G = root[F]; ok = (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 2] != G[:, 0]); G = G[ok]
        used = np.unique(G); remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
        V, F = newV[used], remap[G]
        k = np.sort(F, axis=1); _, idx = np.unique(k, axis=0, return_index=True); F = F[np.sort(idx)]
    return V, F
