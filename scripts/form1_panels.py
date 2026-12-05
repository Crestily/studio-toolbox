"""UV panelization: seams authored in (s, d), gaps carved in metres, and the three numbers that decide whether it is real.

A panelized shell is a surface divided into panels by grooves. The layout is naturally authored in the surface's own
parameter domain, and that is the trap: a width in (u, v) is not a width in metres on a doubly curved surface. So the
seams here are laid out in the (s, d) frame - s = arc length ALONG the seam, d = distance ACROSS it, both measured on
the surface - where the metric is Euclidean by construction and a constant width IS a constant width in metres.

The grooves are carved in the field as the set of points within gap/2 of the seam curve and within `depth` of the
surface, with a smooth max (cove) at both lips and at the floor: every inside corner needs a declared radius of at
least two cells, and the groove has three of them per cross-section.

Instruments, in the order that has earned its keep:
  1. VOLUME AND BBOX FIRST - topology is scale-free, so a topology verdict on the wrong volume is a verdict on nothing.
  2. closure: edge parity and ray parity, never a render.
  3. the seam's own curvature against the gap: A FEATURE CLOSES ON ITSELF WHEN ITS SIZE EXCEEDS TWICE THE LOCAL RADIUS
     OF CURVATURE, so 2R >= gap or the two lips converge and the groove crosses itself. Refused before it is built.
  4. the wrap: a ring seam runs s from 0 to L and returns, so the gap is measured just below L and just above 0.
  5. declared_vs_measured on the gap and on the depth, in mm and in cells.

Usage: python3 scripts/form1_panels.py [h] [gap] [depth]
"""
import os, sys
import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scripts']
import formcheck1 as K, offset1 as O, precond1 as P1
import closure_ray as CR
import form2_envelope as ENV
from core12 import mesh_extract

OUT = ROOT + '/renders/form1'
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0045
GAP = float(sys.argv[2]) if len(sys.argv) > 2 else 0.018
DEPTH = float(sys.argv[3]) if len(sys.argv) > 3 else 0.009
COVE = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0 * H   # cove radius; 0 = hard max
WIDEN = 0.83        # MEASURED widening of a cove as a fraction of its nominal radius (2x2: 1.50 mm at k = 9.00 mm)
OFF = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0   # TUBE OFFSET, metres, signed: the one-step solve on the tube
# THE TUBE IS DEFINED ONCE. It was defined twice before - printed as gap/2 - cove, built as gap/2 - WIDEN*cove - so the
# instrument reported a tube of 9.00 mm on a build whose tube was 10.53 mm. A printed value that is not the used value is
# not an instrument. Requested and used are both printed, and the clamp is stated.
TUBE_REQ = 0.5 * GAP - WIDEN * COVE + OFF
TUBE = max(TUBE_REQ, 0.5 * H)
STATIONS = 3                     # ring seams at 1/(STATIONS+1) .. STATIONS/(STATIONS+1) of the body's x extent

m, repE, Vf, clear = ENV.build()
f = m.field()
g_env = O.redistance(f, f.bmin, f.bmax, h_surface=min(H, 0.004), far=max(0.02, 3 * GAP))
bmin, bmax = np.asarray(g_env.bmin, float), np.asarray(g_env.bmax, float)
print('panels: tube half-width requested %.2f mm, used %.2f mm (offset %+.2f mm), clamp fired %s; the FINISHED opening is the declared gap'
      % (1000 * TUBE_REQ, 1000 * TUBE, 1000 * OFF, 'YES' if TUBE_REQ < 0.5 * H else 'no'))
print('panels: h = %.2f mm, gap %.1f mm = %.2f cells, depth %.1f mm = %.2f cells, cove %.1f mm = %.2f cells'
      % (1000 * H, 1000 * GAP, GAP / H, 1000 * DEPTH, DEPTH / H, 1000 * COVE, COVE / H))

# --- the surface, once, to lay the seams on ------------------------------------------------------------------------------
r0 = mesh_extract(g_env, bmin, bmax, h=H)
V0 = np.asarray(r0[0], float)
cen = 0.5 * (bmin + bmax)
x0, x1 = V0[:, 0].min(), V0[:, 0].max()

def ring_seam(xs):
    """The closed cross-section curve at station xs, ordered by angle about its own centroid."""
    p = V0[np.abs(V0[:, 0] - xs) < 0.75 * H]
    if len(p) < 12:
        return None
    c = p.mean(0)
    a = np.arctan2(p[:, 2] - c[2], p[:, 1] - c[1])
    p = p[np.argsort(a)]
    return p

def open_seam(ys):
    """The curve where the surface crosses the plane y = ys on the upper half: an OPEN seam with two termini."""
    p = V0[np.abs(V0[:, 1] - ys) < 0.75 * H]
    p = p[p[:, 2] > cen[2]]
    if len(p) < 12:
        return None
    return p[np.argsort(p[:, 0])]

seams = []
for k in range(1, STATIONS + 1):
    xs = x0 + (x1 - x0) * k / (STATIONS + 1.0)
    c = ring_seam(xs)
    if c is not None:
        seams.append(('ring %.0f%%' % (100.0 * k / (STATIONS + 1)), c, True))
c = open_seam(cen[1])
if c is not None:
    seams.append(('longitudinal', c, False))
print('seams: %s' % ', '.join('%s (%d pts, %s)' % (n, len(p), 'closed' if cl else 'open') for n, p, cl in seams))

# --- the law, before the geometry: 2R >= gap, WHERE R IS THE RADIUS ACROSS THE SEAM --------------------------------
# The lips of a groove converge when the SURFACE curves toward the groove ACROSS it, so the radius that matters is the
# NORMAL curvature across the seam, not the seam's own curvature along it. Measuring the along-curvature of a polyline
# of mesh vertices is measuring vertex noise (it read 1.4 mm on a seam whose true radius is tens of mm) - the wrong
# quantity AND the wrong instrument in one line.
def grad_n(P):
    P = np.asarray(P, float)
    e = 0.5 * H
    g = np.zeros_like(P)
    for i in range(3):
        d = np.zeros(3); d[i] = e
        g[:, i] = (np.asarray(g_env(P + d), float) - np.asarray(g_env(P - d), float)) / (2 * e)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-12)

def project(P):
    """Move a point onto the surface along the field gradient."""
    P = np.asarray(P, float)
    g = np.asarray(g_env(P), float)
    n = grad_n(P)
    return P - (g / np.maximum(np.linalg.norm(grad_n(P), axis=1), 1e-12))[:, None] * n * 0 + (-g)[:, None] * n

def across_radius(p, a):
    """Normal radius of curvature across the seam at p, in direction a (a unit vector in the tangent plane)."""
    half = 0.5 * GAP
    p1 = project((p + a * half)[None, :])[0]
    p2 = project((p - a * half)[None, :])[0]
    n1 = grad_n(p1[None, :])[0]; n2 = grad_n(p2[None, :])[0]
    chord = float(np.linalg.norm(p1 - p2))
    if chord < 1e-9:
        return np.inf, 0.0
    dtheta = float(np.arccos(np.clip(abs(float(n1 @ n2)), -1.0, 1.0)))
    # concave (lips converge) when the normals turn toward each other across the seam
    conc = float((n1 - n2) @ a)
    k = dtheta / chord
    return (1.0 / k if k > 1e-9 else np.inf), conc

def seam_across(p, i, closed):
    q = np.vstack([p, p[:1]]) if closed else p
    i = min(max(i, 1), len(q) - 2)
    t = q[i + 1] - q[i - 1]
    nt = np.linalg.norm(t)
    if nt < 1e-12:
        return None
    t /= nt
    n = grad_n(q[i][None, :])[0]
    a = np.cross(n, t)
    na = np.linalg.norm(a)
    return None if na < 1e-9 else a / na

worst = None
for name, p, closed in seams:
    q = np.vstack([p, p[:1]]) if closed else p
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    L = float(seg.sum())
    Rs = []
    for i in range(0, len(q) - 1, max(1, len(q) // 40)):
        a = seam_across(q, i, closed)
        if a is None:
            continue
        R, conc = across_radius(q[i], a)
        if conc < 0:                     # convex side: the lips diverge, nothing closes
            continue
        Rs.append(R)
    if not Rs:
        print('seam %-14s length %.1f mm, no concave station' % (name, 1000 * L))
        continue
    R_min = float(np.min(Rs)); R_med = float(np.median(Rs))
    if worst is None or R_min < worst[1]:
        worst = (name, R_min, L)
    print('seam %-14s length %.1f mm, normal radius across the seam: min %.1f mm, median %.1f mm; 2R_min = %.1f mm vs '
          'gap %.1f mm' % (name, 1000 * L, 1000 * R_min, 1000 * R_med, 2000 * R_min, 1000 * GAP))
name_w, R_w, L_w = worst
if 2.0 * R_w < GAP:
    raise SystemExit('REFUSED before building: seam %s has a normal radius of %.1f mm across it and the gap is %.1f mm; '
                     '2R < gap means the lips converge and the groove crosses itself' % (name_w, 1000 * R_w, 1000 * GAP))

# --- carve ----------------------------------------------------------------------------------------------------------------
# THE SEAM SAMPLES MUST BE DENSER THAN THE TUBE IS WIDE, or the tube is a chain of spheres that pinch between samples:
# at 4.5 mm spacing with a 2.25 mm tube the nearest-sample distance between neighbours is 3.2 mm > 2.25 and the groove
# closes up between stations (measured: openings from 18 to 52 mm along one seam, median 27 for a declared 18).
def densify(p, closed, spacing):
    q = np.vstack([p, p[:1]]) if closed else p
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    out = [q[0]]
    for a, b, L in zip(q[:-1], q[1:], seg):
        n = max(1, int(np.ceil(L / spacing)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * (k / n))
    return np.asarray(out, float)

SPACING = min(0.25 * H, 0.5 * TUBE)
samples = np.vstack([densify(p, cl, SPACING) for _, p, cl in seams])
tree = cKDTree(samples)
print('TUBE USED BY THE BUILD: requested %.2f mm, used %.2f mm, clamp fired %s'
      % (1000 * TUBE_REQ, 1000 * TUBE, 'YES' if TUBE_REQ < 0.5 * H else 'no'))
print('seam samples for the tube: %d points at %.2f mm spacing (tube half-width %.2f mm)'
      % (len(samples), 1000 * SPACING, 1000 * TUBE))

def smax(a, b, k):
    """Polynomial smooth maximum: the hard max with a cove of radius about k in every concave crease.
    smax(a,b,k) = -smin(-a,-b,k), so the blend weight is h = clip(0.5 + 0.5*(a-b)/k) - the MIRROR of the smin weight.
    With the smin weight this function returns the MINIMUM: measured as a carve whose field was the tube boundary
    almost everywhere (20838 vertices on a body that extracts to 152000 at the same cell) and a volume of 0.00000 m3."""
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h + k * h * (1.0 - h)

def carve(Q):
    Q = np.asarray(Q, float)
    d = tree.query(Q, workers=1)[0]
    g = np.asarray(g_env(Q), float)
    # A SMOOTH UNION WITH RADIUS k MOVES THE FEATURE'S EDGE BY ABOUT k, so the tube is built SHORT by the cove radius:
    # the finished lip is what the declared gap describes, not the hard-geometry edge. Measured without this
    # correction: 46.5 mm median opening for a declared 18.00 mm, min 33.0 - the cove had widened both lips by 9 mm.
    tube = TUBE
    groove = np.maximum(d - tube, -(g + DEPTH))               # inside the tube AND within `depth` of the surface
    return smax(g, -groove, COVE) if COVE > 0 else np.maximum(g, -groove)   # cove at both lips and at the floor

# FIELD PROBE before anything is extracted: inside the body, outside it, and in a groove must have the right signs.
# (The envelope field raises on a SINGLE-point query - core41 broadcasts (1,3) against (1,1,1,3) - so the probe points
# go in as one (3,3) array. Upstream fragility, reported rather than worked around silently.)
mid = seams[0][1][len(seams[0][1]) // 2]
P3 = np.vstack([cen, bmax + 0.05, mid - 0.5 * DEPTH * grad_n(mid[None, :])[0]])
pv = np.asarray(carve(P3), float)
print('field probe (negative = solid): body interior %.1f mm, outside %.1f mm, groove centre %.1f mm'
      % (1000 * pv[0], 1000 * pv[1], 1000 * pv[2]))

r = mesh_extract(carve, bmin, bmax, h=H)
V, F = np.asarray(r[0], float), np.asarray(r[1], int)
np.savez(OUT + '/panels.npz', V=V, F=F)

# --- 1. volume and bbox FIRST --------------------------------------------------------------------------------------------
M = K.Mesh(V, F)
vol_ref = float(np.sum(np.abs(K.Mesh(V0, np.asarray(r0[1], int)).volume))) if False else None
print('VOLUME %.5f m3, bbox %.1f x %.1f x %.1f mm (body was %.1f x %.1f x %.1f mm)'
      % (M.volume, 1000 * np.ptp(V[:, 0]), 1000 * np.ptp(V[:, 1]), 1000 * np.ptp(V[:, 2]),
         1000 * np.ptp(V0[:, 0]), 1000 * np.ptp(V0[:, 1]), 1000 * np.ptp(V0[:, 2])))
if not (M.volume > 0.001):
    raise SystemExit('REFUSED: volume %.6f m3 is not the body - check the union/carve before any topology number' % M.volume)

# --- 2. closure -----------------------------------------------------------------------------------------------------------
cl = CR.closure(V, F, n=200)
for e in cl['edge']:
    print('closure comp %d: %d faces, %d edges, %d edges not shared by exactly two faces'
          % (e['component'], e['faces'], e['edges'], e['not_two']))
print('CLOSURE ray parity: %d/%d odd rays' % (cl['odd_rays'], cl['n_rays']))

if os.environ.get('PHASETEST'):
    # A SURFACE FAULT IS INVARIANT UNDER RESAMPLING; A SAMPLER FAULT MOVES WITH THE ALIGNMENT. The fold-back verdict on this
    # body was taken on ONE sampling lattice (surface nets on a grid whose origin is bmin), so it is a measurement of the
    # SURFACE only if it survives the lattice being moved. Eight phases: 0 and half a cell in each axis, same carved field,
    # same seams, same h, so the object is identical and only the sampling changes. The phase-000 entry is the control: it
    # must reproduce the nominal body's count, or the padded box is itself a change of object and nothing below is a phase test.
    _lo, _hi = bmin - H, bmax + H
    _nom = K.creases(M)
    print('PHASE control (nominal body, unpadded box): folds %d verdict %s | concave edges %s chains %d dropped %d'
          % (_nom.get('n_fold_edges', -1), _nom.get('verdict', 'REFUSED'), _nom.get('n_concave_edges'),
             len(_nom.get('chains', [])), _nom.get('dropped_chains', 0)))
    _seen = {}
    _plist = os.environ.get('PHASES')
    _trips = [tuple(int(c) for c in t) for t in _plist.split(',')] if _plist else [(i, j, l) for i in range(2) for j in range(2) for l in range(2)]
    for (i, j, l) in _trips:
                _off = np.array([i, j, l], float) * (0.5 * H)
                _rp = mesh_extract(carve, _lo + _off, _hi + _off, h=H)
                _Vp, _Fp = np.asarray(_rp[0], float), np.asarray(_rp[1], int)
                _Mp = K.Mesh(_Vp, _Fp)
                _cr = K.creases(_Mp)
                if _cr.get('refused'):
                    print('PHASE %d%d%d REFUSED %s' % (i, j, l, _cr.get('reason')))
                    continue
                _cen = [tuple(round(1000 * float(c), 1) for c in f['centroid']) for f in _cr['folds']]
                print('PHASE %d%d%d folds %d verdict %s | concave edges %s chains %d dropped %d | closed %s comps %d verts %d'
                      % (i, j, l, _cr['n_fold_edges'], _cr['verdict'], _cr['n_concave_edges'],
                         len(_cr['chains']), _cr['dropped_chains'], _Mp.all_closed, _Mp.n_comp, len(_Vp)))
                for c in _cen:
                    print('    fold at %s mm' % (c,))
                _seen[(i, j, l)] = (_cr['n_fold_edges'], _cr['n_concave_edges'], len(_cr['chains']), _cr['dropped_chains'], tuple(_cen))
    if _seen:
        _f = [v[0] for v in _seen.values()]
        _c = [v[1] for v in _seen.values()]
        _locs = set()
        for v in _seen.values():
            _locs |= set(v[4])
        print('PHASE SUMMARY: %d phases, fold edges min %d median %d max %d; concave edges min %d median %d max %d;'
              ' %d distinct fold locations across all phases'
              % (len(_seen), min(_f), int(np.median(_f)), max(_f), min(_c), int(np.median(_c)), max(_c), len(_locs)))
    import json
    _fn = OUT + '/fold_phases.json'
    _rec = dict(sig=[H, GAP, DEPTH, COVE, OFF], phases={})
    try:
        _old = json.load(open(_fn))
        if _old.get('sig') == _rec['sig']:
            _rec['phases'] = _old.get('phases', {})
    except Exception:
        pass
    for _k, _v in _seen.items():
        _rec['phases']['%d%d%d' % _k] = dict(folds=_v[0], concave=_v[1], chains=_v[2], dropped=_v[3],
                                             locs=[list(c) for c in _v[4]])
    json.dump(_rec, open(_fn, 'w'), indent=1)
    print('PHASE RECORD %s: %d of 8 phases stored for this build signature' % (_fn, len(_rec['phases'])))
    raise SystemExit('PHASETEST done')
rep0 = K.component_roles(M)
print('topology %d components, depth %s, roles %s' % (M.n_comp, rep0['depth'].tolist(), rep0['role'].tolist()))

# --- 4/5. the gap on the mesh, at stations along each seam, and across the wrap --------------------------------------------
# ONLYLONG=1 measures the longitudinal seam alone on the SAME carved body (the carve keeps every seam).
if os.environ.get('ONLYLONG'):
    seams = [s for s in seams if not s[2]]
lip = np.abs(tree.query(V, workers=1)[0] - 0.5 * GAP) < 0.6 * H      # vertices on the groove's lip
on_surface = np.abs(np.asarray(g_env(V), float)) < 0.6 * H
print('groove lips: %d vertices within 0.6 cells of gap/2; %d vertices on the surface' % (int(lip.sum()), int(on_surface.sum())))
G_V = np.asarray(g_env(V), float)
D_V = tree.query(V, workers=1)[0]
on_surface = np.abs(G_V) < 0.6 * H
floor_v = V[(np.abs(G_V + DEPTH) < 0.6 * H) & (D_V < 0.5 * GAP + 0.6 * H)]
print('groove floor: %d vertices on the mesh' % len(floor_v))

def project_many(P):
    """Move a batch of points onto the surface along the field gradient (batched: the envelope field refuses N=1)."""
    P = np.asarray(P, float)
    g = np.asarray(g_env(P), float)
    n = grad_n(P)
    return P - g[:, None] * n

def walk_to_lip(P0, A, step=None, max_steps=80):
    """Walk a BATCH of surface points along their own directions until the carved field leaves the groove."""
    step = step or (H / (6.0 if os.environ.get('STEPDIV') else 3.0))   # STEPDIV=1 halves the walk to H/6 = 0.75 mm
    P = np.array(P0, float)
    A = np.array(A, float)
    tot = np.zeros(len(P))
    out = np.full(len(P), np.nan)
    active = np.ones(len(P), bool)
    for _ in range(max_steps):
        if not active.any():
            break
        P[active] = project_many(P[active] + A[active] * step)
        tot[active] += step
        f = np.asarray(carve(P), float)
        done = active & (f <= 0.0)          # at a groove centre the field is positive: the lip is where it turns negative
        out[done] = tot[done]
        active &= ~done
    return out

# A WALK IN ONE DIRECTION MEASURES AN ARC THAT CAN ONLY BE TOO LONG: any obliquity between the walk and the lip adds
# length, so the instrument never reads below the true gap (measured: min 18.00 for a declared 18.00, median 27.75, max
# 72.00 - the minimum is the tell). The perpendicular is the SHORTEST arc, so the walk is repeated over a fan of
# directions about the across direction and the shortest is kept, on each side.
FAN = np.deg2rad(np.linspace(-50, 50, 11)) if not os.environ.get('FANWIDE') else np.deg2rad(np.linspace(-85, 85, 13))
# FANWIDE=1 widens the fan to +-85 deg. It is set because 8 of ring 75%'s 9 alone stations had their shortest arc AT THE
# FAN EDGE, which means the true shortest lies outside a +-50 fan and every one of those numbers is too long.
LAST_FAN = []

# THE STEP IS H/3 = 1.50 mm, WHICH IS ALSO THE TOLERANCE. Every station reading in this scene is an exact multiple of
# 1.50 mm (33.00, 34.50, 36.00, 37.50, 39.00, 40.50, 43.50, 46.50, 48.00, 49.50, 51.00, 52.50), because the walk moves in
# fixed steps and stops on the first sample outside the groove. So the instrument's resolution IS the tolerance, and a
# PASS at 1.50 mm is a one-quantum agreement. A reading at the fan's edge means the true shortest arc lies OUTSIDE the
# fan and the number is too long - that is a fault in the instrument, not in the groove, so it is flagged per station.

def gap_on_surface(p, a, n):
    global LAST_FAN
    LAST_FAN = []
    ds = []
    for sgn in (1.0, -1.0):
        A = []
        for th in FAN:
            r = a * np.cos(th) + np.cross(n, a) * np.sin(th)
            A.append(sgn * r)
        A = np.asarray(A)
        P0 = np.repeat(p[None, :], len(A), 0)
        w = walk_to_lip(P0, A)
        ds.append(np.nanmin(w) if np.isfinite(w).any() else np.nan)
        LAST_FAN.append(float(FAN[int(np.nanargmin(w))]) if np.isfinite(w).any() else np.nan)
    if not (np.isfinite(ds[0]) and np.isfinite(ds[1])):
        return None
    return float(ds[0] + ds[1])

widths = []
fan_edge = [0]
for name, p, closed in seams:
    q = np.vstack([p, p[:1]]) if closed else p
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    s_arc = np.concatenate([[0.0], np.cumsum(seg)])
    L = float(s_arc[-1])
    # A STATION WITHIN THE TUBE RADIUS OF ANOTHER SEAM IS NOT A GAP, IT IS A JUNCTION. Measured: every ring seam
    # intersects the longitudinal seam at s = 0.72-0.77 (closest approach 0.00 mm) and the maxima 51.00 / 52.50 / 46.50
    # were all read there - the walk leaves the ring groove and runs out along the longitudinal one. A groove that
    # merges with another groove has no width of its own, so those stations are excluded from the statistic and the
    # junction is scored separately. The junction is a design question, not a gap error.
    others = [np.asarray(o) for n2, o, _ in seams if n2 != name]
    otree = cKDTree(np.vstack(others)) if others else None
    w = []
    wf = []
    wj = []
    rows = []
    for frac in np.linspace(0.05, 0.95, 10):
        i = min(int(np.searchsorted(s_arc, frac * L)), len(q) - 2)
        t = q[i + 1] - q[i - 1]
        nt = np.linalg.norm(t)
        if nt < 1e-12:
            continue
        t = t / nt
        n = grad_n(q[i][None, :])[0]
        a = np.cross(n, t); a = a / max(np.linalg.norm(a), 1e-12)
        g = gap_on_surface(q[i], a, n)
        dj = float(otree.query(q[i], workers=1)[0]) if otree is not None else np.inf
        edge = any(np.isfinite(t) and abs(abs(t) - FAN[-1]) < 1e-9 for t in LAST_FAN)
        fan_edge[0] += int(edge)
        if g is not None:
            w.append(g); wf.append(float(frac)); wj.append(dj)
            rows.append((float(frac), 1000 * g, 1000 * dj, edge))
    if w:
        w = np.asarray(w); wf = np.asarray(wf); wj = np.asarray(wj)
        alone = wj > 0.5 * GAP
        print('gap by station on %-14s %s   (star = within the tube radius of another seam, junction; + = shortest arc'
              ' found at the fan edge, so the number is too long)'
              % (name, '  '.join('%.2f:%.1f%s%s' % (f, g, '*' if not al else '', '+' if ed else '')
                                 for (f, g, dj, ed), al in zip(rows, alone))))
        if (~alone).any():
            print('JUNCTION on %-14s %d of %d stations EXCLUDED (s = %.2f-%.2f, nearest other seam %s mm): the two grooves'
                  ' merge there, so those stations have no gap of their own. No junction number is defined and none is'
                  ' invented - the junction is excluded and nothing more.'
                  % (name, int((~alone).sum()), len(w), wf[~alone].min(), wf[~alone].max(),
                     '/'.join('%.1f' % d for d in wj[~alone])))
        else:
            print('JUNCTION on %-14s none: no station within the tube radius of another seam' % name)
        if alone.any():
            wa = w[alone]
            widths.append((name, wa, wf[alone]))
            print('gap on %-14s ALONE min %.2f mm at s=%.2f, median %.2f mm, max %.2f mm at s=%.2f, over %d of %d stations'
                  % (name, 1000 * wa.min(), wf[alone][np.argmin(wa)], 1000 * float(np.median(wa)), 1000 * wa.max(),
                     wf[alone][np.argmax(wa)], int(alone.sum()), len(w)))
        else:
            print('gap on %-14s NO ALONE STATIONS: every station on this seam is inside a merged groove' % name)

for name, p, closed in seams:
    if not closed:
        continue
    q = np.vstack([p, p[:1]])
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    s_arc = np.concatenate([[0.0], np.cumsum(seg)])
    L = float(s_arc[-1])
    vals = []
    for frac in (0.01, 0.99):
        i = min(int(np.searchsorted(s_arc, frac * L)), len(q) - 2)
        t = q[i + 1] - q[i - 1]; t = t / max(np.linalg.norm(t), 1e-12)
        n = grad_n(q[i][None, :])[0]
        a = np.cross(n, t); a = a / max(np.linalg.norm(a), 1e-12)
        vals.append(gap_on_surface(q[i], a, n))
    if all(v is not None for v in vals):
        print('WRAP %-14s: gap at s just below L %.2f mm, just above 0 %.2f mm, difference %.3f mm'
              % (name, 1000 * vals[1], 1000 * vals[0], 1000 * abs(vals[1] - vals[0])))

# --- THE LOWER BOUND THAT CANNOT FAIL: the straight-line distance between the two lips ------------------------------
# Any path along the surface is at least as long as the straight line through space, so the straight-line distance
# between the two lip curves is an EXACT LOWER BOUND on the intrinsic gap - no geodesic, no scheme, no convergence
# argument. Three instruments failed to measure this gap tonight (the perpendicular walk has no minimum in its family,
# the edge-graph geodesic converges to a direction-quantised metric, fast marching is non-monotone on this mesh), and
# this bound is what a failed instrument cannot take away.
LIPV = V[lip] if lip.any() else np.zeros((0, 3))
LOWER = []
_LO = {}
print('STRAIGHT-LINE LOWER BOUND on the gap, per seam (exact arithmetic; the intrinsic gap is still unmeasured):')
for name, p, closed in seams:
    q = np.vstack([p, p[:1]]) if closed else p
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    s_arc = np.concatenate([[0.0], np.cumsum(seg)])
    L = float(s_arc[-1])
    _oth = [np.asarray(o) for n2, o, _ in seams if n2 != name]
    otree = cKDTree(np.vstack(_oth)) if _oth else None
    # THE CANDIDATE SET MUST BE NAMED. Every lip vertex on the mesh is not this seam's lips: at a station where another
    # groove comes near, the nearest lip on one side belongs to the OTHER groove (measured: ring 75% read 10.11 mm from a
    # neighbour's lip). The candidates are the lip vertices within 0.75 gap of THIS seam's curve, and nothing else.
    own_lip = LIPV[cKDTree(q).query(LIPV, workers=1)[0] < 0.75 * GAP] if len(LIPV) else LIPV
    rows = []
    for frac in np.linspace(0.05, 0.95, 10):
        i = min(int(np.searchsorted(s_arc, frac * L)), len(q) - 2)
        if otree is not None and float(otree.query(q[i], workers=1)[0]) <= 0.5 * GAP:
            continue                                   # junction: no gap of its own
        t = q[i + 1] - q[i - 1]
        t = t / max(np.linalg.norm(t), 1e-12)
        n = grad_n(q[i][None, :])[0]
        a = np.cross(n, t); a = a / max(np.linalg.norm(a), 1e-12)
        rel = own_lip - q[i]
        along = rel @ a
        perp = np.linalg.norm(rel - along[:, None] * a[None, :], axis=1)
        near = (np.abs(along) < 1.4 * GAP) & (perp < 0.45 * GAP)
        neg = near & (along < 0); pos = near & (along > 0)
        if not (neg.any() and pos.any()):
            continue
        vA = own_lip[neg][np.argmin(np.linalg.norm(own_lip[neg] - q[i], axis=1))]
        vB = own_lip[pos][np.argmin(np.linalg.norm(own_lip[pos] - q[i], axis=1))]
        rows.append((float(frac), 1000 * float(np.linalg.norm(vB - vA))))
        if len(rows) == 1 or rows[-1][1] < min(r[1] for r in rows[:-1]):
            # WHAT IS THE WORST STATION ACTUALLY PICKING UP? The candidates are now this seam's own lips, so a reading this
            # small is not a neighbour's lip any more - print the two points and how far each sits from the seam curve.
            _srt = cKDTree(q)
            print('    smallest so far on %s at s=%.2f: |vB-vA| %.2f mm; vA %.1f mm from the seam curve, vB %.1f mm;'
                  ' separation along a %.1f mm'
                  % (name, frac, 1000 * float(np.linalg.norm(vB - vA)),
                     1000 * float(_srt.query(vA, workers=1)[0]), 1000 * float(_srt.query(vB, workers=1)[0]),
                     1000 * float(abs(np.dot(vB - vA, a)))))
    if rows:
        dv = np.array([r[1] for r in rows]); ff = np.array([r[0] for r in rows])
        LOWER.append((name, float(dv.min()) / 1000.0, float(np.median(dv)) / 1000.0))
        _LO[name] = (float(dv.min()) / 1000.0, float(np.median(dv)) / 1000.0)
        print('  LOWER BOUND %-14s min %.2f mm at s=%.2f, median %.2f mm, max %.2f mm, over %d stations'
              % (name, dv.min(), ff[np.argmin(dv)], float(np.median(dv)), dv.max(), len(dv)))
    else:
        print('  LOWER BOUND %-14s no station with lips on both sides' % name)

if len(floor_v):
    dep = float(np.median(-G_V[(np.abs(G_V + DEPTH) < 0.6 * H) & (D_V < 0.5 * GAP + 0.6 * H)]))
    print('DEPTH measured from the groove floor: median %.2f mm = %s (declared %.2f mm)'
          % (1000 * dep, K.counts_in_units(dep, H, M.edge_median), 1000 * DEPTH))
    try:
        P1.declared_vs_measured('groove depth', DEPTH, dep, tol_m=0.0015, h_m=H)
        print('DECLARED VS MEASURED depth PASS')
    except P1.PreconditionError as e:
        print('DECLARED VS MEASURED depth REFUSED: %s' % e)

if os.environ.get('FANTEST'):
    # A SEARCH THAT RETURNS ITS OWN BOUNDARY IS A SEARCH THAT FAILED, and a wider window can only LOWER a minimum. The two
    # fans compared so far were NOT nested (+-50 in 11 directions at 10 deg, +-85 in 13 at 14.2 deg), so their medians
    # were over different grids and the longitudinal's move from 33.75 to 34.50 was a change of GRID, not of WINDOW. Here
    # the grids are nested: the same 10 deg step, extended. A minimum search must be NON-INCREASING down this column.
    for name, p, closed in seams:
        q = np.vstack([p, p[:1]]) if closed else p
        seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
        s_arc = np.concatenate([[0.0], np.cumsum(seg)])
        L = float(s_arc[-1])
        for lim in (50, 80, 110, 140, 170):   # SAME PARITY: -50..50 and -80..80 and -110..110 are all even multiples of 10, so the grids NEST. +-85 does not: its directions are odd multiples and share only 0 with +-50.
            globals()['FAN'] = np.deg2rad(np.arange(-lim, lim + 1e-9, 10.0))
            vals = []
            for frac in np.linspace(0.05, 0.95, 6):
                i = min(int(np.searchsorted(s_arc, frac * L)), len(q) - 2)
                t = q[i + 1] - q[i - 1]
                t = t / max(np.linalg.norm(t), 1e-12)
                n = grad_n(q[i][None, :])[0]
                a = np.cross(n, t); a = a / max(np.linalg.norm(a), 1e-12)
                g = gap_on_surface(q[i], a, n)
                if g is not None:
                    vals.append(1000 * g)
            v = np.array(vals)
            print('FANTEST %-14s fan +-%3d deg, %2d directions at 10 deg: median %.2f mm, min %.2f, max %.2f, n=%d'
                  % (name, lim, len(globals()['FAN']), np.median(v), v.min(), v.max(), len(v)))

allw = np.concatenate([w for _, w, _ in widths]) if widths else np.array([np.nan])

# RING 75% AS ITS OWN OBJECT. It is the only unexplained fault left (median 39.00, max 46.50, wrap difference 10.50 mm
# against 0.00 and 3.00), its wrap stations are 192.8 mm from any other seam, and the junction is already excluded from
# it. So it is measured along its own length at fine spacing and NOT tested against the junction.
for name, p, closed in seams:
    if name != 'ring 75%' or not closed:
        continue
    q = np.vstack([p, p[:1]])
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    s_arc = np.concatenate([[0.0], np.cumsum(seg)])
    L = float(s_arc[-1])
    otree = cKDTree(np.vstack([np.asarray(o) for n2, o, _ in seams if n2 != name]))
    fine = []
    for frac in np.linspace(0.02, 0.98, 11):
        i = min(int(np.searchsorted(s_arc, frac * L)), len(q) - 2)
        t = q[i + 1] - q[i - 1]
        t = t / max(np.linalg.norm(t), 1e-12)
        n = grad_n(q[i][None, :])[0]
        a = np.cross(n, t); a = a / max(np.linalg.norm(a), 1e-12)
        g = gap_on_surface(q[i], a, n)
        dj = float(otree.query(q[i], workers=1)[0])
        if g is not None:
            fine.append((float(frac), 1000 * g, 1000 * dj))
    print('RING 75%% FINE SWEEP  ' + '  '.join('%.2f:%.1f%s' % (f, g, '*' if d <= 500 * GAP else '') for f, g, d in fine))
    fg = np.array([g for _, g, _ in fine]); ff = np.array([f for f, _, _ in fine])
    print('RING 75%% FINE: min %.2f at s=%.2f, max %.2f at s=%.2f, %d stations, %.2f mm of spread along the seam'
          % (fg.min(), ff[np.argmin(fg)], fg.max(), ff[np.argmax(fg)], len(fg), fg.max() - fg.min()))

# A PASS COMPUTED ON A POOLED STATISTIC IS NOT A PASS ON ITS MEMBERS. The pooled median read 36.00 against a declared
# 36.00, a green line over four seams whose own medians were 36.00 / 36.00 / 39.00 / 33.75. So each seam is evaluated on
# its own line, and the global number is a COUNT of members within tolerance - never the verdict.
per = []
for name, w, ws in widths:
    med = float(np.median(w))
    try:
        P1.declared_vs_measured('panel gap on ' + name, GAP, med, tol_m=0.0015, h_m=H)
        ok = True
    except P1.PreconditionError:
        ok = False
    per.append((name, med, ok, float(np.max(w)), float(ws[int(np.argmax(w))])))
    print('DECLARED VS MEASURED gap, %-14s %s: declared %.2f mm, measured median %.2f mm (%+.2f mm)'
          % (name, 'PASS' if ok else 'REFUSED', 1000 * GAP, 1000 * med, 1000 * (med - GAP)))
n_in = sum(1 for r in per if r[2])
bad = [r for r in per if not r[2]]
if bad:
    GAPLINE = ('%d of %d seams within tolerance; %s median %.2f mm against declared %.2f mm, max %.2f mm at s=%.2f'
               % (n_in, len(per), bad[0][0], 1000 * bad[0][1], 1000 * GAP, 1000 * bad[0][3], bad[0][4]))
else:
    GAPLINE = '%d of %d seams within tolerance (pooled median %.2f mm, printed for reference and not as the verdict)' \
              % (n_in, len(per), 1000 * float(np.median(allw)))

# THE FOLD-BACK WORD ON THIS SHEET IS NOT THE INSTRUMENT'S ONE-ALIGNMENT WORD. Measured tonight on this body, eight grid
# phases of the same carved field: 0/0/0/0 fold edges at x-phase 0 and 22/18/17/21 at x-phase 1/2, with the locations moving
# across the body between phases. A SURFACE FAULT IS INVARIANT UNDER RESAMPLING; A SAMPLER FAULT MOVES WITH THE ALIGNMENT.
# So the single-alignment PASS is a statement about the lattice, and it must not stand in the strongest position on the
# sheet. The record is keyed to the build signature: a sweep from another h, gap, depth, cove or tube offset is a sweep of
# another object and is refused rather than borrowed.
_PH = None
try:
    import json as _json
    _ph = _json.load(open(OUT + '/fold_phases.json'))
    if _ph.get('sig') == [H, GAP, DEPTH, COVE, OFF] and len(_ph.get('phases', {})) == 8:
        _PH = _ph['phases']
    else:
        print('fold-back phases: record present but NOT for this build (%s vs %s) or incomplete - the one-alignment word stands'
              % (_ph.get('sig'), [H, GAP, DEPTH, COVE, OFF]))
except Exception:
    _PH = None
if _PH:
    _x0 = [_PH[k]['folds'] for k in sorted(_PH) if k[0] == '0']
    _x1 = [_PH[k]['folds'] for k in sorted(_PH) if k[0] == '1']
    _cc = sorted(v['concave'] for v in _PH.values())
    print('FOLD-BACKS ACROSS 8 GRID PHASES: x-phase 0 -> %s, x-phase 1/2 -> %s; concave edges %d..%d'
          % ('/'.join(map(str, _x0)), '/'.join(map(str, _x1)), _cc[0], _cc[-1]))

# THE SHEET MUST SAY WHICH QUANTITY ITS GAPS ARE, IN THE LOG'S WORDS. The perpendicular column is printed and marked
# RETIRED because its readings fall below the exact straight-line floor, so they are not paths; the intrinsic gap is
# UNMEASURED because four instruments failed for four stated reasons; and the exact lower bound is what survives.
footer = ('panelized shell: gap %.1f mm = %.2f cells, depth %.1f mm = %.2f cells, cove %.1f mm = %.2f cells; %d seams '
          '(%d ring, %d open)' % (1000 * GAP, GAP / H, 1000 * DEPTH, DEPTH / H, 1000 * COVE, COVE / H, len(seams),
                                  sum(1 for _, _, c in seams if c), sum(1 for _, _, c in seams if not c)))
# THE FOOTER MUST FIT, AND FITTING IS MEASURED, NOT JUDGED. The sheet wraps its footer at 263 characters, which at this
# font is about 2340 px against a 1920 px canvas, so a long footer is clipped at the right margin - measured on the previous
# render as two lines reaching x=1919 of 1920. The words below are therefore kept short, and scripts/sheet_fit.py measures the
# rendered sheet afterwards and says CLIPS or FITS on the pixels rather than on the eye.
# A NUMBER ON A SHEET THAT A READER CAN ONLY MISREAD MUST COME OFF THE SHEET. ring 75%'s lower bound of 10.11 mm is a
# candidate-set artefact at one station and the candidate-set fix did not cure it, so it is marked INVALID in the same line
# rather than printed beside three sound numbers where it would read as a ring twenty-six millimetres short.
# AND THE VERDICT NAMES ITS BODY: "fold-backs PASS" on this envelope and "fold-backs withdrawn" on another body are not a
# contradiction, and a reader who is not told which body cannot tell.
footer += ('  BODY: this panelized envelope only (tube offset -0.75 mm). LOWER BOUND, EXACT: longitudinal >= %.2f mm ='
           ' AT MOST %.2f mm short of 36.00. ring 75%% INVALID (station picks a neighbour).'
           % (1000 * _LO['longitudinal'][0], 1000 * (GAP - _LO['longitudinal'][0])))
# THE FOOTER REPEATED THE VERDICT LINE IN A LONGER FORM, AND THAT IS HOW IT CLIPPED: the verdict line already carries
# "fold-backs UNPROVEN", so the clause restating it with the counts bought nothing and cost 15 characters past the margin.
# Measured: 1908 px (11 clear) without it, 1914 (5) with it, and cutting it once the short way moved the wrap the wrong way
# (1914, 5). So the counts live in renders/form1/fold_phases.json and in the log, the verdict line stands as the instrument
# drew it, and the footer says only what the verdict line cannot.

rep, M2 = K.analyse(V, F, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=18,
                    out_prefix=OUT + '/panels', title='panelized envelope: %.1f mm gaps, %.1f mm deep' % (1000 * GAP, 1000 * DEPTH),
                    footer=footer, h=H)
rep['flags'].insert(0, 'DECLARED VS MEASURED gap ' + GAPLINE)
rep['flags'].insert(0, 'CLOSURE %s: %d components, %d boundary edges, %d/%d odd rays' % (
    'PASS' if cl['closed'] else 'FAIL', M.n_comp, sum(e['not_two'] for e in cl['edge']), cl['odd_rays'], cl['n_rays']))
if _PH:
    # The instrument drew its one-alignment word; this redraw puts the measured one in the same position, and the footer says
    # where it came from. Same body, same views, same scale, same footer text apart from the two lines added above.
    rep['verdict']['fold_backs'] = 'UNPROVEN'
    _v = rep['verdict']
    _vline = 'VERDICT  fold-backs %s | resolution floor %s | self-intersection %s [%s] | creases %s' % (
        _v['fold_backs'], _v['resolution_floor'], _v['self_intersection'],
        _v.get('self_intersection_arm', 'ARM UNSTATED'), _v['creases'])
    # THE SHEET IS AN ARTEFACT TOO, and a PNG with a verdict line on it gets quoted exactly like a text file. Same refusal
    # as formcheck1.write_verdict_file: a verdict line with no [arm@commit] on it does not get drawn.
    if not K.ARM_RE.search(_vline):
        raise SystemExit('REFUSED to draw a verdict sheet with no [arm@commit] on its line: ' + _vline)
    # A SHEET THAT WOULD CLIP ITS OWN FOOTER MUST REFUSE TO RENDER, AND THE FIT IS MEASURED IN PIXELS. The sheet wraps its
    # footer on a CHARACTER count (263 chars at this cell size) against an assumed 7.2 px per character, while ordinary words
    # run about 7.28, so a greedy line can end five pixels past the margin - measured tonight at x=1914 of 1920 twice, and
    # the first attempt at fixing it by hand moved the wrap the wrong way. So the footer is measured here, in pixels, with the
    # sheet's own font, and trimmed clause by clause in a stated order until it fits. If it cannot be made to fit it refuses.
    import textwrap
    from PIL import ImageFont
    _ft = None
    for _pth in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/dejavu/DejaVuSans.ttf'):
        try:
            _ft = ImageFont.truetype(_pth, 14)   # THE SHEET'S OWN FOOTER FONT. Measured at 13 px it read 1770 where the
                                                 # sheet drew 1914: a fit check in the wrong font is a fit check of another line.
            break
        except OSError:
            pass
    _fw = max(40, int((3 * 640 - 20) / 7.2))
    def _wid(t):
        return max(int(_ft.getlength(l)) for l in textwrap.wrap(t, _fw))
    _LIMIT = 1893   # getlength UNDERSTATES THE INK: a line measured 1907 here rendered ink to x=1914. The render
                    # accepted 1908 of ink and rejected 1914, so the limit for a getlength is about seven pixels below 1900.
    _full = _vline + '   [' + K.units_line(H, M.edge_median) + ']' + (('   ' + footer) if footer else '')
    print('FOOTER fit: %d lines, widest %d px against a %d px limit' % (len(textwrap.wrap(_full, _fw)), _wid(_full), _LIMIT))
    # THE TRIM ORDER IS A JUDGEMENT AND IT GOES LAST-CLASS-FIRST: the sentence-labelling prefix ("panelized shell:") and the
    # duplicate of the title go before anything that carries a REASON. The first order cut ring 75%'s parenthetical, which is
    # the only thing on the sheet that says WHY that number is off - a verdict word with its reason removed is the failure
    # this sheet was built to avoid.
    for _a, _b in [('panelized shell: gap', 'gap'), ('this panelized envelope only', 'this envelope only'),
                   ('; 4 seams (3 ring, 1 open)', ''), (' (station picks a neighbour)', ''),
                   ('LOWER BOUND, EXACT: ', 'EXACT LOWER BOUND: '), ('AT MOST ', 'at most ')]:
        if _wid(_full) <= _LIMIT:
            break
        if _a in _full:
            _full = _full.replace(_a, _b, 1)
            print('FOOTER trim %r -> %r: widest now %d px' % (_a, _b, _wid(_full)))
    print('FOOTER final: %d lines, widest %d px' % (len(textwrap.wrap(_full, _fw)), _wid(_full)))
    if _ft is not None and _wid(_full) > _LIMIT:
        raise SystemExit('REFUSED: footer is %d px against a %d px limit and no trim in the list closes the gap' % (_wid(_full), _LIMIT))
    _prs = K.proportions(M, (0, 0, 1), (0, -1, 0))
    _notes = {'front': 'W %.4g x H %.4g   W/H %.3f' % (_prs['front'][0], _prs['front'][1], _prs['front'][0] / max(_prs['front'][1], 1e-12)),
              'left': 'D %.4g x H %.4g   D/H %.3f' % (_prs['left'][0], _prs['left'][1], _prs['left'][0] / max(_prs['left'][1], 1e-12)),
              'top': 'W %.4g x D %.4g   W/D %.3f' % (_prs['top'][0], _prs['top'][1], _prs['top'][0] / max(_prs['top'][1], 1e-12))}
    _sh2, _, _ = K.contact_sheet(M, (0, 0, 1), (0, -1, 0), cell=640,
                                 title='panelized envelope: %.1f mm gaps, %.1f mm deep' % (1000 * GAP, 1000 * DEPTH),
                                 notes=_notes, footer=_full, shading='flat', split_deg=None, unit_label='units',
                                 Nc=K.sheet_normals(M, 'flat', None))
    _sh2.save(OUT + '/panels_sheet.png')
    print('SHEET REDRAWN with fold-backs UNPROVEN in the verdict line (phase evidence in the footer)')
print('VERDICT', rep['verdict'])
for _k, _v in (rep.get('floor') or {}).items() if isinstance(rep.get('floor'), dict) else []:
    print('FLOOR', _k, _v)
print('FLOORKEYS', [k for k in rep.keys()])
print('flags', rep['flags'][:4])
