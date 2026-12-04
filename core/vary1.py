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

Channel spec rules: value = lo + (hi - lo) * clip(rule + noise * (white - 0.5), 0, 1).  rule default const(0.5); noise default 1.0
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
        return np.clip(base + nz * (ctx.rand(tag) - 0.5), 0, 1)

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


def variant(K, rule=None, noise=None, weights=None, name='variant'):
    """Choose one of K base shapes per instance with the same rule machinery: u in [0,1] is cut into K bins (equal, or sized by
    `weights`), so a gradient rule gives zones (shape by height or crown position), white noise gives a random mix, and a mix of
    both gives zones with scatter. Index lands in out.attrs[name] (int, 0..K-1). The report says what the rule really produced."""
    w = np.ones(K) / K if weights is None else np.asarray(weights, float) / np.sum(weights)
    return _Chan('variant', name, (0, K), rule, noise, K=K, weights=w)


class Varied:
    def __init__(self, mats, attrs, u, dist=None, flipped=0, max_tilt_deg=0.0): self.mats, self.attrs, self.u, self.dist, self.flipped, self.max_tilt_deg = mats, attrs, u, dist or {}, flipped, max_tilt_deg
    def report(self, tol=0.15, flat_std=0.02):
        """Honest summary: per-variant counts vs expected share (flag any off by more than tol), channels whose u is nearly constant
        (the rule collapsed), and frame health (flipped = local z turned past 90 deg from where it started)."""
        rep = []
        for nm, (cnt, exp) in self.dist.items():
            n = cnt.sum(); frac = cnt / max(n, 1); dev = np.abs(frac - exp); ok = bool((dev <= tol).all())
            msg = '%s: %s of %d (expected %s)%s' % (nm, ', '.join('%d: %d (%.0f%%)' % (k, c, 100 * f) for k, (c, f) in enumerate(zip(cnt, frac))), n, ', '.join('%.0f%%' % (100 * e) for e in exp),
                  '' if ok else '  FAIL variant %d takes %.0f%% against %.0f%% expected' % (int(dev.argmax()), 100 * frac[dev.argmax()], 100 * exp[dev.argmax()]))
            rep.append(dict(name=nm, ok=ok, worst=float(dev.max()), counts=cnt.tolist(), message=msg))
        for tag, u in self.u.items():
            sd = float(np.std(u)); ok = sd >= flat_std or tag.split('#')[0] in ('variant',) and False
            if sd < flat_std: rep.append(dict(name=tag, ok=False, worst=sd, message='%s: u is nearly constant (std %.3f, mean %.2f): the rule does not vary over these instances' % (tag, sd, float(np.mean(u)))))
        rep.append(dict(name='frames', ok=self.flipped == 0, worst=self.max_tilt_deg, message='frames: %d flipped past 90 deg, max tilt from start %.0f deg' % (self.flipped, self.max_tilt_deg)))
        return rep
    def ok(self, **kw): return all(r['ok'] for r in self.report(**kw))
    def message(self, **kw): return '; '.join(('OK ' if r['ok'] else 'FAIL ') + r['message'] for r in self.report(**kw))
    def bake(self, bases, shared_colour=None):
        """Merge instances choosing base mesh bases[attrs['variant']] per instance (bases: list of (V,F) triangles or quads).
        Returns V, F, per-vertex colour (from attrs['colour'] times shared_colour if given)."""
        Vs, Fs, Cs, o = [], [], [], 0; var = self.attrs.get('variant', np.zeros(len(self.mats), int)).astype(int)
        for k, (bv, bf) in enumerate(bases):
            idx = np.where(var == k)[0]
            if len(idx) == 0: continue
            bv = np.asarray(bv, float); bf = np.asarray(bf); bf = bf if bf.shape[1] == 3 else np.concatenate([bf[:, [0, 1, 2]], bf[:, [0, 2, 3]]], 0)
            M = self.mats[idx]; W = np.einsum('kij,nj->kni', M[:, :3, :3], bv) + M[:, None, :3, 3]
            Vs.append(W.reshape(-1, 3)); Fs.append((bf[None] + (np.arange(len(idx)) * len(bv))[:, None, None] + o).reshape(-1, 3)); o += len(idx) * len(bv)
            Cs.append(np.repeat(self.attrs['colour'][idx], len(bv), axis=0))
        return np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Cs)
    def instances(self, inst):
        """Rebuild an Instances-like object (anything with .V .F and a constructor (mesh, mats)) with the varied matrices."""
        return inst.__class__((inst.V, inst.F), self.mats)
    def vertex_colours(self, inst):
        """(N*nv, 3) per-vertex colours for a baked Instances in chunk order (all instances, same base mesh)."""
        return np.repeat(self.attrs['colour'], len(inst.V), axis=0)


def _rot(axis, ang):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); x, y, z = a; K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def vary(M, seed=0, channels=(), pos=None, ctx=None, tilt_limit=None):
    """Apply channels in order to placements M (N,4,4) -> Varied. Scale is tracked separately from the rigid frame, so rotate and offset
    always act on clean local axes whatever the scale. `pos` overrides the positions rules see (default: placement origins).
    tilt_limit (degrees): after all channels, any instance whose local z has turned more than this from its starting z is rotated
    back to the limit (about the axis between them). Keeps leaves on the right side of their surface however the rules stack."""
    c = ctx or Ctx(M, seed, pos); M = c.M.copy(); N = c.n
    sc = np.linalg.norm(M[:, :3, :3], axis=1)                               # (N,3) column lengths
    Rg = M[:, :3, :3] / np.maximum(sc[:, None, :], 1e-12); P = M[:, :3, 3].copy()
    attrs = {}; us = {}; cnt = {}; dist = {}; z0 = Rg[:, :, 2].copy()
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
        elif ch.kind == 'variant':
            cum = np.cumsum(ch.kw['weights']); k = np.minimum(np.searchsorted(cum, np.minimum(u, 1 - 1e-12), side='right'), ch.kw['K'] - 1); attrs[ch.name] = k
            dist[ch.name] = (np.bincount(k, minlength=ch.kw['K']), ch.kw['weights'])
        elif ch.kind == 'value':
            v = ch.range[0] + (ch.range[1] - ch.range[0]) * u; attrs[ch.name] = v
    zc = Rg[:, :, 2]; cosang = np.clip((zc * z0).sum(1), -1, 1); tilt = np.degrees(np.arccos(cosang))
    if tilt_limit is not None:
        for i in np.where(tilt > tilt_limit)[0]:
            ax = np.cross(zc[i], z0[i]); sa = np.linalg.norm(ax)
            if sa < 1e-9: ax = np.cross(zc[i], (1, 0, 0) if abs(zc[i][0]) < 0.9 else (0, 1, 0)); sa = np.linalg.norm(ax)
            Rg[i] = _rot(ax / sa, np.radians(tilt[i] - tilt_limit)) @ Rg[i]
        zc = Rg[:, :, 2]; tilt = np.degrees(np.arccos(np.clip((zc * z0).sum(1), -1, 1)))
    flipped = int((tilt > 90).sum()); mt = float(tilt.max()) if N else 0.0
    out = np.tile(np.eye(4), (N, 1, 1)); out[:, :3, :3] = Rg * sc[:, None, :]; out[:, :3, 3] = P
    if 'colour' not in attrs: attrs['colour'] = np.ones((N, 3))
    return Varied(out, attrs, us, dist, flipped, mt)


# ---------------------------------------------------------------- standalone variant assignment for point sets
class Assignment:
    """index: plain int64 array, same order as the input points. report: list of dicts; ok/message like Varied."""
    def __init__(self, index, report): self.index, self.report = index, report
    @property
    def ok(self): return all(r['ok'] for r in self.report)
    def message(self): return '; '.join(('OK ' if r['ok'] else 'FAIL ') + r['message'] for r in self.report)
    def __array__(self, dtype=None): return self.index if dtype is None else self.index.astype(dtype)


def assign_variants(points, K, by=None, weights=None, zone=0.0, mix=1.0, neighbours=8, seed=0, tol=0.1, cluster_limit=1.35, M=None):
    """Variant index (0..K-1) per point, plain int array in input order.
      by: what steers the choice: None (no preference), an (N,) array of any per-point numbers, or a Rule (evaluated with ctx from
          `M` placements, or from the points as positions). Values are ranked, so any scale works.
      weights: wanted share per variant (default equal).
      zone: 0..1. 0 = ignore `by`; 1 = variants follow `by` in strict zones (low values -> variant 0 ...); between = soft preference.
      mix: 0..1 strength of the spatial anti-clustering. Points are assigned in random order and avoid the variants already
          taken by their nearest `neighbours`, so a variant does not form blocks; shares stay on target through a deficit term.
    Report states what was PRODUCED: counts and shares vs wanted (FAIL beyond `tol` absolute), clustering ratio (same-variant
    nearest-neighbour pairs / what random placement gives; FAIL above cluster_limit when mix > 0 was asked), and the largest same-variant
    patch as a share of points."""
    P = np.asarray(points, float).reshape(-1, 3); N = len(P); w = np.ones(K) / K if weights is None else np.asarray(weights, float) / np.sum(weights)
    rng = np.random.default_rng(seed)
    if by is None: q = np.full(N, 0.5)
    else:
        if isinstance(by, Rule) or (callable(by) and not isinstance(by, np.ndarray)):
            Mx = np.tile(np.eye(4), (N, 1, 1)) if M is None else M
            if M is None: Mx[:, :3, 3] = P
            vals = _lift(by)(Ctx(Mx, seed, P))
        else: vals = np.asarray(by, float)
        q = (np.argsort(np.argsort(vals, kind='stable'), kind='stable') + 0.5) / N
    edges = np.r_[0, np.cumsum(w)]; centre = (edges[:-1] + edges[1:]) / 2; half = w / 2
    aff = np.exp(-((q[:, None] - centre[None]) / np.maximum(half[None] * 1.2, 1e-3)) ** 2)                      # (N,K) soft zones
    kk = min(neighbours + 1, N)
    try:
        from scipy.spatial import cKDTree
        nb = cKDTree(P).query(P, k=kk)[1].reshape(N, -1)[:, 1:] if kk > 1 else np.zeros((N, 0), int)
    except Exception:
        D = np.linalg.norm(P[:, None] - P[None], axis=2); nb = np.argsort(D, 1)[:, 1:kk]
    out = np.full(N, -1, np.int64); cnt = np.zeros(K); order = rng.permutation(N); noise = rng.random((N, K)) * 0.05
    for step, i in enumerate(order):
        sc = zone * 2.0 * aff[i] + noise[i]
        if mix > 0 and nb.shape[1]:
            nv = out[nb[i]]; nv = nv[nv >= 0]
            if len(nv): sc = sc - mix * 1.5 * np.maximum(np.bincount(nv, minlength=K) / len(nv) - w, 0)          # penalise only EXCESS of a variant nearby
        sc = sc + 6.0 * (w - cnt / (step + 1))                                                # keep shares on target as we go
        k = int(np.argmax(sc)); out[i] = k; cnt[k] += 1
    counts = np.bincount(out, minlength=K); share = counts / N; dev = np.abs(share - w); okd = bool((dev <= tol).all())
    same = (out[nb] == out[:, None]).mean() if nb.shape[1] else 0.0; rand = float((share ** 2).sum()); ratio = same / max(rand, 1e-9)
    steered = zone > 0; okc = steered or (mix <= 0) or ratio <= cluster_limit              # steering by a coherent quantity is supposed to cluster: measured, never a failure
    # largest same-variant patch via the neighbour graph
    try:
        import scipy.sparse as sp, scipy.sparse.csgraph as cg
        r = np.repeat(np.arange(N), nb.shape[1]); c = nb.ravel(); m = out[r] == out[c]; G = sp.coo_matrix((np.ones(m.sum()), (r[m], c[m])), shape=(N, N)); nc, lab = cg.connected_components(G, directed=False); big = np.bincount(lab).max() / N
    except Exception: big = float('nan')
    rep = [dict(name='variant_share', ok=okd, worst=float(dev.max()), counts=counts.tolist(), message='produced %s of %d (wanted %s)%s' % (', '.join('%d: %d (%.0f%%)' % (k, c, 100 * s) for k, (c, s) in enumerate(zip(counts, share))), N, ', '.join('%.0f%%' % (100 * x) for x in w), '' if okd else '  variant %d off by %.0f points' % (int(dev.argmax()), 100 * dev.max()))),
           dict(name='variant_mixing', ok=okc, worst=float(ratio), message='same-variant neighbour pairs %.2fx what random placement gives (%.0f%% vs %.0f%%); largest single-variant patch %.1f%% of points%s' % (ratio, 100 * same, 100 * rand, 100 * big, ('  (steered by `by`, zone=%.2f: clusters %.2fx random, as expected when steering by a spatially coherent quantity)' % (zone, ratio)) if steered else ('' if okc else '  CLUSTERED: blocks of one variant although mixing was asked for (limit %.2fx)' % cluster_limit)))]
    return Assignment(out, rep)
