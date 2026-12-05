"""ssi1's own pin: the refusal is the claim, so the pin has to see it fire AND see it not fire.

Run: python3 core/pinrun.py core/test_ssi1.py        
The CHEAP half of the ssi1 proof. The expensive bodies (paraboloid down to a 0.22 mm loop, the two-hill saddle sweep, the ring
crater) live in scenes/ssi1_bodies.py and stay report-only: one three-level call on the hills costs ~58 s, so none of them can
report a verdict inside a commit window. This file runs coarse on purpose (n=16, one or two levels) and says so: at n=16 the
cylinder's own mesh deviation estimate is 0.72 mm, so its near-miss threshold is 1.44 mm and a gap under that is refused.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import numpy as np
import freeform1 as ff
import ssi1

PROVE = '--prove' in sys.argv


def plane(c, half=60.0, tilt=(0.0, 0.0)):
    g = np.linspace(-half, half, 4)
    P = np.array([[(x, y, c + tilt[0] * x + tilt[1] * y) for y in g] for x in g])
    return ff.NurbsSurface(P, name='plane')


def plane_x(c, half=60.0):
    g = np.linspace(-half, half, 4)
    P = np.array([[(c, y, z) for y in g] for z in g])
    return ff.NurbsSurface(P, name='plane_x')


def cylinder(r=30.0, half_z=40.0):
    w = np.sqrt(2) / 2
    circ = np.array([[r, 0], [r, r], [0, r], [-r, r], [-r, 0], [-r, -r], [0, -r], [r, -r], [r, 0]], float)
    P = np.zeros((9, 2, 3)); P[:, 0, :2] = circ; P[:, 1, :2] = circ; P[:, 0, 2] = -half_z; P[:, 1, 2] = half_z
    W = np.tile(np.array([1, w, 1, w, 1, w, 1, w, 1.0])[:, None], (1, 2))
    return ff.NurbsSurface(P, W, np.array([0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1.]), np.array([0, 0, 1, 1.]), 2, 1, 'cyl')


def chk(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    assert ok, name


def main():
    CYL = cylinder()

    # 1. A body that DOES cross: answered, one closed loop, on both surfaces to 1e-9.
    R = ssi1.intersect(CYL, plane(5.0, tilt=(0.35, 0.0)), n=16, tol=0.05, levels=(1, 2))
    chk('cylinder x tilted plane is ANSWERED, one closed loop', R['status'] == 'OK' and R['counts'] == dict(closed=1, open=0, junction=0), str(R['counts']))
    b = R['branches'][0]
    chk('the loop lies on both surfaces (cylinder radius and plane residual < 1e-9 mm)',
        np.abs(np.hypot(b['xyz'][:, 0], b['xyz'][:, 1]) - 30.0).max() < 1e-9 and np.abs(b['xyz'][:, 2] - (0.35 * b['xyz'][:, 0] + 5)).max() < 1e-9)
    chk('the levels are compared on COUNT and on LENGTH', R['per_level_counts'][0] == R['per_level_counts'][1] and len(R['lengths']) == 2 and abs(R['lengths'][0] - R['lengths'][1]) < 5e-3 * R['lengths'][1],
        'counts %s lengths %s' % (R['per_level_counts'], [round(x, 4) for x in R['lengths']]))

    # 2. Two surfaces that do NOT cross but sit closer than the mesh can resolve: REFUSED, count withheld.
    S = ssi1.intersect(CYL, plane_x(30.02), n=16, tol=0.05, levels=(1,))
    kinds = [r_['kind'] for r_ in S['refusals']]
    chk('a plane 0.02 mm outside the cylinder is REFUSED by the near-miss rule', S['status'] == 'REFUSED' and 'near-miss' in kinds, str(kinds[:2]))
    chk('a refusal WITHHOLDS the count and keeps it only for diagnosis', S['counts'] is None and isinstance(S['counts_ignored_refusal'], dict))
    chk('the refusal carries a location', any(r_.get('xyz') is not None for r_ in S['refusals']))

    # 3. Refusal is not a blanket: the same two surfaces 3 mm apart (over the 1.44 mm threshold at this n) are ANSWERED with no loops.
    F = ssi1.intersect(CYL, plane_x(33.0), n=16, tol=0.05, levels=(1,))
    chk('a plane 3 mm outside the cylinder is ANSWERED with zero loops', F['status'] == 'OK' and F['counts']['closed'] == 0 and F['counts']['open'] == 0, str(F['counts']))

    # 4. Negative control, run EVERY time (a check in a branch that never runs is not a check): with the near-miss multiplier
    #    at zero the same near pair is answered, so check 2 is the rule biting and not a blanket.
    keep = ssi1.SAFETY
    ssi1.SAFETY = 0.0
    try:
        Z = ssi1.intersect(CYL, plane_x(30.02), n=16, tol=0.05, levels=(1,))
    finally:
        ssi1.SAFETY = keep
    chk('with SAFETY 0 the same near pair is ANSWERED, so check 2 came from the rule and not a blanket',
        Z['status'] == 'OK' and Z['counts']['closed'] == 0, 'status %s' % Z['status'])
    print('CHECKS PASSED')


if __name__ == '__main__':
    main()
