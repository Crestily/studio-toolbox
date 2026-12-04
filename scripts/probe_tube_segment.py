# Slab the TUBE, not the solid: a closed tube segment needs no floor and no ceiling, so splitting a hollow body loses no material.
# Outer wall from z0 to z1, inner wall reversed, an annular cap at each end (a ring of quads between the outer and inner outline).
# Each segment is a valid solid, so it can be cut; the union of cut segments is the hollow drum with its windows.
# python3 -u scripts/probe_tube_segment.py STEP BANDS SEGMENTS
import sys, os, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L, bool1 as B

W0, CR, DRUM_H, TAPER, TWIST, WALL = 12.3, 0.18, 8.0, 0.05, 36.0, 0.35
OPEN, SPACING, SIDE_COS, U0 = (1.1, 1.8, 1.0), (2.4, 2.0), 0.9, 0.66


def peak():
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


def ring(P, zz):
    f = 1. - TAPER * zz / DRUM_H; ang = np.radians(TWIST * zz / DRUM_H); c, s_ = np.cos(ang), np.sin(ang)
    return np.c_[(P[:, 0] * f) * c - (P[:, 1] * f) * s_, (P[:, 0] * f) * s_ + (P[:, 1] * f) * c, np.full(len(P), zz)]


def resample(P, n):
    """Same outline at n points: the annular caps need the outer and inner rings to have the SAME count, and the inner plan is shorter."""
    Q = np.r_[P, P[:1]]; sc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    t = np.linspace(0, sc[-1], n, endpoint=False)
    return np.c_[np.interp(t, sc, Q[:, 0]), np.interp(t, sc, Q[:, 1])]


def tube_segment(Po, Pi, z0, z1, nv, disk_lo=False, disk_hi=False):
    """Closed tube: outer wall, inner wall reversed, annular cap at each end. No floor, no ceiling, so the interior runs through."""
    Pi = resample(Pi, len(Po)); nP = len(Po); V = []; O = []; I = []
    for zz in np.linspace(z0, z1, nv):
        O.append(ring(Po, zz)); I.append(ring(Pi, zz))
    for j in range(nv): V.append(O[j]); V.append(I[j])
    V = np.concatenate(V); nO = len(Po); nI = len(Pi); stride = nO + nI
    F = []
    def oi(j, q): return j * stride + (q % nO)
    def ii(j, q): return j * stride + nO + (q % nI)
    for j in range(nv - 1):
        for q in range(nO):
            a_, b_ = oi(j, q), oi(j, q + 1); c_, d_ = oi(j + 1, q + 1), oi(j + 1, q)
            F.append([a_, b_, c_]); F.append([a_, c_, d_])                      # outer wall, outward
            a_, b_ = ii(j, q), ii(j, q + 1); c_, d_ = ii(j + 1, q + 1), ii(j + 1, q)
            F.append([a_, c_, b_]); F.append([a_, d_, c_])                      # inner wall, inward (reversed)
    for (j, flip, dk) in ((0, True, disk_lo), (nv - 1, False, disk_hi)):          # bottom cap faces -z (flip), top cap faces +z
        if dk:                                                                  # a floor / roof slab: fan the OUTER ring to the centre, no annulus (the annulus plus a disk would leave each inner edge with three faces)
            c = V[j * stride:j * stride + nO].mean(0); V = np.vstack([V, c]); ci = len(V) - 1
            for q in range(nO):
                tri = [oi(j, q), oi(j, q + 1), ci]
                F.append(tri[::-1] if flip else tri)
        else:
            for q in range(nO):
                a_, b_ = oi(j, q), oi(j, q + 1); c_, d_ = ii(j, q + 1), ii(j, q)
                tri = [a_, b_, c_]; tri2 = [a_, c_, d_]
                F.append(tri[::-1] if flip else tri); F.append(tri2[::-1] if flip else tri2)   # annular cap: the interior runs through
    return V, np.array(F, int)


step, nv, NS = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
half = W0; r = CR * 2 * half
Po = plan_u(half, r, step); Pi = plan_u(half - WALL, r - WALL, step)
side = lambda z: (np.sin(np.radians(TWIST * z / DRUM_H)), -np.cos(np.radians(TWIST * z / DRUM_H)), 0.)
Vb, Fb = L.box(*OPEN)
Vo, Fo = tube_segment(Po, Pi, 0., DRUM_H, nv, disk_lo=True, disk_hi=True)
ck0 = B.check((Vo, Fo)); v0 = B.volume((Vo, Fo))
Vp, Fp = [], []                                                              # placements come from a plain prism: a tube's inner wall doubles them
for zz in np.linspace(0., DRUM_H, nv):
    Vp.append(ring(Po, zz))
Vp = np.concatenate(Vp); Fp = []
for j in range(nv - 1):
    for q in range(len(Po)):
        a_, b_ = j * len(Po) + q, j * len(Po) + (q + 1) % len(Po); c_, d_ = (j + 1) * len(Po) + (q + 1) % len(Po), (j + 1) * len(Po) + q
        Fp.append([a_, b_, c_]); Fp.append([a_, c_, d_])
Fp = np.array(Fp, int)
print('whole tube: faces %d, volume %.2f m3 (expected %.2f), closed %s manifold %s' % (
    len(Fo), v0, B.volume(B.merge((Vo, Fo))) if False else 609.20, ck0['closed'], ck0['manifold']))
whole = B.merge((Vo, Fo))

# windows, placed on the outer surface of the whole drum so placements do not move when it is split
gf = S.face_array(Vp, Fp, side=side, spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0, min_gap=1.1)
gb = S.face_array(Vp, Fp, side=lambda z: (np.sin(np.radians(180 + TWIST * z / DRUM_H)), -np.cos(np.radians(180 + TWIST * z / DRUM_H)), 0.),
                  spacing=SPACING, side_cos=SIDE_COS, n_cols='auto', u_start=U0, min_gap=1.1)
centres = np.concatenate([gf.points, gb.points]); mats = np.concatenate([gf.mats, gb.mats])
zs = np.unique(np.round(centres[:, 2], 6)); cuts = [0.0] + [float(0.5 * (zs[i] + zs[i + 1])) for i in range(len(zs) - 1)] + [DRUM_H]
cuts = [0.0] + cuts[1:-1][:NS - 1] + [DRUM_H]
print('segment edges', [round(e, 2) for e in cuts])
t0 = time.time(); pieces = []
for i in range(len(cuts) - 1):
    z0, z1 = cuts[i], cuts[i + 1]
    seg = B.merge(tube_segment(Po, Pi, z0, z1, max(int(round(nv * (z1 - z0) / DRUM_H)), 3),
                               disk_lo=(i == 0), disk_hi=(i == len(cuts) - 2)))
    inside = [k for k in range(len(centres)) if z0 < centres[k, 2] < z1]
    cut = [(Vb @ mats[k][:3, :3].T + mats[k][:3, 3], Fb) for k in inside]
    out = B.subtract(seg, cut) if cut else seg
    ck = B.check(out)
    print('  segment %.2f..%.2f: %d windows, faces %d, volume %.2f, closed %s manifold %s, peak %.0f MB, %.1fs' % (
        z0, z1, len(cut), len(out[1]), B.volume(out), ck['closed'], ck['manifold'], peak(), time.time() - t0))
    pieces.append(out)
body = pieces[0]
for p in pieces[1:]: body = B.merge(body, p)
ckb = B.check(body)
print('union: faces %d, volume %.2f m3 (whole-drum cut at this cell: 585.62), closed %s manifold %s, peak %.0f MB, %.1fs' % (
    len(body[1]), B.volume(body), ckb['closed'], ckb['manifold'], peak(), time.time() - t0))
