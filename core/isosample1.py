"""isosample1: even point samples ON the zero level set of any signed-distance function, carrying attributes,
plus zone painting driven by vary1 rules. numpy + scipy; reuses core41._smin / sweep_field / spline and vary1.Ctx/Rule.

Why it exists: core12.mesh_extract / core41.fuse put the surface on a voxel grid, so a member thinner than ~2 cells
frays or vanishes and curved skin shows grid blobs. The renderer (shade1) only wants points + normals + colour, so the
grid is not needed. Here points are seeded near the shape, Newton-projected onto f=0 and thinned to an even spacing.
Resolution is the point spacing, not a grid, so an ear 8 mm thick survives at 3 mm spacing.

    U = blend_field(fields, ks)                    # smooth union (core41._smin), fields = sweep_field()s or any f(P)
    S = sample_isosurface(U, spacing=0.003)        # S.P (n,3) S.N (n,3) S.owner (n,) index of nearest member, S.report
    ctx = surface_ctx(S, along=...)                # a vary1 context over the samples, so vary1 rules apply as-is
    col = paint(ctx, base_colour, [zone(...), ...])

blend_field(...) returns a callable f(P) with .parts (member fields), .bmin/.bmax, and f.owner(P).
Numbers only, no object names.
"""
import os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core41 import _smin, spline
import vary1
from scipy.interpolate import PchipInterpolator


# ------------------------------------------------------------------ profiles (a section parameter as a function of u)
def profile(knots):
    """Monotone-cubic (no overshoot) curve through (u, value) knots. -> fn(u). core41.curve1d is a piecewise-linear
    smoothed lookup whose smoothing rolls the array, so it overshoots at the ends; this one is shape preserving."""
    k = np.asarray(knots, float)
    p = PchipInterpolator(k[:, 0], k[:, 1], extrapolate=True)
    return lambda u: p(np.clip(np.asarray(u, float), k[0, 0], k[-1, 0]))


def section_from(w, h, n=2.0, dx=None, dy=None):
    """Build core41-style section(u)->(w,h,n,dx,dy) from profile knot lists or callables."""
    cw = profile(w) if not callable(w) else w
    ch = profile(h) if not callable(h) else h
    cdx = (lambda u: 0 * u) if dx is None else (profile(dx) if not callable(dx) else dx)
    cdy = (lambda u: 0 * u) if dy is None else (profile(dy) if not callable(dy) else dy)
    return lambda u: (cw(u), ch(u), n if not callable(n) else n(u), cdx(u), cdy(u))


# ------------------------------------------------------------------ smooth union with ownership
def blend_field(fields, ks=0.01):
    """Smooth-union (polynomial smin, fillet radius ~k) of SDFs. ks: one value or one per field (radius used when that
    field joins). Order matters slightly, as with any chained smin. Members are only evaluated near their own bounding
    box (+ margin), so 25 members cost little more than the few near each point."""
    fields = list(fields)
    ks = list(ks) if isinstance(ks, (list, tuple, np.ndarray)) else [ks] * len(fields)
    kmax = max(ks)
    FAR = 1.0

    def eval_all(P):
        P = np.asarray(P, float)
        D = np.full((len(fields), len(P)), FAR)
        for i, f in enumerate(fields):
            m = max(kmax, 0.0) + 0.03
            ins = np.all((P > f.bmin - m) & (P < f.bmax + m), axis=1)
            if ins.any():
                D[i, ins] = np.minimum(f(P[ins]), FAR)
        return D

    def f(P):
        D = eval_all(P)
        out = D[0]
        for i in range(1, len(fields)):
            out = _smin(out, D[i], ks[i])
        return out

    f.eval_all = eval_all
    f.owner = lambda P: np.argmin(eval_all(P), axis=0)
    f.parts = fields
    f.bmin = np.min([g.bmin for g in fields], 0) - kmax
    f.bmax = np.max([g.bmax for g in fields], 0) + kmax
    return f


# ------------------------------------------------------------------ sampling
class Samples:
    pass


def _grad(f, P, h):
    g = np.empty_like(P)
    f0 = f(P)
    for a in range(3):
        d = np.zeros(3); d[a] = h
        g[:, a] = (f(P + d) - f0) / h
    return g, f0


def sample_isosurface(f, spacing=0.004, bmin=None, bmax=None, band=None, iters=6, rounds=14, per_round=400_000,
                      stop_gain=0.01, seed=0, verbose=True):
    """Even samples on {f = 0}. Each round seeds random points in the box, keeps those within `band` of the surface,
    Newton-projects them (p -= f * grad / |grad|^2, finite-difference gradient), drops any that did not converge, and
    keeps one point per spacing-sized voxel. Stops when a round adds < stop_gain of the total.
    Reports (S.report): count, rounds, converged fraction, and the worst residual |f| of kept points, so a field whose
    surface is not reached (non-SDF, wrong sign) is visible rather than silently thin. Returns Samples(P, N, f, owner)."""
    rng = np.random.default_rng(seed)
    bmin = np.asarray(f.bmin if bmin is None else bmin, float)
    bmax = np.asarray(f.bmax if bmax is None else bmax, float)
    band = 6 * spacing if band is None else band
    gh = spacing * 0.25
    cell = spacing
    kept = {}
    tot_seed = tot_conv = 0
    nrounds = 0
    for r in range(rounds):
        P = bmin + rng.random((per_round, 3)) * (bmax - bmin)
        v = f(P)
        P = P[np.abs(v) < band]
        tot_seed += len(P)
        for _ in range(iters):
            g, v = _grad(f, P, gh)
            gg = np.maximum((g * g).sum(1), 1e-12)
            P = P - (v / gg)[:, None] * g
        g, v = _grad(f, P, gh)
        ok = np.abs(v) < 0.1 * spacing
        tot_conv += ok.sum()
        P, v = P[ok], v[ok]
        key = np.floor((P - bmin) / cell).astype(np.int64)
        kk = (key[:, 0] * 1_000_003 + key[:, 1]) * 1_000_033 + key[:, 2]
        before = len(kept)
        # one per voxel: first occurrence wins; points already kept keep their place
        _, first = np.unique(kk, return_index=True)
        for i in first:
            kept.setdefault(int(kk[i]), P[i])
        nrounds += 1
        gain = (len(kept) - before) / max(len(kept), 1)
        if verbose:
            print('  round %d: %d pts (+%.1f%%)' % (r, len(kept), 100 * gain), flush=True)
        if r >= 1 and gain < stop_gain:
            break
    P = np.array(list(kept.values()))
    g, v = _grad(f, P, gh)
    N = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
    S = Samples()
    S.P, S.N, S.f = P, N, v
    S.owner = f.owner(P) if hasattr(f, 'owner') else np.zeros(len(P), int)
    S.spacing = spacing
    S.D = f.eval_all(P) if hasattr(f, 'eval_all') else None   # per-member distances, for soft membership
    S.report = dict(count=len(P), rounds=nrounds, converged_frac=float(tot_conv) / max(tot_seed * 1.0, 1) / 1.0,
                    max_residual=float(np.abs(v).max()))
    if verbose:
        print('  samples', S.report, flush=True)
    return S


# ------------------------------------------------------------------ attributes along members
def along_member(S, ctrls, ds=0.002):
    """For each sample, the 0..1 arclength fraction of its nearest point on its owner's centre curve (ctrls: one control
    polyline per member, same order as the blend's fields; None -> 0.5). Lets zones say 'the lower half of this member'."""
    from scipy.spatial import cKDTree
    t = np.full(len(S.P), 0.5)
    for i, c in enumerate(ctrls):
        sel = S.owner == i
        if c is None or not sel.any():
            continue
        C = spline(c, ds) if len(c) > 2 else np.linspace(c[0], c[-1], 50)
        tr = cKDTree(C)
        _, j = tr.query(S.P[sel])
        t[sel] = j / max(len(C) - 1, 1)
    return t


# ------------------------------------------------------------------ painting with vary1 rules
def surface_ctx(S, along=None, tau=0.004):
    """A vary1.Ctx over the samples: .pos = points, .normal = surface normals; ctx.along = member parameter (if given)."""
    n = len(S.P)
    M = np.tile(np.eye(4), (n, 1, 1))
    M[:, :3, 3] = S.P
    M[:, :3, 2] = S.N
    ctx = vary1.Ctx(M, seed=0, pos=S.P)
    ctx.owner = S.owner
    ctx.along = along
    ctx.W = None
    if S.D is not None:   # soft membership: weight of member i = softmax(-(d_i - d_min) / tau); hard owner seams vanish
        z = np.exp(-(S.D - S.D.min(0)) / tau)
        ctx.W = (z / z.sum(0)).T
    return ctx


def member_rule(owners, along_range=None):
    """vary1.Rule that is 1 on samples owned by the given member indices (optionally only where along is in range)."""
    owners = list(owners)
    def fn(c):
        m = c.W[:, owners].sum(1) if getattr(c, 'W', None) is not None else np.isin(c.owner, owners).astype(float)
        if along_range is not None:
            m = m * ((c.along >= along_range[0]) & (c.along <= along_range[1]))
        return m
    return vary1.Rule(fn)


def along_rule(a0, a1):
    """vary1.Rule: smoothstep of the member parameter from a0 to a1 (a1<a0 flips)."""
    return vary1.Rule(lambda c: _sstep(a0, a1, c.along))


def normal_rule(direction, e0, e1):
    """vary1.Rule: smoothstep of (normal . direction) from e0 to e1."""
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    return vary1.Rule(lambda c: _sstep(e0, e1, c.normal @ d))


def position_rule(direction, p0, p1):
    """vary1.Rule: smoothstep of (position . direction) from p0 to p1."""
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    return vary1.Rule(lambda c: _sstep(p0, p1, c.pos @ d))


def _sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a if b != a else 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def paint(ctx, base, zones, jitter=None):
    """Colour per sample. zones: list of (colour, weight) applied in order, colour lerped in by weight (a vary1.Rule or
    array in 0..1; rules combine with * + - so 'this member AND below the knee AND facing down' is a product).
    jitter: (rule, amount) multiplies lightness by 1 + amount*(rule-0.5) for fur-like variation."""
    n = len(ctx.pos)
    C = np.broadcast_to(np.asarray(base, float), (n, 3)).copy()
    for col, w in zones:
        wv = np.clip(w(ctx) if callable(w) else np.asarray(w, float), 0, 1)
        C = C * (1 - wv[:, None]) + np.asarray(col, float) * wv[:, None]
    if jitter is not None:
        rule, amt = jitter
        C = C * (1 + amt * (rule(ctx) - 0.5))[:, None]
    return np.clip(C, 0, 1)


def coverage_report(S, radius_factor=2.0):
    """Nearest-neighbour spacing stats of the samples: the largest gap says whether a splat radius of
    radius_factor*spacing closes every hole. A gap above that is a real hole in the surface."""
    from scipy.spatial import cKDTree
    d, _ = cKDTree(S.P).query(S.P, k=2)
    d = d[:, 1]
    return dict(median_nn=float(np.median(d)), p99_nn=float(np.percentile(d, 99)), max_nn=float(d.max()),
                spacing=S.spacing, holes=int((d > radius_factor * S.spacing).sum()))
