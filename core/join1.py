"""join1: the connection engine, one entry point.

Consolidates the fuse/fillet work measured in test_fuse_join.py (parts A to E) and the join policy in
docs/AUTHORING.md section 2. No new operators: it wraps core41.fuse (smooth min or rounded union), welds the
result, validates it and reports the two numbers a junction is judged by.

  join(fields, k, op='round', h=0.002, ...)  -> V, F, info
      fields: solids as f(P) (signed distance or sweep_field) with .bmin/.bmax. k: one radius or one per field.
      op: 'round' (rounded-union fillet, the policy choice for a blend with no mass over the join) or 'smin'
      (polynomial smooth min; what scenes built before this module use). There is no silent default for op:
      you must pass it, because the two give different surfaces (see AUTHORING.md join policy).
      Raises JoinError naming the fault for bad input; never repairs input silently. A mesh that fails
      validation after the weld is returned with info['valid']=False and the counts, not repaired.
  junction_report(V, F, fields, k, ...)       -> dict: crease_deg, dvol_pct, maxout, lift_area, worst_aspect, n_aspect_over
      crease_deg: sharpest concave signed dihedral at the junction (edges whose midpoint is within `band` of BOTH
      fields' surfaces); dvol_pct: enclosed volume against the plain union of the same fields (k=0), i.e. the
      material the blend adds; maxout: max distance of a vertex outside the plain union; lift_area: fraction of
      surface more than 0.2*maxout outside it.
  FIXED_JUNCTIONS, run_fixed(op)              the fixed set of junctions whose numbers are comparable across runs.

Known holes (read before you hit them):
  - join() does not wrap fuse's return_owner. For owner channels (own1) call core41.fuse(..., return_owner=True) directly
    and run bool1.weld / junction_report yourself; join1 is not the only entry point for that case.
  - Triangle aspect outliers are NOT junction faults: they come from the surface-nets extractor at grid coincidences
    (a surface tangent to a grid plane at a grid node, e.g. a radius that is an exact multiple of h). They appear in the
    plain union too, move with h (none over 10 at h=0.003 on the sphere/child plain union, 150 with aspect up to 1358 at
    h=0.0025 on a child wall at y=0.1), and the 0.15 cell weld does not remove them. Pick h so no radius or plane is a
    multiple of it, and read junction_worst_aspect (triangles at the junction) separately from worst_aspect (whole mesh).

Honest limits: the fields must be (close to) signed distances near the junction for `band` and maxout to be
in metres; crease_deg is a mesh-scale measurement (noisy by about 1.5 deg, see LOG_bool1.md); junction_worst_aspect
uses a generous band (2k default), so it is NOT crease-tight: do not quote it as a crease-local number; the metric is
masked to the junction because surface nets dimples rounded convex rims (about 33 deg on a lone cylinder).
"""
import warnings
import numpy as np
import core41 as C
import bool1 as B

WELD = 0.15           # of a cell, the standard post-extraction weld (1e-7 finds nothing)
ASPECT_LIMIT = 10.0   # triangles over this aspect are counted in every report


class JoinError(ValueError):
    """Bad input to join(); the message names the fault."""


def _check_inputs(fields, k, op, h):
    if op not in ('round', 'smin'):
        raise JoinError("op must be 'round' or 'smin', got %r" % (op,))
    if len(fields) < 2:
        raise JoinError('need at least two fields to join, got %d' % len(fields))
    for i, f in enumerate(fields):
        if not callable(f) or not hasattr(f, 'bmin') or not hasattr(f, 'bmax'):
            raise JoinError('field %d needs to be callable with .bmin and .bmax' % i)
        if not (np.all(np.isfinite(f.bmin)) and np.all(np.isfinite(f.bmax)) and np.all(np.asarray(f.bmax) > np.asarray(f.bmin))):
            raise JoinError('field %d has an empty or non-finite bounding box' % i)
    ks = list(k) if isinstance(k, (list, tuple, np.ndarray)) else [k] * len(fields)
    if len(ks) != len(fields):
        raise JoinError('k has %d entries for %d fields' % (len(ks), len(fields)))
    if not all(np.isfinite(x) and x > 0 for x in ks):
        raise JoinError('every k must be finite and > 0 (k=0 is a plain union; pass op and a real radius), got %r' % (ks,))
    if not (np.isfinite(h) and h > 0):
        raise JoinError('h must be finite and > 0, got %r' % (h,))
    return ks


def tangent_planes(center, radius):
    """The six (axis, coordinate) planes a sphere or cylinder of this radius touches: declare them to join()."""
    c = np.asarray(center, float)
    return [(a, float(c[a] + s * radius)) for a in range(3) for s in (-1, 1)]


def grid_coincidences(declared, fields, k, h, tol=0.02):
    """Declared (axis, coordinate) surface planes, symmetry planes or radii-as-planes that land within tol*h of a node of the
    mesher's grid (origin = min of the field boxes minus max k, spacing h). A surface exactly on a node makes sign-tie
    slivers (aspect in the 1000s) that the weld does not remove. Returns [(axis, coord, offset_in_cells)]."""
    ks = list(k) if isinstance(k, (list, tuple, np.ndarray)) else [k] * len(fields)
    origin = np.min([f.bmin for f in fields], 0) - max(ks)
    bad = []
    for a, c in declared:
        cells = (c - origin[a]) / h
        off = cells - np.round(cells)
        if abs(off) < tol:
            bad.append((int(a), float(c), float(off)))
    return bad


def join(fields, k, op, h=0.002, weld=True, declared=(), **fuse_kw):
    """Blend solids into one welded, validated mesh. Returns V, F, info (info = bool1.check counts + valid + op + k +
    grid_coincidences). declared: [(axis, coordinate)] planes the surface touches (see tangent_planes); any on a grid node
    triggers a warning and is listed in info, because that is how the sign-tie slivers are made."""
    ks = _check_inputs(fields, k, op, h)
    gc = grid_coincidences(declared, fields, ks, h)
    if gc:
        warnings.warn("join1: %d declared plane(s) sit on a grid node at h=%g (axis, coord, offset in cells): %s. Expect "
                      "sliver triangles; change h so no radius or plane is a multiple of it." % (len(gc), h, gc), stacklevel=2)
    V, F = C.fuse(list(fields), k=ks, h=h, op=op, **fuse_kw)
    if weld:
        V, F = B.weld((V, F), WELD * h)
    info = B.check((V, F))
    info.update(valid=bool(info['closed'] and info['manifold']), op=op, k=ks, h=h, grid_coincidences=gc)
    return V, F, info


def volume(V, F):
    return float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)


def signed_dihedral_min(V, F, em_mask=None):
    """Sharpest concave edge in degrees from flat (0 if none). Signed dihedral atan2(e.(n1 x n2), n1.n2), e the shared
    edge as wound in face 1; negative = concave on an outward-oriented mesh (calibrated on a box and an L union)."""
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    nn = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    E = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key = np.minimum(E[:, 0], E[:, 1]) * len(V) + np.maximum(E[:, 0], E[:, 1])
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    face_of = np.arange(len(E)) // 3
    order = np.argsort(inv, kind='stable'); inv_s = inv[order]
    slots2 = np.nonzero(cnt == 2)[0]
    start = np.searchsorted(inv_s, slots2)
    r1, r2 = order[start], order[start + 1]
    f1, f2 = face_of[r1], face_of[r2]
    edir = V[E[r1, 1]] - V[E[r1, 0]]
    edir /= np.maximum(np.linalg.norm(edir, axis=1, keepdims=True), 1e-30)
    cn = np.cross(nn[f1], nn[f2])
    ang = np.degrees(np.arctan2(np.einsum('ij,ij->i', cn, edir), np.einsum('ij,ij->i', nn[f1], nn[f2])))
    if em_mask is not None:
        ang = ang[em_mask(0.5 * (V[F[f1]].mean(1) + V[F[f2]].mean(1)))]
    return float(max(0.0, -ang.min())) if len(ang) else 0.0


def aspect_stats(V, F, limit=ASPECT_LIMIT):
    """Worst triangle aspect (longest edge squared over twice the area; equilateral = 1.155) and the count over `limit`."""
    p = V[F]
    e = np.stack([np.linalg.norm(p[:, 1] - p[:, 0], axis=1), np.linalg.norm(p[:, 2] - p[:, 1], axis=1),
                  np.linalg.norm(p[:, 0] - p[:, 2], axis=1)], 1)
    a2 = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    asp = e.max(1) ** 2 / np.maximum(a2, 1e-30)
    return float(asp.max()), int((asp > limit).sum())


def junction_report(V, F, fields, k, h=0.002, band=None, plain=None):
    """The numbers one junction is judged by. `plain` = (V0, F0) of the k=0 union, built here when not given."""
    ks = k if isinstance(k, (list, tuple, np.ndarray)) else [k]
    band = max(2 * max(ks), 0.03) if band is None else band
    if plain is None:
        plain = join(fields, 1e-9, 'smin', h=h)[:2]
    v_plain = volume(*plain)
    out = np.min([f(V) for f in fields], axis=0)
    maxout = float(out.max())

    def mask(em):
        return np.all([np.abs(f(em)) < band for f in fields], axis=0)
    p = V[F]
    area = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    lift = float(area[out[F].mean(1) > 0.2 * maxout].sum() / area.sum()) if maxout > 0 else 0.0
    wa, na = aspect_stats(V, F)
    jm = mask(V[F].mean(1))
    jwa, jna = aspect_stats(V, F[jm]) if jm.any() else (0.0, 0)
    return dict(crease_deg=signed_dihedral_min(V, F, em_mask=mask),
                dvol_pct=(volume(V, F) - v_plain) / v_plain * 100.0, maxout=maxout, lift_area=lift,
                worst_aspect=wa, n_aspect_over=na,
                junction_worst_aspect=jwa, junction_n_aspect_over=jna)


# ------------------------------------------------------------------ the fixed junction set
def _capsule(axis, length, rad, start=(0, 0, 0)):
    ax = np.asarray(axis, float); st = np.asarray(start, float)

    def f(P):
        Q = np.asarray(P, float) - st
        u = Q @ ax - length / 2
        w = Q - np.outer(Q @ ax, ax)
        dr = np.linalg.norm(w, axis=1) - rad
        dz = np.abs(u) - length / 2
        return np.minimum(np.maximum(dr, dz), 0.0) + np.hypot(np.maximum(dr, 0), np.maximum(dz, 0))
    ext = np.abs(ax) * length / 2 + rad * np.sqrt(1.0 - np.minimum(ax * ax, 1.0))
    c = st + ax * length / 2
    f.bmin = c - ext; f.bmax = c + ext
    return f


def _sphere(R):
    def f(P):
        return np.linalg.norm(np.asarray(P, float), axis=1) - R
    f.bmin = np.full(3, -R); f.bmax = np.full(3, R)
    return f


def _dir(deg):
    a = np.radians(deg)
    return np.array([np.cos(a), 0.0, np.sin(a)])


def _two_cyl(deg):   # equal radius 0.05, centred at the crossing
    return [_capsule((1, 0, 0), 0.4, 0.05, (-0.2, 0, 0)),
            _capsule(_dir(deg), 0.4, 0.05, -0.2 * _dir(deg))]


def _child_in(parent, deg):   # child radius 0.1 from the parent's axis outward
    return [parent, _capsule(_dir(deg), 0.5, 0.1)]


# name: (builder, k). k is fixed per junction so numbers compare across runs.
FIXED_JUNCTIONS = {
    'cyl-cyl 90':           (lambda: _two_cyl(90.0), 0.02),
    'cyl-cyl 45':           (lambda: _two_cyl(45.0), 0.02),
    'cyl-cyl 20':           (lambda: _two_cyl(20.0), 0.02),
    'child in cyl 90':      (lambda: _child_in(_capsule((1, 0, 0), 0.9, 0.25, (-0.45, 0, 0)), 90.0), 0.05),
    'child in cyl 45':      (lambda: _child_in(_capsule((1, 0, 0), 0.9, 0.25, (-0.45, 0, 0)), 45.0), 0.05),
    'child in sphere 45':   (lambda: _child_in(_sphere(0.25), 45.0), 0.05),
}


def run_fixed(op, h=0.003):
    """Report for every fixed junction at its fixed k with operator `op`. Returns {name: report + valid}."""
    res = {}
    for name, (build, kk) in FIXED_JUNCTIONS.items():
        fields = build()
        V0, F0, i0 = join(fields, 1e-9, 'smin', h=h)
        V, F, info = join(fields, kk, op, h=h)
        rep = junction_report(V, F, fields, kk, h=h, plain=(V0, F0))
        rep.update(valid=info['valid'], plain_valid=i0['valid'], k=kk, plain_crease_deg=junction_report(
            V0, F0, fields, kk, h=h, plain=(V0, F0))['crease_deg'])
        res[name] = rep
    return res
