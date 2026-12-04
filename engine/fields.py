"""Spatial fields: continuous variation over a volume. A field is data: {type, ...}. Evaluating at points P (N,3)
gives (N,) scalars or (N,3) vectors. Roles are names for how a field is used (density, direction, scale, orientation,
curvature, influence); every role is the same object, so any field can steer any operation.
types: const, noise, gradient, ellipsoid, profile, box, plane, influence, curl, toward, swirl, grad_of, remap, combine, expr, vec"""
import numpy as np


def _hash3(i, j, k, seed):
    h = (i * 374761393 + j * 668265263 + k * 2147483647 + int(seed * 1013) * 40503) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    return (h & 0xFFFF) / 65535.0


def value_noise(P, scale=1.0, seed=0.0, octaves=1):
    P = np.asarray(P, float)
    out = np.zeros(len(P)); amp = 1.0; tot = 0.0
    for o in range(octaves):
        Q = P / scale * (2 ** o)
        i = np.floor(Q).astype(np.int64); f = Q - i
        f = f * f * (3 - 2 * f)
        acc = 0.0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                    acc = acc + w * _hash3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed + o)
        out += amp * acc; tot += amp; amp *= 0.5
    return out / tot * 2 - 1


class Fields:
    """Registry of named fields for one run."""
    def __init__(self, specs=None, points=None):
        self.specs = dict(specs or {}); self.points = points if points is not None else {}; self._cache = {}

    def define(self, name, spec): self.specs[name] = spec; self._cache.pop(name, None)

    def __call__(self, name_or_spec, P):
        P = np.atleast_2d(np.asarray(P, float))
        spec = self.specs[name_or_spec] if isinstance(name_or_spec, str) else name_or_spec
        return self._eval(spec, P)

    def is_vector(self, name_or_spec):
        spec = self.specs[name_or_spec] if isinstance(name_or_spec, str) else name_or_spec
        t = spec['type']
        return t in ('vec', 'curl', 'toward', 'swirl', 'grad_of') or (t == 'combine' and spec.get('vector'))

    def _eval(self, s, P):
        t = s['type']; N = len(P)
        sub = lambda a: self._eval(self.specs[a], P) if isinstance(a, str) else self._eval(a, P)
        if t == 'const': return np.full(N, float(s['value']))
        if t == 'vec': return np.tile(np.asarray(s['value'], float), (N, 1))
        if t == 'noise':
            Q = P + np.asarray(s.get('offset', (0, 0, 0)), float)
            return s.get('amp', 1.0) * value_noise(Q, s.get('scale', 1.0), s.get('seed', 0.0), s.get('octaves', 1)) + s.get('bias', 0.0)
        if t == 'gradient':       # linear ramp along a direction, lo->hi mapped to 0->1
            d = np.asarray(s.get('dir', (0, 0, 1)), float); d = d / np.linalg.norm(d)
            u = (P - np.asarray(s.get('origin', (0, 0, 0)), float)) @ d
            return np.clip((u - s['lo']) / max(s['hi'] - s['lo'], 1e-12), 0, 1)
        if t == 'ellipsoid':      # 1 at the centre, 0 on the boundary, negative outside (superellipsoid, optional noise warp)
            c = np.asarray(s['centre'], float); r = np.asarray(s['radii'], float); p = s.get('power', 2.0)
            q = np.abs((P - c) / r)
            nq = (q ** p).sum(1) ** (1.0 / p)
            if s.get('wobble', 0):
                nq = nq * (1 + s['wobble'] * value_noise(P, s.get('wobble_scale', 1.6), s.get('seed', 0.0)))
            return 1.0 - nq
        if t == 'profile':        # solid of revolution: radius by height from a table [[h, r], ...], h normalised 0..1 over z0..z1.
            c = np.asarray(s.get('centre', (0, 0)), float); z0 = float(s['z0']); z1 = float(s['z1'])
            tb = np.asarray(s['table'], float); h = (P[:, 2] - z0) / (z1 - z0)
            r = np.maximum(np.interp(h, tb[:, 0], tb[:, 1]), 1e-3)
            rho = np.hypot(P[:, 0] - c[0], P[:, 1] - c[1])
            nq = np.maximum(rho / r, np.where(h < 0, -h * (z1 - z0) / r.max() * 4 + 1, np.where(h > 1, (h - 1) * (z1 - z0) / r.max() * 4 + 1, 0.0)))
            if s.get('wobble', 0):
                nq = nq * (1 + s['wobble'] * value_noise(P, s.get('wobble_scale', 1.6), s.get('seed', 0.0)))
            return 1.0 - nq
        if t == 'box':
            lo = np.asarray(s['lo'], float); hi = np.asarray(s['hi'], float)
            c = (lo + hi) / 2; h = (hi - lo) / 2
            return 1.0 - np.max(np.abs(P - c) / h, 1)
        if t == 'plane':
            n = np.asarray(s['normal'], float); n = n / np.linalg.norm(n)
            return (P - np.asarray(s['point'], float)) @ n
        if t == 'influence':      # sum of gaussians around a stored point set
            pts = self.points[s['points']]; r = s.get('radius', 1.0)
            from scipy.spatial import cKDTree
            tr = cKDTree(pts); out = np.zeros(N)
            for i0 in range(0, N, 20000):
                nb = tr.query_ball_point(P[i0:i0 + 20000], 3 * r)
                for k, ids in enumerate(nb):
                    if ids: out[i0 + k] = np.exp(-(((pts[ids] - P[i0 + k]) ** 2).sum(1)) / r ** 2).sum()
            return out
        if t == 'toward':         # unit vectors toward (strength>0) or away from a point; fall-off optional
            d = np.asarray(s['point'], float) - P
            L = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
            return d / L * s.get('strength', 1.0)
        if t == 'swirl':
            a = np.asarray(s.get('axis', (0, 0, 1)), float); c = np.asarray(s.get('centre', (0, 0, 0)), float)
            v = np.cross(a, P - c); return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9) * s.get('strength', 1.0)
        if t == 'curl':           # divergence-free swirl noise, a direction field with no sources
            e = s.get('scale', 1.0) * 0.25
            def n3(Q, off): return value_noise(Q + off, s.get('scale', 1.0), s.get('seed', 0.0))
            out = np.zeros((N, 3))
            for k, off in enumerate(((0, 0, 0), (17.3, 3.1, 9.2), (5.5, 21.7, 1.3))):
                out[:, k] = n3(P, np.array(off))
            return out * s.get('strength', 1.0)
        if t == 'grad_of':        # numerical gradient of a scalar field: points up the field (toward denser/brighter)
            h = s.get('h', 0.05); g = np.zeros((N, 3)); f = s['field']
            for k in range(3):
                e = np.zeros(3); e[k] = h
                g[:, k] = (sub(f) if False else self._eval(self.specs[f] if isinstance(f, str) else f, P + e) - self._eval(self.specs[f] if isinstance(f, str) else f, P - e)) / (2 * h)
            if s.get('unit', True):
                g = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
            return g * s.get('strength', 1.0)
        if t == 'remap':          # piecewise-linear curve on another field: in [a,b] -> out [c,d] with optional power
            v = sub(s['src']); a, b = s.get('in', (0, 1)); c, d = s.get('out', (0, 1))
            u = np.clip((v - a) / max(b - a, 1e-12), 0, 1) ** s.get('power', 1.0)
            return c + (d - c) * u
        if t == 'combine':        # add, mul, min, max, smax over any fields (vectors combine by add only)
            vs = [sub(a) for a in s['args']]; m = s.get('mode', 'add')
            if m == 'add': return sum(vs)
            if m == 'mul':
                o = vs[0]
                for v in vs[1:]: o = o * (v[:, None] if v.ndim == 2 and o.ndim == 1 else v) if False else o * v
                return o
            if m == 'min': return np.minimum.reduce(vs)
            if m == 'max': return np.maximum.reduce(vs)
            if m == 'smax':
                k = s.get('k', 0.1); o = vs[0]
                for v in vs[1:]:
                    h = np.clip(0.5 + 0.5 * (v - o) / k, 0, 1); o = o + (v - o) * h + k * h * (1 - h)
                return o
        if t == 'expr':           # scalar from position and other fields: names x y z, and a dict of named sub-fields
            from .expr import evaluate
            env = dict(x=P[:, 0], y=P[:, 1], z=P[:, 2])
            for nm, sp in s.get('with', {}).items(): env[nm] = sub(sp)
            return evaluate('=' + s['expr'], env, N)
        raise ValueError('unknown field type ' + t)
