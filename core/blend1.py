"""blend1: a concave junction blend between two arbitrary solids, with the radius bounded by measured feature size.

  blend(A, B, r, h, policy='refuse') -> V, F, info
      A, B: solids as fields f(P)->signed distance (negative inside) with .bmin/.bmax, or a list of fields (their union).
            mesh_field(V, F, h) turns a closed mesh into such a field.
      r: requested blend radius (mm). The junction is located (points where both fields are within a band of zero),
         the local feature size is MEASURED there (thickness of each solid along its inward normal, min over both
         solids and over the junction), and r is compared with CAP_FRACTION * feature size (0.5).
         policy='refuse'  r above the cap raises BlendRefused naming r, the cap, the feature size and where.
         policy='cap'     r is lowered to the cap, and info says so (info['capped'] True, info['r_requested']).
      Also refused: no junction found (A and B do not touch), and r < MIN_CELLS * h (a radius the grid cannot carry:
      the fillet would be a cell wide and read as a crease again).
      The blend is the rounded union (tangent arc, adds material only inside the crease, leaves both flat faces where they were),
      so a face away from the junction by more than r is untouched.
  feature_size(A, B, h) -> dict(lfs_min, lfs_p10, n_pts, where): the measurement alone.
  crease_pop(V, F, thr, mask) -> (count, n_edges): edges whose dihedral exceeds thr degrees.
  mesh_report(V, F) -> dict(components, nonmanifold_edges, boundary_edges, volume)
  pappus_arc_volume(r, R, theta): analytic added volume of a 90 deg concave fillet of radius r running as a circular arc
      of radius R (measured to the wall the fillet leans on) over theta radians.
ALL LENGTHS IN THIS MODULE ARE MILLIMETRES. A unit that is only in a docstring is not a unit, so it is stated here
once: r, h, the measured feature size, the cap and every number in a refusal are millimetres, and the strings say mm.

Honest limits: fields must be close to signed distance near the junction; thickness is measured along the normal, so a
solid that is thin only in an oblique direction is over-estimated; the cap is global (the minimum over the junction),
not a per-point radius field.
"""
import os
import numpy as np
from scipy import ndimage
import core41 as C
import bool1 as BOOL

CAP_FRACTION = 0.5
MIN_CELLS = 3.5   # a 90 deg arc needs >= 6 surface-net segments to stay under ~16 deg per edge (measured: r=2 cells leaves creases over 25)


class BlendRefused(ValueError):
    """The blend cannot be expressed; the message carries the numbers."""


def _union(fs):
    fs = list(fs) if isinstance(fs, (list, tuple)) else [fs]
    def f(P):
        o = fs[0](P)
        for g in fs[1:]:
            o = np.minimum(o, g(P))
        return o
    f.bmin = np.min([g.bmin for g in fs], 0); f.bmax = np.max([g.bmax for g in fs], 0)
    return f


def _grad(f, P, e):
    g = np.zeros_like(P)
    for i in range(3):
        d = np.zeros(3); d[i] = e
        g[:, i] = (f(P + d) - f(P - d)) / (2 * e)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)


def _thickness(f, P, h, tmax=5.0):
    """Distance from the surface of f, through the solid along the inward normal, to the far side."""
    d = f(P); n = _grad(f, P, 0.5 * h)
    S = P - d[:, None] * n
    t = np.full(len(P), np.nan)
    # a projection that does not land on the surface (inexact field at an edge) is dropped, not read as thin
    bad = (np.abs(f(S)) > 0.25 * h) | (f(S - 0.5 * h * n) >= 0)
    live = ~bad
    step = 0.25 * h
    s = 1.5 * step                      # first sample strictly inside
    prev = np.full(len(P), -1.0)
    while live.any() and s < tmax:
        idx = np.nonzero(live)[0]
        v = f(S[idx] - s * n[idx])
        out = v >= 0
        pv = prev[idx]
        # linear interpolation of the zero crossing between the last inside sample and this one
        t[idx[out]] = (s - step) + step * (-pv[out]) / np.maximum(v[out] - pv[out], 1e-12)
        live[idx[out]] = False
        prev[idx[~out]] = v[~out]
        s += step
    return t


JUNCTION_CACHE = True          # a junction curve is a function of (geometry, h, band) and nothing else, so it is cached on
# exactly that key. Measured 07:39: one blend invocation asks for it three times (tangency, feature_size, curve_check) on one key,
# 13.0 s of a 22.8 s blend at h = 0.3, and the gate's G5 row pays five scans for one curve. The cache stores the LATTICE HITS, not
# the subsample, because the callers ask for different max_pts and the subsample is a view of the same work.
_JUNCTION_CACHE = {}
_CACHE_MAX_ENTRIES = 4
_CACHE_MAX_POINTS = 4000000
CACHE_STATS = dict(hit=0, miss=0, stored=0, disk_hit=0, disk_write=0)
CACHE_VERSION = 2              # bump when the LATTICE RULE changes (step, band default, ceiling): a stale on-disk curve from an
# older rule is a wrong body that looks certified, and it would survive a process restart, which is exactly the case the disk cache
# exists for. The key carries the version, so bumping it orphans every old file rather than serving it.
# BUMPED TO 2 FOR sdf1 v7 (main, 08:03): "carried far field plus the tie/sliver sign fix". Measured by the sdf lane on the post-bore
# mesh over 2000 uniform points, 12 values differ between the handed file and v7: 7 sign corrections and 5 MAGNITUDE changes OUTSIDE
# the band, where the band short-circuit now returns the carried upper bound instead of the exact distance. In-band magnitudes are
# unchanged to the last bit; it is the out-of-band regime and the sign that moved. A wrong bump costs one full scan - measured,
# 852.1 s and 742 MB. A wrong non-bump serves a stale curve silently, which is the same defect class this whole night has been
# about. Bump it for anything that changes a field magnitude in EITHER regime, the 0.5h lattice step, the band default or the ceiling.
CACHE_DIR = os.environ.get('BLEND1_CACHE_DIR', '/tmp/blend1_junction_cache')


def _field_key(f):
    """A content key for one field: the geometry it reads, not its identity. MeshField hashes its own V and F bytes once; a plain
    callable with no geometry behind it falls back to its own identity, which is honest - it simply never hits across instances."""
    k = getattr(f, '_cache_key', None)
    if k is not None:
        return k
    V = getattr(f, 'V', None); F = getattr(f, 'F', None)
    if V is not None and F is not None:
        import hashlib
        hh = hashlib.md5()
        hh.update(np.ascontiguousarray(np.asarray(V, np.float64)).tobytes())
        hh.update(np.ascontiguousarray(np.asarray(F, np.int64)).tobytes())
        k = hh.hexdigest()
    else:
        k = 'id:%d' % id(f)
    try:
        f._cache_key = k
    except Exception:
        pass
    return k


def _disk_path(key):
    """One file per key: the junction curve is a function of the key and nothing else, so the file name IS the key's hash and the
    content is the lattice hits. This is what turns the gate's two dozen invocations into one recompute - an in-process cache
    saves the five scans inside a run and nothing across runs, because each invocation is a new process."""
    if not JUNCTION_CACHE:
        return None
    import hashlib
    hh = hashlib.md5(repr(key).encode()).hexdigest()[:32]
    return os.path.join(CACHE_DIR, 'jc_%s.npz' % hh)


def cache_clear(disk=False):
    _JUNCTION_CACHE.clear()
    CACHE_STATS.update(hit=0, miss=0, stored=0, disk_hit=0, disk_write=0)
    if disk:
        import glob
        for f in glob.glob(os.path.join(CACHE_DIR, 'jc_*.npz')):
            try:
                os.remove(f)
            except OSError:
                pass


def junction_points(A, B, h, band=None, max_pts=4000):
    band = 1.5 * h if band is None else band
    key = (_field_key(A), _field_key(B), float(h), float(band), CACHE_VERSION)
    if JUNCTION_CACHE and key in _JUNCTION_CACHE:
        P = _JUNCTION_CACHE[key]
        CACHE_STATS['hit'] += 1
        if len(P) > max_pts:
            P = P[np.random.RandomState(0).choice(len(P), max_pts, replace=False)]
        return P.copy()
    if JUNCTION_CACHE:
        _fp = _disk_path(key)
        if _fp is not None and os.path.exists(_fp):
            try:
                P = np.load(_fp)['P']
                _JUNCTION_CACHE[key] = P
                CACHE_STATS['disk_hit'] += 1
                if len(P) > max_pts:
                    P = P[np.random.RandomState(0).choice(len(P), max_pts, replace=False)]
                return P.copy()
            except Exception:
                pass
        CACHE_STATS['miss'] += 1
    lo = np.maximum(A.bmin, B.bmin) - band; hi = np.minimum(A.bmax, B.bmax) + band
    if np.any(hi <= lo):
        return np.zeros((0, 3))
    n = np.maximum(np.ceil((hi - lo) / (0.5 * h)).astype(int) + 1, 2)
    if np.prod(n) > 6e7:
        raise BlendRefused('junction search grid too large (%d points): pass a smaller h domain' % np.prod(n))
    ax = [lo[i] + np.arange(n[i]) * 0.5 * h for i in range(3)]
    pts = []
    for x in ax[0]:
        G = np.stack(np.meshgrid([x], ax[1], ax[2], indexing='ij'), -1).reshape(-1, 3)
        m = (np.abs(A(G)) < band) & (np.abs(B(G)) < band)
        if m.any():
            pts.append(G[m])
    if not pts:
        return np.zeros((0, 3))
    P = np.concatenate(pts)
    if JUNCTION_CACHE and len(P) <= _CACHE_MAX_POINTS:
        while len(_JUNCTION_CACHE) >= _CACHE_MAX_ENTRIES:
            _JUNCTION_CACHE.pop(next(iter(_JUNCTION_CACHE)))
        _JUNCTION_CACHE[key] = P.copy()
        CACHE_STATS['stored'] += 1
        _fp = _disk_path(key)
        if _fp is not None:
            try:
                os.makedirs(CACHE_DIR, exist_ok=True)
                np.savez(_fp, P=P)
                CACHE_STATS['disk_write'] += 1
            except Exception:
                pass
    if len(P) > max_pts:
        P = P[np.random.RandomState(0).choice(len(P), max_pts, replace=False)]
    return P


JUNCTION_SELECT = 'scan'   # 'scan' = the pointwise lattice (junction_points), 'march' = curve following (junction_march).
# The march ships OFF. A new selection step becomes the default only when it has been measured to find the same junction the
# lattice finds, at an h where the lattice is affordable - which is the h=1.0 equivalence in core/measure_junction_march.py.


def _project(A, B, P, e, iters=8):
    """Minimum-norm Newton step onto A = B = 0, one point at a time, in place on a copy. Same algebra as refine_curve, with an
    early exit so a march step does not pay 14 iterations when 3 already landed."""
    P = np.array(P, float)
    for _ in range(iters):
        a, b = A(P), B(P)
        if np.all(np.abs(a) < 1e-9) and np.all(np.abs(b) < 1e-9):
            break
        nA, nB = _grad(A, P, e), _grad(B, P, e)
        g00 = np.einsum('ij,ij->i', nA, nA); g01 = np.einsum('ij,ij->i', nA, nB); g11 = np.einsum('ij,ij->i', nB, nB)
        det = g00 * g11 - g01 ** 2
        ok = det > 1e-6
        l1 = np.where(ok, (g11 * a - g01 * b) / np.where(ok, det, 1), 0.0)
        l2 = np.where(ok, (g00 * b - g01 * a) / np.where(ok, det, 1), 0.0)
        P = P - l1[:, None] * nA - l2[:, None] * nB
    return P


def junction_march(A, B, h, band=None, max_pts=4000, step=None, seed_factor=4.0, dedupe=0.1):
    """Select junction points by MARCHING along the curve A = B = 0 instead of scanning the lattice.

    A selection step and nothing else. Every point it returns is on the curve (projected, and checked to |A|,|B| < 0.05h), and
    every value the blend carries - thickness, curvature, feature size, tangency - is still measured at those points. It cannot
    promote a non-junction into a junction, because a step that will not project is dropped rather than accepted, and the drops
    are counted in `info`.

    All seeds march as ONE BATCH: tangents, steps and the Newton projections are vectorised over every live lane, which is the
    difference between 16 ms and a fraction of a millisecond per point (measured 07:33: the unbatched version cost 63 s for 4,000
    points at h = 0.34, overhead-bound on one-point field calls).

    Seeding is the only place it looks at a box: a lattice at `seed_factor * h` is walked and every point inside both bands becomes
    a seed. Lanes that overlap are deduped at `dedupe * h` afterwards, which is reported, not hidden.

    Returns (points, info) with info['loops'], info['rejected'] (lanes that would not project), info['seeds_used'].
    """
    band = 1.5 * h if band is None else band
    step = 0.5 * h if step is None else step
    lo = np.maximum(A.bmin, B.bmin) - band; hi = np.minimum(A.bmax, B.bmax) + band
    if np.any(hi <= lo):
        return np.zeros((0, 3)), dict(loops=0, rejected=0, seeds_used=0)
    n = np.maximum(np.ceil((hi - lo) / (seed_factor * h)).astype(int) + 1, 2)
    ax = [lo[i] + np.arange(n[i]) * seed_factor * h for i in range(3)]
    grid = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    inside = (np.abs(A(grid)) < band) & (np.abs(B(grid)) < band)
    seeds = grid[inside]
    if len(seeds) == 0:
        return np.zeros((0, 3)), dict(loops=0, rejected=0, seeds_used=0)
    Q = _project(A, B, seeds, 0.5 * h, iters=10)
    ok = (np.abs(A(Q)) < 0.05 * h) & (np.abs(B(Q)) < 0.05 * h)
    starts = Q[ok]
    if len(starts) == 0:
        return np.zeros((0, 3)), dict(loops=0, rejected=int(len(seeds)), seeds_used=0)
    nseed = len(starts)
    cur = np.vstack([starts, starts])
    home = np.vstack([starts, starts])
    tan = np.zeros_like(cur)
    count = np.zeros(len(cur), int)
    alive = np.ones(len(cur), bool)
    rec = [cur.copy()]
    loops = 0; rejected = int((~ok).sum())
    max_steps = int(np.ceil(4.0 * float((hi - lo).max()) / step)) + 10
    for _ in range(max_steps):
        idx = np.nonzero(alive)[0]
        if len(idx) == 0:
            break
        P = cur[idx]
        nA, nB = _grad(A, P, 0.5 * h), _grad(B, P, 0.5 * h)
        tng = np.cross(nA, nB); nt = np.linalg.norm(tng, axis=1)
        good = nt > 1e-9
        tng[good] /= nt[good, None]
        flip = good & (np.einsum('ij,ij->i', tng, tan[idx]) < 0.0)
        tng[flip] *= -1.0
        tan[idx] = tng
        moved = np.zeros(len(idx), bool)
        for s_ in (step, 0.5 * step, 0.25 * step):
            sel = (~moved) & good
            if not sel.any():
                break
            j = idx[sel]
            Q2 = _project(A, B, cur[j] + s_ * tng[sel], 0.5 * h, iters=6)
            goodstep = ((np.abs(A(Q2)) < 0.05 * h) & (np.abs(B(Q2)) < 0.05 * h)
                        & np.all(Q2 >= lo, axis=1) & np.all(Q2 <= hi, axis=1))
            jj = j[goodstep]
            if len(jj):
                cur[jj] = Q2[goodstep]; count[jj] += 1
                moved[np.searchsorted(idx, jj)] = True
        moved_full = np.zeros(len(cur), bool); moved_full[idx] = moved
        closed = alive & (np.linalg.norm(cur - home, axis=1) < step) & (count > 8)
        loops += int(closed.sum())
        alive &= ~(~moved_full | closed)
        rejected += int((~moved_full & alive).sum())
        rec.append(cur[alive | closed].copy())
    P = np.vstack(rec)
    from scipy.spatial import cKDTree
    keep = []; seen = np.zeros(len(P), bool); T = cKDTree(P)
    for i in range(len(P)):
        if seen[i]:
            continue
        keep.append(i)
        for j in T.query_ball_point(P[i], dedupe * h):
            seen[j] = True
    P = P[np.asarray(keep, int)]
    if len(P) > max_pts:
        P = P[np.random.RandomState(0).choice(len(P), max_pts, replace=False)]
    return P, dict(loops=int(loops), rejected=int(rejected), seeds_used=int(nseed))


def junction_select(A, B, h, band=None, max_pts=4000):
    """The one place the blend asks for junction points, so the selection step is named per call rather than implied."""
    if JUNCTION_SELECT == 'march':
        P, info = junction_march(A, B, h, band=band, max_pts=max_pts)
        LAST_SELECT.clear(); LAST_SELECT.update(dict(method='march', n=int(len(P)), **info))
        return P
    P = junction_points(A, B, h, band=band, max_pts=max_pts)
    LAST_SELECT.clear(); LAST_SELECT.update(dict(method='scan', n=int(len(P))))
    return P


LAST_SELECT = {}


def refine_curve(A, B, P, h, iters=14):
    """Newton-project junction points onto the intersection curve (A = B = 0) by the minimum-norm step."""
    P = P.copy(); e = 0.5 * h
    for _ in range(iters):
        a, b = A(P), B(P); nA, nB = _grad(A, P, e), _grad(B, P, e)
        G = np.stack([np.einsum('ij,ij->i', nA, nA), np.einsum('ij,ij->i', nA, nB), np.einsum('ij,ij->i', nB, nB)], 1)
        det = G[:, 0] * G[:, 2] - G[:, 1] ** 2
        ok = det > 1e-6
        l1 = np.where(ok, (G[:, 2] * a - G[:, 1] * b) / np.where(ok, det, 1), 0)
        l2 = np.where(ok, (G[:, 0] * b - G[:, 1] * a) / np.where(ok, det, 1), 0)
        P = P - l1[:, None] * nA - l2[:, None] * nB
    return P, (np.abs(A(P)) < 0.005 * h) & (np.abs(B(P)) < 0.005 * h)


def curve_radii(A, B, h, win=None, max_pts=6000):
    """Local radius of curvature along the intersection curve of A and B: the curve is sampled by refining junction
    points onto A = B = 0, and at each point a circle is fitted (PCA plane, algebraic circle) to the curve points within
    `win` (default 3h). Returns radii (m), np.inf where the neighbourhood is straight. Recovers only the part of the curve
    the junction search finds; a curve narrower than the 1.5h band is missed (n reported by the caller)."""
    from scipy.spatial import cKDTree
    A, B = _union(A), _union(B)
    P0 = junction_points(A, B, h, max_pts=max_pts)
    if len(P0) == 0:
        return np.zeros(0), np.zeros((0, 3))
    P, ok = refine_curve(A, B, P0, h)
    P = P[ok]
    if len(P) < 10:
        return np.zeros(0), P
    win = 3 * h if win is None else win
    T = cKDTree(P); R = np.full(len(P), np.inf)
    for i, nb in enumerate(T.query_ball_point(P, win)):
        if len(nb) < 6: continue
        Q = P[nb] - P[nb].mean(0)
        u, sv, vt = np.linalg.svd(Q, full_matrices=False)
        if sv[1] < 1e-3 * sv[0] or sv[0] < 0.5 * win: continue        # a straight run
        x, y = Q @ vt[0], Q @ vt[1]
        M = np.stack([x, y, np.ones_like(x)], 1)
        try:
            c = np.linalg.lstsq(M, -(x * x + y * y), rcond=None)[0]
        except np.linalg.LinAlgError:
            continue
        r2 = c[0] ** 2 / 4 + c[1] ** 2 / 4 - c[2]
        if r2 > 0: R[i] = np.sqrt(r2)
    return R, P


TIGHT_FRACTION = 0.5


def curve_check(A, B, r, h, raise_=True):
    """Curvature cap. Local radius of curvature along the intersection curve (window 1.5h); a point is tight when its radius is
    under 2r (the rolling ball of radius r cannot follow it). Refuses when more than TIGHT_FRACTION of the curve is tight, printing
    the minimum, the 10th percentile and the fraction. Short corners of a curve made of straight runs (a prism meeting a wall)
    are tight by nature and stay under the fraction; a curve that is tight everywhere (a thin child piercing a parent) does not."""
    R, P = curve_radii(A, B, h, win=1.5 * h)
    if len(R) == 0:
        return dict(n=0, rho_min=None, rho_p10=None, tight=None)
    f = R[np.isfinite(R)]
    tight = float((R < 2 * r).mean())
    out = dict(n=int(len(R)), rho_min=float(f.min()) if len(f) else None, rho_p10=float(np.percentile(f, 10)) if len(f) else None,
               tight=tight, r=float(r), cap_half_min=0.5 * float(np.percentile(f, 50)) if len(f) else None)
    if raise_ and tight > TIGHT_FRACTION:
        raise BlendRefused('radius %.4g mm: %.0f%% of the intersection curve has a local radius of curvature under 2r (min %.4g mm, '
                           'p10 %.4g mm, median %.4g mm); no legal blend radius at this size. Use a construction change (thicken the child).'
                           % (r, 100 * tight, out['rho_min'], out['rho_p10'], np.median(f)))
    return out


def feature_size(A, B, h, band=None):
    A, B = _union(A), _union(B)
    P = junction_points(A, B, h, band)
    if len(P) == 0:
        return dict(lfs_min=np.inf, lfs_p10=np.inf, n_pts=0, where=None)
    tA, tB = _thickness(A, P, h), _thickness(B, P, h)
    t = np.fmin(tA, tB)
    ok = np.isfinite(t)
    # thickness is measured at the projection of a junction point onto each surface; a point whose projection
    # misses (nan) is dropped and counted
    i = np.nanargmin(np.where(ok, t, np.nan))
    return dict(lfs_min=float(t[ok].min()), lfs_p10=float(np.percentile(t[ok], 10)), n_pts=int(len(P)),
                n_dropped=int((~ok).sum()), thick_A_min=float(np.nanmin(tA)), thick_B_min=float(np.nanmin(tB)),
                where=[float(x) for x in P[i]])


TANGENT_COS = 0.99
TANGENT_FRACTION = 0.2


def tangency(A, B, h):
    """Fraction of junction points where the two surface normals are parallel or antiparallel (|nA.nB| > cos 8 deg): coincident or tangent
    surfaces have an area of contact, not a curve, and no rolling-ball blend is defined there."""
    A, B = _union(A), _union(B)
    P = junction_points(A, B, h)
    if len(P) == 0:
        return 0.0, 0
    d = np.abs(np.einsum('ij,ij->i', _grad(A, P, 0.5 * h), _grad(B, P, 0.5 * h)))
    return float((d > TANGENT_COS).mean()), int(len(P))


def blend(A, B, r, h, policy='refuse', coarse=4, slabs=1):
    """Blend two solids at their junction, or refuse with the measurement that forbids it.

    PRECONDITION 1, the one that binds most often (main, p16/p17): a fillet radius r requires the THIN SOLID AT THE
    JUNCTION to be at least 2r thick. Every junction between a thin part and a thick one is limited by the thin part,
    so r <= 0.5 x measured lfs, and nothing about moving the parts relieves it. The horse ear is 9.9 mm, so the largest
    blend it can take is 4.9 mm; the capital leaf is 8-9 mm, so 4 mm. This sits above tangency because it is met far
    more often.
    PRECONDITION 2: the two surfaces must cross along a curve, not touch over an area (tangency gate below).
    PRECONDITION 3: r must be at least MIN_CELLS cells at this h, or the grid cannot carry the fillet.
    """
    if policy not in ('refuse', 'cap'):
        raise BlendRefused("policy must be 'refuse' or 'cap'")
    tf, npts = tangency(A, B, h)
    _rec('blend1/tangency (0.2-tf, past<0 = refused)', TANGENT_FRACTION, tf)
    if tf > TANGENT_FRACTION:
        raise BlendRefused('%.0f%% of %d junction points have parallel surface normals (|cos| > %.2f): the two surfaces are coincident or '
                           'tangent over an area, not crossing along a curve; no blend is defined. Separate or overlap them first.' % (100 * tf, npts, TANGENT_COS))
    fs = feature_size(A, B, h)
    if fs['n_pts'] == 0:
        raise BlendRefused('no junction: A and B are not within %.4g mm of each other' % (1.5 * h))
    cap = CAP_FRACTION * fs['lfs_min']
    info = dict(r_requested=float(r), cap=cap, lfs=fs, capped=False, h=h)
    _rec('blend1/cap (cap-r, past<0 = refused)', cap, r)
    _rec('blend1/floor (r/h-3.5, past<0 = refused)', r / h, MIN_CELLS)
    if r > cap * (1 + 1e-3):
        if policy == 'refuse':
            # THE NUMBERS WERE ALWAYS MILLIMETRES; THE LABEL SAID METRES (main, 05:58). The fields are in mm, r and h are passed
            # in mm, and only this sentence called them metres - so a 3 mm radius was refused as "radius 3 m" against a 1.5 mm cap
            # also printed as "1.5 m". No value changes here, only the unit it is reported in.
            raise BlendRefused('radius %.4g mm exceeds the cap %.4g mm = %.2f x measured local feature size %.4g mm (thinnest '
                               'solid at the junction, at %s)' % (r, cap, CAP_FRACTION, fs['lfs_min'], np.round(fs['where'], 4).tolist()))
        r, info['capped'] = cap, True
    if r < MIN_CELLS * h:
        raise BlendRefused('radius %.4g mm is %.2f cells at h=%.4g: the grid cannot carry a fillet under %.1f cells' % (r, r / h, h, MIN_CELLS))
    info['curve'] = curve_check(A, B, r, h)
    info['r'] = float(r)
    a, b = _union(A), _union(B)
    def d(Q):
        return C._runion(a(Q), b(Q), r)
    # THE EXTRACTION IS THE ONLY PART OF blend() THAT IS NOT ALREADY SCALE-SEPARATED. Everything above this line - the
    # tangency gate, the radius cap, the local feature size, the curvature cap - runs on the junction, at O(junction) cost,
    # on a body of any size. This call runs over the UNION of both boxes at one h, so it is the whole cost. slabs>1 hands it
    # to slab1, whose peak memory is divided by the slab count and whose mesh is now exact (closed, chi 2, seam cell sets
    # identical - core/test_slab1_seam.py). It does NOT make a global-h blend affordable: see the cap/floor note in the
    # module docstring, which is arithmetic and not memory.
    from slab1 import mesh_extract_slabs
    bmin = np.minimum(a.bmin, b.bmin) - r; bmax = np.maximum(a.bmax, b.bmax) + r
    V, F = mesh_extract_slabs(d, bmin, bmax, h=h, coarse=coarse, slabs=slabs)
    V, F = np.asarray(V, float), np.asarray(F, int)
    V, F, _ = C.fix_pinch(V, F, field=d)
    V, F = BOOL.weld((V, F), 0.15 * h)
    info['mesh'] = mesh_report(V, F)
    return V, F, info


def plain_union(A, B, h, coarse=4, slabs=1):
    a, b = _union(A), _union(B)
    from core12 import mesh_extract
    d = lambda Q: np.minimum(a(Q), b(Q))
    from slab1 import mesh_extract_slabs
    V, F = mesh_extract_slabs(d, np.minimum(a.bmin, b.bmin) - h, np.maximum(a.bmax, b.bmax) + h, h=h, coarse=coarse, slabs=slabs)
    V, F = np.asarray(V, float), np.asarray(F, int)
    V, F, _ = C.fix_pinch(V, F, field=d)
    return BOOL.weld((V, F), 0.15 * h)


def _rec(name, value, threshold):
    """Record a threshold comparison with engine/thresholds.py, so the limit that is in charge is found by measurement."""
    try:
        from engine.thresholds import REC
    except Exception:
        return None
    return REC.check(name, value, threshold)


def mesh_report(V, F):
    # int64 edge keys: the key is a*len(V)+b, which overflows int32 once len(V) > 46340. mesh_extract and bool1.weld return int32
    # faces, so with int32 the keys collided and the report invented non-manifold edges that moved with the lattice phase.
    F = np.asarray(F, np.int64)
    E = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
    _, cnt = np.unique(E[:, 0] * len(V) + E[:, 1], return_counts=True)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    used = np.unique(F)
    g = coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(len(V), len(V)))
    nc, lab = connected_components(g, directed=False)
    ncomp = len(np.unique(lab[used]))
    vol = float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6)
    return dict(components=int(ncomp), nonmanifold_edges=int((cnt > 2).sum()), boundary_edges=int((cnt == 1).sum()), volume=vol)


def edge_dihedrals(V, F):
    """Per interior edge: (signed angle deg, midpoint). Negative = concave on an outward-wound mesh (join1.signed_dihedral_min)."""
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    E = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key = np.minimum(E[:, 0], E[:, 1]) * len(V) + np.maximum(E[:, 0], E[:, 1])
    order = np.argsort(key, kind='stable'); ks = key[order]
    first = np.nonzero((ks[1:] == ks[:-1]))[0]
    r1, r2 = order[first], order[first + 1]
    f1, f2 = r1 // 3, r2 // 3
    ed = V[E[r1, 1]] - V[E[r1, 0]]
    ed /= np.maximum(np.linalg.norm(ed, axis=1, keepdims=True), 1e-30)
    ang = np.degrees(np.arctan2(np.einsum('ij,ij->i', np.cross(n[f1], n[f2]), ed), np.einsum('ij,ij->i', n[f1], n[f2])))
    mid = 0.5 * (V[E[r1, 0]] + V[E[r1, 1]])
    return ang, mid


def crease_pop(V, F, thr=25.0, mask=None, kind='any'):
    """Edges over thr degrees: kind 'any' (|angle|), 'concave' (angle < -thr) or 'convex' (angle > thr)."""
    ang, mid = edge_dihedrals(V, F)
    if mask is not None:
        ang = ang[mask(mid)]
    hit = {'any': np.abs(ang) > thr, 'concave': ang < -thr, 'convex': ang > thr}[kind]
    return int(hit.sum()), int(len(ang))


def pappus_arc_volume(r, R, theta):
    """Added volume of a 90 deg concave fillet radius r along a circular arc: the corner area (1-pi/4) r^2 swept by
    Pappus about the axis. R = radius of the wall the fillet leans on; its centroid is 0.2234 r outside that wall."""
    return (1 - np.pi / 4) * r * r * (R + (10 - 3 * np.pi) / (3 * (4 - np.pi)) * r) * theta


def masked_pop(V, F, curve_pts, h, thr=25.0, bands_cells=(0, 1, 2, 3, 5, 8, 12), kind='any', window=None):
    """Crease population by distance from the intersection curve (curve_pts, e.g. from curve_radii). Reports, per band in cells and
    millimetres: creases over thr, edges, and the fraction of ALL window edges that fall in the band, so a metric over a window states
    how much of its population belongs to the feature under test. window = optional mask(mid) to restrict the population."""
    from scipy.spatial import cKDTree
    ang, mid = edge_dihedrals(V, F)
    if window is not None:
        m = window(mid); ang, mid = ang[m], mid[m]
    d = cKDTree(curve_pts).query(mid)[0] / h
    hit = {'any': np.abs(ang) > thr, 'concave': ang < -thr, 'convex': ang > thr}[kind]
    rows = []
    for lo, hi in zip(bands_cells[:-1], bands_cells[1:]):
        b = (d >= lo) & (d < hi)
        rows.append(dict(cells=(lo, hi), millimetres=(lo * h, hi * h), creases=int((hit & b).sum()), edges=int(b.sum()), frac_of_population=float(b.mean())))
    out = dict(bands=rows, beyond_creases=int((hit & (d >= bands_cells[-1])).sum()), beyond_edges=int((d >= bands_cells[-1]).sum()), total_creases=int(hit.sum()), total_edges=int(len(ang)))
    near = d < 3
    out['creases_within_3_cells'] = int((hit & near).sum()); out['edges_within_3_cells'] = int(near.sum())
    out['share_of_creases_within_3_cells'] = float((hit & near).sum() / max(hit.sum(), 1))
    return out


def ray_parity(V, F, P, dirs=3, seed=7, cell_budget=4000000):
    """Independent closure measure that uses no edge keys: for each point, count crossings along `dirs` fixed
    pseudo-random directions. On a closed surface every direction gives the same answer (inside or outside), so a
    disagreement between directions at a point is a hole or a boundary. A closure claim needs this beside the edge
    count, because a collided edge key invents a second face and reads closed."""
    V = np.asarray(V, float); F = np.asarray(F, np.int64); P = np.asarray(P, float)
    rng = np.random.default_rng(seed)
    D = rng.normal(size=(dirs, 3)); D /= np.linalg.norm(D, axis=1, keepdims=True)
    tri = V[F]
    e1 = tri[:, 1] - tri[:, 0]; e2 = tri[:, 2] - tri[:, 0]
    o = tri[:, 0].copy()
    nf = len(F); chunk = max(1, int(cell_budget // max(nf, 1)))
    par = np.zeros((len(P), dirs), bool)
    for k in range(dirs):
        d = D[k]
        hh = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, hh)
        ok = np.abs(a) > 1e-18
        f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
        for s in range(0, len(P), chunk):
            sv = P[s:s + chunk, None, :] - o[None, :, :]
            u = np.einsum('pjf,jf->pj', sv, hh) * f
            q = np.cross(sv, e1[None, :, :])
            v = np.einsum('pjf,f->pj', q, d) * f
            t = np.einsum('pjf,jf->pj', q, e2) * f
            hit = ok[None, :] & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-12)
            par[s:s + chunk, k] = (hit.sum(1) % 2).astype(bool)
    tot = par.sum(1)
    agree = (tot == 0) | (tot == dirs)
    return dict(n=int(len(P)), dirs=int(dirs), agree=float(agree.mean()),
                n_disagree=int((~agree).sum()), inside_frac=float(par.mean()))


def phase_bias(field, h, bmin=None, bmax=None, coarse=4):
    """THE FLOOR UNDER EVERY VOLUME MEASURE ON THIS OBJECT: mesh the same field twice, one grid phase apart, and report
    the volume difference. It costs two meshes and it needs no second operator, because the field does not change - only
    the lattice does. Measured on an isolated 90 deg box pair at h 0.0047: 1.616e-5 m3, which was 3.1x the entire fillet
    being measured there. Any volume line smaller than this is noise, so print it beside the cell size."""
    from core12 import mesh_extract
    lo = (np.asarray(field.bmin, float) - h) if bmin is None else np.asarray(bmin, float)
    hi = (np.asarray(field.bmax, float) + h) if bmax is None else np.asarray(bmax, float)
    vol = []
    for ph in (0.0, 0.5):
        V, F = mesh_extract(field, lo + ph * h, hi, h=h, coarse=coarse)[:2]
        V, F = np.asarray(V, float), np.asarray(F, int)
        vol.append(mesh_report(V, F)['volume'])
    return dict(h=h, phase0=vol[0], phase5=vol[1], bias=abs(vol[0] - vol[1]),
                bias_rel=abs(vol[0] - vol[1]) / max(abs(vol[0]), 1e-30))
