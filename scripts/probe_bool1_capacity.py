# bool1 capacity probe: how much memory one subtract costs, and whether cutting the openings in batches gets around it.
# Builds one tower drum (12.3 m half width, 36 deg per 8 m twist, 0.35 m wall), places the window cutters, then cuts them either in one
# call or in N batches, printing RSS after each step so the peak is attributable.
# python3 -u scripts/probe_bool1_capacity.py STEP BANDS BATCHES
#   scripts/probe_bool1_capacity.py 0.8 12 1     -> 2784-face solid, 36 cutters, one call
#   scripts/probe_bool1_capacity.py 0.5 20 4     -> ~5800-face solid, 36 cutters, four calls
import sys, os, time, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L, bool1 as B

W0, CR, DRUM_H, TAPER, TWIST, WALL = 12.3, 0.18, 8.0, 0.05, 36.0, 0.35
OPEN, SPACING, SIDE_COS, U0 = (1.1, 1.8, 1.0), (2.4, 2.0), 0.9, 0.66


def rss(tag):
    d = {l.split(':')[0]: l.split()[1] for l in open('/proc/self/status') if l.startswith(('VmRSS', 'VmHWM'))}
    print('   %-14s rss %6.0f MB  peak %6.0f MB' % (tag, int(d['VmRSS']) / 1024, int(d['VmHWM']) / 1024), flush=True)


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


step, nv, nb = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
half = W0; r = CR * 2 * half
Vo, Fo = prism(plan_u(half, r, step), 0., DRUM_H, nv, 0)
solid = B.merge((Vo, Fo)); vs = B.volume(solid); rss('solid')
side = lambda t: (lambda z: (np.sin(np.radians(t + TWIST * z / DRUM_H)), -np.cos(np.radians(t + TWIST * z / DRUM_H)), 0.))
Vb, Fb = L.box(*OPEN)
gf = S.face_array(Vo, Fo, side=side(0.), spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0, min_gap=1.1)
gb = S.face_array(Vo, Fo, side=side(180.), spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0, min_gap=1.1)
cut = [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in np.concatenate([gf.mats, gb.mats])]
rss('array')
t0 = time.time(); cur = solid; grp = max(len(cut) // nb, 1)
for i in range(0, len(cut), grp):
    cur = B.subtract(cur, cut[i:i + grp]); ck = B.check(cur)
    print('   batch %d/%d (%d cutters): faces %d volume %.2f closed %s manifold %s  %.1fs' % (
        i // grp + 1, int(np.ceil(len(cut) / grp)), len(cut[i:i + grp]), len(cur[1]), B.volume(cur), ck['closed'], ck['manifold'], time.time() - t0), flush=True)
t1 = time.time(); rss('cut done')
shell = B.subtract(cur, prism(plan_u(half - WALL, r - WALL, step), WALL, DRUM_H - WALL, max(nv - 2, 4), 0))
ck = B.check(shell); rss('hollow')
print(json.dumps(dict(step=step, bands=nv, batches=nb, solid_faces=len(Fo), cutters=len(cut), cut_s=round(t1 - t0, 1),
                      hollow_s=round(time.time() - t1, 1), faces=len(shell[1]), volume=round(B.volume(shell), 2),
                      v_solid=round(vs, 2), closed=bool(ck['closed']), manifold=bool(ck['manifold']))))
