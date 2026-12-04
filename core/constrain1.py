"""constrain1: layout constraints as pure functions. numpy only, no imports from other cores.

Every function takes arrays and numbers and returns a Result: Result.points (or .mats), Result.ok, Result.report.
Nothing is silent: each constraint says whether it was met, the worst residual, which indices failed and why.

  SpatialHash(cell)                       cheap neighbour grid (insert, pairs_within, query)
  min_distance(P, r, ...)                 no two points closer than r (collision-aware spacing, hash based)
  inside(P, sdf, margin, ...)             keep points inside a region with a margin; region is a signed distance fn
  even_along_path(path, n, ...)           n units along a path, even or by weights, min gap checked
  align(M, target, ...)                   orient a local axis of placements at a target direction / fn / point
  solve(P, [constraints], ...)            alternate several point constraints until all hold or iterations run out
  Region helpers: sdf_sphere, sdf_box, sdf_polygon (2D, any simple polygon, extruded in z optionally), sdf_union, sdf_diff
Constraint specs for solve(): dict(kind='min_distance', r=..) | dict(kind='inside', sdf=fn, margin=..) | dict(kind='pin', idx=[..], pos=..)
Report entry: dict(name, ok, worst, failed (indices), message).
"""
import numpy as np


class Result:
    def __init__(self, ok, report, points=None, mats=None, **extra):
        self.ok, self.report, self.points, self.mats = ok, report, points, mats; self.__dict__.update(extra)
    def failed(self): return [r for r in self.report if not r['ok']]
    def message(self): return '; '.join(('OK ' if r['ok'] else 'FAIL ') + r['name'] + ': ' + r['message'] for r in self.report)
    def __repr__(self): return 'Result(ok=%s, %s)' % (self.ok, self.message())


def _n(a, eps=1e-12):
    a = np.asarray(a, float); return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), eps)


# ---------------------------------------------------------------- spatial hash
class SpatialHash:
    """Uniform grid over points. cell ~ the query radius. Insert/rebuild cost O(n); a radius query touches 27 cells."""
    def __init__(self, cell): self.cell = float(cell); self.d = {}; self.P = None
    def _key(self, p): return tuple(np.floor(np.asarray(p) / self.cell).astype(int))
    def build(self, P):
        self.P = np.asarray(P, float); self.d = {}
        for i, p in enumerate(self.P): self.d.setdefault(self._key(p), []).append(i)
        return self
    def query(self, p, r):
        k = self._key(p); m = int(np.ceil(r / self.cell)); out = []
        for dx in range(-m, m + 1):
            for dy in range(-m, m + 1):
                for dz in range(-m, m + 1): out += self.d.get((k[0] + dx, k[1] + dy, k[2] + dz), [])
        out = np.array(out, int)
        if len(out) == 0: return out
        return out[np.linalg.norm(self.P[out] - p, axis=1) < r]
    def pairs_within(self, r):
        """All (i, j) i<j with distance < r."""
        out = []
        for i, p in enumerate(self.P):
            for j in self.query(p, r):
                if j > i: out.append((i, int(j)))
        return np.array(out, int).reshape(-1, 2)


# ---------------------------------------------------------------- regions (signed distance, negative inside)
def sdf_sphere(c, r): c = np.asarray(c, float); return lambda P: np.linalg.norm(np.asarray(P, float) - c, axis=-1) - r
def sdf_box(lo, hi):
    c = (np.asarray(lo, float) + np.asarray(hi, float)) / 2; h = (np.asarray(hi, float) - np.asarray(lo, float)) / 2
    def f(P):
        q = np.abs(np.asarray(P, float) - c) - h; return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0)
    return f
def sdf_polygon(poly, zlo=None, zhi=None):
    """Simple polygon in xy (any winding, concave ok). zlo/zhi give an extruded prism; else the z coordinate is ignored."""
    poly = np.asarray(poly, float)
    def f(P):
        P = np.asarray(P, float); q = P[..., :2].reshape(-1, 2); a = poly; b = np.roll(poly, -1, 0)
        ab = b - a; t = np.clip(((q[:, None] - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-12), 0, 1)
        d = np.linalg.norm(q[:, None] - (a + t[..., None] * ab), axis=-1).min(1)
        ins = np.zeros(len(q), bool)
        for (x0, y0), (x1, y1) in zip(a, b):
            c = ((y0 > q[:, 1]) != (y1 > q[:, 1])) & (q[:, 0] < (x1 - x0) * (q[:, 1] - y0) / (y1 - y0 + 1e-300) + x0); ins ^= c
        s = np.where(ins, -d, d)
        if zlo is not None:
            z = P[..., 2].reshape(-1); dz = np.maximum(zlo - z, z - zhi); s = np.where((s > 0) | (dz > 0), np.hypot(np.maximum(s, 0), np.maximum(dz, 0)), np.maximum(s, dz))
        return s.reshape(P.shape[:-1])
    return f
def sdf_union(*fs): return lambda P: np.min([f(P) for f in fs], 0)
def sdf_diff(a, b): return lambda P: np.maximum(a(P), -b(P))


def _grad(f, P, h=1e-4):
    P = np.asarray(P, float); g = np.zeros_like(P)
    for k in range(3):
        e = np.zeros(3); e[k] = h; g[:, k] = (f(P + e) - f(P - e)) / (2 * h)
    return g


# ---------------------------------------------------------------- leash: bound points to where they started
def _clamp(P, origin, max_move):
    """Pull points back inside a ball of radius max_move (scalar or (N,)) around origin. Returns clamped copy and wanted distance."""
    d = P - origin; L = np.linalg.norm(d, axis=1); m = np.broadcast_to(np.asarray(max_move, float), L.shape)
    over = L > m + 1e-12; Q = P.copy()
    if over.any(): Q[over] = origin[over] + d[over] * (m[over] / L[over])[:, None]
    return Q, L

def leash(P, origin, max_move, tol=1e-9):
    """Check (not move) that every point is within max_move of its origin (scalar or per point). Use after any external move.
    FAIL names each point past its limit and by how much."""
    P = np.asarray(P, float); origin = np.asarray(origin, float); L = np.linalg.norm(P - origin, axis=1)
    m = np.broadcast_to(np.asarray(max_move, float), L.shape); over = np.where(L > m + tol)[0]; ok = len(over) == 0
    msg = 'all %d points within their leash (max moved %.4g)' % (len(P), float(L.max()) if len(L) else 0) if ok else \
          '%d points moved past their leash: %s' % (len(over), ', '.join('#%d moved %.3g, limit %.3g' % (i, L[i], m[i]) for i in over[:8]) + (' ...' if len(over) > 8 else ''))
    return Result(ok, [dict(name='leash', ok=ok, worst=float((L - m).max()) if len(L) else 0.0, failed=over.tolist(), moved=L, message=msg)], points=P)


# ---------------------------------------------------------------- constraints
def min_distance(P, r, fixed=None, iters=60, relax=0.5, plane=None, seed=0, tol=1e-4, origin=None, max_move=None):
    """No two points closer than r. Neighbour search by spatial hash (cell = r). Overlapping pairs are pushed apart along their
    line (coincident points get a seeded random direction); `fixed` indices never move. plane=(nx,ny,nz) keeps motion in a plane.
    Reports how many pairs remain too close and the worst one."""
    P = np.array(P, float); n = len(P); fixed = np.zeros(n, bool) if fixed is None else np.isin(np.arange(n), fixed); rng = np.random.default_rng(seed)
    O = P.copy() if origin is None else np.asarray(origin, float); hit = np.zeros(n, bool)
    pl = None if plane is None else _n(plane); H = SpatialHash(r)
    for it in range(iters):
        pr = H.build(P).pairs_within(r * (1 - tol))
        if len(pr) == 0: break
        D = P[pr[:, 1]] - P[pr[:, 0]]; L = np.linalg.norm(D, axis=1); z = L < 1e-9
        if z.any(): D[z] = rng.normal(size=(z.sum(), 3)); L[z] = np.linalg.norm(D[z], axis=1)
        if pl is not None: D = D - (D @ pl)[:, None] * pl; L = np.maximum(np.linalg.norm(D, axis=1), 1e-9)
        push = (D / L[:, None]) * ((r - L) * relax / 2 + 1e-6)[:, None]
        wa = np.where(fixed[pr[:, 0]], 0, 1.0)[:, None]; wb = np.where(fixed[pr[:, 1]], 0, 1.0)[:, None]
        tot = wa + wb; tot[tot == 0] = 1
        np.add.at(P, pr[:, 0], -push * 2 * wa / tot); np.add.at(P, pr[:, 1], push * 2 * wb / tot)
        if max_move is not None: P, Ld = _clamp(P, O, max_move); hit |= Ld > np.broadcast_to(np.asarray(max_move, float), Ld.shape) + 1e-12
    pr = H.build(P).pairs_within(r * (1 - 1e-3)); worst = 0.0; bad = []
    if len(pr):
        dd = np.linalg.norm(P[pr[:, 1]] - P[pr[:, 0]], axis=1); worst = float(r - dd.min()); bad = sorted(set(pr.ravel().tolist()))
    ok = len(pr) == 0
    msg = 'all %d points >= %.4g apart' % (n, r) if ok else '%d pairs still closer than %.4g after %d iterations (worst %.3g short); too many points for the space, or fixed points overlap' % (len(pr), r, iters, worst)
    if max_move is not None and not ok and hit.any(): msg += '; %d points were held at their leash (max_move) and could not move further: %s' % (int(hit.sum()), ', '.join('#%d' % i for i in np.where(hit)[0][:8]))
    return Result(ok, [dict(name='min_distance', ok=ok, worst=worst, failed=bad, message=msg, held_at_leash=np.where(hit)[0].tolist())], points=P)


def inside(P, sdf, margin=0.0, fixed=None, iters=30, origin=None, max_move=None):
    """Keep points inside region sdf(P)<0 with `margin` to the boundary: points that are out or too close are pushed along the
    region gradient. Reports points that stay outside (region too thin for the margin, or a fixed point is outside)."""
    P = np.array(P, float); n = len(P); fixed = np.zeros(n, bool) if fixed is None else np.isin(np.arange(n), fixed)
    O = P.copy() if origin is None else np.asarray(origin, float); need = np.zeros(n)
    for it in range(iters):
        d = sdf(P); v = (d > -margin + 1e-9) & ~fixed
        if not v.any(): break
        g = _grad(sdf, P[v]); g = _n(g); P[v] -= g * (d[v] + margin + 1e-6)[:, None] * 1.0
        if max_move is not None: P, Ld = _clamp(P, O, max_move); need = np.maximum(need, Ld)
    d = sdf(P); bad = np.where(d > -margin + 1e-5)[0]; ok = len(bad) == 0; worst = float(max(d.max() + margin, 0)) if n else 0.0
    msg = 'all %d points inside with margin %.4g' % (n, margin) if ok else '%d points not inside with margin %.4g (worst %.3g); region may be thinner than 2*margin or points are fixed outside' % (len(bad), margin, worst)
    if max_move is not None and not ok:
        mm = np.broadcast_to(np.asarray(max_move, float), (n,)); lim = [int(i) for i in bad if need[i] > mm[i] + 1e-9]
        if lim: msg += '; %d of them wanted to move past their leash (need %s, limit %s): %s' % (len(lim), '%.3g' % need[lim].max(), '%.3g' % mm[lim].min(), ', '.join('#%d (needs >%.3g, limit %.3g)' % (i, need[i], mm[i]) for i in lim[:8]))
    return Result(ok, [dict(name='inside', ok=ok, worst=worst, failed=bad.tolist(), message=msg)], points=P)


def even_along_path(path, n, closed=False, weights=None, min_gap=0.0, start=0.0, end=1.0, dense=4000):
    """n positions along a polyline, even by arclength, or spaced by weights (fn(t)->relative gap size: bigger = larger gap).
    Reports when the smallest resulting gap is below min_gap (path too short for n units). Returns points, tangents, arclengths."""
    P = np.asarray(path, float); Q = np.r_[P, P[:1]] if closed else P
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; L = seg[-1]
    u = np.linspace(0, L, dense, endpoint=not closed); D = np.stack([np.interp(u, seg, Q[:, k]) for k in range(3)], 1)
    a0, a1 = start * L, end * L; m = n if closed else max(n - 1, 1)
    if weights is None: q = np.arange(n) / m
    else:
        tt = np.linspace(0, 1, 2001); w = np.maximum([weights(x) for x in tt], 1e-9); g = np.cumsum(w)[: -1] if False else np.cumsum(w)       # gaps ~ w
        C = np.r_[0, g[:-1] / g[-1]] if closed else (g - g[0]) / (g[-1] - g[0])
        q = np.interp(np.arange(n) / m, np.linspace(0, 1, len(C)), C) if False else np.interp(np.arange(n) / m, np.linspace(0, 1, 2001)[: len(C)], C)
    s = a0 + q * (a1 - a0); pts = np.stack([np.interp(s % L if closed else s, u, D[:, k]) for k in range(3)], 1)
    tg = _n(np.stack([np.interp(((s + 1e-3 * L) % L) if closed else np.minimum(s + 1e-3 * L, L), u, D[:, k]) - pts[:, k] for k in range(3)], 1) + 0 * pts) if False else None
    d = np.gradient(D, axis=0); d = _n(d); tg = np.stack([np.interp(s % L if closed else s, u, d[:, k]) for k in range(3)], 1); tg = _n(tg)
    gaps = np.diff(s) if not closed else np.diff(np.r_[s, s[0] + (a1 - a0 if end - start < 1 or True else L)])
    gmin = float(gaps.min()) if len(gaps) else float('inf'); ok = gmin >= min_gap - 1e-9
    msg = 'smallest gap %.4g >= %.4g (path length %.4g, %d units)' % (gmin, min_gap, L, n) if ok else 'smallest gap %.4g below min_gap %.4g: %d units need at least %.4g of path, have %.4g' % (gmin, min_gap, n, min_gap * (n if closed else n - 1), a1 - a0)
    return Result(ok, [dict(name='even_along_path', ok=ok, worst=float(max(min_gap - gmin, 0)), failed=[] if ok else np.where(gaps < min_gap - 1e-9)[0].tolist(), message=msg)], points=pts, tangents=tg, arclength=s, length=L)


def align(M, target, axis=0, tol_deg=1.0, strength=1.0, up=(0, 0, 1)):
    """Rotate each (N,4,4) placement so its local `axis` (0 x,1 y,2 z) points at `target`: a vector, an (N,3) array of directions,
    a fn(points)->(N,3) directions, or ('point', p) to face a point, ('away', p) to face away. strength<1 turns part way.
    Roll about the target direction is minimised (twist-free). Reports placements whose direction is degenerate (zero vector)."""
    M = np.array(M, float).reshape(-1, 4, 4); N = len(M); pos = M[:, :3, 3]
    if isinstance(target, tuple) and isinstance(target[0], str):
        p = np.asarray(target[1], float); D = (p - pos) if target[0] == 'point' else (pos - p)
    elif callable(target): D = np.asarray(target(pos), float)
    else: D = np.broadcast_to(np.asarray(target, float), (N, 3)).copy()
    deg = np.linalg.norm(D, axis=1) < 1e-9; D = _n(D)
    out = M.copy(); err = np.zeros(N)
    for i in range(N):
        if deg[i]: continue
        cur = M[i, :3, axis]; cur = cur / np.linalg.norm(cur); tgt = D[i]; c = float(np.clip(cur @ tgt, -1, 1))
        a = np.cross(cur, tgt); sa = np.linalg.norm(a)
        if sa < 1e-9:
            if c > 0: continue
            a = np.cross(cur, (1, 0, 0) if abs(cur[0]) < 0.9 else (0, 1, 0)); sa = np.linalg.norm(a)
        ang = np.arctan2(sa, c) * strength; k = a / sa; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        Rm = np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K; out[i, :3, :3] = Rm @ M[i, :3, :3]
        nowv = out[i, :3, axis] / np.linalg.norm(out[i, :3, axis]); err[i] = np.degrees(np.arccos(np.clip(nowv @ tgt, -1, 1)))
    bad = np.where(deg | (err > tol_deg + 1e-9))[0]; ok = len(bad) == 0; worst = float(err.max()) if N else 0.0
    msg = 'all %d aligned within %.3g deg (worst %.3g)' % (N, tol_deg, worst) if ok else '%d placements not aligned: %d have a zero direction, others off by up to %.3g deg (strength %.2g)' % (len(bad), int(deg.sum()), worst, strength)
    return Result(ok, [dict(name='align', ok=ok, worst=worst, failed=bad.tolist(), message=msg)], mats=out)


def solve(P, constraints, rounds=8, seed=0):
    """Alternate point constraints (min_distance, inside, pin, leash) until every one holds, up to `rounds` passes. The report is the
    last pass; a constraint that cannot be met stays in the report as FAIL with its worst residual, never dropped.
    Order matters when they fight: later constraints win on the points they touch, which is why `inside` is usually last.
    leash: dict(kind='leash', max_move=scalar|(N,), origin=None (default: the points as given), mode='clamp'|'report').
      Points are bound to a host: no constraint may carry them further than max_move from their origin.
      'clamp' (default) pulls a point back to its limit after every constraint step; the leash entry then names every point held at its
      limit and the constraints it kept from being met (FAIL). 'report' lets points move freely and FAILs naming each point that ended
      past its limit and by how much. Silent detachment is never possible."""
    P = np.array(P, float); P0 = P.copy(); pins = [c for c in constraints if c['kind'] == 'pin']; lz = [c for c in constraints if c['kind'] == 'leash']
    for c in pins: P[c['idx']] = c['pos']
    fixed = np.concatenate([np.atleast_1d(c['idx']) for c in pins]).astype(int) if pins else None
    L = lz[0] if lz else None; O = P0 if (L is None or L.get('origin') is None) else np.asarray(L['origin'], float)
    mm = None if L is None else np.broadcast_to(np.asarray(L['max_move'], float), (len(P),)); clamp = L is not None and L.get('mode', 'clamp') == 'clamp'
    held = np.zeros(len(P), bool); want = np.zeros(len(P)); rep = []
    for r in range(rounds):
        rep = []
        for c in constraints:
            k = c['kind']; before = P
            if k == 'min_distance': res = min_distance(P, c['r'], fixed=fixed, iters=c.get('iters', 30), plane=c.get('plane'), seed=seed + r)
            elif k == 'inside': res = inside(P, c['sdf'], c.get('margin', 0.0), fixed=fixed)
            elif k in ('pin', 'leash'): res = None
            else: raise ValueError('unknown constraint ' + k)
            if res is not None:
                P = res.points; rep += res.report
                if L is not None:
                    want = np.maximum(want, np.linalg.norm(P - O, axis=1))
                    if clamp: P, _ = _clamp(P, O, mm); held |= np.linalg.norm(P - O, axis=1) >= mm - 1e-9 * np.maximum(mm, 1)
                    if clamp:                                                           # re-measure the constraint against the clamped result
                        pass
    if L is not None and clamp:                                                     # measure again on the clamped result: the truth, not the pre-clamp pass
        rep = []
        for c in constraints:
            if c['kind'] == 'min_distance': rep += min_distance(P, c['r'], fixed=fixed, iters=0, plane=c.get('plane')).report
            elif c['kind'] == 'inside': rep += inside(P, c['sdf'], c.get('margin', 0.0), fixed=fixed, iters=0).report
    if L is not None:
        moved = np.linalg.norm(P - O, axis=1); over = np.where(moved > mm + 1e-9)[0]; blocked = [x['name'] for x in rep if not x['ok']]
        if clamp:
            ok = True; hl = np.where(held)[0]
            msg = 'no point past its leash (max moved %.4g)' % (float(moved.max()) if len(moved) else 0)
            if len(hl): msg += '; %d points held at their limit' % len(hl) + (' and kept these constraints from being met: ' + ', '.join(blocked) if blocked else '; all constraints still met') + ' (' + ', '.join('#%d wanted %.3g, limit %.3g' % (i, want[i], mm[i]) for i in hl[:8] if want[i] > mm[i] + 1e-9) + ')'
            rep.append(dict(name='leash', ok=ok and not blocked, worst=float(max((want - mm).max(), 0)), failed=hl.tolist() if blocked else [], held=hl.tolist(), message=msg))
        else:
            ok = len(over) == 0
            rep.append(dict(name='leash', ok=ok, worst=float((moved - mm).max()) if len(moved) else 0.0, failed=over.tolist(),
                            message='all %d points within their leash (max moved %.4g)' % (len(P), float(moved.max()) if len(moved) else 0) if ok else '%d points moved past their leash: %s' % (len(over), ', '.join('#%d moved %.3g, limit %.3g' % (i, moved[i], mm[i]) for i in over[:8]))))
    return Result(all(x['ok'] for x in rep), rep, points=P, rounds=r + 1, moved=np.linalg.norm(P - O, axis=1))


# ---------------------------------------------------------------- along-surface
def _tri(F):
    F = np.asarray(F)
    return F if F.shape[1] == 3 else np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]], 0)


def on_surface(V, F, n, min_dist=0.0, seed=0, direction=None, normal_side=None, density=None, fixed_points=None, patience=40, orient=True):
    """Points ON a mesh surface, spread by area, no two closer than min_dist in 3D (so a surface that curves back on itself, like a
    branch or a folded sheet, never gets two points touching across the gap). Poisson-disk dart throwing with a spatial hash.
      V (m,3), F (k,3|4): the surface. n: number requested. min_dist: number, or fn(points)->(N,) for spacing that varies.
      direction: tangent field for local x: a vector, or fn(points, normals)->(N,3) (projected onto the surface tangent plane;
        where it is parallel to the normal a stable fallback axis is used). None: a stable arbitrary tangent.
      normal_side: None keeps face normals as the mesh winds; a vector flips normals that point away from it (outward sense);
        ('away', c) flips normals that point toward the point c (outward from a centre), ('toward', c) the reverse.
      density: fn(points)->[0,1] acceptance probability (clusters units; 1 everywhere by default).
      fixed_points: existing points the new ones must also keep min_dist from (not returned).
      patience: candidate budget per requested point; the surface is called saturated when it is spent.
    Returns Result with points (p,3), normals (p,3), mats (p,4,4: x tangent, z normal), face (p,), and
      report: requested, placed, coverage = placed / requested, saturated, area, capacity_estimate (hex packing upper bound at min_dist,
      and the count actually reached), plus a plain message. ok is False whenever placed < requested."""
    V = np.asarray(V, float); T = _tri(F); a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    cr = np.cross(b - a, c - a); ar = np.linalg.norm(cr, axis=1) / 2; area = float(ar.sum()); nrm = _n(cr); rng = np.random.default_rng(seed)
    if area <= 0 or n <= 0: return Result(n <= 0, [dict(name='on_surface', ok=n <= 0, worst=float(n), failed=[], message='empty surface or n=0', requested=n, placed=0, coverage=0.0, saturated=True)], points=np.zeros((0, 3)), normals=np.zeros((0, 3)), mats=np.zeros((0, 4, 4)), face=np.zeros(0, int))
    w = ar / area; var = callable(min_dist); r0 = float(np.max(min_dist(V))) if var else float(min_dist)
    cell = max(r0, 1e-9) if r0 > 0 else max(np.sqrt(area / max(n, 1)), 1e-9); H = {}
    key = lambda p: tuple(np.floor(p / cell).astype(int)); ptsL = []; fL = []
    def near(p, r):
        k = key(p); m = int(np.ceil(r / cell))
        for dx in range(-m, m + 1):
            for dy in range(-m, m + 1):
                for dz in range(-m, m + 1):
                    for q in H.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        rr = r if not var else max(r, q[1])
                        if np.linalg.norm(q[0] - p) < rr: return True
        return False
    if fixed_points is not None:
        for q in np.asarray(fixed_points, float): H.setdefault(key(q), []).append((q, r0 if not var else float(min_dist(q[None])[0])))
    budget = int(patience * n) + 200; tried = 0
    while len(ptsL) < n and tried < budget:
        m = min(4096, budget - tried); tf = rng.choice(len(T), m, p=w); r1, r2 = np.sqrt(rng.random(m)), rng.random(m)
        P = (1 - r1)[:, None] * a[tf] + (r1 * (1 - r2))[:, None] * b[tf] + (r1 * r2)[:, None] * c[tf]
        acc = rng.random(m) < (1.0 if density is None else np.clip(density(P), 0, 1)); rr = min_dist(P) if var else None
        for q, f, ok, i in zip(P, tf, acc, range(m)):
            tried += 1
            if not ok: continue
            r = float(rr[i]) if var else r0
            if r > 0 and near(q, r): continue
            H.setdefault(key(q), []).append((q, r)); ptsL.append(q); fL.append(f)
            if len(ptsL) >= n: break
    P = np.array(ptsL).reshape(-1, 3); fi = np.array(fL, int); N = nrm[fi] if len(fi) else np.zeros((0, 3))
    if normal_side is not None and len(P):
        if isinstance(normal_side, tuple):
            cen = np.asarray(normal_side[1], float); s = np.sign(((P - cen) * N).sum(1)); s[s == 0] = 1; N = N * (s if normal_side[0] == 'away' else -s)[:, None]
        else:
            s = np.sign(N @ np.asarray(normal_side, float)); s[s == 0] = 1; N = N * s[:, None]
    p = len(P); M = np.tile(np.eye(4), (p, 1, 1))
    if p:
        if direction is None: D = np.tile((1.0, 0, 0), (p, 1))
        elif callable(direction): D = np.asarray(direction(P, N), float)
        else: D = np.broadcast_to(np.asarray(direction, float), (p, 3)).copy()
        X = D - (D * N).sum(1)[:, None] * N; bad = np.linalg.norm(X, axis=1) < 1e-6
        if bad.any():
            alt = np.where(np.abs(N[bad, 2:3]) < 0.9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]])); X[bad] = alt - (alt * N[bad]).sum(1)[:, None] * N[bad]
        X = _n(X); Y = np.cross(N, X); M[:, :3, 0], M[:, :3, 1], M[:, :3, 2], M[:, :3, 3] = X, Y, N, P
    cap = area / (0.866 * r0 * r0) if r0 > 0 else float('inf'); sat = p < n; cov = p / n
    if not sat: msg = 'placed all %d (surface area %.4g, min_dist %.4g, hex-packing bound %.0f)' % (n, area, r0, cap)
    else: msg = 'placed %d of %d requested (%.0f%% coverage): surface saturated at min_dist %.4g after %d candidates; area %.4g, hex-packing upper bound %.0f. Random placement jams near 55-65%% of the packing bound. Not piled up: reduce min_dist, ask for fewer, or add surface' % (p, n, 100 * cov, r0, tried, area, cap)
    rep = dict(name='on_surface', ok=not sat, worst=float(n - p), failed=[], message=msg, requested=n, placed=p, coverage=cov, saturated=sat, area=area, capacity_upper_bound=cap, candidates=tried)
    return Result(not sat, [rep], points=P, normals=N, mats=M, face=fi)


# ====================================================================================== sheet-versus-sheet clearance
# Thin oriented sheets (petals, scales, feathers, tiles, cladding panels, leaves). A sheet is given in its OWN frame as a
# (nu, nv, 3) mid-surface grid: u runs along +y (length), v across +x (width), +z is the face normal, the hinge is the local origin
# with its axis along local x. M (4x4) places it. Nothing here knows what a sheet is.
def _sheet_xf(tilt, wscale, lscale, slide):
    """Local change applied before M: scale width (x) and length (y) about the hinge, slide along the length, then tilt about the hinge axis (local x)."""
    c, s = np.cos(tilt), np.sin(tilt); R = np.eye(4); R[1, 1], R[1, 2], R[2, 1], R[2, 2] = c, -s, s, c
    S = np.diag([wscale, lscale, 1.0, 1.0]); Tr = np.eye(4); Tr[1, 3] = slide
    return R @ Tr @ S


class _Sh:
    def __init__(self, d, stride_pts, stride_ref):
        P = np.asarray(d['P'], float); nu, nv = P.shape[:2]; self.nu, self.nv = nu, nv
        T = np.asarray(d.get('T', np.full((nu, nv), 0.01)), float)
        if 'U' in d: U = np.asarray(d['U'], float)
        else: U = np.repeat(np.linspace(0, 1, nu)[:, None], nv, 1)
        V = np.asarray(d['V'], float) if 'V' in d else np.repeat(np.linspace(-1, 1, nv)[None], nu, 0)
        self.M = np.asarray(d['M'], float)
        dv = np.gradient(P, axis=1); du = np.gradient(P, axis=0); N = np.cross(dv, du); N = N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)
        self.full = (P.reshape(-1, 3), N.reshape(-1, 3), T.reshape(-1), U.reshape(-1), V.reshape(-1))
        def sub(st):
            a = np.arange(0, nu, max(st[0], 1)); b = np.arange(0, nv, max(st[1], 1)); a = np.unique(np.r_[a, nu - 1]); b = np.unique(np.r_[b, nv - 1]); ix = (a[:, None] * nv + b[None]).ravel(); return ix
        self.ix_pts = sub(stride_pts); self.ix_ref = sub(stride_ref); self.ix_c = sub((max(nu // 14, 1), max(nv // 8, 1)))   # coarse set for the candidate search
    def world(self, xf, ix):
        P, N, T, U, V = self.full; A = self.M @ xf
        return P[ix] @ A[:3, :3].T + A[:3, 3], _unit(N[ix] @ np.linalg.inv(A[:3, :3])), T[ix], U[ix], V[ix]


def _unit(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def _pair_violation(Pi, Ti, Ui, ref, side, clearance, u_free, reach):
    """Signed violation of sheet i's points against one reference sheet: > 0 means too close or on the wrong side by that much, <= 0 is margin.
    ref = (tree, Q, Nq, Tq, rimq, Uq). Points of i past `reach` from the reference are ignored. Points whose nearest reference point is on its rim
    use plain distance (an edge has no side); interior ones use the signed distance along the reference normal, so crossing a sheet is a large positive."""
    tree, Q, Nq, Tq, rimq, Uq = ref[:6]
    d, ix = tree.query(Pi, distance_upper_bound=reach); ok = np.isfinite(d) & (Ui >= u_free)
    if not ok.any(): return np.zeros(0), np.zeros(0, int)
    k = np.where(ok)[0]; ixk = ix[k]; need = 0.5 * (Ti[k] + Tq[ixk]) + clearance
    s = ((Pi[k] - Q[ixk]) * Nq[ixk]).sum(1)
    sgn = np.where(rimq[ixk], d[k], side * s)
    return need - sgn, k


def clear_sheets(sheets, order=None, clearance=0.008, neighbours=None, modes=None, u_free=0.0, side=None, reach=None, sample=(3, 3), search=1.0, max_candidates=700,
                 extended=True, verbose=False):
    """Clear a whole set of oriented thin sheets of each other, signed, in one call. Sheets are resolved in `order` (inner / earlier first): a sheet only
    moves to clear sheets that come before it, so an earlier sheet never changes after it is settled.
    sheets: list of dict(P (nu,nv,3) local mid-surface grid, M (4,4) placement, T (nu,nv) thickness (optional), U (nu,nv) length coordinate 0..1 (optional), V optional).
    order: index list, earliest first (default 0..n-1). Pairs are found by geometry (bounding spheres + clearance), not given; `neighbours` caps how many
      earlier sheets each one is checked against (nearest first; None = every overlapping one).
    clearance: required gap between the FACES (half thickness of each plus this).
    modes: dict of the allowed changes, each with a limit and a weight (cost per unit of the normalised change; the cheapest clearing combination is chosen):
      tilt=dict(max_deg=15, weight=1.0, signs=(-1, 1))   rotate about the hinge (local x)
      width=dict(min=0.7, weight=1.0)                    scale across the sheet (1 = unchanged)
      length=dict(min=0.85, weight=1.0)                  scale along the sheet from the hinge
      slide=dict(max=0.15, weight=1.0)                   move along the length, as a fraction of the sheet's length (position on the parent)
      Leave a mode out to forbid it. Default: tilt 12 deg, width 0.7, length 0.85, slide 0.1.
    u_free: points with length coordinate below this are exempt (they sit on the shared hub); the exempt count is reported.
    side: None = the side each sheet starts on relative to the earlier one is kept (the median signed distance of its points); or a dict {(i, j): +1|-1}.
    reach: ignore points farther than this from the reference (default 6 x clearance + largest cell, scale free).
    Returns Result with .mats (N,4,4 new placements: M @ change), .params (per sheet tilt rad, width, length, slide), .report, .failed_sheets (list of dicts with
      the reason), .before / .after (per-sheet signed violation: max over neighbours of need minus gap; > 0 is interpenetrating or too close).
    The report names: pairs checked, sheets overlapping before, how many were cleared, the cheapest mode that did it, and for each sheet it could not clear:
      the neighbours still violating with the depth, what each mode does ALONE with its limit lifted (so you can see whether a limit or the geometry is the blocker)."""
    from scipy.spatial import cKDTree
    n = len(sheets); order = list(range(n)) if order is None else list(order); rank = {s: r for r, s in enumerate(order)}
    dm = dict(tilt=dict(max_deg=12.0, weight=1.0, signs=(-1, 1)), width=dict(min=0.7, weight=1.0), length=dict(min=0.85, weight=1.0), slide=dict(max=0.1, weight=1.0))
    modes = dm if modes is None else {k: {**dm.get(k, {}), **v} for k, v in modes.items()}
    SH = [_Sh(d, (sample[0], sample[1]), (1, 1)) for d in sheets]
    ident = _sheet_xf(0, 1, 1, 0); rest = [s.world(ident, s.ix_pts) for s in SH]   # placements as given
    cen = np.array([r[0].mean(0) for r in rest]); rad = np.array([np.linalg.norm(r[0] - c, axis=1).max() for r, c in zip(rest, cen)])
    cells = np.array([np.median(np.linalg.norm(np.diff(np.asarray(d['P'], float), axis=0), axis=2)) for d in sheets]); reach = float(reach) if reach else 6 * clearance + 2 * float(cells.max())
    length_of = np.array([np.linalg.norm(np.asarray(d['P'], float)[-1, :, :].mean(0) - np.asarray(d['P'], float)[0, :, :].mean(0)) for d in sheets])
    state = [dict(tilt=0.0, width=1.0, length=1.0, slide=0.0) for _ in range(n)]
    def xf_of(st, k): return _sheet_xf(st['tilt'], st['width'], st['length'], st['slide'] * length_of[k])
    def ref_of(j, st):
        P, N, T, U, V = SH[j].world(xf_of(st, j), SH[j].ix_ref); rim = (np.abs(V) > 0.96) | (U > 0.985) | (U < 0.015)
        return (cKDTree(P), P, N, T, rim, U, N)
    refs = {}
    pair_total = 0; sides = {}
    def neighbours_of(i, st_i):
        Pi = SH[i].world(xf_of(st_i, i), SH[i].ix_pts)[0]; ci = Pi.mean(0); ri = np.linalg.norm(Pi - ci, axis=1).max()
        cand = [j for j in order if rank[j] < rank[i] and np.linalg.norm(cen[j] - ci) < rad[j] + ri + reach]
        cand.sort(key=lambda j: np.linalg.norm(cen[j] - ci)); return cand if neighbours is None else cand[:neighbours]
    def viol(i, st, nb, detail=False):
        Pi, Ni, Ti, Ui, Vi = SH[i].world(xf_of(st, i), SH[i].ix_pts); worst = -np.inf; per = {}
        lo, hi = Pi.min(0) - reach, Pi.max(0) + reach
        for j in nb:
            Pj = refs[j][1]
            if (Pj.max(0) < lo).any() or (Pj.min(0) > hi).any(): continue
            v, _ = _pair_violation(Pi, Ti, Ui, refs[j], sides[(i, j)], clearance, u_free, reach)
            if len(v): per[j] = float(v.max()); worst = max(worst, per[j])
        return (worst, per) if detail else worst
    def _fast_eval(i, nb):
        """One merged KD tree over the neighbours for sheet i; each candidate is one query of the coarse points (k=3 nearest, so a second sheet is not hidden)."""
        Q = np.concatenate([refs[j][1] for j in nb]); Nq = np.concatenate([_ref_n(j) for j in nb]); Tq = np.concatenate([refs[j][3] for j in nb]); rq = np.concatenate([refs[j][4] for j in nb])
        sd = np.concatenate([np.full(len(refs[j][1]), sides[(i, j)]) for j in nb]); tree = cKDTree(Q)
        def f(st):
            Pi, _, Ti, Ui, _ = SH[i].world(xf_of(st, i), SH[i].ix_c); d, ix = tree.query(Pi, k=3, distance_upper_bound=reach); ok = np.isfinite(d) & (Ui >= u_free)[:, None]
            if not ok.any(): return -1.0
            ix = np.minimum(ix, len(Q) - 1); need = 0.5 * (Ti[:, None] + Tq[ix]) + clearance; sg = ((Pi[:, None, :] - Q[ix]) * Nq[ix]).sum(2)
            sg = np.where(rq[ix], d, sd[ix] * sg); v = np.where(ok, need - sg, -np.inf); return float(v.max())
        return f
    def _ref_n(j): return refs[j][6]
    before = np.full(n, -np.inf); after = np.full(n, -np.inf); failed = []; used = []; checked = 0; exempt = 0; overlapped = 0; pairs_total = 0
    # the set of candidate changes, cheapest first. normalised change per mode in [0, 1]; cost = weighted sum
    def candidates(m, lift=False):
        levels = {}
        if 'tilt' in m:
            mx = np.radians(m['tilt']['max_deg'] * (5 if lift else 1)); sg = m['tilt'].get('signs', (-1, 1)); k = np.linspace(0, 1, 13 if not lift else 25)
            levels['tilt'] = sorted({(float(sgn * a * mx), float(a)) for a in k for sgn in sg}, key=lambda t: t[1])
        if 'width' in m:
            lo_ = m['width']['min'] if not lift else 0.15; k = np.linspace(0, 1, 7 if not lift else 12); levels['width'] = [(float(1 - a * (1 - lo_)), float(a)) for a in k]
        if 'length' in m:
            lo_ = m['length']['min'] if not lift else 0.3; k = np.linspace(0, 1, 5 if not lift else 8); levels['length'] = [(float(1 - a * (1 - lo_)), float(a)) for a in k]
        if 'slide' in m:
            mx = m['slide']['max'] * (4 if lift else 1); k = np.linspace(0, 1, 5 if not lift else 8); levels['slide'] = [(float(a * mx), float(a)) for a in k]
        names = list(levels); import itertools
        out = []
        for combo in itertools.product(*[levels[k_] for k_ in names]):
            cost = sum(m[nm].get('weight', 1.0) * c[1] for nm, c in zip(names, combo)); out.append((cost, dict(zip(names, [c[0] for c in combo]))))
        out.sort(key=lambda t: t[0]); return out
    cand_all = candidates(modes)
    if len(cand_all) > max_candidates:                                             # keep every single-mode change, thin the rest evenly
        single = [c for c in cand_all if sum(1 for k_, v in c[1].items() if abs(v - (1.0 if k_ in ('width', 'length') else 0.0)) > 1e-12) <= 1]
        rest_ = [c for c in cand_all if c not in single]; keep = np.linspace(0, len(rest_) - 1, max(max_candidates - len(single), 1)).astype(int) if rest_ else []
        cand_all = sorted(single + [rest_[k] for k in keep], key=lambda t: t[0])
    for i in order:
        refs_needed = []
        nb = neighbours_of(i, state[i]); pairs_total += len(nb)
        for j in nb:
            if j not in refs: refs[j] = ref_of(j, state[j])
            if (i, j) not in sides:
                if isinstance(side, (int, float)): sides[(i, j)] = 1 if side >= 0 else -1                 # one rule for every pair, e.g. -1 = outside sheets lie on the back (-N) face of the inner ones
                elif side is not None and (i, j) in side: sides[(i, j)] = int(np.sign(side[(i, j)])) or 1
                else:
                    Pi, _, Ti, Ui, _ = SH[i].world(xf_of(state[i], i), SH[i].ix_pts); tree, Q, Nq, Tq, rimq, Uq = refs[j][:6]
                    d, ix = tree.query(Pi, distance_upper_bound=reach); m_ = np.isfinite(d) & (Ui >= u_free) & ~rimq[np.minimum(ix, len(Q) - 1)]
                    sides[(i, j)] = 1 if not m_.any() else (1 if np.median(((Pi[m_] - Q[ix[m_]]) * Nq[ix[m_]]).sum(1)) >= 0 else -1)
        exempt += int((SH[i].world(xf_of(state[i], i), SH[i].ix_pts)[3] < u_free).sum()) if u_free > 0 else 0
        v0, per0 = viol(i, state[i], nb, detail=True); before[i] = v0
        if v0 > 0: overlapped += 1
        chosen = None; best = (v0, state[i], 0.0)
        if v0 > 0:
            fast = _fast_eval(i, nb)
            def mk(c): return dict(tilt=c.get('tilt', 0.0), width=c.get('width', 1.0), length=c.get('length', 1.0), slide=c.get('slide', 0.0))
            for cost, c in cand_all:
                st = mk(c)
                vf = fast(st)
                if vf > 0.25 * clearance: continue                                 # coarse set says no; skip the fine check (margin because the coarse set can miss a little)
                v = viol(i, st, nb)                                                 # candidate that looks clear: confirm on the fine sample
                if v < best[0]: best = (v, st, cost)
                if v <= 0: chosen = (st, cost); break
            if chosen is None:                                                      # nothing confirmed: the best by the coarse measure, then fine-checked
                scored = sorted(((fast(mk(c)), cost, mk(c)) for cost, c in cand_all[::max(len(cand_all) // 150, 1)]), key=lambda t_: t_[0])[:6]
                for vf, cost, st in scored:
                    v = viol(i, st, nb)
                    if v < best[0]: best = (v, st, cost)
            if chosen is not None: state[i] = chosen[0]; used.append((i, chosen[1], [k_ for k_ in ('tilt', 'width', 'length', 'slide') if abs(chosen[0][k_] - (1.0 if k_ in ('width', 'length') else 0.0)) > 1e-9]))
            else: state[i] = best[1]
        refs[i] = ref_of(i, state[i]); vend, perend = viol(i, state[i], nb, detail=True); after[i] = vend
        if vend > 0:
            info = dict(sheet=i, before=float(v0), after=float(vend), blocking={int(j): float(v) for j, v in perend.items() if v > 0}, applied=dict(state[i]), alone={})
            if extended:                                                           # what each mode does alone with its limit lifted: is it a limit or the geometry?
                for nm in modes:
                    lifted = candidates({nm: modes[nm]}, lift=True); best_nm = None
                    for cost, c in lifted:
                        st = dict(tilt=c.get('tilt', 0.0), width=c.get('width', 1.0), length=c.get('length', 1.0), slide=c.get('slide', 0.0))
                        if viol(i, st, nb) <= 0: best_nm = st[nm]; break
                    info['alone'][nm] = best_nm
            failed.append(info)
        if verbose: print(i, 'before %.4f after %.4f' % (v0, vend))
    mats = np.stack([sheets[i]['M'] @ xf_of(state[i], i) for i in range(n)])
    # independent final check at FULL sample resolution, every pair found by geometry (not only the `neighbours` cap)
    fullchk = dict(pairs=0, violating_pairs=0, worst=-np.inf, points=0)
    fx = [SH[i].world(xf_of(state[i], i), np.arange(len(SH[i].full[0]))) for i in range(n)]
    ftree = [cKDTree(f[0]) for f in fx]; frim = [(np.abs(f[4]) > 0.96) | (f[3] > 0.985) | (f[3] < 0.015) for f in fx]
    c2 = np.array([f[0].mean(0) for f in fx]); r2 = np.array([np.linalg.norm(f[0] - c, axis=1).max() for f, c in zip(fx, c2)]); bad_pairs = []
    for i in order:
        for j in order:
            if rank[j] >= rank[i] or np.linalg.norm(c2[i] - c2[j]) > r2[i] + r2[j] + reach: continue
            sd = sides.get((i, j)) if not isinstance(side, (int, float)) else (1 if side >= 0 else -1)
            if sd is None:                                                         # a pair beyond the neighbour cap: side from its own median
                tree, Q, Nq = ftree[j], fx[j][0], fx[j][1]; d, ix = tree.query(fx[i][0], distance_upper_bound=reach); m_ = np.isfinite(d) & (fx[i][3] >= u_free)
                sd = 1 if not m_.any() else (1 if np.median(((fx[i][0][m_] - Q[ix[m_]]) * Nq[ix[m_]]).sum(1)) >= 0 else -1)
            ref = (ftree[j], fx[j][0], fx[j][1], fx[j][2], frim[j], fx[j][3]); v, _ = _pair_violation(fx[i][0], fx[i][2], fx[i][3], ref, sd, clearance, u_free, reach)
            fullchk['pairs'] += 1
            if len(v) and v.max() > 0: fullchk['violating_pairs'] += 1; fullchk['points'] += int((v > 0).sum()); fullchk['worst'] = max(fullchk['worst'], float(v.max())); bad_pairs.append((i, j, float(v.max())))
    fullchk['worst'] = float(fullchk['worst']) if np.isfinite(fullchk['worst']) else 0.0
    nfail = len(failed); modes_used = {}
    for _, _, ms in used:
        key = '+'.join(ms) if ms else 'none'; modes_used[key] = modes_used.get(key, 0) + 1
    rep = [dict(name='sheet_pairs', ok=True, worst=0.0, message='%d sheets, %d sheet-vs-neighbour checks found by geometry (bounding spheres + %.3g reach), %d sheets overlapped before; hub-exempt points (length coord < %.2f): %d' % (n, pairs_total, reach, overlapped, u_free, exempt)),
           dict(name='sheet_cleared', ok=nfail == 0, worst=float(after.max()) if n else 0.0, failed=[f['sheet'] for f in failed],
                message='%d of %d overlapping sheets cleared (needed face gap = half thicknesses + %.4g); cheapest combination used: %s%s' % (overlapped - nfail, overlapped, clearance, ', '.join('%s x%d' % kv for kv in sorted(modes_used.items())) or 'none needed',
                        '' if nfail == 0 else '; %d NOT cleared: %s' % (nfail, '; '.join('sheet %d still %.4f too close to %s (best it could do within the limits; alone with limits lifted: %s)' % (f['sheet'], f['after'], ','.join(str(k_) for k_ in f['blocking']) or 'none', ', '.join('%s %s' % (k_, ('%.3g' % v) if v is not None else 'cannot') for k_, v in f['alone'].items())) for f in failed[:8])))),
           dict(name='sheet_final_check', ok=fullchk['violating_pairs'] == 0, worst=fullchk['worst'], pairs=bad_pairs,
                message='independent check at full sample resolution over every geometrically overlapping pair: %d pairs, %d violating (%d points, worst %.4f too close or crossed)%s' % (fullchk['pairs'], fullchk['violating_pairs'], fullchk['points'], fullchk['worst'], '' if not bad_pairs else '; worst pairs (outer, inner, depth): ' + ', '.join('(%d,%d,%.4f)' % b for b in sorted(bad_pairs, key=lambda b: -b[2])[:5])))]
    params = dict(tilt=np.array([s['tilt'] for s in state]), width=np.array([s['width'] for s in state]), length=np.array([s['length'] for s in state]), slide=np.array([s['slide'] for s in state]))
    return Result(nfail == 0 and fullchk['violating_pairs'] == 0, rep, mats=mats, params=params, failed_sheets=failed, before=before, after=after, final=fullchk)
