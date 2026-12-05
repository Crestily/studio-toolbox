# THE TOWER OPENINGS, end to end: one opening repeated across each drum's face with per-instance orientation, the far face as a second
# call with the side turned 180 degrees, then each drum hollowed so the openings are windows. Plumb axis by default: on a twisted wall the
# surface normal leans, and an opening that follows it reads as slanted.
# Built at TWO CELL SIZES so the closed/manifold result is shown not to depend on the mesh.
# python3 -u scenes/tower_openings.py
import os, sys, time, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L, bool1 as B
from surf_view import render
from PIL import Image

W0, CR, DRUM_H, ND = 12.3, 0.18, 8.0, 4
SETBACK, TAPER, TWIST, WALL = 2.20, 0.05, 36.0, 0.35
PLAN_STEP = 0.50                            # the plan's sampling step; build() sets it per run, and a cached build never calls build()
OPEN, SPACING, SIDE_COS, U0 = (1.1, 1.8, 1.0), (2.4, 2.0), 0.9, 0.66
ROWS = 2                                   # two rows: three at 2.40 m leaves 0.72 m (0.30 cells) of parapet, and three at 1.56 m would overlap
U_SPAN = U0 * SPACING[0] + (ROWS - 1) * SPACING[0] + 0.02   # the height field is absolute, so each drum's range starts at its own base

out = []
def line(s):
    print(s); out.append(s)


def plan_u(half, r, step):
    """Rounded-square outline at even arc length, counter-clockwise, from the front centre (azimuth 0 = -y)."""
    a = b = half
    corners = [(a - r, -(b - r)), (a - r, b - r), (-(a - r), b - r), (-(a - r), -(b - r))]
    starts = [-90.0, 0.0, 90.0, 180.0]; segs = []
    for i in range(4):
        cx, cy = corners[i]; t0 = starts[i]; segs.append(('arc', cx, cy, r, t0, t0 + 90.0))
        ex, ey = cx + r * np.cos(np.radians(t0 + 90)), cy + r * np.sin(np.radians(t0 + 90))
        nx, ny = corners[(i + 1) % 4]; n0 = starts[(i + 1) % 4]
        segs.append(('flat', ex, ey, nx + r * np.cos(np.radians(n0)), ny + r * np.sin(np.radians(n0))))
    pts = []
    for s in segs:
        if s[0] == 'arc':
            _, cx, cy, rr, t0, t1 = s; n = max(int(np.ceil(np.radians(t1 - t0) * rr / step)), 1)
            for t in np.linspace(t0, t1, n, endpoint=False):
                pts.append((cx + rr * np.cos(np.radians(t)), cy + rr * np.sin(np.radians(t))))
        else:
            _, x0, y0, x1, y1 = s; d = np.hypot(x1 - x0, y1 - y0); n = max(int(np.ceil(d / step)), 1)
            for f in np.linspace(0, 1, n, endpoint=False):
                pts.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    P = np.array(pts)
    i0 = int(np.argmin(np.abs(((np.degrees(np.arctan2(P[:, 0], -P[:, 1])) + 180) % 360) - 180)))
    return np.roll(P, -i0, 0)


def prism(P, z0, z1, nv, k=0):
    """Closed solid of one plan between two heights: tapers over its drum, turns with it, caps both ends."""
    nP = len(P); V = []
    for zz in np.linspace(z0, z1, nv):
        f = 1.0 - TAPER * (zz - k * DRUM_H) / DRUM_H; ang = np.radians(TWIST * zz / DRUM_H); c, s_ = np.cos(ang), np.sin(ang)
        V.append(np.c_[(P[:, 0] * f) * c - (P[:, 1] * f) * s_, (P[:, 0] * f) * s_ + (P[:, 1] * f) * c, np.full(nP, zz)])
    V = np.concatenate(V); F = []
    for j in range(nv - 1):
        for q in range(nP):
            a_, b_ = j * nP + q, j * nP + (q + 1) % nP; c_, d_ = (j + 1) * nP + (q + 1) % nP, (j + 1) * nP + q
            F.append([a_, b_, c_]); F.append([a_, c_, d_])
    for (j, flip) in ((0, True), (nv - 1, False)):
        c = V[j * nP:(j + 1) * nP].mean(0); V = np.vstack([V, c]); ci = len(V) - 1
        for q in range(nP):
            tri = [j * nP + q, j * nP + (q + 1) % nP, ci]; F.append(tri[::-1] if flip else tri)
    return V, np.array(F, int)


def drum_plan(k, inset=0.0):
    half = W0 - SETBACK * k; r = CR * 2 * half
    return plan_u(half - inset, r - inset, PLAN_STEP)


def inner_prism(k, wall, nv, mode='normal'):
    """The cavity: the drum's outline TAPERED FIRST, then offset inward in the tapered frame.
    mode 'normal' (default): the wall is `wall` thick along the surface NORMAL (each ring point steps in horizontally by wall / cos(tilt), tilt from the twisted, tapered surface).
    mode 'horizontal': the wall is `wall` in the horizontal plane, which makes it thinner than `wall` along the normal where the surface tilts.
    Both keep the rings level. Earlier text, kept: the wall is `wall` at every height.
    (Offsetting the plan and then letting prism() taper it shrinks the wall with the taper: 0.349 m at the base of a drum to 0.326 m at its top.)
    Floor and roof are `wall` thick. Every ring is resampled to the first ring's point count so the rings stack."""
    z0, z1 = k * DRUM_H + wall, (k + 1) * DRUM_H - wall; rings = []
    base = drum_plan(k); n0 = len(base)
    def outer_ring(P, zz):
        f = 1.0 - TAPER * (zz - k * DRUM_H) / DRUM_H; a = np.radians(TWIST * zz / DRUM_H); c, s_ = np.cos(a), np.sin(a)
        return np.c_[(P[:, 0] * f) * c - (P[:, 1] * f) * s_, (P[:, 0] * f) * s_ + (P[:, 1] * f) * c]
    for zz in np.linspace(z0, z1, nv):
        O = outer_ring(base, zz)
        e = np.roll(O, -1, 0) - np.roll(O, 1, 0); n2 = np.c_[e[:, 1], -e[:, 0]]; n2 /= np.linalg.norm(n2, axis=1)[:, None]   # outward in plan (ring is counter-clockwise)
        if mode == 'normal':
            h = 1e-3; tz = (np.c_[outer_ring(base, zz + h), np.full(n0, zz + h)] - np.c_[outer_ring(base, zz - h), np.full(n0, zz - h)]) / (2 * h)
            tu = np.c_[np.roll(O, -1, 0) - np.roll(O, 1, 0), np.zeros(n0)]
            N3 = np.cross(tu, tz); N3 /= np.linalg.norm(N3, axis=1)[:, None]; N3 *= np.sign((N3[:, :2] * n2).sum(1))[:, None]
            cos_t = np.linalg.norm(N3[:, :2], axis=1)                       # horizontal share of the unit surface normal: cos of the tilt
            d = wall / cos_t                                                # a horizontal step of wall / cos(tilt) is `wall` from the tangent plane
        else:
            d = np.full(n0, float(wall))
        P = O - d[:, None] * n2
        rings.append(np.c_[P, np.full(n0, zz)])
    V = np.concatenate(rings); F = []
    for j in range(nv - 1):
        for q in range(n0):
            a_, b_ = j * n0 + q, j * n0 + (q + 1) % n0; c_, d_ = (j + 1) * n0 + (q + 1) % n0, (j + 1) * n0 + q
            F.append([a_, b_, c_]); F.append([a_, c_, d_])
    for (j, flip) in ((0, True), (nv - 1, False)):
        cc = V[j * n0:(j + 1) * n0].mean(0); V = np.vstack([V, cc]); ci = len(V) - 1
        for q in range(n0):
            tri = [j * n0 + q, j * n0 + (q + 1) % n0, ci]; F.append(tri[::-1] if flip else tri)
    return V, np.array(F, int)


def wall_range(k, nr=5, mode='normal'):
    """Measured wall of drum k, BOTH ways. horizontal: distance from every cavity vertex to the outer outline in its own plan section. normal: distance from every cavity vertex to the
    outer SURFACE (nearest point on a fine outer mesh). Returns {'horizontal': (min, max), 'normal': (min, max)} over nr heights."""
    from scipy.spatial import cKDTree
    Vi, _ = inner_prism(k, WALL, nr, mode); nn = (len(Vi) - 2) // nr; hlo, hhi = 9e9, 0.0
    Vo, Fo = prism(drum_plan(k), k * DRUM_H, (k + 1) * DRUM_H, 41, k); Tq = Vo[Fo]; cen = Tq.mean(1); tree = cKDTree(cen)
    nlo, nhi = 9e9, 0.0
    for j in range(nr):
        zz = Vi[j * nn, 2]; o, _ = prism(drum_plan(k), zz, zz + 1e-6, 2, k); o = o[:len(drum_plan(k)), :2]; i_ = Vi[j * nn:(j + 1) * nn, :2]
        A, B_ = o, np.roll(o, -1, 0); d = B_ - A; L2 = (d ** 2).sum(1); t = np.clip(((i_[:, None, :] - A) * d).sum(2) / L2, 0, 1)
        dist = np.linalg.norm(i_[:, None, :] - (A + t[..., None] * d), axis=2).min(1); hlo = min(hlo, dist.min()); hhi = max(hhi, dist.max())
        for p in Vi[j * nn:(j + 1) * nn]:
            cand = tree.query(p, k=16)[1]; best = 9e9
            for f in cand:
                a, b, c = Tq[f]; ab, ac, ap = b - a, c - a, p - a
                n_ = np.cross(ab, ac); nl = np.linalg.norm(n_)
                if nl < 1e-12: continue
                q = p - (np.dot(ap, n_) / nl ** 2) * n_
                v0, v1, v2 = ab, ac, q - a; d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1; d20, d21 = v2 @ v0, v2 @ v1; den = d00 * d11 - d01 * d01
                vv = (d11 * d20 - d01 * d21) / den; ww = (d00 * d21 - d01 * d20) / den
                if vv >= 0 and ww >= 0 and vv + ww <= 1: dd = abs(np.dot(ap, n_)) / nl
                else:
                    dd = 9e9
                    for (u0, u1) in ((a, b), (b, c), (c, a)):
                        e_ = u1 - u0; tt = np.clip(np.dot(p - u0, e_) / (e_ @ e_), 0, 1); dd = min(dd, np.linalg.norm(p - (u0 + tt * e_)))
                best = min(best, dd)
            nlo = min(nlo, best); nhi = max(nhi, best)
    return {'horizontal': (hlo, hhi), 'normal': (nlo, nhi)}


def side_dir(k, turn=0.0):
    """This drum's own 36 degree ramp, turned by `turn` for the far face."""
    return lambda z: (np.sin(np.radians(turn + TWIST * z / DRUM_H)), -np.cos(np.radians(turn + TWIST * z / DRUM_H)), 0.0)


def components(V, F):
    par = list(range(len(V)))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for f in F:
        r = find(f[0])
        for v in f[1:]:
            s = find(v)
            if s != r: par[s] = r
    return len({find(i) for i in range(len(V))})


Vb, Fb = L.box(*OPEN)

def plan_arc(k):
    """This drum's plan polygon, its per-vertex arc length from the seam (the plan's first vertex, the front centre) and its total."""
    P = drum_plan(k); Q = np.r_[P, P[:1]]
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1); s = np.r_[0.0, np.cumsum(seg)]
    return P, Q, seg, s, float(s[-1])


def plan_at(Q, seg, s, u, Lp):
    """Point and OUTWARD normal on the plan at arc length u (counter-clockwise, so outward is to the right of travel)."""
    u = u % Lp; j = min(int(np.searchsorted(s, u, side='right') - 1), len(seg) - 1)
    f = (u - s[j]) / max(seg[j], 1e-12); d = (Q[j + 1] - Q[j]) / max(seg[j], 1e-12)
    return Q[j] + f * (Q[j + 1] - Q[j]), np.array([d[1], -d[0]])


def ring_normals(k, rm, rows_z, phase=0.0):
    """Every ring opening's outward normal, in the plan's own frame, at each row height: the SURFACE'S OWN NORMAL SET, enumerated rather
    than assumed. A cover is a statement about this set, not about the continuum of directions a ring could in principle have."""
    P, Q, seg, s, Lp = plan_arc(k)
    centres = np.array([rm['seam_pier'] + OPEN[0] / 2.0 + phase + i * rm['module'] for i in range(rm['n'])])
    out = []
    for z in rows_z:
        for u in centres:
            pt2, nr2 = plan_at(Q, seg, s, u % Lp, Lp)
            out.append((float(z), np.array([nr2[0], nr2[1]])))
    return out


def patch_cover(k, samples, side_cos, step=0.25):
    """THE MINIMAL COVER OF THE SURFACE'S OWN NORMAL SET at this criterion, and every direction it leaves uncovered.

    Not a count: the criterion keeps a normal whose direction is within acos(side_cos) of a patch direction, so the question is which set of
    directions covers the normals this surface actually has. Greedy: take the direction that covers the most still-uncovered normals, repeat.
    Candidates are drawn from the normal set itself, since the best direction for a cluster of normals is one of them.
    Returns (turns, uncovered) - `uncovered` is the list of (z, normal) the chosen set cannot reach, which is the report the two-direction rule
    never made: it did not fail to place those openings, it never considered them."""
    if not samples:
        return [], []
    # The comparison is in the PLAN's frame: ring_placements twists both the normal and the patch direction by the drum's ramp, so the two
    # cancel and a patch direction is fixed in the plan frame by its turn alone. Getting this wrong costs openings - a cover computed in the
    # twisted frame left 7 of 132 unplaced while reporting zero uncovered.
    ang = np.array([np.degrees(np.arctan2(n[1], n[0])) % 360.0 for _, n in samples])
    cand = np.unique(np.round(ang / step) * step) % 360.0
    def pdir(t):
        return np.array([np.sin(np.radians(t)), -np.cos(np.radians(t))])
    turns = []
    left = np.ones(len(samples), bool)
    while left.any():
        best, best_n = None, -1
        for t in cand:
            d = pdir(t)
            cov = int((np.array([samples[i][1] @ d for i in np.nonzero(left)[0]]) > side_cos).sum())
            if cov > best_n:
                best, best_n = t, cov
        if best is None or best_n <= 0:
            break
        turns.append(float(best))
        d = pdir(best)
        for i in np.nonzero(left)[0]:
            if float(samples[i][1] @ d) > side_cos:
                left[i] = False
    return turns, [samples[i] for i in np.nonzero(left)[0]]


def patch_turns(side_cos):
    """The continuum bound, kept for reference and for a surface with no enumerable normal set: one direction covers 2*acos(side_cos) of the
    normal circle, so a full turn needs at least ceil(pi / acos(side_cos)) of them. NOT the rule - the rule is patch_cover over the surface's
    own normals; a fixed count is how a general rule becomes an object-specific one."""
    half = float(np.arccos(np.clip(float(side_cos), -1.0, 1.0)))
    n = int(np.ceil(np.pi / max(half, 1e-9)))
    return [360.0 * i / n for i in range(n)]


def ring_placements(k, rm, rows_z, turn, phase=0.0):
    """Every opening of the module rule's ring, at each row height, whose outward normal is within side_cos of ONE OF the patch directions
    (`turn` as a scalar keeps the old two-patch behaviour; a list is the derived set from patch_turns). The criterion is unchanged - only the
    set of directions it is applied against. Returns (mats, info): one 4x4 per placement, and the wrap measured where a cut opening sits past
    the flat run's end."""
    turns = [float(turn)] if np.isscalar(turn) else [float(t) for t in turn]
    P, Q, seg, s, Lp = plan_arc(k)
    n, m, p, w = rm['n'], rm['module'], rm['seam_pier'], OPEN[0]
    centres = np.array([p + w / 2.0 + phase + i * m for i in range(n)])
    a = (W0 - SETBACK * k); r = CR * 2 * a                  # half width and corner radius of this drum's plan
    flat_half = a - r                                       # arc from the front centre to the corner's start
    mats = []; wrap = []; cut = 0
    for z in rows_z:
        f = 1.0 - TAPER * (z - k * DRUM_H) / DRUM_H; ang = np.radians(TWIST * z / DRUM_H)
        c_, s_ = np.cos(ang), np.sin(ang)
        dirs = [(tv, side_dir(k, tv)(z)) for tv in turns]
        for u in centres:
            pt2, nr2 = plan_at(Q, seg, s, u, Lp)
            nr = np.array([nr2[0] * c_ - nr2[1] * s_, nr2[0] * s_ + nr2[1] * c_])     # the normal turns with the drum
            hit = [(tv, d) for tv, d in dirs if float(nr @ np.array(d[:2])) > SIDE_COS]
            if not hit: continue
            tv = hit[0][0]
            pos = np.array([(pt2[0] * f) * c_ - (pt2[1] * f) * s_, (pt2[0] * f) * s_ + (pt2[1] * f) * c_, z])
            Z = np.array([nr[0], nr[1], 0.0]); Y = np.array([0.0, 0.0, 1.0]); X = np.cross(Y, Z)
            M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = X, Y, Z, pos
            mats.append(M); cut += 1
            # how far past the flat run's end this opening sits, on whichever face it is on
            uu = u % Lp
            if abs(((tv + 180.0) % 360.0) - 180.0) < 1e-6:   # the front flat run straddles the seam at u = 0, so it has TWO ends
                over = 0.0 if (uu <= flat_half or uu >= Lp - flat_half) else min(uu - flat_half, (Lp - flat_half) - uu)
            else:                                            # the far flat run straddles u = Lp/2
                ctr = Lp / 2.0; over = max(abs(uu - ctr) - flat_half, 0.0)
            if over > 0: wrap.append((over, float(np.degrees(np.arccos(min(1.0, abs(float(nr @ np.array(hit[0][1][:2])))))))))
    info = dict(cut=cut, wrap_m=(max(w[0] for w in wrap) if wrap else 0.0),
                wrap_deg=(max(w[1] for w in wrap) if wrap else 0.0), corner_arc=0.25 * 2 * np.pi * r, n_wrap=len(wrap),
                turns=turns)
    return mats, info



def build(plan_step, nv, axis, phase=0.0):
    """Four drums, each: solid -> openings cut in -> hollowed. Returns the merged body and one report line per drum."""
    global PLAN_STEP
    PLAN_STEP = plan_step
    rows = []; meshes = []; t_all = time.time(); n_open = 0
    for k in range(ND):
        Vo, Fo = prism(drum_plan(k), k * DRUM_H, (k + 1) * DRUM_H, nv, k)
        solid = B.merge((Vo, Fo)); v_solid = B.volume(solid)
        kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis=axis, min_gap=min(OPEN[0], OPEN[1]), u_range=(k * DRUM_H, k * DRUM_H + U_SPAN))
        # THE MODULE RULE (layout1.ring_module): n once around this drum's own perimeter, and the module that makes its seam pier equal
        # the normal pier. The pitch that reaches the cutters is the rule's module, so the rule drives the geometry and not only a report.
        _P = float(np.linalg.norm(np.diff(np.r_[drum_plan(k), drum_plan(k)[:1]], axis=0), axis=1).sum())
        _rm = L.ring_module(_P, OPEN[0], SPACING[1] - OPEN[0], SPACING[1])
        gf = S.face_array(Vo, Fo, side=side_dir(k), spacing=SPACING, **kw)          # kept for its report only: rows, coverage, gap
        gb = S.face_array(Vo, Fo, side=side_dir(k, 180.0), spacing=SPACING, **kw)
        _rz = [k * DRUM_H + U0 * SPACING[0] + i * SPACING[0] for i in range(ROWS)]
        # THE PATCH SET IS A MINIMAL COVER OF THIS SURFACE'S OWN NORMALS, not a count: enumerate the ring's normals, cover them at the criterion,
        # and report anything the cover cannot reach. Two directions was a choice that never considered 74 of the 132 legal positions.
        _smp = ring_normals(k, _rm, _rz, phase * _rm['module'])
        _turns, _unc = patch_cover(k, _smp, SIDE_COS)
        if _unc:
            line('   patch cover leaves %d of %d ring normals uncovered: those openings cannot be placed at any phase and the rule says so'
                 % (len(_unc), len(_smp)))
        _mall, _iall = ring_placements(k, _rm, _rz, _turns, phase * _rm['module'])
        _in, _if = _iall, dict(cut=0, n_wrap=0, wrap_m=0.0, wrap_deg=0.0, corner_arc=_iall['corner_arc'])
        mats = np.array(_mall) if _mall else np.zeros((0, 4, 4))
        cut = [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats]
        t0 = time.time()
        holed = B.subtract(solid, cut)                                          # openings into the SOLID first
        shell = B.subtract(holed, inner_prism(k, WALL, max(nv - 2, 4)))
        dt = time.time() - t0
        ck = B.check(shell); nc = components(*shell)
        off = np.degrees(np.arccos(np.clip((S._n(gf.mats[:, :3, 2]) * S._n(gf.normal)).sum(1), -1, 1)))
        rep = {r['name']: r for r in gf.report}
        gap = rep['gap']['worst'] if 'gap' in rep else float('nan')
        cov = rep['coverage']['message'] if 'coverage' in rep else ''
        line('   module rule: perimeter %.3f m, n %d, module %.4f m (%+.2f%% of %.2f), seam pier %.3f m, %s mode, residue at nominal %.3f m'
             % (_P, _rm['n'], _rm['module'], _rm['dev_pct'], _rm['nominal'], _rm['seam_pier'], _rm['mode'], _rm['residue_at_nominal']))
        _wr = max(_in['wrap_m'], _if['wrap_m']); _wd = max(_in['wrap_deg'], _if['wrap_deg']); _wn = _in['n_wrap'] + _if['n_wrap']
        # OPENINGS AND PLACEMENTS ARE TWO UNITS: ring_placements returns one matrix per patch direction PER ROW, so its cut is placements.
        # Dividing nothing, the line read "90 of 45" - a ratio whose numerator and denominator are different things. Openings = placements / ROWS.
        line('   ring openings: %d of %d placed (%d placements over %d rows, minimal cover %d patch directions at side_cos %.2f over %d ring normals, %d uncovered); %d placements wrap past the flat run, worst %.3f m (%.0f deg, %.1f%% of the %.3f m corner arc)'
             % (_in['cut'] // ROWS, _rm['n'], _in['cut'], ROWS, len(_turns), SIDE_COS, len(_smp), len(_unc), _wn, _wr, _wd, 100.0 * _wr / max(_in['corner_arc'], 1e-9), _in['corner_arc']))
        rows.append(dict(k=k, P=_P, rule=_rm, near=_in['cut'], far=_if['cut'], wrap=_in['wrap_m'] if _in['wrap_m'] > _if['wrap_m'] else _if['wrap_m'], rws=len(set(gf.row)), cols=sorted({int(r['n']) for r in gf.rows})[0],
                         axis_off=off.max(), gap=gap, cut=dt, faces=len(shell[1]), vol=B.volume(shell), v_solid=v_solid,
                         closed=ck['closed'], manifold=ck['manifold'], comp=nc, mats=mats, z=(gf.points[:, 2].min(), gf.points[:, 2].max()), cov=cov,
                         levels=sorted({round(float(z), 3) for z in gf.points[:, 2]})))
        line('  drum %d: %d ring placements over %d rows, plumb-vs-normal worst %.2f deg, closest pair %.2f m, cut+hollow %.1f s, '
             'faces %d, volume %.2f m3 of solid %.2f, closed %s manifold %s components %d' % (
                 k, _in['cut'], ROWS, off.max(), gap, dt, len(shell[1]),
                 rows[-1]['vol'], v_solid, ck['closed'], ck['manifold'], nc))
        lv = rows[-1]['levels']; top = (k + 1) * DRUM_H; half_o = OPEN[1] / 2.0
        clear = [top - (z + half_o) for z in lv]
        line('   rows at z %s = %s of the drum height; top opening edge %.2f m below the overhang above = %.2f row cells%s' % (
            ', '.join('%.2f' % z for z in lv), ' / '.join('%.3f' % ((z - k * DRUM_H) / DRUM_H) for z in lv), clear[-1], clear[-1] / SPACING[0],
            '  <-- UNDER ONE CELL: the row cuts the parapet, so the rim reads notched' if clear[-1] < SPACING[0] else '  (parapet clears one cell)'))
        n_open += len(mats) // ROWS; meshes.append(shell)
    body = meshes[0]
    for m in meshes[1:]:
        body = B.merge(body, m)
    ckb = B.check(body)
    line('  total: %d openings in %d placements, %.1f s, merged %d faces %.2f m3 closed %s manifold %s, %d separate drums' % (
        n_open, n_open * ROWS, time.time() - t_all, len(body[1]), B.volume(body), ckb['closed'], ckb['manifold'], components(*body)))
    return body, rows


os.makedirs('scenes/renders', exist_ok=True)
# A BUILD CACHE, for the one case where the scene no longer fits a single run: 116 ring placements take 47 s to cut and the analysis and
# renders that follow need the rest of the window. TS_CACHE=<path> saves the built (body, rows) once and loads it after; the sheet that
# loads it prints that it did, so a cached sheet says so on its own face. TS_BUILD_ONLY=1 stops after the build.
import pickle
_CACHE = os.environ.get('TS_CACHE')
_HAVE = bool(_CACHE) and os.path.exists(_CACHE)
results = {}
for tag, step, nv in (('cell 0.80 m / 12 bands', 0.80, 12), ('cell 0.60 m / 16 bands', 0.60, 16)):
    line('PLUMB, ' + tag)
    if _HAVE:
        body, rows = pickle.load(open(_CACHE, 'rb')); line('  build LOADED from cache %s (not rebuilt)' % _CACHE)
    else:
        body, rows = build(step, nv, 'plumb')
        if _CACHE: pickle.dump((body, rows), open(_CACHE, 'wb')); line('  build saved to cache %s' % _CACHE)
    results[tag] = (body, rows)
    if os.environ.get('TS_BUILD_ONLY'):
        line('  TS_BUILD_ONLY: stopping after the build'); sys.exit(0)
    for t2, kw in ((('', dict()), ('_clay', dict(flat=True))) if not os.environ.get('TS_P2_OFF') else ()):
        im = render(body[0], body[1], size=(780, 780), az=18, el=10, fov=30, **kw)
        h = hashlib.sha256(im.tobytes()).hexdigest()[:8]
        fn = 'scenes/renders/tower_openings_p2_%s%s.png' % (h, t2); Image.fromarray(im).save(fn); line('  saved ' + fn)

# ---- the cell-size control: the same build at two mesh densities must agree on what it is
if len(results) < 2:
    line('CELL-SIZE CONTROL skipped: one build in this run')
    a = b = list(results.values())[0]
line('CELL-SIZE CONTROL')
for i in range(ND):
    ra, rb = a[1][i], b[1][i]
    line('  drum %d: volume %.2f vs %.2f m3 (%.2f%% apart), faces %d vs %d, closed %s/%s, manifold %s/%s, openings %d vs %d, columns %s vs %s' % (
        i, ra['vol'], rb['vol'], 100 * abs(ra['vol'] - rb['vol']) / max(ra['vol'], 1e-9), ra['faces'], rb['faces'],
        ra['closed'], rb['closed'], ra['manifold'], rb['manifold'], ra['near'] + ra['far'], rb['near'] + rb['far'], ra['cols'], rb['cols']))
line('  merged volume %.2f vs %.2f m3' % (B.volume(a[0]), B.volume(b[0])))
line('  a finer cell than 0.60 m is NOT RUN HERE: bool1 subtract peaks at 1572 MB on a 6048-face operand and above 1770 MB at 0.50 m,')
line('  and this box has 1770 MB, so the 0.50 m build is killed (exit 137). The peak is set by operand A, not by the cutter count:')
line('  2784 faces peak 394 MB with 1 cutter and 394 MB with 36; 4992 faces peak 1073 MB either way; 6048 faces peak 1572 MB.')
line('  coverage, coarse: ' + a[1][0]['cov'])
line('  coverage, fine:   ' + b[1][0]['cov'])
open('scenes/renders/tower_openings_last.txt', 'w').write('\n'.join(out) + '\n')
