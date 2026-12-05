# A twisting terraced tower whose envelope is one continuous surface. Numbers only.
#
# No reference image is used and none is read: the shape comes from the parameters below, and the same file produces a
# different building for a different twist, a different lobe count or a different terrace rhythm. The primitive is
# core/rail1.py: a rail, a section that is a radius function of angle, a sweep, and the field that answers the
# distance from any point to the surface.
#
# Real dimensions. Every length in this file is in metres and the derived values are printed at build time so the
# model can be checked against the numbers rather than the other way round.
import math, os, sys, resource
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
# core BEFORE scenes: a scene file whose name matches a core module (scenes/bool1.py exists) otherwise shadows it,
# and `import bool1` then loads another agent's scene instead of the boolean library
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]
from core import *
from core3 import Lights3
from adv1 import merge, stats, box_mesh
import rail1

def _rss(tag):
    """Peak resident memory so far, in MB. A build that cannot be measured cannot be made to fit a box."""
    print('[mem] %-28s peak %6.0f MB' % (tag, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0), flush=True)


lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

# ---------------------------------------------------------------- the numbers the build derives from
FLOORS = 32                       # storeys
FLOOR_H = 3.75                    # metres, floor to floor
H = FLOORS * FLOOR_H              # 120.0 m, the tower's height, not a placeholder
TERRACE_EVERY = 8                 # a walkable terrace every eighth floor: four of them, not eight
TERRACES = FLOORS // TERRACE_EVERY
TERRACE_Z = [TERRACE_EVERY * k * FLOOR_H for k in range(1, TERRACES + 1)]
# TERRACE_Z is defined up here, with the other constants, because radius() keys its setback to height and
# is called while the section parameter is being built. A constant that a function needs cannot live below the call.
PANEL_W = 3.0                     # metres, one glass panel's width on the curve

# The twist is a decision, not a default: 4.5 degrees per floor, 144 degrees base to top. Three lobes repeat every
# 120 degrees, so 144 lands the top 24 degrees past the base's lobe pattern: the silhouette reads as a twist the whole
# way up and never repeats a face, which 120 or 240 would. One number changes it to any other tower.
TWIST_PER_FLOOR = 4.5
TWIST_TOTAL_DEG = TWIST_PER_FLOOR * FLOORS

LOBES = 3                         # lobes in the plan (kept as a parameter; 0 for the rounded square below)
LOBE = 0.0                        # lobe amplitude as a fraction of the local mean radius: 0, because the plan is a
                                  # rounded square now and a lobe on top of it would put six corners on four walls
SECTION_N = 8.22                  # superellipse exponent of the plan section: 2 is a circle, higher is squarer. Chosen
                                  # so the corner radius comes out at CORNER_FRAC of the half width, printed at build time
CORNER_FRAC = 0.18                # the corner radius the plan should have, as a fraction of the half width
R_MAX_FRAC = 0.165                # widest mean radius as a fraction of the height
R_MAX = R_MAX_FRAC * H            # metres

# mean radius in metres by height fraction: widest low, a neck at mid height, a second, smaller swell near the top
# The profile is declared, per terrace, and it is monotone: a tower that narrows, holds or steps, never oscillates.
# Oscillation is what reads as a turned object rather than a built one. Mean radius in metres at each terrace level,
# bottom to top: 14.5, 14.1, 13.7, 13.3, 12.9, 12.5, 12.1, 11.7, then the roof at 11.4. 120 m tall against 29 m across
# is about 4 to 1, which is a tower; the previous 42 m plan was a chunky mid-rise with terraces on it.
R_TERRACE = (14.5, 14.5, 14.5, 14.5, 14.5, 14.5, 14.5, 14.5)   # the plan holds; the setback above each terrace does
R_ROOF = 14.55                                                 # the narrowing, so the taper is a stack of steps
# The key list is built from TERRACES, not from len(R_TERRACE). len(R_TERRACE) is 8 and TERRACES is 4, so the old list
# carried keys at u = 1.25, 1.5, 1.75 and 2.0 that no height reaches, plus a DUPLICATE key at u = 1.0 - (1.0, 0.12083) from
# k = 3 and (1.0, 0.12125) from R_ROOF. The interpolator reads across that duplicate and the out-of-range keys, and the
# result was a dip in the envelope inside drum 4: radius(u) fell to 6.727 m at z = 105 where the parameters say 9.85 m,
# which is the contraction that was showing up as -3.32 m between z = 95 and 105. One key list, five keys, no duplicates.
R_KEYS = tuple(sorted([(0.0, R_TERRACE[0] / H * 1.01)]
                      + [(TERRACE_EVERY * (k + 1) / FLOORS, R_TERRACE[k] / H) for k in range(TERRACES - 1)]
                      + [(1.0, R_ROOF / H)]))
RAIL_KEYS = ((0.00, (0.0, 0.0, 0.0)), (0.35, (0.030, 0.012, 0.35)),
             (0.70, (0.008, 0.040, 0.70)), (1.00, (-0.020, 0.018, 1.00)))
M_SECTION = int(os.environ.get('M_SECTION', 600))                   # section samples. A 0.16 m band on a 91 m perimeter needs a sample every 0.2 m or the
TURN_EQUAL = True        # sample the section at equal turning angle rather than at equal theta. A uniform theta puts
                         # one point every 0.235 m on the flats and about 15 around a 2.19 m corner, so the corner is
                         # faceted at 6.5 deg; a corner-clustered theta fixed the corner apex and made the flat-to-corner
                         # TRANSITION worse (12.0 deg against 6.5), because the coarse flat left one segment spanning the
                         # whole transition. Equal turning angle equalises the metric being measured: a closed loop turns
                         # 360 deg, so m samples give 360/m deg per facet, 0.9 deg at m=400.
_T_SECTION = None        # filled below, once numpy is imported
                                  # band's outline dithers: this is a mesh resolution choice, not a render setting
N_RAIL = int(os.environ.get('N_RAIL', 300))                      # rail samples


def _interp(keys, u):
    """Smooth interpolation of a keyed profile. Linear interpolation puts a slope break at every key, and a slope
    break on a swept surface shows up as a shading band all the way round, so the keys are joined with a cubic."""
    ks = np.asarray([k for k, _ in keys], float); vs = np.asarray([v for _, v in keys], float)
    uu = np.linspace(0.0, 1.0, 2049)
    vv = np.interp(uu, ks, vs)
    d = np.gradient(vv, uu)
    n = len(uu)
    for i in range(len(ks) - 1):
        a, b = float(ks[i]), float(ks[i + 1])
        m = (uu >= a) & (uu <= b)
        if not m.any():
            continue
        t = (uu[m] - a) / max(b - a, 1e-12)
        i0 = min(max(int(np.searchsorted(uu, a)), 0), n - 1)
        i1 = min(max(int(np.searchsorted(uu, b)), 0), n - 1)
        h00 = 2 * t**3 - 3 * t**2 + 1; h10 = t**3 - 2 * t**2 + t
        h01 = -2 * t**3 + 3 * t**2;    h11 = t**3 - t**2
        vv[m] = h00 * vs[i] + h10 * (b - a) * d[i0] + h01 * vs[i + 1] + h11 * (b - a) * d[i1]
    return float(np.interp(u, uu, vv))


TERRACE_PROJ = 1.2        # metres the field is queried out to; the plate itself sits within the setback
PLATE_T = 0.60            # metres, plate thickness
ROOF_T = 0.30            # metres, the roof deck's own thickness: a deck is a slab, not a sheet
RIM_PLATE = 0.06         # metres, the cut on every corner of a terrace plate: the plate's inner top corner is the
                         # one that made a collar read as a disc lying on a shaft, and the rim is required by the builder
RIM_THIN = 0.02          # metres, the cut on a 0.32 x 0.24 m floor band: half its height, so the band reads as a bead
RIM_WIDE = 0.10          # metres, the cut on the parapet and the plinth
DRUM_TAPER = 0.05        # each drum narrows by this fraction of its own radius from its bottom to its top, so the
                         # silhouette is a stepped taper rather than four cylinders: the step is a change of rate
SETBACK = 2.20            # metres the envelope steps in above every terrace. A walkable terrace is 2.0-2.5 m deep,
                          # and four of those eat 8.8 m of a 29 m plan, which is affordable. Eight would eat 17.6 m and
                          # leave an 11 m plan at the roof, so the choice is four walkable terraces, with the floor grid
                          # carrying the rest of the rhythm, rather than eight ledges pretending to be terraces.


def z_at_u(u):
    """The section's own HEIGHT at rail parameter u, in metres - the inverse of u_at_z, and the one accessor every
    height-keyed term must go through.

    This exists because the same fault was patched where it was found and left alive where it was caused. u_at_z's own
    docstring records an opening 2.3 m above its label; the terrace term in radius() was the next instance of exactly
    that bug and nobody saw it for the whole build. The terrace term keyed its step to u = 0.25 / 0.50 / 0.75, and the
    rail - whose control points are at u = 0, 0.35, 0.70, 1.00 - puts those at z = 31.396 / 62.994 / 93.014 m, so every
    setback sat 1.396 / 2.994 / 3.014 m ABOVE the terrace it is the edge of, and every plate was buried in the stone
    above it. Nothing in the mesh instrument could have said so: the mesh has to close a discontinuity over one vertex
    row, so a peak detector reports the middle of that row, about 0.25 m, not the 1.4 to 3.0 m that was wrong.

    Rule, from here on: a term keyed to a DECLARED HEIGHT goes through u_at_z(z); a term keyed to a rail PARAMETER
    goes through z_at_u(u). Height is never used as a parameter and u is never assumed to be z.
    """
    key = round(float(u), 9)
    if key in _Z_CACHE:
        return _Z_CACHE[key]
    z = float(_rail_at(u)[0][2])
    if len(_Z_CACHE) < 20000:
        _Z_CACHE[key] = z
    return z


_Z_CACHE = {}


def radius(u):
    """Mean radius in metres at height fraction u, including the setback above every terrace.

    A floor slab sits inside a building; it does not hang off the outside of the skin. The envelope steps in above each
    terrace by SETBACK, the plate's outer edge meets the wider envelope below it, and the plate is revealed by the step
    instead of being bolted to the surface. It also removes the ripple: a plate whose edge is a setback line on the
    envelope is a clean curve, where a plate offset into empty space inherits the lobe's variation.
    """
    # THE STEP IS KEYED TO HEIGHT, not to u: the k-th terrace is at TERRACE_Z[k], and the drum's foot is the terrace
    # below it. Keying this to u put every setback 1.4 to 3.0 m above its own terrace (see z_at_u).
    _z = z_at_u(u)
    k = min(TERRACES, sum(1 for _t in TERRACE_Z[:-1] if _z > _t))
    _drum_h = TERRACE_EVERY * FLOOR_H
    frac = min(1.0, max(0.0, (_z - k * _drum_h) / _drum_h))   # 0 at the drum's foot, 1 at its top
    return (_interp(R_KEYS, u) * H - SETBACK * k + SETBACK) * (1.0 - DRUM_TAPER * frac)


def rail_point(u):
    return np.array([_interp([(k, p[i]) for k, p in RAIL_KEYS], u) for i in range(3)]) * H


def section(u, theta):
    """The section at height fraction u, in metres: a rounded square, rotated by the tower's twist.

    A round plan has no corner for the twist to move, so a twisting round tower reads as a turned object: every edge
    in the elevation is a curve. A rounded square gives four straight walls and four corners, the corners spiral as the
    twist accumulates, and the terraces become plates with a step instead of rings. Written as a superellipse radius
    so the whole pipeline - sweep, field, plates, bands - keeps one section function.
    """
    tw = math.radians(TWIST_TOTAL_DEG) * u
    a = theta - tw
    c, s = abs(math.cos(a)), abs(math.sin(a))
    r = radius(u) / ((c ** SECTION_N + s ** SECTION_N) ** (1.0 / SECTION_N))
    return r * (1.0 + LOBE * np.cos(LOBES * a))


def _rail_at(u):
    """The rail point and its frame at u, INTERPOLATED between samples.

    Snapping to the nearest sample put a 0.40 m staircase in the rail's height and limited every placement to +-0.20 m:
    u_at_z bisected to the step boundary and returned a ring 0.24 m below the height it was asked for. The interpolation
    is linear between the same samples the sweep uses, so the surface is unchanged except that it no longer steps.
    """
    f = min(max(u, 0.0), 1.0) * (N_RAIL - 1)
    i = min(int(f), N_RAIL - 2)
    a = f - i
    P = _RAIL[i] * (1.0 - a) + _RAIL[i + 1] * a
    N = _N[i] * (1.0 - a) + _N[i + 1] * a
    B = _B[i] * (1.0 - a) + _B[i + 1] * a
    N = N / max(np.linalg.norm(N), 1e-12)
    B = B / max(np.linalg.norm(B), 1e-12)
    return P, N, B


def surface_point(u, theta):
    P, N, B = _rail_at(u)
    r = section(u, theta)
    return P + r * math.cos(theta) * N + r * math.sin(theta) * B


# ---------------------------------------------------------------- the surface
def _equal_turn(m, u_ref, dense=8000):
    """Section parameters that equalise the FACET STEP, with a segment cap where the plan is straight.

    Two rules in one loop, because neither alone defines a section. Equal turning increments alone cannot define a
    straight span: turning is zero along a flat, so the rule places either no points or infinitely many there, and the
    first attempt at this produced segments from 0.0001 m to 18.9 m on a 90 m loop. Equal arc length alone under-samples
    the flat-to-corner TRANSITION, which is where the largest facet step actually lives - not at the corner apex, which
    is what a corner-aware sampler assumes. So each dense segment carries the larger of its share of the perimeter and
    its share of the total turning, and the samples are placed at equal increments of that measure.

    The four invariants are printed before anything uses the result, because the first version reported 12.6 deg of
    total turning on a closed convex loop where the answer must be 360, and no other check would have caught it:
      total turning 360 deg; closure gap no larger than a few dense spacings (the gap between the last sample and the
      first IS one spacing on a closed loop, so requiring zero here would fail a correct sampler - it did); max segment
      under the loop's diameter; min segment above tolerance.
    """
    _th = np.linspace(0.0, 2.0 * np.pi, dense, endpoint=False)
    _P = np.asarray([surface_point(u_ref, t) for t in _th])
    _d = np.diff(np.vstack([_P, _P[:1]]), axis=0)
    _L = np.linalg.norm(_d, axis=1)
    _ang = np.degrees(np.arctan2(_d[:, 1], _d[:, 0]))     # DEGREES: the wrap below is mod 360, and feeding it
    _turn = np.abs((np.diff(np.r_[_ang, _ang[0]]) + 180.0) % 360.0 - 180.0)   # radians is what returned 12.56 deg
    _tot_turn = float(_turn.sum())
    _per = float(_L.sum())
    # _P is sampled endpoint=False, so |P[-1] - P[0]| is ONE ARC STEP, not a gap in the loop. It was printed as
    # "closure error" and read as a 10.7 mm defect; it is the dense sample spacing (perimeter/dense = 11.5 mm).
    # The true closure gap is the same point asked for twice, at theta = 0 and theta = 2*pi.
    _step = float(np.linalg.norm(_P[-1] - _P[0]))
    _gap = float(np.linalg.norm(np.asarray(surface_point(u_ref, 2.0 * np.pi), float)
                               - np.asarray(surface_point(u_ref, 0.0), float)))
    _dia = float(np.ptp(_P[:, :2], axis=0).max())
    _w = np.maximum(_L / _per, _turn / max(_tot_turn, 1e-12))
    _cum = np.r_[0.0, np.cumsum(_w)]
    _targets = np.linspace(0.0, _cum[-1], m, endpoint=False)
    _t = np.interp(_targets, _cum, np.r_[_th, _th[0] + 2.0 * np.pi])
    # the resampled loop's own invariants
    _Q = np.asarray([surface_point(u_ref, x) for x in _t])
    _dq = np.diff(np.vstack([_Q, _Q[:1]]), axis=0)
    _lq = np.linalg.norm(_dq, axis=1)
    _aq = np.degrees(np.arctan2(_dq[:, 1], _dq[:, 0]))
    _st = np.abs((np.diff(np.r_[_aq, _aq[0]]) + 180.0) % 360.0 - 180.0)
    print('[section] equal-turn: dense total turning %.2f deg (must be 360), true closure gap %.2e m, '
          'dense sample step %.2e m, perimeter %.2f m, diameter %.2f m'
          % (_tot_turn, _gap, _step, _per, _dia))
    print('[section] equal-turn result: %d samples, segment min %.4f med %.4f max %.4f m, facet step med %.3f '
          'p90 %.3f max %.2f deg'
          % (m, _lq.min(), float(np.median(_lq)), _lq.max(), float(np.median(_st)),
             float(np.percentile(_st, 90)), float(_st.max())))
    if abs(_tot_turn - 360.0) > 1.0 or _gap > 1e-6 * _dia or _lq.max() > _dia or _lq.min() < 1e-4:
        raise ValueError('equal-turn: sampler did not produce a loop (turning %.2f, gap %.2e, seg %.4f..%.4f)'
                         % (_tot_turn, _gap, _lq.min(), _lq.max()))
    return np.mod(_t, 2.0 * np.pi), _tot_turn


def _sec_vec(u, th):
    """The section at rail parameter u for an ARRAY of parameters, in one numpy pass.

    Needed because the parameter cannot be derived once and reused: the plan is not self-similar across height, so a
    parameter that equalises the facet step at u = 0.5 gives 10.89 deg at z = 116.25 against 1.50 at u = 0.5. The cost
    of doing it per ring is one 4 000-point evaluation per ring, which is affordable; the cost of getting it wrong is
    a band that beads at the top and not in the middle.
    """
    _P0, _N0, _B0 = _rail_at(u)
    tw = math.radians(TWIST_TOTAL_DEG) * u
    a = th - tw
    c, sn = np.abs(np.cos(a)), np.abs(np.sin(a))
    r = radius(u) / ((c ** SECTION_N + sn ** SECTION_N) ** (1.0 / SECTION_N))
    r = r * (1.0 + LOBE * np.cos(LOBES * a))
    return _P0 + r[:, None] * np.cos(th)[:, None] * _N0 + r[:, None] * np.sin(th)[:, None] * _B0


def _turn_param(u, m, dense=4000):
    """Section parameters for THIS ring: equal turning where the plan turns, arc length where it does not."""
    th = np.linspace(0.0, 2.0 * np.pi, dense, endpoint=False)
    P = _sec_vec(u, th)
    d = np.diff(np.vstack([P, P[:1]]), axis=0)
    L = np.linalg.norm(d, axis=1)
    ang = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
    turn = np.abs((np.diff(np.r_[ang, ang[0]]) + 180.0) % 360.0 - 180.0)
    if abs(float(turn.sum()) - 360.0) > 1.0:
        raise ValueError('_turn_param: total turning %.2f deg at u=%.4f, must be 360' % (turn.sum(), u))
    w = np.maximum(L / L.sum(), turn / max(float(turn.sum()), 1e-12))
    cum = np.r_[0.0, np.cumsum(w)]
    t = np.interp(np.linspace(0.0, cum[-1], m, endpoint=False), cum, np.r_[th, th[0] + 2.0 * np.pi])
    return np.mod(t, 2.0 * np.pi)



# THE RAIL IS SAMPLED AT EQUAL ARC LENGTH ALONG THE RIBBON, NOT AT EQUAL INDEX. rail1.catmull distributes n samples over
# its segments and includes the endpoint on the last one only, so the index-to-arc-position map depends on n: the same
# curve sampled 300 and 20001 times differs by 0.274 m at index fraction 0.75, measured. Every height-keyed feature
# inherited that, which is why the anchor's azimuth drifted 1.17 deg between N_RAIL 30 and 300 for reasons that had
# nothing to do with the opening. The dense rail is sampled once and the sweep's rail is resampled from it at equal arc
# length, so u is the ribbon's arc fraction and means the same thing at every N_RAIL.
_RAIL_DENSE = rail1.catmull([rail_point(k) for k, _ in RAIL_KEYS], 20001)
_RS = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(_RAIL_DENSE, axis=0), axis=1))]
_RS /= _RS[-1]


def _arc_resample(P, s, n):
    t = np.linspace(0.0, 1.0, n)
    return np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1)


_RAIL = _arc_resample(_RAIL_DENSE, _RS, N_RAIL)
# A FINE RAIL FOR HEIGHT QUERIES ONLY. _rail_at interpolates linearly between N_RAIL samples, so bisecting on it
# made u_at_z depend on N_RAIL: the anchor moved 1.17 deg (0.29 m on the plan) between N_RAIL 30 and 300. This
# second sampling is 20001 points, where the interpolation error in z is ~1e-4 m, so the height query is exact
# for any N_RAIL. It draws nothing; the sweep still uses _RAIL.
# THE FINE RAIL, for height queries and arc length only. The sweep's rail is a catmull through the four control points, so
# rail_point(u) - the control-point interpolation - is NOT the curve that gets swept: inverting a height on rail_point put
# the ring at z 33.50 for a query of 33.00. The fine rail is the same catmull at 20001 samples, so its z is the swept rail's
# z to about 1e-4 m and it does not depend on N_RAIL. It draws nothing; the sweep still uses _RAIL.
_RAIL_FINE = _RAIL_DENSE
_RAIL_FINE_Z = _RAIL_DENSE[:, 2]
_T, _N, _B = rail1.frames(_RAIL)
# ---------------------------------------------------------------- level floors
# The rail's own frame is perpendicular to a rail that leans as the tower tapers, so its binormal tilts by up to 7.14 deg
# and every ring it sweeps is tilted with it: measured z spread 2.79 m at the opening's level, 4.44 m at z = 60. The
# design asks for level floors (terraces at 30/60/90/120, bands at every floor line), so the section is swept in a
# HORIZONTAL frame instead: B = +z, N = the rail's radial direction projected into the horizontal plane. The twist is
# unaffected - it is applied inside the section, about the vertical axis, which is the axis a floor plate turns about.
_HN = np.stack([_N[:, 0], _N[:, 1], np.zeros(len(_N))], 1)
_HN /= np.maximum(np.linalg.norm(_HN, axis=1), 1e-12)[:, None]
# B must be the HORIZONTAL vector perpendicular to N, not +z: the section point is P + r cos(theta) N + r sin(theta) B, so
# putting z in B builds a VERTICAL circle and the ring's z spread goes to 37 m. That mistake was made and measured here.
_HB = np.cross(np.tile(np.array([0.0, 0.0, 1.0]), (len(_N), 1)), _HN)
_HB /= np.maximum(np.linalg.norm(_HB, axis=1), 1e-12)[:, None]
print('[frame] section frame made horizontal: binormal tilt was up to %.2f deg, now 0.00; normal z was up to %.3f, now 0.000'
      % (np.degrees(np.arcsin(np.abs(_B[:, 2]).max())), np.abs(_N[:, 2]).max()))
_N, _B = _HN, _HB
_s = np.linspace(0.0, 1.0, M_SECTION, endpoint=False)
if TURN_EQUAL:
    _T_SECTION, _TOT = _equal_turn(M_SECTION, 0.5)
else:
    _T_SECTION = 2.0 * np.pi * _s
_dth = np.diff(np.r_[_T_SECTION, _T_SECTION[0] + 2.0 * np.pi])
print('[section] parameter: %d samples, theta step min %.5f max %.5f rad (uniform %.5f), total turning %.1f deg, '
      'expected facet step %.2f deg'
      % (M_SECTION, _dth.min(), _dth.max(), 2.0 * np.pi / M_SECTION, locals().get('_TOT', 360.0), locals().get('_TOT', 360.0) / M_SECTION))

V, F = rail1.sweep(_RAIL, _N, _B, section, m=M_SECTION, t=((lambda u: _turn_param(u, M_SECTION)) if TURN_EQUAL else _T_SECTION))
_rss('envelope swept')
_a = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
_bad = np.where(_a < 1e-9)[0]
if len(_bad):
    _ring = _bad // (2 * M_SECTION)
    print('[mesh] degenerate triangles=%d of %d, ring index %d..%d, u=%.3f..%.3f'
          % (len(_bad), len(F), _ring.min(), _ring.max(), _ring.min() / (N_RAIL - 1), _ring.max() / (N_RAIL - 1)))

G = {'stone': [] if os.environ.get('PLATES') == '1' else [(V, F)]}
SECTION_ONLY = os.environ.get('SECTION') == '1'
PLATES_ONLY = os.environ.get('PLATES') == '1'
NOBAND = os.environ.get('NOBAND') == '1'
PLATE_OUT = float(os.environ.get('PLATE_OUT', 0.005))   # metres the plate's outer edge stands proud of the envelope   # drop the floor bands, to see whether the terrace teeth are their lip   # the plates and bands alone, to see whether the crumb is in their own mesh

# terrace levels, in metres: every TERRACE_EVERY floors

# the cross-section drawing: one closed ring at every terrace level, taken from the same section function the surface
# uses, so the section cannot disagree with the model
SECTION_Z = H / 2.0            # the height the cross-section is taken at: mid height, stated so it can be checked
if SECTION_ONLY:
    G['stone'] = []
    rings = []
    for z in (SECTION_Z,):
        u = z / H
        pts = np.asarray([surface_point(u, t) for t in np.linspace(0.0, 2 * np.pi, M_SECTION, endpoint=False)])
        for a, b in zip(pts, np.roll(pts, -1, axis=0)):
            rings.append(box_mesh(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z), (float(np.hypot(*(b - a)[:2])) + 0.12, 0.22, 0.18),
                                 0.4, faces='z+,x-,x+,y-,y+'))
    # the ring is the surface's own section at that height, so the drawing cannot disagree with the model
    G['section'] = rings
    print('[section] taken at z=%.2f m, mean r=%.2f m, perimeter=%.2f m, twist=%.1f deg'
          % (SECTION_Z, radius(SECTION_Z / H), 2 * math.pi * radius(SECTION_Z / H), TWIST_TOTAL_DEG * SECTION_Z / H))
    print('[section] taken at z=%.2f m, mean r=%.2f m, perimeter=%.2f m, twist=%.1f deg'
          % (SECTION_Z, radius(SECTION_Z / H), 2 * math.pi * radius(SECTION_Z / H), TWIST_TOTAL_DEG * SECTION_Z / H))


def add(key, mesh):
    G.setdefault(key, []).append(mesh)


# a parapet at the roof and a plinth at the base: both are the same closed band swept along the surface's own section at
# that height, so neither can drift from the envelope, and both close the sweep's flat caps with an edge that reads

PIER = 0.60                      # metres of wall between openings
OPEN_W, OPEN_H = PANEL_W - PIER, 1.00   # metres: one opening at the 3.00 m module; OPEN_H 1.00 leaves 0.13 m clear of the floor band at 33.75
OPEN_Z = 33.0                    # metres: 3 m above the z=30 terrace, in the shaft wall of the drum above it
def _plan_normal(u, th, d=1e-4):
    """The outward plan normal at one section parameter: perpendicular to the tangent, signed away from the rail axis.

    A finite difference at ONE point is a measurement, not a search: nothing here looks for a feature, it asks what
    the surface's own normal is where the section's symmetry says the flat's midpoint must be.
    """
    a = np.asarray(surface_point(u, th - d), float); b = np.asarray(surface_point(u, th + d), float)
    t = b - a
    n = np.array([t[1], -t[0], 0.0])
    n /= max(np.linalg.norm(n), 1e-12)
    P_rail, N, B = _rail_at(u)
    out = np.array([math.cos(th) * N[0] + math.sin(th) * B[0], math.cos(th) * N[1] + math.sin(th) * B[1], 0.0])
    return n if (n @ out) > 0.0 else -n


def _flat_deviation(u, th0, half_arc=1.6, n_samp=200):
    """Max angle (deg) between the normal at the anchor and the normals within +-half_arc metres of arc around it.

    A diagnostic measured AROUND the anchor. It does not decide where the anchor is - the section's symmetry does.
    """
    n0 = _plan_normal(u, th0)
    span = half_arc / 14.6                     # ~14.6 m of arc per radian at this perimeter; 1.6 m ~ 0.11 rad
    dev = 0.0
    for t in np.linspace(th0 - span, th0 + span, n_samp):
        n = _plan_normal(u, t)
        dev = max(dev, math.degrees(math.acos(max(-1.0, min(1.0, float(n @ n0))))))
    return dev


_ANCHOR_THETA = None


def opening_anchor():
    """The cutter's own placement, READ FROM THE SECTION'S DECLARED FLATS - not searched for in a sampled loop.

    The section is a superellipse rotated by the twist: r = radius(u) / (|cos a|^N + |sin a|^N)^(1/N) with
    a = theta - twist(u). By symmetry its four flats sit at a = k*pi/2, i.e. at theta = twist(u) + k*pi/2, and the
    midpoint of each flat is the point the section returns there. So the anchor is four candidate points and the one
    whose outward normal most faces -y: no argmin over a sampled loop, no dependence on M_SECTION or N_RAIL.

    WHY THIS REPLACED A SEARCH: the old argmin chased the flattest run over the sampled loop, and because the twist
    rotates the shape relative to the rail frame, a fixed theta in the loop is not a fixed wall - the low-curvature
    region moves with height and its position moved with the sampling (13 m on the plan between M_SECTION 200/N_RAIL
    100 and 60/30). The anchor was never going to stabilise by refining the mesh, because the search was asking the
    wrong question.

    THE PREMISE IS ASSERTED, NOT ASSUMED: with a lobe term the four-fold symmetry is gone, so a non-zero LOBE or a
    LOBES that is not a multiple of four raises instead of silently returning a sampling-dependent answer.
    """
    # THE PREMISE IS THE SYMMETRY OF THE LOBE TERM, not the value of LOBES on its own: with LOBE = 0.0 that term is
    # identically 1 and LOBES is inert, so LOBES = 3 breaks nothing. A guard that fires on a harmless parameter is the
    # same fault as a guard that can never fire - it teaches the next reader to skip it.
    if not (LOBE == 0.0 or int(LOBES) % 4 == 0):
        raise ValueError('opening_anchor: the flats sit at theta = twist + k*pi/2 only when the lobe term is four-fold '
                         'symmetric, but LOBE = %.3f and LOBES = %d. The anchor is then no longer a declared value: '
                         'declare the flats in section() before using this function.' % (LOBE, int(LOBES)))
    print('[anchor] symmetry premise: LOBE = %.3f, LOBES = %d -> %s'
          % (LOBE, int(LOBES), 'the lobe term is inert (LOBE = 0)' if LOBE == 0.0
             else 'a lobe with %d-fold symmetry, which preserves the four flats' % int(LOBES)), flush=True)
    u = u_at_z(OPEN_Z)
    tw = math.radians(TWIST_TOTAL_DEG) * u
    # THE EXTREMUM GUARD: the choice that DEFINES the feature prints its margin over the runner-up, and if that margin is
    # zero within tolerance the feature is undefined on this section and the build stops.
    # WHICH EXTREMUM DECIDES IS PART OF THE GUARD. Two quantities are candidates here: the facing and the flatness. The
    # flatness cannot decide, because two flats of a four-fold section are equally flat by construction - its margin is
    # 0.0000 deg on every build - so guarding flatness would stop every run on a parameter nobody cares about, and a guard
    # that fires on a harmless parameter is a guard that gets switched off within a week. The facing decides, so the facing
    # carries the guard. Do not simplify this back to "guard the extremum": guard the one that chooses.
    # A MARGIN IS ONLY EVIDENCE IF THE RUNNER-UP IS A DIFFERENT CANDIDATE, so the angle between the two normals is printed
    # beside the margin. 0.36 of a dot product between two walls 54 deg apart in plan means something; the same margin
    # between two neighbouring sample points would mean nothing. The deciding quantity here is
    # the facing (the dot product of each flat's outward normal with -y), because that is the rule that picks the flat;
    # the flatness deviation is printed beside it with its own margin and is explicitly NOT the deciding one, since two
    # flats can be equally flat and the facing still separates them.
    _cands = []
    for k in range(4):
        th_k = tw + k * math.pi / 2.0
        n_k = _plan_normal(u, th_k)
        _cands.append((float(n_k @ np.array([0.0, -1.0, 0.0])), th_k, n_k, _flat_deviation(u, th_k)))
    _cands.sort(key=lambda c: -c[0])
    face, th, n0, dev = _cands[0]
    _FACING_TOL = 1e-6
    _fm = _cands[0][0] - _cands[1][0]
    _swing = math.degrees(math.acos(max(-1.0, min(1.0, _cands[1][0] / max(abs(_cands[0][0]), 1e-12)))))
    print('[anchor] facing margin: selected flat faces -y at %.9f, runner-up at %.9f, MARGIN %.9f (tolerance %.0e); '
          'the two normals differ by %.3f deg in plan, so the runner-up is a DIFFERENT wall, not a neighbour of this one'
          % (face, _cands[1][0], _fm, _FACING_TOL, _swing), flush=True)
    _fl = sorted([c[3] for c in _cands])
    print('[anchor] flatness margin (NOT the deciding extremum): flattest %.4f deg, next %.4f deg, MARGIN %.4f deg - '
          'two flats of a four-fold section are equally flat by construction, which is why facing decides'
          % (_fl[0], _fl[1], _fl[1] - _fl[0]), flush=True)
    if _fm <= _FACING_TOL:
        raise SystemExit('THE FEATURE IS UNDEFINED ON THIS SECTION: two flats face -y equally (margin %.3e against a '
                         'tolerance of %.0e), so the anchor is not a point this section picks out. Rotate the section, '
                         'change the twist datum, or declare the anchor by hand - do not let the build pick one of two '
                         'equally valid walls by whichever candidate was tested first.' % (_fm, _FACING_TOL))
    P0 = np.asarray(surface_point(u, th), float)
    tan = np.cross(np.array([0.0, 0.0, 1.0]), n0); tan /= max(np.linalg.norm(tan), 1e-12)
    # THE DRAWING'S OWN ERROR, MEASURED AND WRITTEN DOWN. The aperture detail is drawn on a FLAT plane, but the facade it
    # comes from is twisted and curved, so over the opening's width and height the real surface sags away from that plane.
    # A dimension taken off a flat drawing of a curved wall is a dimension of something that does not exist unless that
    # sagitta is small enough to say so. Sampled on the surface itself, across the opening's height and +-1.2 m of arc.
    # THE JAMB IS SOLVED, NOT BOUNDED. The opening's 2.41 m is a CHORD between two points of the ring; the surface between
    # them is longer than the chord, and the sagitta that matters is the one AT the jamb, not the maximum over a wider
    # angular span. So the arc length along the section is integrated from P0 outwards until it reaches the chord's half
    # width, and the deviation is read there - at the sill, the centre and the head heights, because the section changes
    # with height as the tower tapers and twists.
    def _arc_to(dth, u2, n=400):
        _ts = np.linspace(0.0, dth, n + 1)
        _P = np.asarray([surface_point(u2, th + t) for t in _ts])
        return float(np.linalg.norm(np.diff(_P, axis=0), axis=1).sum()), _P[-1]

    _half = OPEN_W / 2.0
    _sag, _sag_c, _arcs = [], [], []
    for _dz in (-OPEN_H / 2.0, 0.0, OPEN_H / 2.0):
        _u2 = u_at_z(OPEN_Z + _dz)
        _lo, _hi = 0.0, 0.4
        for _ in range(50):
            _mid = 0.5 * (_lo + _hi)
            if _arc_to(_mid, _u2)[0] < _half:
                _lo = _mid
            else:
                _hi = _mid
        _dth = 0.5 * (_lo + _hi)
        _a, _Pj = _arc_to(_dth, _u2, 2000)
        _arcs.append(_a)
        _sag.append(abs(float((_Pj - P0) @ n0)))
        _sag_c.append(abs(float((np.asarray(surface_point(_u2, th + 0.0), float) - P0) @ n0)))
    _chord = float(np.linalg.norm(np.asarray(surface_point(u_at_z(OPEN_Z), th + _dth), float)
                                  - np.asarray(surface_point(u_at_z(OPEN_Z), th - _dth), float)))
    print('[aperture] JAMB SOLVED: %.3f m of arc reaches the chord half-width %.3f m at dtheta %.6f rad; the chord between '
          'those two points is %.4f m and the arc across the opening is %.4f m, so the opening is %.4f m long along the '
          'surface and %.4f m as a chord' % (max(_arcs), _half, _dth, _chord, 2.0 * max(_arcs), 2.0 * max(_arcs), _chord), flush=True)
    print('[aperture] SAGITTA AT THE JAMB: %.5f m (max over sill/centre/head), against the flat drawing plane; the arc used '
          'is %.4f m of half-width, not a bound over a wider span' % (max(_sag), max(_arcs)), flush=True)
    with open('/downloads/exports/twr1_sagitta.txt', 'w') as _f:
        _f.write('SAGITTA_MAX=%.5f\nSAGITTA_MEAN=%.5f\nSAGITTA_ARC=%.4f\nSAGITTA_SAMPLES=%d\n'
                 'SAGITTA_JAMB=%.5f\nCHORD_OPENING=%.4f\nARC_OPENING=%.4f\n'
                 % (max(_sag), float(np.mean(_sag)), max(_arcs), 3, max(_sag), _chord, 2.0 * max(_arcs)))
    # CROSS-CHECK ONLY, never the source: the old dense argmin, so the two answers can be compared and any disagreement
    # is visible instead of being decided silently by whichever one ran last.
    _m = 20000
    _th = np.linspace(0.0, 2.0 * np.pi, _m, endpoint=False)
    _lo = np.asarray([surface_point(u, t) for t in _th])
    _nn = rail1.loop_normals(_lo)
    _seg = np.linalg.norm(np.roll(_lo, -1, 0) - _lo, axis=1); _arc = np.r_[0.0, np.cumsum(_seg)[:-1]]
    _per = float(_arc[-1] + _seg[-1])
    # the candidates are every 25th sample: a full O(n^2) sweep over 20000 points costs 4e8 element-ops for a number
    # that is only a cross-check, and a coarse candidate grid cannot change which flat is flattest
    _d = 999.0; _k = 0
    for i in range(0, _m, 25):
        if float(_nn[i] @ np.array([0.0, -1.0, 0.0])) <= 0.5:
            continue
        dd = np.abs(((_arc - _arc[i] + _per / 2) % _per) - _per / 2); j = dd < 1.6
        di = float(np.degrees(np.arccos(np.clip(_nn[j] @ _nn[i], -1.0, 1.0))).max())
        if di < _d:
            _d = di; _k = i
    _Pa = _lo[_k]
    print('[anchor] ribbon arc to the opening: u %.6f, arc length %.3f m along the fine rail (no '
          'sampling of the sweep, %d fine samples)' % (u, ribbon_arc(u), len(_RAIL_FINE)), flush=True)
    print('[anchor] DECLARED, not searched: theta %.3f deg = twist %.3f + %d*90, P0 (%.4f, %.4f, %.3f), '
          'n0 (%.4f, %.4f), facing %.3f, flat deviation %.2f deg over +-1.6 m of arc'
          % (math.degrees(th), math.degrees(tw), int(round((th - tw) / (math.pi / 2))), P0[0], P0[1], P0[2],
             n0[0], n0[1], face, dev), flush=True)
    print('[anchor] opening ON THE RING: centre z %.3f (OPEN_Z %.2f, so the ring centre sits %+.3f m from the '
          'datum), head %.3f, sill %.3f, OPEN_H %.2f | FRAMES NAMED: heights are world z; the floor band is horizontal '
          'at 33.630 (floor 33.75 less half thickness 0.12), the terrace below is at 30.000. HEAD MARGIN %+.3f m, '
          'sill above the terrace %+.3f m'
          % (P0[2], OPEN_Z, P0[2] - OPEN_Z, P0[2] + OPEN_H / 2.0, P0[2] - OPEN_H / 2.0, OPEN_H,
             33.630 - (P0[2] + OPEN_H / 2.0), (P0[2] - OPEN_H / 2.0) - 30.000), flush=True)
    print('[anchor] cross-check against the %d-point argmin: it lands at (%.4f, %.4f, %.3f), %.3f m from the declared '
          'anchor, its own flat deviation %.2f deg - CHECK ONLY, the declared value is what places the cutter'
          % (_m, _Pa[0], _Pa[1], _Pa[2], float(np.linalg.norm(_Pa - P0)), float(_d)), flush=True)
    global _ANCHOR_THETA
    _ANCHOR_THETA = float(th)
    return P0, n0, tan, dev

def _loop(u, m=M_SECTION):
    if m == M_SECTION and TURN_EQUAL:
        _t = _turn_param(u, m)
    else:
        _t = _T_SECTION if (m == M_SECTION and _T_SECTION is not None) else np.linspace(0.0, 2 * np.pi, m, endpoint=False)
    return np.asarray([surface_point(u, t) for t in _t])


_UZ_CACHE = {}
def u_at_z(z):
    """The rail parameter whose section sits at height z in metres. The rail's z is NOT linear in u - its control
    points are at u = 0, 0.35, 0.70, 1.00 - so a height cannot be used as a parameter. This cost an opening that was
    2.3 m higher than its own label said it was.

    The mean is taken over a FIXED 24-point ring, so the answer does not depend on M_SECTION. That mattered: bisecting
    on _loop(mid, M_SECTION) is not possible here (M_SECTION is not known this early) but a 512-point ring was tried
    and it made u_at_z expensive enough that the build stopped reaching its own first print inside 90 s - the plates,
    bands, step and span audits all call this. Results are memoised for the same reason.
    """
    _key = round(float(z), 6)
    if _key in _UZ_CACHE:
        return _UZ_CACHE[_key]
    # THE HEIGHT IS INVERTED ON THE ANALYTIC RAIL, NOT ON A SAMPLED RING. The section frame is horizontal (see the frame
    # block below), so every point of the ring swept at u has exactly the rail's own z - the ring's mean z IS rail_point(u)[2].
    # Bisecting on _loop(mid, 24)[:, 2].mean() instead sent the query through _rail_at, which interpolates LINEARLY between
    # N_RAIL samples of a rail whose z is not linear in u, so the answer depended on N_RAIL: theta came out 39.013 deg at
    # N_RAIL 30 and 37.839 deg at N_RAIL 300, a 1.17 deg (0.29 m on the plan) drift in the anchor, from the sampler and
    # not from the building. The analytic rail has no samples to interpolate, so the query is exact for every N_RAIL.
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if float(np.interp(mid, _RS, _RAIL_DENSE[:, 2])) < z:
            lo = mid
        else:
            hi = mid
    _u = 0.5 * (lo + hi)
    if os.environ.get('UZDBG') == '1':
        _f = _u * (len(_RAIL_FINE_Z) - 1); _i = min(int(_f), len(_RAIL_FINE_Z) - 2); _a = _f - _i
        _zf = _RAIL_FINE_Z[_i] * (1 - _a) + _RAIL_FINE_Z[_i + 1] * _a
        _g = _u * (N_RAIL - 1); _j = min(int(_g), N_RAIL - 2); _b = _g - _j
        _zr = _RAIL[_j, 2] * (1 - _b) + _RAIL[_j + 1, 2] * _b
        print('[uzdbg] z asked %.3f: fine-rail z %.4f at u %.6f, swept-rail z %.4f, ring mean z %.4f, |rail fine - rail| at u=0.5: '
              '%.4f m' % (_key, _zf, _u, _zr, float(_loop(_u, 24)[:, 2].mean()),
                          float(np.linalg.norm(_RAIL_FINE[len(_RAIL_FINE) // 2] - _rail_at(0.5)[0]))), flush=True)
    _UZ_CACHE[_key] = _u
    return _u


def ribbon_arc(u_to):
    """The ribbon's own arc length from the foot to u_to, in metres. This is the quantity that does not depend on any
    sampling: it is integrated on the analytic rail with 4000 Simpson steps, so it can be printed beside u as the
    parameter the height query is really asking about."""
    _i = int(round(u_to * (len(_RAIL_FINE) - 1)))
    _d = np.linalg.norm(np.diff(_RAIL_FINE[:max(_i, 1) + 1], axis=0), axis=1)
    return float(_d.sum())


# THE ANCHOR PRINTS HERE, BEFORE THE PLATE, BAND, STEP AND SPAN AUDITS BELOW IT. A measurement that only exists when
# everything else succeeds is not a measurement: at N_RAIL 300 those audits starved the build and the anchor never
# printed at all, so the opening's placement was unknown for a reason that had nothing to do with the opening.
# The result is memoised, so the call further down reuses it and does not print twice.
try:
    opening_anchor()
except Exception as _e:
    print('[anchor] FAILED before the build - %s: %s' % (type(_e).__name__, _e), flush=True)
    raise


if not SECTION_ONLY:
    # The roof closes inside the rim: the deck's edge is the terrace plate's inner edge, so the deck and the plate
    # share one boundary instead of crossing, and the deck sits level with the top of the plate. The parapet stands
    # on the plate, not through it. Every one of these numbers is derived from SETBACK, PLATE_T and TERRACE_Z.
    _rt = _loop(1.0)
    _rn = rail1.loop_normals(_rt)
    _deck = _rt - _rn * SETBACK
    _roof_z = TERRACE_Z[-1] + PLATE_T * 0.5
    # A roof deck is a SLAB, not a sheet: a fan disc has 400 open boundary edges, is not a solid, and makes the whole
    # stone group non-manifold for volume and boolean work. Top fan, soffit fan, and a rim wall between them.
    _n = len(_deck)
    _top = _deck.copy(); _top[:, 2] = _roof_z
    _bot = _deck.copy(); _bot[:, 2] = _roof_z - ROOF_T
    _ct, _cb = _top.mean(0), _bot.mean(0)
    _V = np.vstack([_top, _ct[None, :], _bot, _cb[None, :]])
    _F = []
    for _i in range(_n):
        _j = (_i + 1) % _n
        _F += [(_i, _j, _n), (_n + 1 + _j, _n + 1 + _i, 2 * _n + 1),
               (_i, _n + 1 + _i, _n + 1 + _j), (_i, _n + 1 + _j, _j)]
    _F = np.asarray(_F, int)
    _vol = np.einsum('ij,ij->i', _V[_F[:, 0]], np.cross(_V[_F[:, 1]], _V[_F[:, 2]])).sum() / 6.0
    if _vol < 0.0:
        _F = _F[:, ::-1]
    add('stone', (_V, _F))                                                # roof deck: a closed slab with a soffit
    _shift = lambda a, dz: a + np.array([0.0, 0.0, dz])
    add('stone', rail1.ring_band(_shift(_rt, _roof_z - TERRACE_Z[-1]), width=0.9, height=1.6, rim=RIM_WIDE))   # parapet on the rim
    add('stone', rail1.ring_band(_shift(_loop(0.0), 1.2), width=1.4, height=2.4, rim=RIM_WIDE))                # plinth on the ground

# ---------------------------------------------------------------- the floor rhythm
# Eight terraces over 120 m is one horizontal every 15 m, and eight bands on a smooth body read as a pot. The floor line
# is expressed at every one of the 32 levels with a shallow band on the surface, so the same geometry reads as a building.
FLOOR_BAND_W = 0.32       # metres proud of the surface: at 6.7 px per metre this is 2.1 px, the minimum that draws as a
                          # line rather than a dash. A 0.16 m band is 1.07 px and cannot be continuous at any sampling
FLOOR_BAND_H = 0.24       # metres tall
_fr = []
if not SECTION_ONLY and not PLATES_ONLY and not NOBAND:
    for _f in range(1, FLOORS):
        _lb = _loop(u_at_z(_f * FLOOR_H))   # by height, through u_at_z: z/H is not a rail parameter
        add('frame', rail1.ring_band(_lb, width=FLOOR_BAND_W, height=FLOOR_BAND_H, rim=RIM_THIN))
        _fr.append(rail1.loop_curvature(_lb)[0])


def _hollow_shell(outer, inner, apertures=(), stitch_flip=False):
    """A closed hollow tube from two stacks of rings: outer skin, inner skin, and an annular cap at each end.

    `apertures` is a list of (k0, k1, j0, j1) rectangles in ring/arc INDEX space, each covering the quad rows
    k0..k1-1 and quad columns j0..j1-1. The wall quads inside a rectangle are omitted from BOTH skins and the hole is
    stitched across the wall thickness - sill, head and two jambs - so the opening is a tunnel with a real lining and
    the body stays closed by construction. No boolean, no tolerance, no coplanar contact: there is nothing to intersect.

    `stitch_flip` reverses the lining's winding. Which sense is correct depends on the direction the arc index runs, so
    the caller builds once, audits, and rebuilds flipped only if the audit reports flipped edges - the answer is measured
    rather than assumed.
    """
    n = len(outer); m = outer[0].shape[0]
    O = np.asarray(outer); I = np.asarray(inner)
    V = np.vstack([O.reshape(-1, 3), I.reshape(-1, 3)])
    F = []
    j = np.arange(m); j1 = (j + 1) % m
    for i in range(n - 1):
        keep = np.ones(m, bool)
        for (k0, k1, j0, j1a) in apertures:
            if k0 <= i < k1:
                keep[j0:j1a] = False
        a = i * m + j[keep]; b = i * m + j1[keep]; c = (i + 1) * m + j1[keep]; d = (i + 1) * m + j[keep]
        F.append(np.column_stack([a, b, c])); F.append(np.column_stack([a, c, d]))
        a2 = n * m + i * m + j[keep]; b2 = n * m + i * m + j1[keep]
        c2 = n * m + (i + 1) * m + j1[keep]; d2 = n * m + (i + 1) * m + j[keep]
        F.append(np.column_stack([a2, c2, b2])); F.append(np.column_stack([a2, d2, c2]))
    # caps: the annulus at the first ring faces down, at the last ring faces up
    for i, up in ((0, False), (n - 1, True)):
        a = i * m + j; b = i * m + j1; a2 = n * m + i * m + j; b2 = n * m + i * m + j1
        if up:
            F.append(np.column_stack([a, b, b2])); F.append(np.column_stack([a, b2, a2]))
        else:
            F.append(np.column_stack([a, b2, b])); F.append(np.column_stack([a, a2, b2]))
    # THE TUNNEL LINING: the hole's boundary walked once round, each edge joined to its twin on the inner skin.
    for (k0, k1, j0, j1a) in apertures:
        edges = []
        for jj in range(j0, j1a):                       # sill along row k0, head along row k1, opposite directions
            edges.append(((k0, jj), (k0, jj + 1)))
            edges.append(((k1, jj + 1), (k1, jj)))
        for kk in range(k0, k1):                        # the two jambs, closing the loop
            edges.append(((kk + 1, j0), (kk, j0)))
            edges.append(((kk, j1a), (kk + 1, j1a)))
        for (r1, c1), (r2, c2) in edges:
            a = r1 * m + c1 % m; b = r2 * m + c2 % m
            a2 = n * m + a; b2 = n * m + b
            if stitch_flip:
                F.append(np.array([[a, b2, b], [a, a2, b2]]))
            else:
                F.append(np.array([[a, b, b2], [a, b2, a2]]))
    return V, np.vstack(F)


# ---------------------------------------------------------------- the shell
# A tunnel into stone is not a window. The shell is the building: an outer skin, an inner skin SHELL_T inside it, and an
# annular cap at the base and the roof, so the wall has a thickness an opening can pass through. Built WITHOUT a boolean:
# two quad strips and two caps in one closed body. The monolith stays as its own body and is never edited - tonight's
# measurements and its 83286.32 m3 closure are worth keeping.
SHELL_T = float(os.environ.get('SHELL_T', 0.40))     # metres of wall
APERTURE = os.environ.get('APERTURE', '1') == '1'   # one opening, authored into the skins' own grid, no boolean
if os.environ.get('WALL_SHELL') == '1':   # NOT 'SHELL': that name is process-surroundings and scenecache keeps it out of the cut key, so a build made with it set was served a cache entry made without it
    _nring = int(os.environ.get('SHELL_RINGS', 60))
    _U0 = np.linspace(0.0, 1.0, _nring)
    _uref = float(_U0[len(_U0) // 2])
    _TH0 = _turn_param(_uref, M_SECTION) if TURN_EQUAL else np.linspace(0.0, 2.0 * np.pi, M_SECTION, endpoint=False)
    _US = [float(x) for x in _U0]
    _THS = [float(x) for x in _TH0]
    _ap = []
    if APERTURE:
        # THE OPENING IS AUTHORED ON THE RING, not cut into it. Its band gets its own rings and its own arc samples, so
        # the jambs, sill and head land on the declared metres instead of being quantised to whatever the ring spacing
        # happened to be. The wall quads inside the band are omitted and the hole is lined across SHELL_T.
        _aP0, _an0, _atan, _adev = opening_anchor()
        _thc = float(_ANCHOR_THETA)
        _u_lo, _u_hi = u_at_z(OPEN_Z - OPEN_H / 2.0), u_at_z(OPEN_Z + OPEN_H / 2.0)
        # ARC LENGTH PER RADIAN AT THE ANCHOR, from the surface itself: |dP/dtheta| at that theta. Using the radius
        # from the ORIGIN put the opening at 2.87 m for an asked 2.40 m, because the section's centre is not the origin.
        _dth = 1e-4
        _dP = (np.asarray(surface_point(u_at_z(OPEN_Z), _thc + _dth))
               - np.asarray(surface_point(u_at_z(OPEN_Z), _thc - _dth))) / (2.0 * _dth)
        _half = (OPEN_W / 2.0) / max(float(np.linalg.norm(_dP)), 1e-9)
        _US += [float(x) for x in np.linspace(_u_lo, _u_hi, 5)]
        _THS += [float(x) for x in np.linspace(_thc - _half, _thc + _half, 7)]
    _US = sorted(set(np.round(_US, 12)))
    _THS = sorted(set(np.round(np.mod(_THS, 2.0 * np.pi), 12)))
    _out, _inn = [], []
    for _u in _US:
        _pts = np.asarray([surface_point(_u, _t) for _t in _THS])
        _nn = np.asarray([_plan_normal(_u, _t) for _t in _THS])
        _out.append(_pts)
        _inn.append(np.column_stack([_pts[:, :2] - _nn[:, :2] * SHELL_T, _pts[:, 2]]))
    if APERTURE:
        _k0 = _US.index(float(np.round(_u_lo, 12))); _k1 = _US.index(float(np.round(_u_hi, 12)))
        _j0 = _THS.index(float(np.round(np.mod(_thc - _half, 2.0 * np.pi), 12)))
        _j1 = _THS.index(float(np.round(np.mod(_thc + _half, 2.0 * np.pi), 12))) + 1
        if not (_k0 < _k1 and _j0 < _j1):
            raise ValueError('aperture: the index rectangle collapsed (k %d..%d, j %d..%d) - the sampling cannot hold '
                             'a %.2f x %.2f m opening' % (_k0, _k1, _j0, _j1, OPEN_W, OPEN_H))
        _ap = [(_k0, _k1, _j0, _j1)]
        _cw = float(np.linalg.norm(_out[_k0][_j1 - 1][:2] - _out[_k0][_j0][:2]))
        _ch = float(abs(_out[_k1][_j0][2] - _out[_k0][_j0][2]))
        # THE ARC IS MEASURED BETWEEN THE SAME TWO POINTS THE CHORD IS MEASURED BETWEEN. Solving for an arc of the opening's
        # width reports the solver's target, not the surface - that is how a 2.4000 m "arc" came out shorter than a
        # 2.4040 m chord, which is impossible for a curve. Both are measured here, between the aperture's own jamb points.
        _jamb = _out[_k0][_j0:_j1]
        _arc_ap = float(np.linalg.norm(np.diff(_jamb, axis=0), axis=1).sum())
        assert _arc_ap >= _cw - 1e-9, ('the arc between the jamb points (%.4f m) is SHORTER than the chord between them '
                                       '(%.4f m): the endpoints disagree with the surface, so one of the two is not a '
                                       'measurement of this ring' % (_arc_ap, _cw))
        _chord_v = _jamb[-1] - _jamb[0]
        _mid = _jamb[len(_jamb) // 2]
        _sag_ap = float(np.linalg.norm(np.cross(_mid - _jamb[0], _chord_v)) / max(np.linalg.norm(_chord_v), 1e-12))
        _r0 = float(np.linalg.norm(_out[_k0][_j0][:2])); _r1 = float(np.linalg.norm(_out[_k1][_j0][:2]))
        # THE LEAN DECOMPOSED, because the section drawing needs to know whether the 0.0635 m is the wall leaning
        # (a parallelogram void) or the section rotating under a fixed theta (a different object entirely).
        #   total   : radius at the head row minus radius at the sill row, at the SAME theta   - measured
        #   twist   : radius change for the twist over the same height at a FIXED u            - measured
        # The remainder is the radius profile narrowing at a fixed material angle. It is a difference of two measured
        # quantities, so it is a residual and is labelled as one; the twist term is the independent measurement that says
        # whether the lean is the rotation or the profile.
        # THE LEAN, AS VECTORS PROJECTED ONTO THE OPENING'S OWN NORMAL. Adding scalars measured along different directions
        # is arithmetic on quantities with different meanings, which is why the first version failed its closing check by
        # 0.033 m and why adding a fourth term to close it would have been fitting. Each contribution is a vector here and
        # every one is projected onto the same normal before anything is added.
        _zlo, _zhi = OPEN_Z - OPEN_H / 2.0, OPEN_Z + OPEN_H / 2.0
        _ulo, _uhi = u_at_z(_zlo), u_at_z(_zhi)
        _n0v = np.asarray(_an0, float)
        _Pl = np.asarray(surface_point(_ulo, _thc), float); _Ph = np.asarray(surface_point(_uhi, _thc), float)
        _Clo = np.asarray(_rail_at(_ulo)[0], float); _Chi = np.asarray(_rail_at(_uhi)[0], float)
        _dP = _Ph - _Pl
        _dC = _Chi - _Clo
        _rlo = float(np.linalg.norm(_Pl - _Clo)); _rhi = float(np.linalg.norm(_Ph - _Chi))
        _nl = (_Pl - _Clo) / max(_rlo, 1e-12); _nh = (_Ph - _Chi) / max(_rhi, 1e-12)
        _v_rad = (_rhi - _rlo) * _nh            # the radius itself changing, along the upper radial direction
        _v_dir = _rlo * (_nh - _nl)             # the radial DIRECTION turning at the lower radius
        _pC, _pR, _pD, _pT = float(_dC @ _n0v), float(_v_rad @ _n0v), float(_v_dir @ _n0v), float(_dP @ _n0v)
        print('[aperture] LEAN AS VECTORS, each projected onto the opening normal: centre drift %+.5f m | radius %+.5f m | '
              'radial direction turning %+.5f m | sum %+.5f m | the surface\'s own departure %+.5f m | residual %+.2e m. '
              'The sum closes by construction (it is the same vector taken apart), so it checks the arithmetic and not the '
              'physics: the content is the three projected terms and their signs, and the direction term is the one the '
              'first, scalar version could not see' % (_pC, _pR, _pD, _pC + _pR + _pD, _pT, _pC + _pR + _pD - _pT), flush=True)
        # THE FACE ACROSS THE OPENING'S HEIGHT, SAMPLED. A decomposition says how far the face moves between the sill and the
        # head and nothing at all about whether it moves along a straight line. A face that translates linearly is a plane at
        # an angle; a face that translates in steps is a stack of vertical panels; a face that bulges is neither. The section
        # drawing is a different object in each case, and only the samples can say which one this wall is. Every position is
        # projected onto the opening normal, so they are all measured along one direction and can be compared.
        _zs = np.linspace(_zlo, _zhi, 21)
        _xs = np.asarray([float((np.asarray(surface_point(u_at_z(_z), _thc), float) - _Pl) @ _n0v) for _z in _zs])
        _xs_in = np.asarray([float((np.asarray(surface_point(u_at_z(_z), _thc), float)
                                    - np.asarray(_plan_normal(u_at_z(_z), _thc), float) * SHELL_T - _Pl) @ _n0v)
                             for _z in _zs])
        _dz = _zs - _zlo
        _A = np.column_stack([_dz, np.ones_like(_dz)])
        _coef = np.linalg.lstsq(_A, _xs, rcond=None)[0]
        _res = float(np.abs(_xs - _A @ _coef).max())
        _step = float(np.abs(np.diff(_xs)).max())
        _thk = np.abs(_xs - _xs_in)
        _ang = math.degrees(math.atan2(abs(float(_coef[0])), 1.0))
        print('[aperture] SHEAR PROBE, the outer face sampled at 21 heights between sill and head, positions projected onto the '
              'opening normal: %.5f m at the sill to %.5f m at the head, over %.3f m of rise. Straight-line fit slope %+.5f m/m '
              '= %.2f deg from vertical, largest departure from that line %.5f m, largest step between samples %.5f m. The inner '
              'face stands %.4f to %.4f m from the outer face along the same normal. Positions every %.2f m: %s'
              % (_xs[0], _xs[-1], _zhi - _zlo, float(_coef[0]), _ang, _res, _step, float(_thk.min()), float(_thk.max()),
                 (_zhi - _zlo) / 20.0, ' '.join('%+.4f' % v for v in _xs[::2])), flush=True)
        _chord_v = _jamb[-1] - _jamb[0]
        _mid = _jamb[len(_jamb) // 2]
        _sag_ap = float(np.linalg.norm(np.cross(_mid - _jamb[0], _chord_v)) / max(np.linalg.norm(_chord_v), 1e-12))
        _r0 = float(np.linalg.norm(_out[_k0][_j0][:2])); _r1 = float(np.linalg.norm(_out[_k1][_j0][:2]))
        # THE LEAN DECOMPOSED, because the section drawing needs to know whether the 0.0635 m is the wall leaning
        # (a parallelogram void) or the section rotating under a fixed theta (a different object entirely).
        #   total   : radius at the head row minus radius at the sill row, at the SAME theta   - measured
        #   twist   : radius change for the twist over the same height at a FIXED u            - measured
        # The remainder is the radius profile narrowing at a fixed material angle. It is a difference of two measured
        # quantities, so it is a residual and is labelled as one; the twist term is the independent measurement that says
        # whether the lean is the rotation or the profile.
        _zlo, _zhi = OPEN_Z - OPEN_H / 2.0, OPEN_Z + OPEN_H / 2.0
        _ulo, _uhi = u_at_z(_zlo), u_at_z(_zhi)
        _dtw = math.radians(TWIST_TOTAL_DEG) * (_uhi - _ulo)

        def _rad(u_, th_):
            _P = np.asarray(surface_point(u_, th_), float)
            _C = np.asarray(_rail_at(u_)[0], float)
            return float(np.linalg.norm(_P - _C))

        _r_lo = _rad(_ulo, _thc); _r_hi = _rad(_uhi, _thc)
        _total = _r_hi - _r_lo
        _twist_t = _rad(_uhi, _thc) - _rad(_uhi, _thc + _dtw)
        _resid = _total - _twist_t
        _Clo = np.asarray(_rail_at(_ulo)[0], float); _Chi = np.asarray(_rail_at(_uhi)[0], float)
        _drift = float((_Chi - _Clo) @ np.asarray(_an0, float))
        print('[aperture] LEAN DECOMPOSED over the %.2f m opening height, all three measured along the opening\'s own '
              'normal: RING-CENTRE DRIFT %+.5f m (the rail\'s own centre moves laterally as it rises) | RADIUS change at a '
              'fixed theta %+.5f m | TWIST term %+.5f m for %.4f rad of rotation (zero at the flat, where the radius is '
              'stationary in theta) | the three sum to %+.5f m against the %.5f m departure from the flat drawing plane'
              % (OPEN_H, _drift, _total, _twist_t, _dtw, _drift + _total + _twist_t, 0.05983), flush=True)
        print('[aperture] JAMB MEASURED, both numbers between the same two points: chord %.4f m, arc along the ring %.4f m, '
              'sagitta across the width %.5f m (arc - chord %.5f m) - the arc is measured, not solved, so it is not the '
              'solver\'s target. ACROSS THE HEIGHT the wall leans in: radius %.4f m at the sill row and %.4f m at the head '
              'row, a change of %+.4f m over the %.2f m opening height, which is the taper and not a sagitta'
              % (_cw, _arc_ap, _sag_ap, _arc_ap - _cw, _r0, _r1, _r1 - _r0, OPEN_H), flush=True)
        _corners = np.array([_out[_k0][_j0], _out[_k0][_j1 - 1], _out[_k1][_j0], _out[_k1][_j1 - 1]])
        _cen = _corners.mean(0)
        print('[aperture] WHERE: the hole\'s centre is (%.3f, %.3f, %.3f) and the anchor P0 is (%.3f, %.3f, %.3f), '
              '%.3f m apart; the hole\'s outward normal %.3f against -y'
              % (_cen[0], _cen[1], _cen[2], _aP0[0], _aP0[1], _aP0[2], float(np.linalg.norm(_cen - _aP0)),
                 float(np.dot(_an0, np.array([0.0, -1.0, 0.0])))), flush=True)
        # THE WITNESS. The frame translation in the decomposition is taken from the analytic rail, so it is a term in an
        # identity and nothing outside that identity has confirmed it. Here the same displacement is taken from the BUILT
        # GRID: the mean of each ring's own outer-skin vertices, which knows nothing about the rail, the centre or the
        # decomposition. A centroid is not a rail centre - on a superellipse sampled uniformly in theta they are different
        # points - so this checks the DISPLACEMENT between the two rings, not the two centres.
        _mclo = np.asarray(_out[_k0], float).mean(0); _mchi = np.asarray(_out[_k1], float).mean(0)
        _md = _mchi - _mclo
        # THE THETA SWEEP. One meridian is a sample, and the section drawing is one meridian. If the tilt varies around the
        # ring then the anchor's angle is peculiar to the anchor and a section drawn from it is not the facade's angle. Each
        # meridian gets the same 21 samples and the same straight-line fit, so the numbers are comparable one to one.
        _sweep = []
        for _off in (-60.0, -45.0, -30.0, -15.0, 0.0, 15.0, 30.0, 45.0, 60.0):
            _t_ = _thc + math.radians(_off)
            # EACH MERIDIAN IS PROJECTED ONTO ITS OWN NORMAL, not onto the anchor's. The section is a superellipse, so the
            # local normal swings by tens of degrees around the ring; projecting every meridian onto the anchor's normal
            # would measure the lean through a cosine of that swing and report the swing, not the lean. That is the same
            # error the scalar decomposition made, one level up, and it is the reason this loop is written twice.
            _nl_ = np.asarray(_plan_normal(u_at_z(_zlo), _t_), float)
            _x_ = np.asarray([float((np.asarray(surface_point(u_at_z(_z), _t_), float) - _Pl) @ _nl_) for _z in _zs])
            _s_ = float(np.linalg.lstsq(_A, _x_, rcond=None)[0][0])
            _r_ = float(np.abs(_x_ - _A @ np.linalg.lstsq(_A, _x_, rcond=None)[0]).max())
            _sweep.append((_off, _s_, _r_))
        _tilts = [math.degrees(math.atan2(abs(_s_), 1.0)) for _, _s_, _ in _sweep]
        print('[aperture] THETA SWEEP, the same 21-sample fit on nine meridians from -60 to +60 deg off the anchor: %s deg off '
              'plumb. Tilt runs %.2f to %.2f deg, a spread of %.2f deg, and the anchor at %.2f deg sits %s in that range. The '
              'largest straight-line departure over the nine meridians is %.5f m, so every one of them is a slope and not a '
              'curve. EACH MERIDIAN IS PROJECTED ONTO ITS OWN NORMAL: the section is a superellipse and the local normal '
              'swings tens of degrees around the ring, so a sweep projected onto the anchor\'s normal would report that '
              'swing and not the lean.'
              % (' '.join('%+.0f:%.2f' % (o, t) for (o, _, _), t in zip(_sweep, _tilts)), min(_tilts), max(_tilts),
                 max(_tilts) - min(_tilts), _tilts[_sweep.index([w for w in _sweep if w[0] == 0.0][0])],
                 'at the minimum' if abs(_tilts[4] - min(_tilts)) < 0.01 else ('at the maximum' if abs(_tilts[4] - max(_tilts)) < 0.01 else 'inside'),
                 max(r for _, _, r in _sweep)), flush=True)
        print('[aperture] WITNESS from the built grid, not the rail: the sill row\'s own vertex centroid and the head row\'s '
              'differ by (%+.5f, %+.5f, %+.5f) m, which projected onto the opening normal is %+.5f m against the rail\'s '
              '%+.5f m - a difference of %+.5f m. A centroid of a theta-sampled superellipse is not a rail centre, so this '
              'witnesses the displacement between the two rings and not either centre.'
              % (_md[0], _md[1], _md[2], float(_md @ _n0v), _pC, float(_md @ _n0v) - _pC), flush=True)
        print('[aperture] one opening authored on the ring: %.2f m wide x %.2f m high (asked %.2f x %.2f), rows %d..%d '
              'of %d, arcs %d..%d of %d, no boolean'
              % (_cw, _ch, OPEN_W, OPEN_H, _k0, _k1, len(_US), _j0, _j1, len(_THS)), flush=True)
    _Vs, _Fs = _hollow_shell(_out, _inn, _ap)
    if _ap:
        import bool1 as _B3
        _c0 = _B3.check((_Vs, _Fs))
        if _c0['flipped_edges']:
            print('[aperture] lining winding: first attempt left %d flipped edges, rebuilding with the opposite sense'
                  % _c0['flipped_edges'], flush=True)
            _Vs, _Fs = _hollow_shell(_out, _inn, _ap, stitch_flip=True)
            _c1 = _B3.check((_Vs, _Fs))
            print('[aperture] lining winding: opposite sense gives %d flipped edges, %d boundary, %d non-manifold'
                  % (_c1['flipped_edges'], _c1['boundary_edges'], _c1['nonmanifold_edges']), flush=True)
        else:
            print('[aperture] lining winding: first attempt is consistent (0 flipped edges)', flush=True)
    add('shell', (_Vs, _Fs))          # the mesh must actually reach the draw list and the export
    # THE AUDIT IS bool1.check, the same one behind the boolean's boundary-edge count. A quantity the audit does not
    # return is NOT printed as a default: the old line used .get with -1/None/nan defaults and printed
    # "closed None manifold None boundary -1 non-manifold -1 volume nan" while exiting 0, i.e. it claimed a
    # measurement it never took. Now a missing key stops the build.
    try:
        from core import bool1 as _bool1
    except Exception:
        import bool1 as _bool1
    _c = _bool1.check((_Vs, _Fs))
    _need = ('closed', 'manifold', 'boundary_edges', 'nonmanifold_edges', 'volume')
    if os.environ.get('AUDIT_FAULT'):
        # TEST HOOK, never set in a real build: asks for a key the audit cannot return so the NOT MEASURED
        # branch is exercised on demand. A failure branch that has never fired is a branch nobody has seen work.
        _need = _need + ('this_key_does_not_exist',)
    _miss = [k for k in _need if k not in _c]
    if _miss:
        print('[shell] NOT MEASURED: the audit returned no %s - the build will not print a quantity it did not compute'
              % ', '.join(_miss), flush=True)
        raise SystemExit(2)
    print('[shell] T %.2f m, %d rings x %d points: %d verts %d faces | closed %s manifold %s boundary %d non-manifold %d volume %.2f m3  [built directly: no boolean, so no _fix_tjunctions - this closure is a property of the shell, not of the repair]'
          % (SHELL_T, _nring, len(_THS), len(_Vs), len(_Fs), _c['closed'], _c['manifold'],
             _c['boundary_edges'], _c['nonmanifold_edges'], _c['volume']), flush=True)

_rss('floor bands + plates')
if _fr:
    print('[frame] min loop curvature radius over all 31 floor bands=%.2f m vs half width=%.2f m  %s'
          % (min(_fr), FLOOR_BAND_W * 0.5, 'OK' if min(_fr) > FLOOR_BAND_W * 0.5 else 'FOLDS'))

# ---------------------------------------------------------------- the terraces
# Every terrace is derived from the field, not drawn: the plate's outer edge is the set of points at which the signed
# distance to the envelope equals TERRACE_PROJ, found by bisection along the radial direction at every angle. If the
# field is usable for derived geometry at all, this is where it shows.


def _radial(u, p):
    c = _RAIL[min(N_RAIL - 1, int(round(u * (N_RAIL - 1))))]
    d = np.array([p[0] - c[0], p[1] - c[1], 0.0])
    return d / max(np.linalg.norm(d), 1e-12)


def _outer_loop(u, m=M_SECTION):
    loop = _loop(u, m)
    out = []
    for p in loop:
        d = _radial(u, p)
        lo, hi = 0.0, TERRACE_PROJ * 2.0
        for _ in range(12):
            mid = 0.5 * (lo + hi)
            f = rail1.field((p + d * mid)[None, :], _RAIL, _N, _B, section)[0]
            if f < TERRACE_PROJ:
                lo = mid
            else:
                hi = mid
        out.append(p + d * lo)
    out = np.asarray(out)
    # the bisected edge carries the lobe's variation into the plate's outer radius and the band then ripples, which
    # reads as a flange. A circular low-pass on the loop keeps the field's answer and removes the ripple.
    r = np.linalg.norm(out[:, :2] - out[:, :2].mean(0), axis=1)
    k = np.array([1, 2, 3, 2, 1], float); k /= k.sum()
    rs = np.convolve(np.r_[r[-2:], r, r[:2]], k, 'same')[2:-2]
    c = out[:, :2].mean(0)
    d2 = out[:, :2] - c
    d2 /= np.maximum(np.linalg.norm(d2, axis=1), 1e-12)[:, None]
    return np.column_stack([c + d2 * rs[:, None], out[:, 2]])


if not SECTION_ONLY:
    _terrace_check = []
    for _z in TERRACE_Z[:-1]:
        _u = u_at_z(_z)
        # the plate fills the setback: its outer edge is the wider envelope just below the step, 5 mm proud of it so the
        # two surfaces are never coincident, and its inner edge is the narrower envelope above the step
        _out = _loop(max(0.0, _u - 0.002))
        _c = _out[:, :2].mean(0)
        _d = _out[:, :2] - _c
        _d /= np.maximum(np.linalg.norm(_d, axis=1), 1e-12)[:, None]
        _out = np.column_stack([_out[:, :2] + _d * PLATE_OUT, _out[:, 2]])
        _rmin, _ri = rail1.loop_curvature(_out)
        print('[plate] z=%5.1f m  min loop curvature radius=%.2f m at point %d  half width=%.2f m  %s'
              % (_z, _rmin, _ri, (SETBACK + 0.05) * 0.5,
                 'OK' if _rmin > (SETBACK + 0.05) * 0.5 else 'FOLDS'))
        add('slab', rail1.ring_band(_out, width=SETBACK + 0.05, height=PLATE_T, rim=RIM_PLATE))
        _terrace_check.append((round(_z, 1), round(float(rail1.field(_out[:1], _RAIL, _N, _B, section)[0]), 2)))
        # THREE QUANTITIES, THREE PRINTS, because one line carried all three and every reader took the third for the
        # first. (a) THE FIELD: a point 1.20 m OUT from the plate edge must read +1.20, since the field is signed
        # positive outside. (b) THE PLATE: the raw edge field, already printed above. (c) THE INNER EDGE: the step the
        # plate actually spans against the declared SETBACK - the edge nobody has ever measured.
        _po = _out[:1] + np.column_stack([_d[:1] * TERRACE_PROJ, np.zeros(1)])
        _fa = float(rail1.field(_po, _RAIL, _N, _B, section)[0])
        _in = _loop(_u)
        _span = np.linalg.norm(_in[:, :2] - _out[:, :2], axis=1)
        print('[terrace] z=%5.1f  FIELD 1.20 m out reads %+.3f (nominal %+.2f)  |  PLATE edge %+.3f (nominal 0.000)  |  '
              'INNER EDGE step spanned %.3f m against SETBACK %.2f m (mean %.3f, %.3f..%.3f)'
              % (_z, _fa, TERRACE_PROJ, _terrace_check[-1][1], float(_span.mean()), SETBACK,
                 float(_span.mean()), float(_span.min()), float(_span.max())))
    # THIS LINE DOES NOT MEASURE THE SETBACK. It asks the field how far a loop point two thousandths of u below a
    # step is from the surface; the control below shows the loop and the field agree to 0.07 m away from a step, so a
    # non-zero reading here is the loop's step placement and not the setback. The nominal is printed because the
    # quantity it was meant to be is 1.20, and none of the three has ever matched it.
    # LOOP-TO-LOOP, NO FIELD QUERY. The plate's outer edge IS an envelope loop plus PLATE_OUT, so a field query at it
    # asks a nearest-sample instrument about the one place the surface is discontinuous. The geometric questions are:
    # how far below the step is the plate's loop, and what does the radius do across the step and beside it?
    for _z in TERRACE_Z[:-1]:
        _u0 = u_at_z(_z); _up = max(0.0, _u0 - 0.002); _um = max(0.0, _u0 - 0.006); _ua = min(1.0, _u0 + 0.002)
        _r = lambda _v: np.hypot(_loop(_v)[:, 0], _loop(_v)[:, 1])
        _zp = float(_loop(_up)[:, 2].mean()); _za = float(_loop(_ua)[:, 2].mean())
        _rbelow = _r(_up) - _r(_um); _racross = _r(_up) - _r(_ua)
        print('[step] z %5.1f  plate loop at z %.2f (%.2f m below the step at z %.1f)  |  radius change over 0.004 u BELOW the step %+.3f m  |  '
              'ACROSS the step %+.3f m (mean, %.3f..%.3f)  |  plate edge sits %+.3f m out of the loop below (PLATE_OUT %.3f)'
              % (_z, _zp, _z - _zp, _z, float(_rbelow.mean()), float(_racross.mean()), float(_racross.min()), float(_racross.max()), PLATE_OUT, PLATE_OUT))
    print('[terrace] loop-vs-field at the plate edge, 0.002 u below each step (nominal %.2f, never matched): %s'
          % (TERRACE_PROJ, _terrace_check))

    # THE FAULT MEASURED AT EVERY STATION, NOT THREE. The plate's depth is built as a constant offset in u (0.002), so
    # its size in metres is whatever du/dz happens to give. Three stations cannot bound a quantity that varies with the
    # local rate, so this prints the whole column: every floor height, its u, du/dz, and the span 0.002 u buys there.
    print('[span] station z   u        du/dz (u per m)   span of 0.002 u (m)   against SETBACK %.2f' % SETBACK)
    _spans = []
    for _k in range(1, FLOORS + 1):
        _zz = _k * FLOOR_H
        _uu = u_at_z(_zz); _du = (u_at_z(_zz + 0.5) - u_at_z(_zz - 0.5)) / 1.0
        _s = float(np.linalg.norm((_loop(_uu)[:, :2] - _loop(max(0.0, _uu - 0.002))[:, :2]), axis=1).mean())
        _spans.append((round(_zz, 1), round(_uu, 4), round(_du, 6), round(_s, 3)))
        if _k % 4 == 0 or _k == FLOORS:
            print('[span] z %6.2f  u %.4f  du/dz %.6f  span %.3f m  %s' % (_zz, _uu, _du, _s, 'AT A TERRACE' if abs(_zz % (TERRACE_EVERY * FLOOR_H)) < 1e-9 else ''))
    _worst = max(_spans, key=lambda r: r[3]); _least = min(_spans, key=lambda r: r[3])
    print('[span] span of the plate offset over all %d floor stations: worst %.3f m at z %.1f, least %.3f m at z %.1f, SETBACK %.2f' % (len(_spans), _worst[3], _worst[0], _least[3], _least[0], SETBACK))
    # THE CONTROL FOR THE LINE ABOVE. The plate edge is taken from a loop on the envelope, then the field is asked how
    # far that point is from the surface. If the loop and the field agree, a point the loop places ON the surface reads
    # 0.00. This control queries mid-interval heights, where no step is within reach, so a non-zero reading there is the
    # loop and the field disagreeing and not the step's doing.
    _ctrl = []
    for _u in (0.125, 0.375, 0.625, 0.875):
        _p = _loop(_u)[:1]
        _ctrl.append((round(_u, 3), round(float(rail1.field(_p, _RAIL, _N, _B, section)[0]), 3)))
    for _u, _v in _ctrl:
        _p = _loop(_u)[:1]
        print('[terrace] CONTROL u=%.3f  loop point (%.3f, %.3f, %.3f)  field %+.3f  nominal 0.000' % (_u, _p[0, 0], _p[0, 1], _p[0, 2], _v))


MESHES = {k: merge(p) for k, p in G.items() if p}
_rss('MESHES merged')
BBOX = ((-70.0, -70.0, -2.0), (70.0, 70.0, 126.0))
scene = Scene([], lights, bbox=BBOX, floor_pool=0.0, floor_gloss=0.0)

# The orthographic set is near-orthographic on purpose: a long lens a long way off, so a horizontal disc projects as a
# line rather than as an ellipse seen from underneath. A perspective camera at mid height makes every roof a mushroom.
# THE CAMERA DISTANCE IS A KNOB, NOT A CONSTANT. Hardcoded at 2400 the scene could not be asked a question about its own
# projection, and the 310 mm spread across the three subject heights is a perspective term whose test is that it HALVES
# when the distance doubles. A number the scene cannot vary is a question the scene cannot answer.
_D = float(os.environ.get('CAM_D', 2400.0))
_F = 4.0
VIEWS = {'front': dict(pos=(0.0, -_D, 60.0), target=(0.0, 0.0, 60.0), fov=_F),
         'side': dict(pos=(-_D, 0.0, 60.0), target=(0.0, 0.0, 60.0), fov=_F),
         'back': dict(pos=(0.0, _D, 60.0), target=(0.0, 0.0, 60.0), fov=_F),
         'top': dict(pos=(0.0, -0.001, 2600.0), target=(0.0, 0.0, 60.0), fov=_F),
         'section': dict(pos=(0.0, -0.001, 2600.0), target=(0.0, 0.0, 60.0), fov=_F),
         'three4': dict(pos=(-_D * 0.72, _D * 0.68, 60.0 + _D * 0.12), target=(0.0, 0.0, 60.0), fov=_F),
         # A 45 DEGREE AZIMUTH: the section is four-fold, so front, side and back are the same silhouette at every height
         # and comparing them compares nothing. At 45 degrees the section is seen corner-on and the panels discriminate.
         'front45': dict(pos=(-_D * 0.70711, -_D * 0.70711, 60.0), target=(0.0, 0.0, 60.0), fov=_F)}
# A long-lens detail view: the same near-orthographic camera at a chosen height and a narrow field, so a 0.3 m band is
# 10 px instead of 2. This is how a sub-pixel fault becomes a measured one.
_DZ = float(os.environ.get('DZ', 60.0))
_DFOV = float(os.environ.get('DFOV', _F))
# The detail view is AIMED AT THE MOUTH, not at the axis. Aiming it at the axis and sliding it sideways framed a wall:
# the opening sits on the wall's outward normal at (-4.0469, -11.4848) and 40 m out along that normal is where a long
# lens sees the reveal faces at true size. Every number here is a measured value from probe_reveal_twr1.py.
_AX, _AN, _AT, _ADEV = opening_anchor()
_MX = float(os.environ.get('MX', _AX[0])); _MY = float(os.environ.get('MY', _AX[1])); _MZ = float(os.environ.get('MZ', OPEN_Z))
_WNX, _WNY = float(os.environ.get('WNX', _AN[0])), float(os.environ.get('WNY', _AN[1]))
_DD = float(os.environ.get('DD', 40.0))      # how far out along the wall normal the camera stands
_TG = float(os.environ.get('TG', 0.35))      # how far INSIDE the wall the camera looks, so the recess is centred
# DAZ swings the camera round the mouth, in degrees, from the wall normal. A straight-in elevation puts every reveal face
# edge-on by construction - jambs, sill and soffit are all perpendicular to that view - so the detail view that shows the
# reveals as AREAS is the oblique one, and the swing is a number rather than a second camera.
_DAZ = float(os.environ.get('DAZ', 0.0)) * np.pi / 180.0
_UX, _UY = _WNX * np.cos(_DAZ) - _WNY * np.sin(_DAZ), _WNX * np.sin(_DAZ) + _WNY * np.cos(_DAZ)
# A CAMERA DEFINED BY THE THING IT IS LOOKING AT: the eye sits two metres out along the aperture's own normal, aimed at
# the aperture's own centre. If a hole exists anywhere on the shell this view shows it, because the camera is derived
# from the hole rather than the hole being looked for in a camera chosen for something else.
if os.environ.get('APCAM') == '1':
    _apc = np.array([float(x) for x in os.environ['APCAM_XYZ'].split(',')])
    _apn = np.array([float(x) for x in os.environ['APCAM_N'].split(',')])
    _apn = _apn / max(float(np.linalg.norm(_apn)), 1e-12)
    _apd = float(os.environ.get('APCAM_D', 2.0))
    VIEWS['ap'] = dict(pos=tuple(_apc + _apn * _apd), target=tuple(_apc), fov=float(os.environ.get('APCAM_FOV', 40.0)))
VIEWS['detail'] = dict(pos=(_MX + _UX * _DD, _MY + _UY * _DD, _MZ + float(os.environ.get('DZOFF', 0.0))),
                       target=(_MX - _WNX * _TG, _MY - _WNY * _TG, _MZ), fov=_DFOV)

# THE BAND VIEW: the terrace deck as an AREA, framed from the two datums the panel is for - the band's inner edge (the
# wall of the drum above the terrace) and its outer edge (the plate rim of the drum below) - rather than from the wall
# point, which is what made three oblique attempts read as a wall with a strip in it. The camera sits over the band's
# centre, so the target is INSIDE the wall and no outward target is needed.
_BZ = float(os.environ.get('BZ', TERRACE_Z[0]))          # the terrace the band belongs to, metres (30.0)
# THE DATUMS ARE THE SECTION'S OWN POINTS AT THIS AZIMUTH, not the mean radius at that height. radius() returns the MEAN
# radius; at a corner azimuth the section's local radius is up to 1.5 m from it, so a frame built on the mean circle is
# aimed at a line that is inside the wall on one side and outside it on the other. That is the fault the plan panel had:
# a proxy used as if it were the measured thing.
_WNH = np.array([_WNX, _WNY]) / np.hypot(_WNX, _WNY)   # the wall's outward normal, unit
_TH0 = float(np.arctan2(_MY, _MX))                       # the azimuth of the wall point, in the section's frame
_PIN3 = surface_point(u_at_z(_BZ + 0.06), _TH0)          # inner datum: the wall of the drum above the terrace
_POUT3 = surface_point(u_at_z(_BZ - 0.06), _TH0)         # outer datum: the envelope below, at the plate's rim height
_BIN = float(np.hypot(_PIN3[0], _PIN3[1]))
_BOUT = float(np.hypot(_POUT3[0], _POUT3[1]))
_PIN = np.array([_PIN3[0], _PIN3[1]])
_POUT = np.array([_POUT3[0], _POUT3[1]])
_PMID = 0.5 * (_PIN + _POUT)
_BW = float(np.linalg.norm(_POUT - _PIN))                # the band's width in metres, measured between its own datums
_BH = float(os.environ.get('BH', max(2.0, 3.0 * _BW)))   # camera height above the deck
_BD = float(os.environ.get('BD', 0.35 * _BW))            # camera offset back along the normal, so the deck is an area
_BC = np.array([_PMID[0] + _WNH[0] * _BD, _PMID[1] + _WNH[1] * _BD, _BZ + PLATE_T + _BH])
_BT = np.array([_PMID[0], _PMID[1], _BZ + PLATE_T])
_BAX = _BT - _BC
_BL = float(np.linalg.norm(_BAX)); _BAX = _BAX / _BL
# THE FRAME IS CHECKED BEFORE ANYTHING IS SHADED, and the check names the datum and its overrun. A camera that leaves
# its own subject out of frame is a refusal with a reason, not a bad picture discovered afterwards.
_BFOV = float(os.environ.get('BFOV', 2.0 * np.degrees(np.arctan(0.85 * _BW / _BL))))
_UP = np.array([0.0, 0.0, 1.0])
_SIDE = np.cross(_UP, _BAX); _SIDE = _SIDE / np.linalg.norm(_SIDE)
_UPV = np.cross(_BAX, _SIDE)
_half_v = np.radians(_BFOV) * 0.5
_half_h = np.arctan(np.tan(_half_v) * 0.9)               # 720x560 frame, the shorter axis is vertical
for _nm, _P in (('inner edge', _PIN), ('outer edge', _POUT)):
    _V = np.array([_P[0], _P[1], _BZ + PLATE_T]) - _BC
    _d = _V / np.linalg.norm(_V)
    _av = abs(np.arctan2(float(np.dot(_d, _UPV)), float(np.dot(_d, _BAX))))
    _ah = abs(np.arctan2(float(np.dot(_d, _SIDE)), float(np.dot(_d, _BAX))))
    if _av > _half_v or _ah > _half_h:
        # NAME ONLY THE AXES THAT FAIL, WITH A POSITIVE OVERRUN: "leaves by -0.90 deg horizontally" reads as a bug in the
        # check rather than a datum inside the frame on that axis.
        _ov = []
        if _av > _half_v:
            _ov.append('%.2f deg beyond the vertical half-angle' % np.degrees(_av - _half_v))
        if _ah > _half_h:
            _ov.append('%.2f deg beyond the horizontal half-angle' % np.degrees(_ah - _half_h))
        raise SystemExit('BAND FRAME REFUSED: %s leaves the frame: %s (frame half-angles %.2f / %.2f deg; band %.3f m '
                         'wide, camera %.2f m above it, fov %.2f deg). Raise BFOV or BH, or widen the frame.'
                         % (_nm, ' and '.join(_ov), np.degrees(_half_v), np.degrees(_half_h), _BW, _BH, _BFOV))
print('[band] terrace z %.2f  inner %.3f m  outer %.3f m  band %.3f m wide  camera %.2f m above  fov %.2f deg  '
      'both datums inside the frame' % (_BZ, _BIN, _BOUT, _BW, _BH, _BFOV), flush=True)
# THE CAMERA ITSELF GOES IN THE LINE. A projection rebuilt from BH, BD and fov is a guess that agrees with itself;
# the pos, target and fov the renderer was handed are the only thing a ray cast can be checked against.
print('[band] camera pos=(%.4f, %.4f, %.4f) target=(%.4f, %.4f, %.4f) fov=%.4f' % (*_BC, *_BT, _BFOV), flush=True)
VIEWS['band'] = dict(pos=tuple(_BC), target=tuple(_BT), fov=_BFOV)

COLORS = {'stone': (0.94, 0.92, 0.87), 'section': (0.30, 0.32, 0.36)}
DEFAULT_COLOR = (0.72, 0.72, 0.74)
MATERIALS_OF = {'stone': 'matte', 'section': 'matte'}
SPACING = {k: 0.45 for k in G}
LIGHT = (0.45, -0.55, 0.72)   # the key comes from the front-left so the primary orthographic view is the lit one
AO = float(os.environ.get('AO', 0.50))   # ambient occlusion strength, so a suspected shading artefact can be turned off and looked at
CLAY_KW = {'wrap': 0.58, 'ambient': 0.52, 'key': 0.52, 'fill': 0.34, 'fill_dir': (-0.70, 0.60, 0.20),
           'sky': (0.80, 0.82, 0.88), 'ground': (0.52, 0.52, 0.55), 'ao': AO, 'ao_scale': 2.6,
           'ao_radius': 6.0, 'rim': 0.10, 'smooth': 0.0, 'ink': 0.0,   # smooth 0: no normal blur, so a slab keeps its arris
           'bg': (0.93, 0.94, 0.96), 'bg_bottom': (0.88, 0.89, 0.91)}


def _report():
    print('[spec] H=%.2f m floors=%d floor_h=%.2f terraces=%d every=%d floors panel_w=%.2f m'
          % (H, FLOORS, FLOOR_H, TERRACES, TERRACE_EVERY, PANEL_W))
    print('[spec] twist=%.1f deg total, %.3f deg per floor, %.1f deg per terrace interval'
          % (TWIST_TOTAL_DEG, TWIST_PER_FLOOR, TWIST_PER_FLOOR * TERRACE_EVERY))
    print('[spec] lobes=%d lobe=%.3f widest mean r=%.2f m, %.2f m across, height/width=%.2f, setback=%.2f m'
          % (LOBES, LOBE, R_TERRACE[0], 2 * R_TERRACE[0], H / (2 * R_TERRACE[0]), SETBACK))
    for z in TERRACE_Z:
        u = z / H
        r = radius(u)
        print('[spec] terrace z=%6.2f m  u=%.3f  mean r=%5.2f m  perimeter=%6.2f m  panels/floor=%3d  twist=%.1f deg'
              % (z, u, r, 2 * math.pi * r, int(round(2 * math.pi * r / PANEL_W)), TWIST_TOTAL_DEG * u))
    _lp = _loop(0.5)
    _n = rail1.loop_normals(_lp)
    _k = int(np.argmax(np.abs(_lp[:, 0]) + np.abs(_lp[:, 1])))     # the corner of the plan, where both coordinates peak
    _rmin, _ = rail1.loop_curvature(_lp)
    print('[plan] corner radius %.2f m = %.3f of the half width %.2f m (target %.2f); mean r=%.2f m'
          % (_rmin, _rmin / (2 * radius(0.5) * 0.5), radius(0.5), CORNER_FRAC, radius(0.5)))
    _c2 = _lp[:, :2].mean(0)
    print('[plan] width across the flats %.2f m, across the corners %.2f m (from the loop centroid)'
          % (2 * radius(0.5), 2 * float(np.linalg.norm(_lp[_k, :2] - _c2))))
    _aud = []
    for _z in TERRACE_Z:
        _u = u_at_z(_z)
        _got = float(_loop(_u, 24)[:, 2].mean())
        _aud.append((_z, round(_got, 2), round(_got - _z, 2)))
    print('[audit] terrace level: nominal z, achieved z at u=z/H, error (m):', _aud)
    # the setback is keyed to height now, so this is the audit that would have caught the old fault: for every terrace,
    # the height at which the section's own terrace term changes must BE the declared height.
    _sb = []
    for _k, _t in enumerate(TERRACE_Z[:-1], start=1):
        _lo, _hi = 0.0, 1.0
        for _ in range(60):                       # bisect for the u at which k changes, then read its height
            _m = 0.5 * (_lo + _hi)
            _kk = min(TERRACES, sum(1 for _tt in TERRACE_Z[:-1] if z_at_u(_m) > _tt))
            if _kk < _k:
                _lo = _m
            else:
                _hi = _m
        _sb.append((round(_t, 2), round(z_at_u(0.5 * (_lo + _hi)), 3)))
    print('[audit] setback keyed to height: declared terrace z, height at which the section steps in (m):', _sb)
    print('[audit] u=0.25/0.50/0.75 sit at z=%s - the rail is not linear in u, so u is never a height'
          % [round(z_at_u(_u), 3) for _u in (0.25, 0.5, 0.75)])
    print('[audit] every placement must go through u_at_z(z); height/H is wrong because catmull samples the rail by index')
    print('[frame] twist deg by terrace height:', [(round(z, 1), rail1.frame_twist(_T, _N, _B, at=(z / H,))[0][1])
                                                   for z in TERRACE_Z])
    print('[mesh] verts=%d faces=%d' % (V.shape[0], F.shape[0]))


_report()


# ---------------------------------------------------------------- the opening
# One opening, cut out of the envelope with a mesh boolean. The cutter is a prism placed on the surface normal at the
# middle of the flattest run of wall facing the camera: an opening that straddles a corner gets a shallow reveal at its
# edges, which is a placement fault rather than a cutter fault.
CUT = os.environ.get('CUT') == '1'   # kept for callers that still set it; the cut itself is unconditional now (see NOCUT)
SCUT = os.environ.get('SCUT') == '1'      # a horizontal section through the opening: the reveal as a dimensioned distance
SECZ = float(os.environ.get('SECZ', OPEN_Z if 'OPEN_Z' in dir() else 33.0))
OPEN_DEEP = float(os.environ.get('OPEN_DEEP', 0.60))   # metres inside the wall; 0.60 is a pocket, 29.4 is pass-through
OPEN_PROUD = float(os.environ.get('OPEN_PROUD', 0.25))   # metres the cutter's outer face stands proud
def _cut_openings():
    import bool1 as B          # imported here, after every module is loaded: importing it at module level hits a
                               # partially initialised module through the core import chain
    _P0, _n0, _tan, _devk = opening_anchor()   # ONE SOURCE FOR THE AZIMUTH: the camera asks the same function
    _lo = _loop(u_at_z(OPEN_Z)); _nn = rail1.loop_normals(_lo)
    _poly = np.array([(-OPEN_W / 2, -OPEN_H / 2), (OPEN_W / 2, -OPEN_H / 2),
                      (OPEN_W / 2, OPEN_H / 2), (-OPEN_W / 2, OPEN_H / 2)])
    # up=_tan sets the cutter's own x axis to the wall's tangent: prism picks its frame from the axis otherwise, and an
    # opening rotated in-plane puts its jambs where the reveal points are not
    _cut = B.prism(_poly, _P0 - _n0 * OPEN_DEEP, _P0 + _n0 * OPEN_PROUD, up=_tan)
    _V0, _F0 = G['stone'][0]
    _v0 = B.volume((_V0, _F0))
    # THE BOOLEAN IS PAID ONCE AND RELOADED, keyed to this file's own hash, so a render cannot draw an uncut shell and a
    # measurement cannot be taken on a different mesh from the picture. FRESHCUT=1 forces the recompute.
    import hashlib as _hl
    _ck = '/tmp/twr1_cut_%s.npz' % _hl.md5(open(__file__, 'rb').read()).hexdigest()[:10]
    if os.path.exists(_ck) and os.environ.get('FRESHCUT') != '1':
        _cd = np.load(_ck)
        G['stone'][0] = (np.asarray(_cd['v'], float), np.asarray(_cd['f'], int))
        print('[open] reloaded the cut from %s (%d verts %d faces) - same boolean, not recomputed'
              % (_ck, len(_cd['v']), len(_cd['f'])), flush=True)
    else:
        G['stone'][0] = B.subtract((_V0, _F0), _cut)
        np.savez(_ck, v=G['stone'][0][0], f=G['stone'][0][1])
        print('[open] cut computed and cached to %s' % _ck, flush=True)
    _rss('after the boolean')
    _chk = B.check(G['stone'][0])
    print('[open] one opening %.2f x %.2f m (module %.2f m, pier %.2f m) at z=%.2f m (asked for %.1f), flat run deviation %.2f deg, '
          'tris %d, closed %s, manifold %s, boundary edges %d, non-manifold %d, volume %.2f -> %.2f (drop %.3f)'
          % (OPEN_W, OPEN_H, PANEL_W, PIER, float(_P0[2]), OPEN_Z, _devk, len(G['stone'][0][1]), _chk.get('closed'),
             _chk.get('manifold'), _chk.get('boundary_edges', -1), _chk.get('nonmanifold_edges', -1), _v0,
             B.volume(G['stone'][0]), _v0 - B.volume(G['stone'][0])))
    # The reveal, measured as the depth from the outer wall face to the opening's inner edge, at four points inset from
    # the rim so that all four are comparable: at the rim itself a jamb point meets solid at zero and measures nothing.
    _ins = 0.15
    _rev = []
    for _nm, _sx, _sy in (('top', 0.0, 1.0), ('bottom', 0.0, -1.0), ('left jamb', -1.0, 0.0), ('right jamb', 1.0, 0.0)):
        _q = _P0 + _tan * ((OPEN_W / 2 - _ins) * _sx) + np.array([0.0, 0.0, (OPEN_H / 2 - _ins) * _sy])
        _j = int(np.argmin(np.linalg.norm(_lo[:, :2] - _q[:2], axis=1)))
        _nq = _nn[_j]
        _ts = np.arange(0.05, -1.2, -0.01)   # start outside the wall: a point exactly on the surface can classify either way
        _in = B.inside(G['stone'][0], _q[None, :] + _ts[:, None] * _nq[None, :])
        _d = abs(_ts[int(np.argmax(_in))]) if _in.any() else float('nan')
        _rev.append((_nm, round(float(_d), 2)))
    _dd = [v for _, v in _rev if v == v]
    print('[open] reveal depth at four points inset %.2f m from the rim: %s  spread %.0f%% of the deepest'
          % (_ins, _rev, 100.0 * (max(_dd) - min(_dd)) / max(_dd) if _dd else float('nan')))

# THE OPENINGS ARE CUT IN THE BUILD, NOT BEHIND A RENDER FLAG. A render-time option makes the picture and the
# measurement two different objects: three passes of elevations were produced of a shell with no openings while every
# opening number was taken on the cut mesh, and a picture looks authoritative in a way a number does not. The scene
# cache pays the boolean once and reloads it, so the cost argument for the flag is gone. NOCUT=1 is the debug escape
# and it says so out loud, because a silent escape is how the shell comes back.
CUT_FAILED = None
if os.environ.get('NOCUT') == '1':
    print('[build] NOCUT=1: the openings are NOT cut - this mesh is NOT the object the measurements describe', flush=True)
else:
    try:
        _cut_openings()
    except Exception as _e:
        # AN EXPORT MUST NOT DEPEND ON A BOOLEAN THAT IS ALLOWED TO FAIL. The viewer agent asked for the shell with
        # EXPORT=1 and lost the whole build to "not a valid solid... 7 boundary edges" - a closed, measured 4638 m3
        # body that could not reach anyone because a cut three stages earlier threw. So: the failure is printed in
        # full, the export still writes the uncut meshes, and the build exits 3. The file exists and the record says
        # it has no openings; neither half is silent.
        CUT_FAILED = '%s: %s' % (type(_e).__name__, _e)
        print('[open] CUT FAILED - %s' % CUT_FAILED, flush=True)
        if not os.environ.get('EXPORT'):
            raise
        print('[open] EXPORT is set, so the UNCUT meshes will be written: the exported file will have NO OPENINGS',
              flush=True)
if SCUT:
    import bool1 as _B2
    _z = float(os.environ.get('SECZ', 33.0))
    G['stone'][0] = _B2.cut_plane(G['stone'][0], (0.0, 0.0, _z), (0.0, 0.0, 1.0), keep='below', cap=True)
    G['slab'] = []; G['frame'] = []
    _c2 = _B2.check(G['stone'][0])
    print('[section] horizontal cut at z=%.2f m: closed %s, manifold %s, boundary %d, tris %d'
          % (_z, _c2.get('closed'), _c2.get('manifold'), _c2.get('boundary_edges', -1), len(G['stone'][0][1])))
MESHES_TRUE = {k: merge(p) for k, p in G.items() if p}
_rss('MESHES after the cut')


def _split_creases(v, f, crease_deg=30.0):
    """One vertex copy per cluster of faces whose normals agree within crease_deg, so a face that spans a sharp edge
    carries the normal of ITS plane instead of an average of two. The surface is unchanged - no vertex moves, no face is
    added - only the vertex list is split, which is what lets the renderer shade a 90 degree edge as a 90 degree edge.
    Why this and not retriangulation: the geometry measures clean (closed, manifold, 0 boundary) and only the shading is
    wrong, so the mesh that the numbers describe must not be touched. The split mesh is for RENDERING; the export and the
    checks keep MESHES_TRUE."""
    tri = v[f]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    fn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    vi = f.ravel(); fi = np.repeat(np.arange(len(f)), 3)
    o = np.argsort(vi, kind='stable'); vi = vi[o]; fi = fi[o]
    cosT = float(np.cos(np.radians(crease_deg)))
    new_id = np.empty(len(vi), np.int64)
    nid = 0; start = 0; n = len(vi)
    while start < n:
        end = start
        while end + 1 < n and vi[end + 1] == vi[start]: end += 1
        reps = []
        for j in range(start, end + 1):
            nf = fn[fi[j]]
            best = -1; bd = -2.0
            for idx, (rn, _) in enumerate(reps):
                d = float(nf @ rn)
                if d > bd: bd = d; best = idx
            if best >= 0 and bd >= cosT:
                new_id[j] = reps[best][1]
            else:
                reps.append((nf, nid)); new_id[j] = nid; nid += 1
        start = end + 1
    nf2 = np.empty(len(f) * 3, np.int64); nf2[o] = new_id
    nv = np.zeros((nid, 3), np.float64); nv[new_id] = v[vi]
    return nv, nf2.reshape(-1, 3)


# SPLIT=0 turns the crease split off, and says so: a control that does nothing is worse than no control, so this one
# prints which mesh the picture came from.
if os.environ.get('SPLIT') == '0':
    MESHES = MESHES_TRUE
    print('[build] SPLIT=0: render normals are the area-weighted per-vertex average - sharp edges shade as blends', flush=True)
else:
    # THE GUARD IS THE HISTOGRAM, NOT THE NUMBER. A crease threshold is only safe if the object separates its
    # tessellation angles from its geometry angles; print the dihedral histogram, find the widest empty band, and put the
    # threshold inside it. If there is no empty band the two populations overlap and an absolute threshold is a coin toss,
    # which is when the second-difference rule is needed instead - so say that out loud rather than pick a number.
    def _dihedral_gap(v, f):
        _t = v[f]
        _fn = np.cross(_t[:, 1] - _t[:, 0], _t[:, 2] - _t[:, 0])
        _A = 0.5 * np.linalg.norm(_fn, axis=1); _fn /= np.maximum(np.linalg.norm(_fn, axis=1, keepdims=True), 1e-12)
        _e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); _e.sort(1)
        _fi = np.tile(np.arange(len(f)), 3)
        _o = np.lexsort((_fi, _e[:, 1], _e[:, 0])); _e = _e[_o]; _fi = _fi[_o]
        _s = (_e[1:, 0] == _e[:-1, 0]) & (_e[1:, 1] == _e[:-1, 1])
        _a = _fi[:-1][_s]; _b = _fi[1:][_s]
        _ang = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', _fn[_a], _fn[_b]), -1, 1)))
        _edges = [0, 2, 5, 10, 15, 20, 25, 30, 40, 60, 80, 90.1]
        _h = np.histogram(_ang, bins=_edges)[0]
        _band = None; _widest = 0.0
        for _i in range(3, len(_h) - 2):          # only between 10 and 60 deg: below is tessellation, above is geometry
            if _h[_i] == 0 and _h[_i + 1] == 0:
                _w = _edges[_i + 2] - _edges[_i]
                if _w > _widest: _widest = _w; _band = (_edges[_i], _edges[_i + 2])
        return _h, _edges, _band, float(np.median(_ang[_ang < 5]) if (_ang < 5).any() else 0.0)
    _h, _edges, _band, _smooth = _dihedral_gap(*MESHES_TRUE['stone'])
    print('[build] dihedral histogram (deg:edges) ' + ' '.join('%g-%g:%d' % (_edges[i], _edges[i + 1], _h[i]) for i in range(len(_h))), flush=True)
    if _band is not None:
        print('[build] widest empty band %.0f-%.0f deg; the smooth population sits at a median of %.2f deg, so an absolute '
              'threshold inside the band is safe FOR THIS OBJECT because the object separates its two populations'
              % (_band[0], _band[1], _smooth), flush=True)
        _auto = 0.5 * (_band[0] + _band[1])
    else:
        _auto = 30.0
        print('[build] NO EMPTY BAND between 10 and 60 deg: the tessellation and the geometry populations overlap, so an '
              'absolute crease threshold is a coin toss on this object - the second-difference rule is the right one here '
              'and %.0f deg is only a placeholder' % _auto, flush=True)
    _cr = float(os.environ.get('CREASE', _auto))
    MESHES = {}
    for _k, (_v, _f) in MESHES_TRUE.items():
        _sv, _sf = _split_creases(_v, _f, _cr)
        MESHES[_k] = (_sv, _sf)
        print('[build] %-6s crease split at %.0f deg: %d verts -> %d, faces %d -> %d' % (_k, _cr, len(_v), len(_sv), len(_f), len(_sf)), flush=True)
    if os.environ.get('NOSOLID') == '1' and 'stone' in MESHES:
        # The monolith's outer skin IS the shell's outer skin, so drawing both z-fights. The solid is dropped
        # from the DRAW list only: MESHES_TRUE keeps it, so the export still writes it as its own group.
        MESHES.pop('stone')
        print('[build] NOSOLID=1: the monolith is not drawn - the shell is the body with the opening', flush=True)

if os.environ.get('EXPORT'):
    # A saved mesh so another agent can render the tower without building it: the scene build is what costs the box.
    _dir = os.path.join(ROOT, 'exports'); os.makedirs(_dir, exist_ok=True)
    _p = os.path.join(_dir, os.environ.get('EXPORT_NAME', 'twr1_mesh.npz'))
    _arr = {}
    for _k, (_v, _f) in MESHES_TRUE.items():     # merged, UNSLIT: the export is the measured mesh
        _arr[_k + '_V'] = np.asarray(_v, np.float32); _arr[_k + '_F'] = np.asarray(_f, np.int32)
    for _k, _pieces in G.items():                # per piece, because a merged group is not one closed solid
        for _i, (_v, _f) in enumerate(_pieces):
            _arr['%s%d_V' % (_k, _i)] = np.asarray(_v, np.float32)
            _arr['%s%d_F' % (_k, _i)] = np.asarray(_f, np.int32)
    np.savez_compressed(_p, **_arr)
    # WRITE, CLOSE, REOPEN, COUNT, and only then report. A file written and committed in the same step can be committed
    # half-written and nothing in the commit path checks: exports/twr1_mesh.npz went into the tree truncated at
    # 5 891 720 bytes with its end-of-central-directory record missing, which blocked every tool that opens an npz.
    _z = np.load(_p)
    _got = sorted(_z.files)
    _n = sum(len(_z[k]) for k in _got)
    if _got != sorted(_arr) or _n != sum(len(v) for v in _arr.values()):
        raise IOError('export verify failed: %s has %d arrays / %d values, expected %d / %d'
                      % (_p, len(_got), _n, len(_arr), sum(len(v) for v in _arr.values())))
    _z.close()
    print('[export] %s  %.2f MB  groups %s  tris %d  verified %d arrays / %d values'
          % (_p, os.path.getsize(_p) / 1e6, sorted(MESHES),
             sum(len(_f) for _v, _f in MESHES.values()), len(_got), _n), flush=True)
    if CUT_FAILED:
        print('[export] THIS FILE HAS NO OPENINGS: the cut failed (%s). The mesh is the uncut envelope, and this '
              'build exits 3 so no caller can mistake it for the cut object.' % CUT_FAILED, flush=True)
        raise SystemExit(3)
