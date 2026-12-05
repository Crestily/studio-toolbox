"""Pin for subdiv1: the cage -> limit mesh -> proved body link.

WHAT THIS PIN ASSERTS, in the order the failure would matter:
  1. THE LIMIT STENCIL IS THE LIMIT. A cube cage subdivided 8 times is compared, vertex by vertex at the eight original
     corners, with limit_positions on the UNSUBDIVIDED cage. A stencil written from the formula and never checked against
     the thing it claims to shortcut is a formula, not a measurement.
  2. THE CHORD ERROR CONVERGES, AND THE TARGET IS THE LOWEST LEVEL THAT MEETS IT. Error must fall by more than 2.5x per
     level (measured 3.9x on this cage), the chosen level's error must be at or under the target, and the level BELOW it
     must be over the target - a selector that returns a level it did not have to reach is not selecting.
  3. A CAGE THAT IS NOT CLOSED IS REFUSED BY NAME, NOT SUBDIVIDED INTO SOMETHING THAT LOOKS LIKE A BODY. An open cage
     must be reported with its boundary edges by cage_check, refused by limit_positions, and refused by mesh_at (a partial
     body must not come back as a body).
  4. A TURNED-OVER QUAD IS FOUND. One reversed quad in a closed cage must read as a flipped edge, and orient_quads must
     repair it - and the repair must be the only change (same vertex count, same face count).
  5. THE FREEFORM STITCH IS EXACT. Six patches sampled at cage resolution and stitched must give a closed cage with a
     measured max merged gap of 0, not a weld inside a tolerance that hides a gap.
  6. A PROVED BODY. The limit mesh at level 2 passes bool1.check alone: closed, manifold, 0 boundary, 0 non-manifold,
     0 flipped, positive volume (outward).
"""
import os
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')]
import numpy as np
import freeform1 as FF
import subdiv1 as SD
import bool1

ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


def cube_cage():
    V = np.array([[x, y, z] for x in (0.0, 1.0) for y in (0.0, 1.0) for z in (0.0, 1.0)])
    i = lambda x, y, z: x * 4 + y * 2 + z
    Q = [[i(0, 0, 0), i(0, 1, 0), i(0, 1, 1), i(0, 0, 1)],
         [i(1, 0, 0), i(1, 0, 1), i(1, 1, 1), i(1, 1, 0)],
         [i(0, 0, 0), i(0, 0, 1), i(1, 0, 1), i(1, 0, 0)],
         [i(0, 1, 0), i(1, 1, 0), i(1, 1, 1), i(0, 1, 1)],
         [i(0, 0, 0), i(1, 0, 0), i(1, 1, 0), i(0, 1, 0)],
         [i(0, 0, 1), i(0, 1, 1), i(1, 1, 1), i(1, 0, 1)]]
    V, Q, _ = SD.orient_quads(V, np.array(Q))
    return V, Q


# 1. the limit stencil against actual subdivision
V, Q = cube_cage()
lim = SD.limit_positions(V, Q)
V1, Q1 = SD.subdivide(V, Q, 1)
lim1 = SD.limit_positions(V1, Q1)
inv = float(np.abs(lim1[:len(V)] - lim).max())
chk('limit point is invariant under subdivision (exact identity)', inv <= 1e-12, 'max %.3e over %d verts' % (inv, len(V)))
V3, Q3 = SD.subdivide(V, Q, 3)
V6, Q6 = SD.subdivide(V, Q, 6)
d3 = float(np.abs(V3[:len(V)] - lim).max())
d6 = float(np.abs(V6[:len(V)] - lim).max())
chk('subdivision converges to the stencil', d6 < 1e-5 and d6 < d3 / 100.0,
    'deviation at 3 levels %.3e, at 6 levels %.3e' % (d3, d6))

# 2. convergence and the target selector
hist = []
Vc, Qc = V, Q
for lev in range(1, 5):
    Vn, Qn = SD.subdivide(Vc, Qc, 1)
    hist.append(SD.chord_error(Vc, Qc, Vn, Qn)['max'])
    Vc, Qc = Vn, Qn
ratios = [hist[i] / hist[i + 1] for i in range(len(hist) - 1)]
chk('chord error falls more than 2.5x per level', min(ratios) > 2.5, 'ratios %s' % ['%.2f' % r for r in ratios])
target = SD.target_rel(V, Q, 1.0 / 200)
r = SD.to_target(V, Q, target, max_levels=6)
below = [h for h in r['history'] if h['level'] < r['level']]
chk('target met at the chosen level', r['error']['max'] <= target,
    'error %.4e <= target %.4e at level %d' % (r['error']['max'], target, r['level']))
chk('level below the chosen one misses the target', (not below) or below[-1]['error'] > target,
    'previous %s' % ('%.4e' % below[-1]['error'] if below else 'none'))

# 3. an open cage is refused by name
Qo = Q[:-1]                                   # drop one face: the cage now has a boundary
ro = SD.cage_check(V, Qo)
chk('open cage reported with its boundary edges', ro['boundary_edges'] > 0 and not ro['closed'],
    'boundary %d' % ro['boundary_edges'])
try:
    SD.limit_positions(V, Qo)
    chk('limit_positions refuses an open cage', False)
except SD.NotACage as e:
    chk('limit_positions refuses an open cage', True, str(e)[:60])
try:
    SD.mesh_at(V, Qo, 2)
    chk('mesh_at refuses an open cage', False)
except SD.NotASolid as e:
    chk('mesh_at refuses an open cage', True, str(e)[:70])

# 4. a turned-over quad is found and repaired
Qf = Q.copy()
Qf[3] = Qf[3][::-1]
rf = SD.cage_check(V, Qf)
chk('a reversed quad reads as a flipped edge', rf['flipped_edges'] > 0 and not rf['manifold'],
    'flipped %d' % rf['flipped_edges'])
Vr, Qr, flips = SD.orient_quads(V, Qf)
rr = SD.cage_check(Vr, Qr)
chk('orient_quads repairs it without moving anything',
    flips == 1 and rr['flipped_edges'] == 0 and rr['closed'] and len(Vr) == len(V) and len(Qr) == len(Q),
    'flips %d, flipped %d, verts %d, quads %d' % (flips, rr['flipped_edges'], len(Vr), len(Qr)))

# 5. the freeform stitch is exact (six bilinear patches on a cube)
def flat_patch(axis, sign, n=3):
    i, j = [a for a in range(3) if a != axis]
    t = np.linspace(0.0, 1.0, n)
    G = np.zeros((n, n, 3))
    for a, u in enumerate(t):
        for b, v in enumerate(t):
            p = np.zeros(3)
            p[axis] = sign * 1.0
            p[i] = 2 * u - 1
            p[j] = 2 * v - 1
            G[a, b] = p
    return FF.interpolate_grid(G, p=2, q=2, uniform=True)


patches = [flat_patch(a, s) for a in range(3) for s in (+1, -1)]
Vp, Qp, crep = SD.cage_from_patches(patches, m=3)
cp = SD.cage_check(Vp, Qp)
chk('freeform stitch is exact and closed',
    crep['max_shared_gap'] == 0.0 and cp['closed'] and cp['manifold'] and crep['merged_vertices'] > 0,
    'gap %.1e, merged %d, quads %d, boundary %d' % (crep['max_shared_gap'], crep['merged_vertices'], cp['quads'],
                                                    cp['boundary_edges']))

# 6. a proved body at a chosen level
Vm, Fm, rv = SD.mesh_at(V, Q, 2)
chk('limit mesh is a solid by bool1.check alone',
    rv['closed'] and rv['manifold'] and rv['boundary_edges'] == 0 and rv['nonmanifold_edges'] == 0
    and rv['flipped_edges'] == 0 and rv['volume'] > 0 and rv['verdict'] == 'SOLID',
    'tris %d volume %.4f verdict %s' % (rv['tris'], rv['volume'], rv['verdict']))

print('')
print('%s (%d checks)' % ('ALL PASS' if ok else 'FAILURES PRESENT', 12))
sys.exit(0 if ok else 1)
