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


def inner_prism(k, wall, nv):
    """The cavity: the drum's outline TAPERED FIRST, then offset inward by `wall` in the tapered frame, so the wall is `wall` at every height.
    (Offsetting the plan and then letting prism() taper it shrinks the wall with the taper: 0.349 m at the base of a drum to 0.326 m at its top.)
    Floor and roof are `wall` thick. Every ring is resampled to the first ring's point count so the rings stack."""
    z0, z1 = k * DRUM_H + wall, (k + 1) * DRUM_H - wall; rings = []; n0 = None
    for zz in np.linspace(z0, z1, nv):
        f = 1.0 - TAPER * (zz - k * DRUM_H) / DRUM_H; half = (W0 - SETBACK * k) * f; r = CR * 2 * (W0 - SETBACK * k) * f
        P = plan_u(half - wall, r - wall, PLAN_STEP)
        if n0 is None: n0 = len(P)
        if len(P) != n0:
            Q = np.r_[P, P[:1]]; sc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; t = np.linspace(0, sc[-1], n0, endpoint=False)
            P = np.c_[np.interp(t, sc, Q[:, 0]), np.interp(t, sc, Q[:, 1])]
        ang = np.radians(TWIST * zz / DRUM_H); c, s_ = np.cos(ang), np.sin(ang)
        rings.append(np.c_[P[:, 0] * c - P[:, 1] * s_, P[:, 0] * s_ + P[:, 1] * c, np.full(n0, zz)])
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


def wall_range(k, nr=5):
    """Measured horizontal wall of drum k: the distance from every cavity vertex to the outer outline at the same height, min and max over nr heights."""
    Vi, _ = inner_prism(k, WALL, nr); nn = (len(Vi) - 2) // nr; lo, hi = 9e9, 0.0
    for j in range(nr):
        zz = Vi[j * nn, 2]; o, _ = prism(drum_plan(k), zz, zz + 1e-6, 2, k); o = o[:len(drum_plan(k)), :2]; i = Vi[j * nn:(j + 1) * nn, :2]
        A, B_ = o, np.roll(o, -1, 0); d = B_ - A; L2 = (d ** 2).sum(1); t = np.clip(((i[:, None, :] - A) * d).sum(2) / L2, 0, 1)
        dist = np.linalg.norm(i[:, None, :] - (A + t[..., None] * d), axis=2).min(1); lo = min(lo, dist.min()); hi = max(hi, dist.max())
    return lo, hi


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


def build(plan_step, nv, axis):
    """Four drums, each: solid -> openings cut in -> hollowed. Returns the merged body and one report line per drum."""
    global PLAN_STEP
    PLAN_STEP = plan_step
    rows = []; meshes = []; t_all = time.time(); n_open = 0
    for k in range(ND):
        Vo, Fo = prism(drum_plan(k), k * DRUM_H, (k + 1) * DRUM_H, nv, k)
        solid = B.merge((Vo, Fo)); v_solid = B.volume(solid)
        kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis=axis, min_gap=min(OPEN[0], OPEN[1]), u_range=(k * DRUM_H, k * DRUM_H + U_SPAN))
        gf = S.face_array(Vo, Fo, side=side_dir(k), spacing=SPACING, **kw)
        gb = S.face_array(Vo, Fo, side=side_dir(k, 180.0), spacing=SPACING, **kw)
        mats = np.concatenate([gf.mats, gb.mats])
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
        rows.append(dict(k=k, near=len(gf.points), far=len(gb.points), rws=len(set(gf.row)), cols=sorted({int(r['n']) for r in gf.rows})[0],
                         axis_off=off.max(), gap=gap, cut=dt, faces=len(shell[1]), vol=B.volume(shell), v_solid=v_solid,
                         closed=ck['closed'], manifold=ck['manifold'], comp=nc, mats=mats, z=(gf.points[:, 2].min(), gf.points[:, 2].max()), cov=cov,
                         levels=sorted({round(float(z), 3) for z in gf.points[:, 2]})))
        line('  drum %d: %d near + %d far (%d rows x %d columns), plumb-vs-normal worst %.2f deg, closest pair %.2f m, cut+hollow %.1f s, '
             'faces %d, volume %.2f m3 of solid %.2f, closed %s manifold %s components %d' % (
                 k, len(gf.points), len(gb.points), len(set(gf.row)), rows[-1]['cols'], off.max(), gap, dt, len(shell[1]),
                 rows[-1]['vol'], v_solid, ck['closed'], ck['manifold'], nc))
        lv = rows[-1]['levels']; top = (k + 1) * DRUM_H; half_o = OPEN[1] / 2.0
        clear = [top - (z + half_o) for z in lv]
        line('   rows at z %s = %s of the drum height; top opening edge %.2f m below the overhang above = %.2f row cells%s' % (
            ', '.join('%.2f' % z for z in lv), ' / '.join('%.3f' % ((z - k * DRUM_H) / DRUM_H) for z in lv), clear[-1], clear[-1] / SPACING[0],
            '  <-- UNDER ONE CELL: the row cuts the parapet, so the rim reads notched' if clear[-1] < SPACING[0] else '  (parapet clears one cell)'))
        n_open += len(mats); meshes.append(shell)
    body = meshes[0]
    for m in meshes[1:]:
        body = B.merge(body, m)
    ckb = B.check(body)
    line('  total: %d openings, %.1f s, merged %d faces %.2f m3 closed %s manifold %s, %d separate drums' % (
        n_open, time.time() - t_all, len(body[1]), B.volume(body), ckb['closed'], ckb['manifold'], components(*body)))
    return body, rows


os.makedirs('scenes/renders', exist_ok=True)
results = {}
for tag, step, nv in (('cell 0.80 m / 12 bands', 0.80, 12), ('cell 0.60 m / 16 bands', 0.60, 16)):
    line('PLUMB, ' + tag)
    body, rows = build(step, nv, 'plumb'); results[tag] = (body, rows)
    for t2, kw in (('', dict()), ('_clay', dict(flat=True))):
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
