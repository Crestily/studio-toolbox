"""own1: ownership channel for smooth-union fusion. Which input field owns each output vertex, and how strongly.

fuse_owned(fields, k, h, coarse) -> (V, F, owner, blend, W)
  owner  (nV,) int32   index of the field with the largest weight at the vertex
  blend  (nV,) float32 weight of that owner, 1 = deep inside one part, ~0.5 = middle of a fillet between two
  W      (nV, nF) float32 full partition of unity (rows sum to 1); only returned when full=True
The weights replay the exact smooth-min recurrence used to build the surface: folding field i into the running
union with t = clip(0.5 + 0.5 (f_i - run) / k_i, 0, 1) gives the running union weight t and the new field 1 - t, so
weights of earlier fields are multiplied by t. Works for any number of fields. No world coordinates, no names.
Cost: zero extra triangles; one extra evaluation of every field at the output vertices (nV points, not grid points),
only when requested. fuse() in core41 calls this only when return_owner=True; otherwise nothing here runs."""
import numpy as np


def ownership(fields, ks, P):
    """Weights (len(P), nF) of each field at points P. ks: one smooth radius per field."""
    P = np.asarray(P, float); n = len(P)
    run = fields[0](P); W = np.ones((n, len(fields)), np.float64)
    W[:, 1:] = 0.0
    for i in range(1, len(fields)):
        b = fields[i](P); k = ks[i]
        if k <= 0: t = (run <= b).astype(float); run = np.minimum(run, b)
        else:
            t = np.clip(0.5 + 0.5 * (b - run) / k, 0, 1)
            run = b + (run - b) * t - k * t * (1 - t)
        W[:, :i] *= t[:, None]; W[:, i] = 1 - t
    return W


def fuse_owned(fields, k=0.01, h=0.002, coarse=4, full=False, fuse_fn=None):
    """fuse() plus the ownership channel. fuse_fn: the plain mesher (defaults to core41.fuse)."""
    if fuse_fn is None:
        import core41; fuse_fn = core41.fuse
    V, F = fuse_fn(fields, k=k, h=h, coarse=coarse)
    ks = list(k) if isinstance(k, (list, tuple)) else [k] * len(fields)
    W = ownership(fields, ks, V)
    owner = W.argmax(1).astype(np.int32)
    blend = W[np.arange(len(V)), owner].astype(np.float32)
    return V, F, owner, blend, (W.astype(np.float32) if full else None)


def blend_by_part(owner, blend, W, values, smooth=True):
    """Per-vertex attribute that follows the part: values[i] (scalar or RGB) for field i, mixed by the full weights W.
    smooth=False uses owner only (hard seams)."""
    values = np.asarray(values, float)
    if not smooth: return values[owner]
    return np.tensordot(W.astype(float), values, axes=(1, 0))


# ----------------------------------------------------------------------------- parametric (u, theta) channel and part-local markings
def colour_weights(fields, V, k_colour):
    """Partition of unity for COLOUR at the vertices, with its own blend width. k_colour = the geometric fillet k reproduces fuse's weights;
    smaller sharpens a two-colour joint, larger softens it. Geometry is untouched: weights are replayed from the fields, not the mesh."""
    nF = len(fields); kc = list(k_colour) if isinstance(k_colour, (list, tuple)) else [k_colour] * nF
    return ownership(fields, kc, V)


def part_coords(fields, V, W, wmin=1e-3):
    """Per-field (u, theta) at the vertices where that field has weight >= wmin (NaN elsewhere). Returns U, TH of shape (nV, nF).
    Fields without .coords (not sweep_field) stay NaN. Cost: one coords() call per field, on the vertices it has weight at."""
    nV, nF = W.shape; U = np.full((nV, nF), np.nan); TH = np.full((nV, nF), np.nan)
    for i, f in enumerate(fields):
        if not hasattr(f, 'coords'): continue
        m = W[:, i] >= wmin
        if m.any(): U[m, i], TH[m, i] = f.coords(np.asarray(V)[m])
    return U, TH


def paint(fields, V, W, U, TH, rules, base):
    """Colour that follows parts and their parametric markings, no world coordinates.
    base[i]: RGB of part i. rules[i]: None or a list of markings; a marking is a function (u, theta) -> (rgb, alpha) with alpha in 0..1 (its
    own edge softness lives in alpha). A vertex colour = sum_i W[v, i] * (base[i] mixed with the markings of part i read at part i's own
    (u, theta)). Where two parts meet, the weights decide whose marking shows, so a marking near a joint fades instead of tearing."""
    base = np.asarray(base, float); C = np.zeros((len(V), 3))
    for i in range(W.shape[1]):
        ci = np.tile(base[i], (len(V), 1)); m = W[:, i] > 1e-6
        if rules and rules[i] and m.any():
            for mk in rules[i]:
                rgb, al = mk(U[m, i], TH[m, i]); al = np.nan_to_num(al)
                ci[m] = ci[m] * (1 - al[:, None]) + np.asarray(rgb, float) * al[:, None]
        C += W[:, i:i + 1] * ci
    return C


def band(lo, hi, soft=0.0):
    """alpha = 1 for lo <= x <= hi, fading linearly over `soft` outside (soft=0: hard edge)."""
    def a(x):
        if soft <= 0: return ((x >= lo) & (x <= hi)).astype(float)
        return np.clip(1 - np.maximum(lo - x, x - hi) / soft, 0, 1)
    return a


def angular_band(centre, half, soft=0.0):
    """alpha for an arc of theta around `centre` (wraps at +-pi)."""
    def a(t):
        d = np.abs((t - centre + np.pi) % (2 * np.pi) - np.pi)
        return ((d <= half).astype(float) if soft <= 0 else np.clip(1 - np.maximum(d - half, 0) / soft, 0, 1))
    return a


def count(U, TH, W, i, u=None, theta=None, wmin=0.5):
    """Honest inspection: how many vertices read part i with weight >= wmin, inside the given u range and/or theta arc ((centre, half)).
    A marking that owns zero vertices returns 0, so a mis-placed marking is found by counting, not by looking."""
    m = W[:, i] >= wmin
    if u is not None: m &= (U[:, i] >= u[0]) & (U[:, i] <= u[1])
    if theta is not None: m &= np.abs((TH[:, i] - theta[0] + np.pi) % (2 * np.pi) - np.pi) <= theta[1]
    return int(m.sum())


# ----------------------------------------------------------------------------- channels for ANY vertex set (mesh_extract, fuse, adapt1, welded, hybrid halves)
def channels(fields, V, k=0.01, k_colour=None, subset=None, full=True, wmin=1e-3):
    """Ownership and (u, theta) at an arbitrary set of vertices V, replayed from the fields. The channel lives in the FIELD, not in the
    mesher, so it works on the output of core41.fuse, core12.mesh_extract, adapt1.fuse_adaptive, a welded or clustered mesh, or one half of a
    hybrid. Nothing is carried through the mesher: a vertex is just a point, and the weights are evaluated there.
    subset: indices (into `fields`) that built THIS mesh, e.g. the thick parts of a hybrid. owner/W/U/TH are returned in the ORIGINAL index
    space (W and U/TH have one column per field in `fields`; fields outside the subset stay 0 / NaN), so concatenated halves line up.
    k_colour: separate colour blend width (default = k, the geometric fillet). Returns dict(owner, blend, W, Wc, U, TH, geo_gap):
    W = geometric weights (what the surface was built from), Wc = colour weights (k_colour), geo_gap = |fused field| at the vertices
    (how far they are from the surface the weights assume; large means the vertices are not on that fused surface)."""
    V = np.asarray(V, float); nF = len(fields)
    sub = list(range(nF)) if subset is None else list(subset)
    ks = list(k) if isinstance(k, (list, tuple)) else [k] * nF
    kc = ks if k_colour is None else (list(k_colour) if isinstance(k_colour, (list, tuple)) else [k_colour] * nF)
    fs = [fields[i] for i in sub]
    def expand(Ws):
        W = np.zeros((len(V), nF), np.float32); W[:, sub] = Ws; return W
    W = expand(ownership(fs, [ks[i] for i in sub], V))
    Wc = W if k_colour is None else expand(ownership(fs, [kc[i] for i in sub], V))
    owner = W.argmax(1).astype(np.int32); blend = W[np.arange(len(V)), owner]
    U, TH = part_coords(fields, V, Wc if k_colour is not None else W, wmin) if subset is None else _coords_sub(fields, V, Wc, sub, wmin)
    run = fs[0](V)
    for j in range(1, len(fs)):
        b = fs[j](V); kk = ks[sub[j]]
        if kk <= 0: run = np.minimum(run, b)
        else:
            t = np.clip(0.5 + 0.5 * (b - run) / kk, 0, 1); run = b + (run - b) * t - kk * t * (1 - t)
    return dict(owner=owner, blend=blend, W=W if full else None, Wc=Wc if full else None, U=U, TH=TH, geo_gap=np.abs(run))


def _coords_sub(fields, V, W, sub, wmin):
    U = np.full((len(V), len(fields)), np.nan); TH = U.copy()
    for i in sub:
        f = fields[i]
        if not hasattr(f, 'coords'): continue
        m = W[:, i] >= wmin
        if m.any(): U[m, i], TH[m, i] = f.coords(V[m])
    return U, TH


# ----------------------------------------------------------------------------- markings with their own blend width, spanning parts
class Marking:
    """A marking written as one piece per part, each in that part's own (u, theta), blended by weights at the MARKING's own colour width.
    pieces: {field_index: fn(u, theta) -> alpha in 0..1}. k: this marking's blend width (None = the default k_colour of paint_markings).
    alpha(v) = sum_i Wk_i(v) * alpha_i(u_i, theta_i), Wk = partition of unity at width k. Where two parts both say alpha=1 the marking is
    1 across their fillet, so a stripe that straddles a seam has no gap; a part with no piece contributes 0."""
    def __init__(self, pieces, rgb, k=None, name=''):
        self.pieces = dict(pieces); self.rgb = np.asarray(rgb, float); self.k = k; self.name = name


def paint_markings(fields, V, base, markings, k_colour, wmin=1e-3, return_alpha=False):
    """Colour = base colour (part colours blended at k_colour) with each Marking laid over it at its own width. No world coordinates."""
    nF = len(fields); V = np.asarray(V, float); base = np.asarray(base, float)
    ks = [m.k if m.k is not None else k_colour for m in markings]
    Wb = ownership(fields, [k_colour] * nF if np.isscalar(k_colour) else list(k_colour), V)
    C = Wb @ base; alphas = []
    cache = {}
    for m, km in zip(markings, ks):
        key = float(km) if np.isscalar(km) else tuple(km)
        if key not in cache: cache[key] = ownership(fields, [km] * nF if np.isscalar(km) else list(km), V)
        Wk = cache[key]; al = np.zeros(len(V))
        for i, fn in m.pieces.items():
            sel = Wk[:, i] >= wmin
            if not sel.any(): continue
            u, th = fields[i].coords(V[sel]); al[sel] += Wk[sel, i] * np.clip(np.nan_to_num(fn(u, th)), 0, 1)
        al = np.clip(al, 0, 1); alphas.append(al)
        C = C * (1 - al[:, None]) + m.rgb * al[:, None]
    return (C, alphas) if return_alpha else C
