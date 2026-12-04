# THE TOWER OPENINGS, end to end, on a four-drum twisting envelope built from numbers: cut ONE opening, repeat it across each drum's
# face with per-instance orientation from the local normal, do the far side as a second call with the side turned 180 degrees (a mirror is
# not the far side on a twisting body), then hollow each drum so the openings are windows, not pockets.
# ORDER MATTERS: (solid - openings) - inner shell works; (solid - inner shell) - openings returns the complement and an invalid solid.
# python3 -u scenes/tower_openings.py
import os, sys, time, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L, bool1 as B
from surf_view import render
from PIL import Image

# ---- envelope parameters, all numbers
W0 = 12.3          # half width across the flats, base drum
CR = 0.18          # corner radius as a fraction of the full width
DRUM_H = 8.0       # one drum
ND = 4             # drums
SETBACK = 2.20     # inward step at each terrace
TAPER = 0.05       # each drum narrows this fraction of its own half width, foot to top
TWIST = 36.0       # degrees of azimuth per drum, continuous
WALL = 0.35        # wall thickness
OPEN = (1.1, 1.8, 1.0)   # opening width, height, cutter depth (deeper than the wall: a window, not a pocket)
SPACING = (2.4, 2.0)     # row step, column step
SIDE_COS = 0.9
U0 = 0.66          # row phase, chosen so no opening clips a floor or ceiling slab


def plan_u(half, r, step):
    """Rounded-square outline sampled at even arc length, counter-clockwise, starting at the front centre (azimuth 0 = -y)."""
    a = b = half
    corners = [(a - r, -(b - r)), (a - r, b - r), (-(a - r), b - r), (-(a - r), -(b - r))]
    starts = [-90.0, 0.0, 90.0, 180.0]; segs = []
    for i in range(4):
        cx, cy = corners[i]; t0 = starts[i]
        segs.append(('arc', cx, cy, r, t0, t0 + 90.0))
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
    """Closed solid of one plan between two heights, tapering over the drum and rotating with it. Triangles, caps as fans."""
    nP = len(P); V = []
    for zz in np.linspace(z0, z1, nv):
        f = 1.0 - TAPER * (zz - k * DRUM_H) / DRUM_H; ang = np.radians(TWIST * zz / DRUM_H)
        c, s_ = np.cos(ang), np.sin(ang)
        V.append(np.c_[(P[:, 0] * f) * c - (P[:, 1] * f) * s_, (P[:, 0] * f) * s_ + (P[:, 1] * f) * c, np.full(nP, zz)])
    V = np.concatenate(V); F = []
    for j in range(nv - 1):
        for q in range(nP):
            a_, b_ = j * nP + q, j * nP + (q + 1) % nP; c_, d_ = (j + 1) * nP + (q + 1) % nP, (j + 1) * nP + q
            F.append([a_, b_, c_]); F.append([a_, c_, d_])
    for (j, flip) in ((0, True), (nv - 1, False)):
        c = V[j * nP:(j + 1) * nP].mean(0); V = np.vstack([V, c]); ci = len(V) - 1
        for q in range(nP):
            tri = [j * nP + q, j * nP + (q + 1) % nP, ci]
            F.append(tri[::-1] if flip else tri)
    return V, np.array(F, int)


def drum_plan(k, inset=0.0):
    half = W0 - SETBACK * k
    r = CR * 2 * half
    return plan_u(half - inset, r - inset, 0.8)


def side_dir(k, turn=0.0):
    """The face direction as a function of height: this drum's own 36 deg ramp, turned by `turn` for the far side."""
    return lambda z: (np.sin(np.radians(turn + TWIST * z / DRUM_H)), -np.cos(np.radians(turn + TWIST * z / DRUM_H)), 0.0)


out = []
def line(s):
    print(s); out.append(s)


def az(P):
    v = P / np.maximum(np.linalg.norm(P[:, :2], axis=1), 1e-12)[:, None]
    return np.degrees(np.arctan2(v[:, 0], -v[:, 1]))


Vb, Fb = L.box(*OPEN)


def cutters(mats):
    return [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats]


def components(V, F):
    """Connected components of the surface. One component = the openings reach the inner void (windows). Two = they are pockets."""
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


def overlaps(mats):
    """Adjacent placements whose openings would touch: the check that belongs at authoring time, like the sector rule."""
    P = mats[:, :3, 3]; n = 0
    for i in range(len(P)):
        d = np.linalg.norm(P - P[i], axis=1); n += int(((d > 1e-9) & (d < max(OPEN[0], OPEN[1]))).sum())
    return n // 2


t_all = time.time(); total_f = total_b = 0; meshes = []
for k in range(ND):
    Vo, Fo = prism(drum_plan(k), k * DRUM_H, (k + 1) * DRUM_H, 12, k)
    solid = B.merge((Vo, Fo))
    gf = S.face_array(Vo, Fo, side=side_dir(k), up=(0, 0, 1), spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0)
    gb = S.face_array(Vo, Fo, side=side_dir(k, 180.0), up=(0, 0, 1), spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0)
    ang = np.degrees(np.arccos(np.clip((gf.mats[:, :3, 2] * S._n(gf.normal)).sum(1), -1, 1)))
    ideal = np.array([side_dir(k)(z) for z in gf.points[:, 2]])
    trk = np.degrees(np.arccos(np.clip((S._n(gf.normal) * ideal).sum(1), -1, 1))).max()
    v_solid = B.volume(solid)
    t0 = time.time()
    holed = B.subtract(solid, cutters(np.concatenate([gf.mats, gb.mats])))     # openings first, into the solid
    shell = B.subtract(holed, prism(drum_plan(k, WALL), k * DRUM_H + WALL, (k + 1) * DRUM_H - WALL, 10, k))   # then hollow it
    dt = time.time() - t0
    ck = B.check(shell); nc = components(*shell)
    line('drum %d: half width %.2f, front %d + far %d openings (%d rows x %d columns each), orientation worst %.2f deg, tracking worst %.2f deg, '
         'overlapping placements %d, cut+hollow %.1f s, faces %d, volume %.2f m3 (solid %.2f, openings+void removed %.2f), '
         'closed %s manifold %s surface components %d' % (
             k, W0 - SETBACK * k, len(gf.points), len(gb.points), len(set(gf.row)), sorted({int(r['n']) for r in gf.rows})[0],
             ang.max(), trk, overlaps(gf.mats), dt, len(shell[1]), B.volume(shell), v_solid, v_solid - B.volume(shell), ck['closed'], ck['manifold'], nc))
    line('   positions: z %.2f..%.2f, azimuth %.1f..%.1f, columns at %.2f m, rows at %.2f m, distinct faces per row %s' % (
        gf.points[:, 2].min(), gf.points[:, 2].max(), az(gf.points).min(), az(gf.points).max(), SPACING[1], SPACING[0],
        [len(set(gf.face[gf.row == r])) for r in sorted(set(gf.row))]))
    total_f += len(gf.points); total_b += len(gb.points); meshes.append(shell)
line('%d drums: %d openings on the near faces, %d on the far faces, %d in total, %.1f s for the whole build' % (
    ND, total_f, total_b, total_f + total_b, time.time() - t_all))
body = meshes[0]
for m in meshes[1:]:
    body = B.merge(body, m)
ckb = B.check(body)
line('merged: %d verts %d faces, volume %.2f m3, closed %s manifold %s, %d separate drums (stacked, not fused)' % (
    len(body[0]), len(body[1]), B.volume(body), ckb['closed'], ckb['manifold'], components(*body)))
line('window area: %d openings of %.2f x %.2f m = %.1f m2 of opening, %.1f%% of the %.1f m2 of wall the four drums enclose' % (
    total_f + total_b, OPEN[0], OPEN[1], (total_f + total_b) * OPEN[0] * OPEN[1], 100 * (total_f + total_b) * OPEN[0] * OPEN[1] / sum(
        2 * (2 * (W0 - SETBACK * k)) * DRUM_H for k in range(ND)), sum(2 * (2 * (W0 - SETBACK * k)) * DRUM_H for k in range(ND))))

os.makedirs('scenes/renders', exist_ok=True)
for tag, kw in (('', dict()), ('_clay', dict(flat=True))):
    im = render(body[0], body[1], size=(780, 780), az=18, el=10, fov=30, **kw)
    h = hashlib.sha256(im.tobytes()).hexdigest()[:8]
    fn = 'scenes/renders/tower_openings_p1_%s%s.png' % (h, tag); Image.fromarray(im).save(fn); line('saved ' + fn)
open('scenes/renders/tower_openings_last.txt', 'w').write('\n'.join(out) + '\n')
