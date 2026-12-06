"""Pin: fastdist1.mesh_distance_culled returns the SAME number as kinem1.mesh_distance, on the same meshes, at distances
from a crossing out to far apart - and the comparison is shown to be able to fail, by tightening the cull until it does.

Why this pin exists: fastdist1 is an ENGINE change to the distance every other lamp check stands on. A faster distance that
silently loses the pair holding the minimum would make a certificate green on a body that touches. So the claim it makes
("the prefilter cannot discard the pair holding the minimum") is checked against the unculled routine, not asserted.

Closed-form-free on purpose: the reference here is the old implementation, which is exactly what has to be reproduced.
"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kinem1 as K
import fastdist1 as FD


def cube(c, s):
    c = np.asarray(c, float)
    h = s / 2.0
    V = np.array([[x, y, z] for x in (-h, h) for y in (-h, h) for z in (-h, h)]) + c
    F = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1],
                  [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    return V, F


def sphere(c, r, n=16):
    th = np.linspace(0, np.pi, n)
    ph = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False)
    V = np.array([[r * np.sin(t) * np.cos(p), r * np.sin(t) * np.sin(p), r * np.cos(t)]
                  for t in th for p in ph]) + np.asarray(c, float)
    F = []
    for i in range(n - 1):
        for j in range(2 * n):
            a, b = i * 2 * n + j, i * 2 * n + (j + 1) % (2 * n)
            c2, d = (i + 1) * 2 * n + j, (i + 1) * 2 * n + (j + 1) % (2 * n)
            F.append([a, b, d]); F.append([a, d, c2])
    return V, np.array(F)


fails = []


def check(name, cond, detail):
    if not cond:
        fails.append('%s: %s' % (name, detail))
    print('  %-50s %s  %s' % (name, 'ok' if cond else 'FAIL', detail))


BIG = sphere((0, 0, 0), 50.0, 20)          # 800 triangles, diagonal 100
cases = [('crossing (box inside the sphere surface)', 49.0),
         ('0.5 mm apart', 50.5), ('5 mm apart', 55.0), ('50 mm apart', 100.0), ('500 mm apart', 550.0)]
for label, x in cases:
    small = cube((x, 0, 0), 10.0)
    ref = K.mesh_distance(BIG, small)
    got = FD.mesh_distance_culled(BIG, small)
    check('agrees with the reference: %s' % label, abs(ref - got) < 1e-9,
          'ref %.9f culled %.9f' % (ref, got))

# the cull must be shown able to lose the minimum when it is too tight, or the agreement above proves nothing
tight = [abs(FD.mesh_distance_culled(cube((x, 0, 0), 10.0), BIG, cull_scale=0.5) - K.mesh_distance(BIG, cube((x, 0, 0), 10.0)))
         for _l, x in cases]
check('a cull tightened by half DISAGREES somewhere (falsification)', max(tight) > 1e-6,
      'worst disagreement %.3e mm over %d cases' % (max(tight), len(tight)))

# a crossing must come back as exactly 0.0, not as a small positive number, from both implementations
small = cube((49.0, 0, 0), 10.0)
check('a crossing is exactly 0.0 in both', K.mesh_distance(BIG, small) == 0.0 == FD.mesh_distance_culled(BIG, small),
      'ref %r culled %r' % (K.mesh_distance(BIG, small), FD.mesh_distance_culled(BIG, small)))

print('FAILED: %s' % '; '.join(fails) if fails else 'all checks green')
sys.exit(1 if fails else 0)
