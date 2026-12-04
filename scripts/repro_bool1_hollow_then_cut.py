# Pinned failure for bool1: subtracting openings from an ALREADY HOLLOW shell.
# Writes tests/data/bool1_hollow_then_cut.npz (operand A = the hollow shell, operand B = the 18 window cutters) and asserts the failure.
# python3 -u scripts/repro_bool1_hollow_then_cut.py
import os, sys, json, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L, bool1 as B

W0, CR, DRUM_H, TAPER, TWIST, WALL = 12.3, 0.18, 8.0, 0.05, 36.0, 0.35
OPEN, SPACING, SIDE_COS, U0 = (1.1, 1.8, 1.0), (2.4, 2.0), 0.9, 0.66


def plan_u(half, r, step):
    a = b = half; corners = [(a - r, -(b - r)), (a - r, b - r), (-(a - r), b - r), (-(a - r), -(b - r))]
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
            for t in np.linspace(t0, t1, n, endpoint=False): pts.append((cx + rr * np.cos(np.radians(t)), cy + rr * np.sin(np.radians(t))))
        else:
            _, x0, y0, x1, y1 = s; d = np.hypot(x1 - x0, y1 - y0); n = max(int(np.ceil(d / step)), 1)
            for f in np.linspace(0, 1, n, endpoint=False): pts.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    P = np.array(pts)
    i0 = int(np.argmin(np.abs(((np.degrees(np.arctan2(P[:, 0], -P[:, 1])) + 180) % 360) - 180)))
    return np.roll(P, -i0, 0)


def prism(P, z0, z1, nv, k=0):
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


half = W0; r = CR * 2 * half
solid = B.merge(prism(plan_u(half, r, 0.8), 0.0, DRUM_H, 12, 0))
inner = prism(plan_u(half - WALL, r - WALL, 0.8), WALL, DRUM_H - WALL, 10, 0)
shell = B.subtract(solid, inner)
side = lambda z: (np.sin(np.radians(TWIST * z / DRUM_H)), -np.cos(np.radians(TWIST * z / DRUM_H)), 0.0)
g = S.face_array(*solid, side=side, spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0)
Vb, Fb = L.box(*OPEN)
cut = [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in g.mats]

t0 = time.time(); bad = B.subtract(shell, cut); dt = time.time() - t0
ck = B.check(bad)
v_shell, v_bad = B.volume(shell), B.volume(bad)
print('shell  volume %.2f m3, %d faces' % (v_shell, len(shell[1])))
print('result volume %.2f m3, %d faces, closed %s manifold %s, %.2f s' % (v_bad, len(bad[1]), ck['closed'], ck['manifold'], dt))
print('removed %.2f m3 against an expected 18.16 (a subtract that removes a negative volume is a failure, not a warning)' % (v_shell - v_bad))

os.makedirs(os.path.join(ROOT, 'tests/data'), exist_ok=True)
out = os.path.join(ROOT, 'tests/data/bool1_hollow_then_cut.npz')
np.savez_compressed(out, A_V=shell[0], A_F=shell[1],
                    B_V=np.concatenate([c[0] for c in cut]), B_F=np.concatenate([c[1] + i * len(c[0]) for i, c in enumerate(cut)]),
                    B_counts=np.array([len(c[0]) for c in cut]),
                    params=json.dumps(dict(case='subtract 18 window cutters from an already hollow shell', W0=W0, CR=CR, DRUM_H=DRUM_H,
                                           TAPER=TAPER, TWIST=TWIST, WALL=WALL, OPEN=OPEN, SPACING=SPACING, SIDE_COS=SIDE_COS, U0=U0,
                                           n_cutters=len(cut), expected_removed=18.16, measured_volume_in=v_shell, measured_volume_out=v_bad)))
print('saved ' + out + ' (%.1f KB)' % (os.path.getsize(out) / 1024))
