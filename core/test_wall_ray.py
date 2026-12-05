"""Pin for the RAY wall instrument (scripts/wall_ray.py), and for the pairing's failure beside it.

The case: a wall thickness reported from a vertex pairing is a LOWER BOUND (docs/AUTHORING.md), and the capital's p5 7.81 mm was
quoted as a measurement for hours. The ray is the instrument to quote - but a ray cast whose reach, glancing filter and failure mode
are not pinned is the same fault one level down, so this file pins all three, in BOTH directions:

  1. THE RIVAL IS MEASURABLY WRONG: a 2 mm slab whose two grids are offset by half a cell. The pairing returns ZERO measurements -
     it cannot see a wall that is there - and the ray reads 0.002000 m on every accepted face. This is the case the pin exists for;
     a pin on a body where both instruments agree proves nothing about either.
  2. THE CONTROL: where both are right, both read 0.010000 - so 1 is not passing because the instruments are unrelated.
  3. THE RAY'S OWN FAILURE MODE, PINNED SO IT CANNOT BE QUOTED AS A WALL: on a coarsely sampled curved shell the face normal is a
     CHORD, so the ray leaves the surface and crosses the lumen. A 2 mm shell at r 20 mm with 8 segments reads 0.036955 m - the
     diameter, not the wall - while the pairing reads 0.0020 correctly. The ray is not simply better than the pairing; it is better
     on flat walls and it has this artefact on coarse curved ones.
  4. REACH IS A REFUSAL, NOT A GUESS: a 60 mm wall with max_t 50 mm returns nan on every face, and 0.060000 when the reach allows.
  5. THE GLANCING FILTER IS LIVE AND ITS TOLERANCE DECIDES: on a wedge with an 80 degree slope the first hits at 30 degrees of
     tolerance are REJECTED AND COUNTED, and loosening to 85 degrees accepts them.
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')]
import wall_ray as R
import wall_thickness as W

ok = True
def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


def slab(t, Wx=0.040, Wy=0.040, n=5, off=(0.0, 0.0)):
    """A closed flat slab of thickness t in z; the top grid is aligned, the bottom grid offset by `off` metres."""
    def grid(z, dx, dy):
        xs = np.linspace(-Wx / 2 + dx, Wx / 2 + dx, n + 1); ys = np.linspace(-Wy / 2 + dy, Wy / 2 + dy, n + 1)
        return np.array([[x, y, z] for x in xs for y in ys])
    top, bot = grid(t, 0, 0), grid(0.0, off[0], off[1])
    V = np.vstack([top, bot]); F = []
    for base, flip in ((0, False), (len(top), True)):
        for i in range(n):
            for j in range(n):
                a = base + i * (n + 1) + j; b = a + 1; c = a + (n + 1); dd = c + 1
                F.extend([[a, b, c], [b, dd, c]] if flip else [[a, c, b], [b, c, dd]])
    return V, np.array(F)


def shell(t=0.002, r0=0.020, nseg=8, nz=3, h=0.040):
    """Two concentric cylinders, r0 and r0+t, nseg segments around: a coarsely sampled curved wall."""
    th = np.linspace(0, 2 * np.pi, nseg, endpoint=False); zs = np.linspace(0, h, nz + 1)
    g = lambda r: np.array([[r * np.cos(a), r * np.sin(a), z] for z in zs for a in th])
    out, inn = g(r0 + t), g(r0); F = []
    for base, flip in ((0, False), (len(out), True)):
        for i in range(nz):
            for j in range(nseg):
                j2 = (j + 1) % nseg
                a = base + i * nseg + j; b = base + i * nseg + j2; c = a + nseg; dd = b + nseg
                F.extend([[a, b, c], [b, dd, c]] if flip else [[a, c, b], [b, c, dd]])
    return np.vstack([out, inn]), np.array(F)


def wedge(slope_deg, Wx=0.040, L=0.040):
    """A closed prism whose top face rises at slope_deg: a first hit at 90 - slope degrees of incidence."""
    s = np.tan(np.radians(slope_deg)) * L
    V = np.array([(x, y, z) for x in (0.0, Wx) for (y, z) in ((0.0, 0.0), (L, 0.0), (L, s))], float)
    F = [(0, 1, 2), (3, 5, 4)]
    for a, b in ((0, 1), (1, 2), (2, 0)):
        F.extend([(a, b, a + 3), (b, b + 3, a + 3)])
    return V, np.array(F, int)


# 1. THE CASE THE PIN EXISTS FOR: a 2 mm wall the pairing cannot see.
V, F = slab(0.002, off=(0.004, 0.004))
T = W.thickness(V, F, reach=0.05)
d = R.wall_ray_faces(V, F, max_t=0.05)
th = d['thickness'][~np.isnan(d['thickness'])]
chk('the PAIRING returns NO measurement on a 2 mm wall with the grids offset half a cell', len(T) == 0, 'n=%d of %d vertices' % (len(T), len(V)))
chk('...and the RAY reads the wall exactly', len(th) > 0 and abs(float(np.median(th)) - 0.002) < 1e-9,
    'median %.6f m over %d of %d faces' % (float(np.median(th)) if len(th) else float('nan'), len(th), d['n_faces']))
chk('...on every accepted face, not on the median alone', len(th) > 0 and float(np.ptp(th)) < 1e-9, 'spread %.3e m' % (float(np.ptp(th)) if len(th) else float('nan')))

# 2. THE CONTROL: where both can see the wall, both are right.
V2, F2 = slab(0.010)
T2 = W.thickness(V2, F2, reach=0.05); d2 = R.wall_ray_faces(V2, F2, max_t=0.05)
th2 = d2['thickness'][~np.isnan(d2['thickness'])]
chk('control: on an ALIGNED 10 mm slab both instruments read 0.010000',
    len(T2) > 0 and abs(float(np.median(T2)) - 0.010) < 1e-9 and abs(float(np.median(th2)) - 0.010) < 1e-9,
    'pairing %.6f, ray %.6f' % (float(np.median(T2)), float(np.median(th2))))

# 3. THE RAY'S OWN ARTEFACT, pinned as a limit rather than a defect: the chord across a coarse curved shell.
V3, F3 = shell()
T3 = W.thickness(V3, F3, reach=0.05); d3 = R.wall_ray_faces(V3, F3, max_t=0.05)
th3 = d3['thickness'][~np.isnan(d3['thickness'])]
chk('on a coarse 2 mm shell the RAY reads the CHORD across the lumen (the diameter, not the wall)',
    len(th3) > 0 and float(np.median(th3)) > 0.030, 'ray median %.6f m' % (float(np.median(th3)) if len(th3) else float('nan')))
chk('...and the PAIRING reads that same shell correctly, so neither instrument is primary on every body',
    len(T3) > 0 and abs(float(np.median(T3)) - 0.002) < 1e-6, 'pairing median %.6f m' % (float(np.median(T3)) if len(T3) else float('nan')))

# 4. REACH IS A REFUSAL.
V4, F4 = slab(0.060)
d4 = R.wall_ray_faces(V4, F4, max_t=0.05)
chk('a 60 mm wall with a 50 mm reach returns nan on EVERY face (a refusal, not a guess)',
    int((~np.isnan(d4['thickness'])).sum()) == 0, 'accepted %d of %d' % (int((~np.isnan(d4['thickness'])).sum()), d4['n_faces']))
d4b = R.wall_ray_faces(V4, F4, max_t=0.10)
chk('...and the same wall reads 0.060000 when the reach allows it',
    abs(float(np.nanmedian(d4b['thickness'])) - 0.060) < 1e-9, 'median %.6f m' % float(np.nanmedian(d4b['thickness'])))

# 5. THE GLANCING FILTER IS LIVE AND ITS TOLERANCE DECIDES.
V5, F5 = wedge(80.0)
d30 = R.wall_ray_faces(V5, F5, max_t=0.05, max_angle_deg=30.0)
d85 = R.wall_ray_faces(V5, F5, max_t=0.05, max_angle_deg=85.0)
chk('at 30 degrees the near-parallel first hits are REJECTED and counted', d30['n_rejected_first_hit'] > 0,
    'rejected %d of %d faces, distances %s' % (d30['n_rejected_first_hit'], d30['n_faces'], np.round(d30['rejected_dist'], 5).tolist()))
chk('...and loosening to 85 degrees accepts them, so the filter is doing something and not merely present',
    d85['n_rejected_first_hit'] == 0 and int((~np.isnan(d85['thickness'])).sum()) > int((~np.isnan(d30['thickness'])).sum()),
    'accepted %d at 30 deg against %d at 85 deg' % (int((~np.isnan(d30['thickness'])).sum()), int((~np.isnan(d85['thickness'])).sum())))

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
