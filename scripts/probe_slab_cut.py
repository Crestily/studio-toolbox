# Can a drum be cut slab by slab and re-merged, to get under bool1's operand-A memory ceiling (about 6000 faces on this box)?
# Each slab is a CLOSED solid (it needs caps, or it is not a solid), cut with the windows that fall inside it, then hollowed with its own
# floor and ceiling, then merged. Reports per-slab memory and validity, the union's volume against the whole-drum cut, and the volume the
# extra caps cost, which is the price of the decomposition.
# python3 -u scripts/probe_slab_cut.py STEP BANDS SLABS
import sys, os, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L, bool1 as B

W0, CR, DRUM_H, TAPER, TWIST, WALL = 12.3, 0.18, 8.0, 0.05, 36.0, 0.35
OPEN, SPACING, SIDE_COS, U0 = (1.1, 1.8, 1.0), (2.4, 2.0), 0.9, 0.66


def rss():
    d = {l.split(':')[0]: l.split()[1] for l in open('/proc/self/status') if l.startswith('VmHWM')}
    return int(d['VmHWM']) / 1024


def plan_u(half, r, st):
    a = b = half; corners = [(a - r, -(b - r)), (a - r, b - r), (-(a - r), b - r), (-(a - r), -(b - r))]
    starts = [-90., 0., 90., 180.]; segs = []
    for i in range(4):
        cx, cy = corners[i]; t0 = starts[i]; segs.append(('arc', cx, cy, r, t0, t0 + 90.))
        ex, ey = cx + r * np.cos(np.radians(t0 + 90)), cy + r * np.sin(np.radians(t0 + 90))
        nx, ny = corners[(i + 1) % 4]; n0 = starts[(i + 1) % 4]
        segs.append(('flat', ex, ey, nx + r * np.cos(np.radians(n0)), ny + r * np.sin(np.radians(n0))))
    pts = []
    for s in segs:
        if s[0] == 'arc':
            _, cx, cy, rr, t0, t1 = s; n = max(int(np.ceil(np.radians(t1 - t0) * rr / st)), 1)
            for t in np.linspace(t0, t1, n, endpoint=False): pts.append((cx + rr * np.cos(np.radians(t)), cy + rr * np.sin(np.radians(t))))
        else:
            _, x0, y0, x1, y1 = s; d = np.hypot(x1 - x0, y1 - y0); n = max(int(np.ceil(d / st)), 1)
            for f in np.linspace(0, 1, n, endpoint=False): pts.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    P = np.array(pts); i0 = int(np.argmin(np.abs(((np.degrees(np.arctan2(P[:, 0], -P[:, 1])) + 180) % 360) - 180)))
    return np.roll(P, -i0, 0)


def prism(P, z0, z1, nv, k=0):
    nP = len(P); V = []
    for zz in np.linspace(z0, z1, nv):
        f = 1. - TAPER * (zz - k * DRUM_H) / DRUM_H; ang = np.radians(TWIST * zz / DRUM_H); c, s_ = np.cos(ang), np.sin(ang)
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


step, nv, NS = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
half = W0; r = CR * 2 * half
side = lambda z: (np.sin(np.radians(TWIST * z / DRUM_H)), -np.cos(np.radians(TWIST * z / DRUM_H)), 0.)
Vb, Fb = L.box(*OPEN)

# windows, placed on the whole drum so the placements do not move when the drum is split
Vo, Fo = prism(plan_u(half, r, step), 0., DRUM_H, nv, 0)
gf = S.face_array(Vo, Fo, side=side, spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0, min_gap=1.1)
gb = S.face_array(Vo, Fo, side=lambda z: (np.sin(np.radians(180 + TWIST * z / DRUM_H)), -np.cos(np.radians(180 + TWIST * z / DRUM_H)), 0.),
                  spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0, min_gap=1.1)
centres = np.concatenate([gf.points, gb.points]); mats = np.concatenate([gf.mats, gb.mats])
whole_solid = B.merge((Vo, Fo)); v_solid = B.volume(whole_solid)

# slab boundaries: midway between window rows, so no cutter straddles a boundary
zs = np.unique(np.round(centres[:, 2], 6)); edges = [0.0]
for i in range(len(zs) - 1): edges.append(0.5 * (zs[i] + zs[i + 1]))
edges.append(DRUM_H)
edges = [0.0] + [float(e) for e in edges[1:-1][:NS - 1]] + [DRUM_H]
print('slab edges', [round(e, 2) for e in edges])
t0 = time.time(); pieces = []; caps = 0.0
for i in range(len(edges) - 1):
    z0, z1 = edges[i], edges[i + 1]
    slab = B.merge(prism(plan_u(half, r, step), z0, z1, max(int(nv * (z1 - z0) / DRUM_H), 3), 0))
    inside = [k for k in range(len(centres)) if z0 < centres[k, 2] < z1]
    cut = [(Vb @ mats[k][:3, :3].T + mats[k][:3, 3], Fb) for k in inside]
    s1 = B.subtract(slab, cut) if cut else slab
    inner = prism(plan_u(half - WALL, r - WALL, step), z0 + WALL, z1 - WALL, max(int(nv * (z1 - z0) / DRUM_H) - 2, 3), 0)
    s2 = B.subtract(s1, inner); ck = B.check(s2)
    caps += B.volume(s1) - B.volume(s2)
    print('  slab %.2f..%.2f: %d windows, faces %d, volume %.2f, closed %s manifold %s, peak so far %.0f MB, %.1fs' % (
        z0, z1, len(cut), len(s2[1]), B.volume(s2), ck['closed'], ck['manifold'], rss(), time.time() - t0))
    pieces.append(s2)
body = pieces[0]
for p in pieces[1:]: body = B.merge(body, p)
ckb = B.check(body)
print('union: faces %d, volume %.2f m3, closed %s manifold %s, peak %.0f MB, %.1fs' % (
    len(body[1]), B.volume(body), ckb['closed'], ckb['manifold'], rss(), time.time() - t0))
print('sum of slabs %.2f m3; the %d extra floors and ceilings cost %.2f m3 of the %.2f m3 hollow interior' % (
    sum(B.volume(p) for p in pieces), 2 * (len(pieces) - 1), caps, v_solid - B.volume(whole_solid)))
