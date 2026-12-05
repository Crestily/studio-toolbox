"""layout1: layout, repeat, instancing, symmetry and a parametric attach graph. numpy only. Numbers in, meshes out.

Conventions: a mesh is (V (n,3), F (m,3|4)). A transform is a 4x4 matrix. Local frame of a placed instance:
x = along (tangent / outward), y = side, z = up/normal, unless `align` says otherwise.

Pieces
  transforms   T, R, Rx/Ry/Rz, S, compose, frame, between(a, b, radius)
  primitives   box, cylinder (general, tiny; any mesh works as a base)
  Instances    one base mesh + (N,4,4) matrices. Memory is N*16 floats, not N copies. bake() / chunks() build vertices.
  distribute   grid, radial, along_curve (count, spacing, or a density function), scatter_surface-free jitter by seed
  rules        per-instance functions of (i, t, n): scale, rotation, offset, skip; jitter(pos, rot, scale, seed)
  symmetry     mirror, mirrored (keep + reflect), rotational (n-fold)
  Graph        named numbers + derived nodes + parts attached to parents by anchors. Change a number, rebuild, children follow.
"""
import numpy as np


# ---------------------------------------------------------------- transforms
def _n(a, eps=1e-12):
    a = np.asarray(a, float); return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), eps)


def I4(): return np.eye(4)
def T(x=0, y=0, z=0):
    if np.ndim(x) == 1: x, y, z = x
    m = np.eye(4); m[:3, 3] = (x, y, z); return m
def S(sx=1, sy=None, sz=None):
    sy = sx if sy is None else sy; sz = sx if sz is None else sz
    return np.diag([sx, sy, sz, 1.0])
def R(axis, ang):
    """Rotation about an axis (radians), Rodrigues."""
    a = _n(axis); c, s = np.cos(ang), np.sin(ang); x, y, z = a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]]); m = np.eye(4); m[:3, :3] = c * np.eye(3) + s * K + (1 - c) * np.outer(a, a); return m
def Rx(a): return R((1, 0, 0), a)
def Ry(a): return R((0, 1, 0), a)
def Rz(a): return R((0, 0, 1), a)
def compose(*ms):
    """compose(A, B, C) applies C first, then B, then A (matrix product left to right). Works on stacks (N,4,4) too."""
    out = ms[0]
    for m in ms[1:]: out = out @ m
    return out
def frame(origin, x=None, z=None):
    """Matrix whose columns are the local axes: x direction and z hint (made orthogonal). Either may be None."""
    o = np.asarray(origin, float)
    if x is None: x = (1, 0, 0)
    x = _n(x)
    if z is None: z = (0, 0, 1) if abs(x[2]) < 0.95 else (1, 0, 0)
    z = _n(z); y = _n(np.cross(z, x)); z = np.cross(x, y)
    m = np.eye(4); m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, o; return m
def between(a, b, radius=1.0, radius2=None):
    """Matrix mapping a unit rod (z from 0 to 1, xy radius 1) onto the segment a-b with this radius. Use with cylinder(unit=True)."""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d)
    m = frame(a, z=d, x=None) if False else None
    z = d / max(L, 1e-12); h = (1, 0, 0) if abs(z[0]) < 0.9 else (0, 1, 0)
    x = _n(np.cross(h, z)); y = np.cross(z, x)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, a
    return M @ S(radius, radius if radius2 is None else radius2, L)
def apply(M, V):
    V = np.asarray(V, float); return V @ M[:3, :3].T + M[:3, 3]


# ---------------------------------------------------------------- primitives (general bases for instancing)
def box(sx=1, sy=1, sz=1, center=True):
    c = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float) - (0.5 if center else 0)
    V = c * (sx, sy, sz)
    F = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
    return V, F

def cylinder(r=1.0, h=1.0, n=16, unit=False, caps=True, r2=None):
    """Rod along z from 0 to h (unit=True: h=1, r=1). r2 makes a cone frustum."""
    if unit: r, h = 1.0, 1.0
    r2 = r if r2 is None else r2
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); c, s = np.cos(a), np.sin(a)
    V = np.r_[np.stack([r * c, r * s, 0 * c], 1), np.stack([r2 * c, r2 * s, 0 * c + h], 1)]
    i = np.arange(n); j = (i + 1) % n
    F = [np.stack([i, j, n + j, n + i], 1)]
    if caps:
        V = np.r_[V, [[0, 0, 0], [0, 0, h]]]
        F += [np.stack([np.full(n, 2 * n), j, i], 1), np.stack([np.full(n, 2 * n + 1), n + i, n + j], 1)]
    return V, _tri(np.concatenate([_tri(f) for f in F]))

def _tri(F):
    F = np.asarray(F)
    return F if F.shape[1] == 3 else np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]], 0)

def merge(*meshes):
    Vs, Fs, o = [], [], 0
    for V, F in meshes:
        Vs.append(np.asarray(V, float)); Fs.append(_tri(F) + o); o += len(V)
    return np.concatenate(Vs), np.concatenate(Fs)


# ---------------------------------------------------------------- instances
class Instances:
    """One base mesh, N matrices. Never stores N copies until you bake. Optional per-instance ids and values."""
    def __init__(self, mesh, mats, ids=None):
        self.V = np.asarray(mesh[0], float); self.F = _tri(mesh[1])
        self.M = np.asarray(mats, float).reshape(-1, 4, 4)
        self.ids = np.arange(len(self.M)) if ids is None else np.asarray(ids)
    def __len__(self): return len(self.M)
    @property
    def count(self): return len(self.M)
    def transformed(self, M):
        """Apply one matrix (or a stack the same length) to every instance (parent-follows-child chaining)."""
        M = np.asarray(M, float); return Instances((self.V, self.F), M @ self.M if M.ndim == 2 else M @ self.M, self.ids)
    def nest(self, outer):
        """Instances of this instance set: result has len(outer) * N matrices (outer placed, inner inside it)."""
        o = outer.M if isinstance(outer, Instances) else np.asarray(outer, float).reshape(-1, 4, 4)
        return Instances((self.V, self.F), (o[:, None] @ self.M[None]).reshape(-1, 4, 4))
    def select(self, mask): return Instances((self.V, self.F), self.M[mask], self.ids[mask])
    def chunks(self, per=2048):
        """Yield (V, F) in chunks of `per` instances: bounded memory for huge counts."""
        n = len(self.V)
        for a in range(0, len(self.M), per):
            M = self.M[a:a + per]; k = len(M)
            V = np.einsum('kij,nj->kni', M[:, :3, :3], self.V) + M[:, None, :3, 3]
            F = (self.F[None] + (np.arange(k) * n)[:, None, None]).reshape(-1, 3)
            yield V.reshape(-1, 3), F
    def bake(self):
        parts = list(self.chunks(max(1, 400000 // max(1, len(self.V)))))
        return merge(*parts) if parts else (np.zeros((0, 3)), np.zeros((0, 3), int))
    def bbox(self):
        c = self.V.min(0), self.V.max(0)
        P = np.array([[x, y, z] for x in (c[0][0], c[1][0]) for y in (c[0][1], c[1][1]) for z in (c[0][2], c[1][2])])
        W = np.einsum('kij,nj->kni', self.M[:, :3, :3], P) + self.M[:, None, :3, 3]
        return W.reshape(-1, 3).min(0), W.reshape(-1, 3).max(0)
    def memory_mb(self): return (self.M.nbytes + self.V.nbytes + self.F.nbytes) / 1e6


def _call(f, i, t, n, default):
    if f is None: return default
    return f(i, t, n) if callable(f) else f


def jitter(n, pos=0.0, rot=0.0, scale=0.0, seed=0):
    """Per-instance random offsets from a seed. pos: scalar or (3,) max shift. rot: degrees about each axis (scalar or (3,)).
    scale: fraction (0.1 = +-10%). Returns (N,4,4) matrices to right-multiply into a placement: M_i @ J_i."""
    rng = np.random.default_rng(seed)
    pos = np.broadcast_to(np.asarray(pos, float), (3,)); rot = np.broadcast_to(np.radians(np.asarray(rot, float)), (3,))
    out = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        m = T(*(rng.uniform(-1, 1, 3) * pos)) @ Rz(rng.uniform(-1, 1) * rot[2]) @ Ry(rng.uniform(-1, 1) * rot[1]) @ Rx(rng.uniform(-1, 1) * rot[0])
        out[i] = m @ S(1 + rng.uniform(-1, 1) * scale)
    return out


def _finish(mesh, base, scale, rot, offset, skip, jit, N, ts, ids=None):
    """Shared rule pass. base (N,4,4) placements. scale/rot/offset are numbers or fn(i,t,n). rot: degrees about local z unless 3-vector."""
    M = base.copy(); keep = np.ones(N, bool)
    for i in range(N):
        t = ts[i]
        if skip is not None and _call(skip, i, t, N, False): keep[i] = False; continue
        s = _call(scale, i, t, N, 1.0); r = _call(rot, i, t, N, 0.0); o = _call(offset, i, t, N, (0, 0, 0))
        s = np.broadcast_to(np.asarray(s, float), (3,)); r = np.broadcast_to(np.radians(np.asarray(r, float)), (3,)) if np.ndim(r) else np.array([0, 0, np.radians(r)])
        local = T(*o) @ Rx(r[0]) @ Ry(r[1]) @ Rz(r[2]) @ S(*s)
        M[i] = M[i] @ local
    if jit is not None:
        M = M @ (jit if isinstance(jit, np.ndarray) else jitter(N, **jit))
    inst = Instances(mesh, M[keep], None if ids is None else np.asarray(ids)[keep]); return inst


def grid(mesh, nx=1, ny=1, nz=1, spacing=(1, 1, 1), origin=(0, 0, 0), center=True, scale=None, rot=None, offset=None, skip=None, jit=None):
    """Rectangular array. spacing: number or (dx,dy,dz) or per-axis arrays of positions. Rules get (i, t, n) with t = (ix,iy,iz)."""
    sp = np.broadcast_to(np.asarray(spacing, float), (3,)); ns = (nx, ny, nz)
    ax = [np.arange(k) * sp[a] - (sp[a] * (k - 1) / 2 if center else 0) for a, k in enumerate(ns)]
    X, Y, Z = np.meshgrid(*ax, indexing='ij'); P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1) + np.asarray(origin, float)
    idx = np.stack(np.meshgrid(*[np.arange(k) for k in ns], indexing='ij'), -1).reshape(-1, 3)
    base = np.tile(np.eye(4), (len(P), 1, 1)); base[:, :3, 3] = P
    N = len(P); return _finish(mesh, base, scale, rot, offset, skip, jit, N, [tuple(i) for i in idx])


def radial(mesh, n=8, radius=1.0, start=0.0, sweep=360.0, axis=2, center=(0, 0, 0), face_out=True, tilt=0.0, scale=None, rot=None, offset=None, skip=None, jit=None, z_step=0.0):
    """n instances around an axis (0=x,1=y,2=z), angles in degrees. Local x points outward when face_out. tilt rotates about the tangent.
    The last angle is excluded when sweep is a full 360. z_step lifts each instance (helix)."""
    full = abs(sweep - 360.0) < 1e-9
    ang = np.radians(start + (np.arange(n) * sweep / (n if full else max(n - 1, 1))))
    c, s = np.cos(ang), np.sin(ang)
    base = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        out = np.array([c[i], s[i], 0.0]); tang = np.array([-s[i], c[i], 0.0])
        m = frame(out * radius + (0, 0, z_step * i), x=out if face_out else (1, 0, 0), z=(0, 0, 1))
        if tilt: m = m @ R((0, 1, 0), np.radians(tilt))
        base[i] = m
    if axis != 2:                                                           # rotate whole ring so its axis is x or y
        B = Ry(np.pi / 2) if axis == 0 else Rx(-np.pi / 2); base = B @ base
    base[:, :3, 3] += np.asarray(center, float)
    ts = ang / (2 * np.pi); return _finish(mesh, base, scale, rot, offset, skip, jit, n, ts)


def resample(path, closed=False, dense=2000):
    """Dense polyline, arclength s (0..L), tangents, parallel-transport normals. path: (k,3) polyline or fn(u in [0,1])->(3,)."""
    if callable(path): P = np.array([path(u) for u in np.linspace(0, 1, dense, endpoint=not closed)], float)
    else:
        P = np.asarray(path, float)
        if len(P) < dense // 4:
            seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[P, P[:1]] if closed else P, axis=0), axis=1))]
            Q = np.r_[P, P[:1]] if closed else P
            u = np.linspace(0, seg[-1], dense, endpoint=not closed); P = np.stack([np.interp(u, seg, Q[:, k]) for k in range(3)], 1)
    Pc = np.r_[P, P[:1]] if closed else P
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Pc, axis=0), axis=1))]
    return Pc if not closed else Pc, s


def catmull_path(ctrl, closed=False, per=40):
    """Smooth polyline through control points (Catmull-Rom). Handy as a curve for along_curve."""
    P = np.asarray(ctrl, float); n = len(P)
    idx = lambda i: P[i % n] if closed else P[min(max(i, 0), n - 1)]
    out = []
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = idx(i - 1), idx(i), idx(i + 1), idx(i + 2)
        for t in np.linspace(0, 1, per, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed: out.append(P[-1])
    return np.array(out)


def curve_frames(Pc, s, at, up=(0, 0, 1)):
    """Origins, tangents and parallel-transport frames at arclengths `at`. Frames: x tangent, z roughly up, no flips."""
    d = np.gradient(Pc, axis=0); d = _n(d)
    # parallel transport along the dense curve
    Nn = np.zeros_like(d); u = _n(np.asarray(up, float))
    nrm = u - d[0] * np.dot(u, d[0])
    if np.linalg.norm(nrm) < 1e-6: nrm = np.cross(d[0], (1, 0, 0))
    Nn[0] = _n(nrm)
    for i in range(1, len(d)):
        a = np.cross(d[i - 1], d[i]); sa = np.linalg.norm(a)
        if sa < 1e-9: Nn[i] = Nn[i - 1]
        else: Nn[i] = _n(R(a / sa, np.arcsin(min(sa, 1.0)))[:3, :3] @ Nn[i - 1])
    pos = np.stack([np.interp(at, s, Pc[:, k]) for k in range(3)], 1)
    tg = _n(np.stack([np.interp(at, s, d[:, k]) for k in range(3)], 1)); nz = np.stack([np.interp(at, s, Nn[:, k]) for k in range(3)], 1)
    return pos, tg, nz


def along_curve(mesh, path, n=None, spacing=None, density=None, closed=False, start=0.0, end=1.0, up=(0, 0, 1), align=True, roll=0.0,
                scale=None, rot=None, offset=None, skip=None, jit=None, dense=3000):
    """Place along a 3D curve (polyline, control points through Catmull-Rom if `smooth`, or fn(u)). Choose one:
       n: count, evenly by arclength.  spacing: distance between instances (count follows length).
       density: fn(t in [0,1]) -> relative density (any positive shape); positions come from inverting its integral,
       so spacing can tighten toward an end or pulse. start/end: fraction of the length used. roll: degrees about the tangent,
       a number or fn(i, t, n) (alternate links: roll=lambda i,t,n: 90*(i%2)). Local x = tangent, z = parallel-transported up."""
    Pc, s = resample(path, closed, dense); L = s[-1]; a0, a1 = start * L, end * L
    if spacing is not None:
        n = max(int(np.floor((a1 - a0) / spacing + (0 if closed else 1e-9))) + (0 if closed else 1), 1)
        pos_s = a0 + (np.arange(n) * spacing if closed or n < 2 else np.linspace(0, (n - 1) * spacing, n))
    elif density is not None:
        tt = np.linspace(0, 1, 4001); w = np.maximum([density(x) for x in tt], 1e-9); C = np.r_[0, np.cumsum((w[1:] + w[:-1]) / 2)]; C /= C[-1]
        q = (np.arange(n) + (0 if closed else 0)) / (n if closed else max(n - 1, 1)); u = np.interp(q, C, tt); pos_s = a0 + u * (a1 - a0)
    else:
        pos_s = a0 + np.arange(n) * (a1 - a0) / (n if closed else max(n - 1, 1))
    n = len(pos_s); pos, tg, nz = curve_frames(Pc, s, pos_s % L if closed else pos_s, up)
    base = np.tile(np.eye(4), (n, 1, 1)); ts = pos_s / L
    for i in range(n):
        if align:
            ny = np.cross(nz[i], tg[i]); m = np.eye(4); m[:3, 0], m[:3, 1], m[:3, 2] = tg[i], _n(ny), _n(np.cross(tg[i], _n(ny)))
        else: m = np.eye(4)
        m[:3, 3] = pos[i]
        r = _call(roll, i, ts[i], n, 0.0)
        base[i] = m @ Rx(np.radians(r))
    return _finish(mesh, base, scale, rot, offset, skip, jit, n, ts)


def along_line(mesh, a, b, n=None, spacing=None, density=None, **kw):
    """Straight-line shortcut for along_curve (fins along a facade)."""
    return along_curve(mesh, np.array([a, b], float), n=n, spacing=spacing, density=density, **kw)


def on_points(mesh, points, normals=None, up=(0, 0, 1), scale=None, rot=None, offset=None, skip=None, jit=None):
    """Instances at explicit points; optional normals become local z."""
    P = np.asarray(points, float); n = len(P); base = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        if normals is not None:
            z = _n(normals[i]); x = _n(np.cross(up, z)) if abs(z[2]) < 0.99 else np.array([1.0, 0, 0]); y = np.cross(z, x)
            base[i, :3, :3] = np.stack([x, y, z], 1)
        base[i, :3, 3] = P[i]
    return _finish(mesh, base, scale, rot, offset, skip, jit, n, np.linspace(0, 1, n))


def scatter_surface(mesh, V, F, n=100, seed=0, min_dist=0.0, up=(0, 0, 1), scale=None, rot=None, offset=None, skip=None, jit=None, max_try=30):
    """Instances on a surface: area-weighted random points, local z = face normal. min_dist rejects points closer than that (dart throwing)."""
    V = np.asarray(V, float); F = _tri(F); a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    cr = np.cross(b - a, c - a); ar = np.linalg.norm(cr, axis=1) / 2; nrm = _n(cr); rng = np.random.default_rng(seed)
    w = ar / ar.sum(); pts, nn = [], []; tries = 0
    while len(pts) < n and tries < n * max_try:
        k = len(pts); m = max(n - k, 1) * 2; tf = rng.choice(len(F), m, p=w); r1, r2 = np.sqrt(rng.random(m)), rng.random(m)
        P = (1 - r1)[:, None] * a[tf] + (r1 * (1 - r2))[:, None] * b[tf] + (r1 * r2)[:, None] * c[tf]
        for q, f in zip(P, tf):
            tries += 1
            if min_dist > 0 and pts and np.min(np.linalg.norm(np.array(pts) - q, axis=1)) < min_dist: continue
            pts.append(q); nn.append(nrm[f])
            if len(pts) >= n: break
    return on_points(mesh, np.array(pts), np.array(nn), up, scale, rot, offset, skip, jit)


# ---------------------------------------------------------------- symmetry
def mirror(V, F, normal=(1, 0, 0), point=(0, 0, 0)):
    """Reflect a mesh across a plane. Winding flips so normals stay outward."""
    nrm = _n(normal); p = np.asarray(point, float); V = np.asarray(V, float)
    W = V - 2 * ((V - p) @ nrm)[:, None] * nrm
    F = _tri(F); return W, F[:, ::-1].copy()

def mirrored(V, F, normal=(1, 0, 0), point=(0, 0, 0), weld=True, tol=1e-6):
    """Mesh plus its reflection as one mesh. Vertices on the plane are welded so the seam closes."""
    W, G = mirror(V, F, normal, point); out = merge((V, F), (W, G))
    return _weld(*out, tol) if weld else out

def rotational(V, F, n=3, axis=(0, 0, 1), point=(0, 0, 0), weld=True, tol=1e-6):
    """n-fold rotational copies of a mesh about an axis through a point."""
    p = np.asarray(point, float); parts = []
    for k in range(n): M = T(*p) @ R(axis, 2 * np.pi * k / n) @ T(*-p); parts.append((apply(M, V), _tri(F)))
    out = merge(*parts); return _weld(*out, tol) if weld else out

def _weld(V, F, tol=1e-6):
    key = np.round(V / tol).astype(np.int64); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel(); F2 = inv[F]; ok = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    return V[first], F2[ok]

def symmetrize_matrices(M, normal=(1, 0, 0), point=(0, 0, 0)):
    """Instances for the mirror image of an instance set: mirrored placements (use with a mirrored base mesh)."""
    nrm = _n(normal); p = np.asarray(point, float); Rf = np.eye(4); Rf[:3, :3] = np.eye(3) - 2 * np.outer(nrm, nrm); Rf[:3, 3] = 2 * (p @ nrm) * nrm
    return Rf @ M @ Rf


# ---------------------------------------------------------------- parametric graph
class Graph:
    """Named numbers, derived values, and parts attached to parents. Change a number with set(); rebuild() recomputes only
    what depends on it. Everything is a function of the graph so a child follows its parent through anchors.

        g = Graph(hub_r=0.05, rim_r=0.33, spokes=24)
        g.derive('spoke_len', lambda g: g['rim_r'] - g['hub_r'])
        g.part('hub', lambda g: cylinder(g['hub_r'], 0.05, 24))
        g.anchor('hub', 'rim_pt', lambda g, k: T(g['rim_r'] * cos(...)))        # k from a rule
        g.part('spokes', build_fn, parent='hub', at=lambda g: matrix)           # matrix is local to parent frame
    A build_fn returns a mesh (V,F) or Instances. at(g) returns a 4x4 (or None) giving the placement in the parent's frame.
    """
    def __init__(self, **params):
        self.p = dict(params); self.derived = {}; self.parts = {}; self.order = []; self._cache = {}; self._anch = {}; self._reads = None; self._pc = {}; self.rebuilt = []
    def __getitem__(self, k):
        if self._reads is not None: self._reads.add(k)
        if k in self.p: return self.p[k]
        if k in self.derived:
            if k not in self._cache: self._cache[k] = self.derived[k](self)
            return self._cache[k]
        raise KeyError(k)
    def set(self, **kw):
        for k, v in kw.items():
            if k not in self.p: raise KeyError('unknown number ' + k)
            self.p[k] = v
        self._cache.clear(); return self
    def derive(self, name, fn): self.derived[name] = fn; self._cache.pop(name, None); return self
    def part(self, name, build, parent=None, at=None, anchor=None, inherit=True):
        """anchor: name of an anchor on the parent whose frame becomes this part's origin (applied before `at`)."""
        self.parts[name] = dict(build=build, parent=parent, at=at, anchor=anchor, inherit=inherit)
        if name not in self.order: self.order.append(name)
        return self
    def anchors(self, part, fn): self._anch[part] = fn; return self       # fn(g) -> {name: 4x4 in the part's own frame}
    def world(self, name, _stack=(), _own=True):
        """World matrix. inherit=False on a child means it follows the parent's parents and anchors but not the parent's own `at`."""
        if name in _stack: raise ValueError('attach cycle at ' + name)
        d = self.parts[name]; M = np.eye(4)
        if d['parent'] is not None:
            M = self.world(d['parent'], _stack + (name,), _own=d['inherit'])
            if d['anchor'] is not None: M = M @ self._anch[d['parent']](self)[d['anchor']]
        if d['at'] is not None and _own:
            a = d['at'](self); M = M @ (a if a is not None else np.eye(4))
        return M
    def _deps(self, k):
        """Numbers a part reads (build, at, and its ancestors), recorded by running them once."""
        out = []; self._reads = set()
        try:
            self.parts[k]['build'](self); self.world(k)
            names = set(self._reads)
        finally: self._reads = None
        return sorted(n for n in names if n in self.p or n in self.derived)
    def _key(self, k, deps): return tuple(repr(self[n]) if not isinstance(self[n], np.ndarray) else self[n].tobytes() for n in deps)
    def build(self, only=None, cache=True):
        """Dict name -> mesh or Instances in world space. Parts follow their parents. Only parts whose numbers changed rebuild
        (see .rebuilt for the names rebuilt in the last call)."""
        out = {}; self.rebuilt = []
        for k in (only or self.order):
            ent = self._pc.get(k)
            if cache and ent is not None and ent[0] == self._key(k, ent[2]): out[k] = ent[1]; continue
            deps = self._deps(k); b = self.parts[k]['build'](self); W = self.world(k)
            out[k] = b.transformed(W) if isinstance(b, Instances) else (apply(W, b[0]), _tri(b[1]))
            self._pc[k] = (self._key(k, deps), out[k], deps); self.rebuilt.append(k)
        return out
    def mesh(self):
        parts = []
        for k, b in self.build().items(): parts.append(b.bake() if isinstance(b, Instances) else b)
        return merge(*parts)


def tube_segment(O, I, lo='open', hi='open'):
    """A closed hollow segment from two stacks of rings, so a hollow body can be cut into pieces that are each a valid solid.
    O: (a, n, 3) outer rings, bottom to top, counter-clockwise seen from +z.  I: (b, n, 3) inner rings, same n, same direction.
    lo, hi: what closes each end.
      'open'  an annulus joins the outer ring to the inner ring: the interior runs through. No material is added, so splitting a hollow body
              at a plane loses nothing.
      'plug'  the end is a slab: the outer ring is fanned to its centre (facing outward) and the inner ring is fanned to ITS centre (facing into
              the cavity). The slab is the material between O[0] and I[0], so I[0] sits one wall thickness above (or, at the top, below) O[0].
              This is the drum's floor or roof; a plug only on the outer ring (no inner fan) would make a solid disk and add the cavity back.
    Returns (V, F). Checked in core/test_tube_segment.py against volumes worked by hand."""
    O = np.asarray(O, float); I = np.asarray(I, float)
    if O.ndim != 3 or I.ndim != 3 or O.shape[1] != I.shape[1] or O.shape[2] != 3:
        raise ValueError('tube_segment: O and I must be (rows, n, 3) with the same n; got %s and %s. Resample the shorter outline to the same '
                         'point count before stacking the rings.' % (O.shape, I.shape))
    for nm, e in (('lo', lo), ('hi', hi)):
        if e not in ('open', 'plug'):
            raise ValueError("tube_segment: %s must be 'open' or 'plug', got %r" % (nm, e))
    a, n, _ = O.shape; b = I.shape[0]
    V = np.concatenate([O.reshape(-1, 3), I.reshape(-1, 3)]); F = []
    oi = lambda j, q: j * n + (q % n)
    ii = lambda j, q: a * n + j * n + (q % n)
    for j in range(a - 1):
        for q in range(n):
            p, r, s, t = oi(j, q), oi(j, q + 1), oi(j + 1, q + 1), oi(j + 1, q)
            F += [[p, r, s], [p, s, t]]
    for j in range(b - 1):
        for q in range(n):
            p, r, s, t = ii(j, q), ii(j, q + 1), ii(j + 1, q + 1), ii(j + 1, q)
            F += [[p, s, r], [p, t, s]]
    for jo, ji, end, down in ((0, 0, lo, True), (a - 1, b - 1, hi, False)):
        if end == 'open':
            for q in range(n):
                p, r, s, t = oi(jo, q), oi(jo, q + 1), ii(ji, q + 1), ii(ji, q)
                F += [[p, r, s][::-1] if down else [p, r, s], [p, s, t][::-1] if down else [p, s, t]]
        else:
            for ring_idx, rows_i, outward in ((oi, jo, True), (ii, ji, False)):
                V = np.vstack([V, V[[ring_idx(rows_i, q) for q in range(n)]].mean(0)]); c = len(V) - 1
                for q in range(n):
                    tri = [ring_idx(rows_i, q), ring_idx(rows_i, q + 1), c]
                    face_down = down if outward else not down       # the inner fan faces the opposite way: into the cavity
                    F.append(tri[::-1] if face_down else tri)
    return V, np.array(F, int)


def plane_fit(P, up=(0.0, 0.0, 1.0)):
    """Least-squares plane through points P (n,3) by SVD. Returns dict: n, centroid, normal (unit, sign toward `up`), tilt_deg (the normal against `up`),
    residual median / p90 / max (m, perpendicular distance to the fitted plane), z_spread (max z - min z). A ring that is planar and tilted has residual ~0 and tilt > 0;
    a warped ring has residual > 0. Checked in core/test_plane_fit.py against a plane tilted by a known angle."""
    P = np.asarray(P, float); c = P.mean(0)
    u, s, vt = np.linalg.svd(P - c, full_matrices=False); n = vt[2] / np.linalg.norm(vt[2])
    up = np.asarray(up, float) / np.linalg.norm(up)
    if n @ up < 0: n = -n
    r = np.abs((P - c) @ n)
    return dict(n=len(P), centroid=c, normal=n, tilt_deg=float(np.degrees(np.arccos(np.clip(n @ up, -1, 1)))), res_median=float(np.median(r)),
                res_p90=float(np.percentile(r, 90)), res_max=float(r.max()), z_spread=float(P[:, 2].max() - P[:, 2].min()))

def ring_module(perimeter, width, pier, module=None, tol=0.02):
    """How many elements fit once around a closed ring, and at what pitch. Numbers only: a perimeter, an element width, a pier.

    The count is the LARGEST n whose seam pier is still non-negative at the NOMINAL module, not floor(perimeter / module). Those differ
    wherever the residue is large: floor() takes the count from the perimeter and then dumps the whole residue into one wide seam pier,
    which reads as a gap in the rhythm. Counting up until the seam pier runs out keeps every pier inside the tolerance and puts the
    residue where it belongs - into the module.

    Then the drum's module is set so the seam pier equals the normal pier exactly: module = perimeter / n. If that module deviates from
    nominal by more than `tol` (2 per cent by default), the drum takes the CONSTANT-module mode instead - module stays nominal and the
    seam pier carries the residue - because a rhythm that is visibly stretched is worse than one wide pier.

    Returns dict(n, module, dev, dev_pct, seam_pier, mode, nominal, residue_at_nominal). `dev` is the signed fraction the fitted module
    differs from nominal; `residue_at_nominal` is the seam pier the nominal module would have left, which is what makes the count
    checkable by hand.

    Checked against the buildings builder's four twr1 drums (perimeters 122.605, 106.200, 90.377, 74.125 m, width 2.40, pier 0.60,
    nominal module 3.00): n 41 / 35 / 30 / 24, modules 2.9904 / 3.0343 / 3.0126 / 3.0000, seam piers 0.600 / 0.600 / 0.600 / 2.725,
    the last one constant. n, mode and seam pier match its rows exactly; the modules differ by at most 0.001 m, from the P values fed in.
    """
    P = float(perimeter); w = float(width); p = float(pier)
    m0 = float(module) if module is not None else w + p
    if not (P > 0 and w > 0 and m0 > 0):
        raise ValueError('ring_module: perimeter, width and module must all be positive (got %r, %r, %r)' % (perimeter, width, m0))
    if p < 0:
        raise ValueError('ring_module: pier must be non-negative (got %r)' % (pier,))
    # the seam pier at the nominal module is  P + pier - n * module  (n elements and n piers around a closed ring: the seam pier is the
    # nth pier). It is non-negative while n <= (P + pier) / module, so the largest such n is the floor of that quotient.
    n = int(np.floor((P + p) / m0))
    if n < 1:
        raise ValueError('ring_module: perimeter %.3f m cannot hold one element %.3f m wide with a %.3f m pier at a %.3f m module'
                         % (P, w, p, m0))
    residue = P + p - n * m0
    fitted = P / n
    dev = fitted / m0 - 1.0
    if abs(dev) > float(tol):
        return dict(n=n, module=m0, dev=0.0, dev_pct=0.0, seam_pier=residue, mode='constant', nominal=m0, residue_at_nominal=residue,
                    fitted_module=fitted, fitted_dev_pct=100.0 * dev)
    return dict(n=n, module=fitted, dev=dev, dev_pct=100.0 * dev, seam_pier=p, mode='stretched', nominal=m0, residue_at_nominal=residue,
                fitted_module=fitted, fitted_dev_pct=100.0 * dev)
