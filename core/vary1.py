"""vary1: rule-driven variation of repeated instances. numpy only, imports nothing from other cores.

Given N placements (N,4,4) and a seed, produce N distinct placements plus per-instance attributes. Variation is NOT white noise by default
you choose: every channel maps a per-instance value u in [0,1] to a range, and u comes from a RULE (constant, gradient along an axis,
function of index or position, coherent noise, facing a direction...) plus an optional white-noise amplitude. Rules combine with
+ - * and remap(). Same seed + same inputs -> same output, and adding a channel never changes the others (each channel has its own
random stream keyed by the seed and its name).

    out = vary(M, seed=7, channels=[
        scale((0.6, 1.5), rule=facing((-.5,-.6,.8)), noise=0.15),            # bigger toward the light
        scale((0.7, 1.0), axes=(0, 0, 1), rule=facing((-.5,-.6,.8))),        # and flatter away from it (local z only)
        rotate('x', (0, 70), rule=gradient((0, 0, 1), 0, 3) * noise_field(0.8), noise=0.2),   # twist grows toward the tips
        offset((0, 0, 1), (0, 0.05), noise=1.0),
        colour((0.2, 0.45, 0.12), (0.7, 0.62, 0.2), rule=gradient((0, 0, 1), 0, 3), noise=0.25),
        value('wetness', (0, 1), rule=by_index(lambda i, n: i / n)),
    ], pos=None)
    out.mats  (N,4,4)    out.attrs['colour'] (N,3)    out.attrs['wetness'] (N,)    out.u['scale#0'] (N,) the u behind each channel

Channel spec rules: value = lo + (hi - lo) * clip(rule + noise * (white - 0.5) * 2, 0, 1).  rule default const(0.5); noise default 1.0
when no rule is given (pure random in range) and 0.0 when a rule is given.
"""
import zlib
import numpy as np


# ---------------------------------------------------------------- context and rules
class Ctx:
    """What a rule sees: n, i (indices), t = i/(n-1), pos (N,3), M (N,4,4), and deterministic random streams rand(name)."""
    def __init__(self, M, seed, pos=None):
        self.M = np.asarray(M, float).reshape(-1, 4, 4); self.n = len(self.M); self.seed = int(seed)
        self.i = np.arange(self.n); self.t = self.i / max(self.n - 1, 1); self.pos = self.M[:, :3, 3] if pos is None else np.asarray(pos, float)
        self.normal = self.M[:, :3, 2] / np.maximum(np.linalg.norm(self.M[:, :3, 2], axis=1, keepdims=True), 1e-12)
        self.axis_x = self.M[:, :3, 0] / np.maximum(np.linalg.norm(self.M[:, :3, 0], axis=1, keepdims=True), 1e-12)
    def rand(self, name, k=1):
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, zlib.crc32(str(name).encode())]))
        return rng.random(self.n) if k == 1 else rng.random((self.n, k))


class Rule:
    """A per-instance value function ctx -> (N,) array. Combine with + - * and remap()."""
    def __init__(self, fn): self.fn = fn
    def __call__(self, ctx): return np.asarray(self.fn(ctx), float) * np.ones(ctx.n)
    def _bin(self, o, op): o = _lift(o); return Rule(lambda c: op(self(c), o(c)))
    def __add__(s, o): return s._bin(o, np.add)
    def __radd__(s, o): return _lift(o)._bin(s, np.add)
    def __sub__(s, o): return s._bin(o, np.subtract)
    def __rsub__(s, o): return _lift(o)._bin(s, np.subtract)
    def __mul__(s, o): return s._bin(o, np.multiply)
    def __rmul__(s, o): return _lift(o)._bin(s, np.multiply)
    def __neg__(s): return Rule(lambda c: -s(c))


def _lift(r):
    if isinstance(r, Rule): return r
    if callable(r): return Rule(r)
    return Rule(lambda c, v=r: np.full(c.n, float(v)))


def const(v): return _lift(v)
def white(name='white'): return Rule(lambda c: c.rand(name))
def by_index(fn): return Rule(lambda c: np.array([fn(int(i), c.n) for i in c.i], float))
def by_position(fn): return Rule(lambda c: np.asarray(fn(c.pos), float))
def one_minus(r): return 1.0 - _lift(r)
def remap(r, lo=0.0, hi=1.0, power=1.0, clamp=True):
    """Rescale a rule from [lo, hi] to [0, 1] with an optional power curve (power>1 keeps small values small)."""
    r = _lift(r); return Rule(lambda c: np.clip((r(c) - lo) / (hi - lo), 0, 1) ** power if clamp else ((r(c) - lo) / (hi - lo)) ** power)
def gradient(direction=(0, 0, 1), p0=0.0, p1=1.0, power=1.0):
    """0 at p0 and 1 at p1 measured along `direction` (a unit axis of position space). Outside the span it clamps."""
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    return Rule(lambda c: np.clip(((c.pos @ d) - p0) / (p1 - p0), 0, 1) ** power)
def radial(center=(0, 0, 0), r0=0.0, r1=1.0, axis=None, power=1.0):
    """0 at distance r0 from a centre (or from an axis through it) and 1 at r1."""
    ce = np.asarray(center, float)
    def f(c):
        d = c.pos - ce
        if axis is not None: a = np.asarray(axis, float); a = a / np.linalg.norm(a); d = d - (d @ a)[:, None] * a
        return np.clip((np.linalg.norm(d, axis=1) - r0) / (r1 - r0), 0, 1) ** power
    return Rule(f)
def facing(direction, power=1.0):
    """1 where the instance normal (local z) points along `direction`, 0 where it points away: closeness to a light."""
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    return Rule(lambda c: np.clip(0.5 + 0.5 * (c.normal @ d), 0, 1) ** power)
def along(direction, power=1.0):
    """Same as facing but for the instance's local x (its long axis): 1 where it points along `direction`."""
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    return Rule(lambda c: np.clip(0.5 + 0.5 * (c.axis_x @ d), 0, 1) ** power)
def noise_field(freq=1.0, seed=0, octaves=2, name=None):
    """Smooth coherent noise of position (value noise, 0..1): neighbours get similar values, so patches form instead of static."""
    def lat(ix, iy, iz, s):
        h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (s * 2654435761); h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF; h ^= h >> 16
        return (h & 0xFFFF) / 65535.0
    def f(c):
        tot = np.zeros(c.n); amp = 1.0; norm = 0.0; fr = freq
        for o in range(octaves):
            q = c.pos * fr; i0 = np.floor(q).astype(np.int64); f0 = q - i0; w = f0 * f0 * (3 - 2 * f0); v = 0
            for dx in (0, 1):
                for dy in (0, 1):
                    for dz in (0, 1):
                        wt = (w[:, 0] if dx else 1 - w[:, 0]) * (w[:, 1] if dy else 1 - w[:, 1]) * (w[:, 2] if dz else 1 - w[:, 2])
                        v = v + wt * lat(i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz, seed + o * 17)
            tot += amp * v; norm += amp; amp *= 0.5; fr *= 2.0
        return tot / norm
    return Rule(f)


# ---------------------------------------------------------------- channels
class _Chan:
    def __init__(self, kind, name, rng, rule, noise, **kw): self.kind, self.name, self.range, self.rule, self.noise, self.kw = kind, name, rng, rule, noise, kw
    def u(self, ctx, tag):
        base = _lift(0.5 if self.rule is None else self.rule)(ctx); nz = (1.0 if self.rule is None else 0.0) if self.noise is None else self.noise
        return np.clip(base + nz * (ctx.rand(tag) - 0.5) * 2, 0, 1)

def scale(range=(0.8, 1.2), rule=None, noise=None, axes=(1, 1, 1)):
    """Scale factor lerped over range. axes (sx, sy, sz) of 0/1 choose which local axes scale (flatten = axes (0,0,1))."""
    return _Chan('scale', 'scale', range, rule, noise, axes=np.asarray(axes, float))
def rotate(axis='z', range=(-15, 15), rule=None, noise=None, space='local'):
    """Rotate by degrees lerped over range about a local axis ('x','y','z' or a vector). space='world' rotates about world axes."""
    return _Chan('rotate', 'rotate', range, rule, noise, axis=axis, space=space)
def offset(direction=(0, 0, 1), range=(-0.1, 0.1), rule=None, noise=None, space='local'):
    """Move along a direction by a distance lerped over range (in unscaled local units, or world units)."""
    return _Chan('offset', 'offset', range, rule, noise, direction=np.asarray(direction, float), space=space)
def colour(c0=(0.4, 0.4, 0.4), c1=(0.8, 0.8, 0.8), rule=None, noise=None):
    """RGB lerped from c0 (u=0) to c1 (u=1). Several colour channels multiply together."""
    return _Chan('colour', 'colour', (np.asarray(c0, float), np.asarray(c1, float)), rule, noise)
def value(name, range=(0.0, 1.0), rule=None, noise=None):
    """Any named per-instance number (wetness, emission, thickness...). Lands in out.attrs[name]."""
    return _Chan('value', name, range, rule, noise)


class Varied:
    def __init__(self, mats, attrs, u): self.mats, self.attrs, self.u = mats, attrs, u
    def instances(self, inst):
        """Rebuild an Instances-like object (anything with .V .F and a constructor (mesh, mats)) with the varied matrices."""
        return inst.__class__((inst.V, inst.F), self.mats)
    def vertex_colours(self, inst):
        """(N*nv, 3) per-vertex colours for a baked Instances in chunk order (all instances, same base mesh)."""
        return np.repeat(self.attrs['colour'], len(inst.V), axis=0)


def _rot(axis, ang):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); x, y, z = a; K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def vary(M, seed=0, channels=(), pos=None, ctx=None):
    """Apply channels in order to placements M (N,4,4) -> Varied. Scale is tracked separately from the rigid frame, so rotate and offset
    always act on clean local axes whatever the scale. `pos` overrides the positions rules see (default: placement origins)."""
    c = ctx or Ctx(M, seed, pos); M = c.M.copy(); N = c.n
    sc = np.linalg.norm(M[:, :3, :3], axis=1)                               # (N,3) column lengths
    Rg = M[:, :3, :3] / np.maximum(sc[:, None, :], 1e-12); P = M[:, :3, 3].copy()
    attrs = {}; us = {}; cnt = {}
    for ch in channels:
        k = cnt.get(ch.name, 0); cnt[ch.name] = k + 1; tag = '%s#%d' % (ch.name, k); u = ch.u(c, tag); us[tag] = u
        if ch.kind == 'scale': f = ch.range[0] + (ch.range[1] - ch.range[0]) * u; sc = sc * np.where(ch.kw['axes'][None] > 0, f[:, None], 1.0)
        elif ch.kind == 'rotate':
            ax = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}.get(ch.kw['axis'], ch.kw['axis']) if isinstance(ch.kw['axis'], str) else ch.kw['axis']
            ang = np.radians(ch.range[0] + (ch.range[1] - ch.range[0]) * u)
            for i in range(N):
                Rm = _rot(ax, ang[i]); Rg[i] = Rg[i] @ Rm if ch.kw['space'] == 'local' else Rm @ Rg[i]
        elif ch.kind == 'offset':
            d = ch.range[0] + (ch.range[1] - ch.range[0]) * u; dr = ch.kw['direction']
            if ch.kw['space'] == 'local': P += np.einsum('nij,j->ni', Rg, dr / np.linalg.norm(dr)) * d[:, None]
            else: P += (dr / np.linalg.norm(dr))[None] * d[:, None]
        elif ch.kind == 'colour':
            col = ch.range[0][None] + (ch.range[1] - ch.range[0])[None] * u[:, None]; attrs['colour'] = col if 'colour' not in attrs else attrs['colour'] * col
        elif ch.kind == 'value':
            v = ch.range[0] + (ch.range[1] - ch.range[0]) * u; attrs[ch.name] = v
    out = np.tile(np.eye(4), (N, 1, 1)); out[:, :3, :3] = Rg * sc[:, None, :]; out[:, :3, 3] = P
    if 'colour' not in attrs: attrs['colour'] = np.ones((N, 3))
    return Varied(out, attrs, us)
