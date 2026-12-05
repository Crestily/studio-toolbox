"""Falsification attempt for the claim that the near-miss rule guards MISSED INTERSECTIONS, not only small loops.

The claim: wherever two surfaces pass through each other, triangles from each surface nearly touch without crossing at any
resolution coarser than the crossing. So a missed loop must leave near-miss pairs behind, and status OK (no near-miss pair)
should mean no missed crossing, whatever the reason the crossing was missed.

The falsifier would be a body whose truth is ONE closed loop where the engine reports OK with ZERO near-miss pairs. Three
constructions, each with its own reason it might beat the rule:
  F1  a loop in open space far from any other feature: paraboloid vs plane at delta 0.02 mm, loop radius 1.41 mm against a
      2.55 mm cell, no other geometry within 20 mm
  F2  a crossing at a shallow angle: plane tilted 0.3 deg across the cylinder, loop long and thin
  F3  a loop that crosses the cylinder's parameter SEAM, where the engine's own log says seam pairs are not densified
Settings are stated per row: a falsifier does not need the full three-level budget, and a smaller n is a harder test of the
rule, not an easier one (a coarser mesh misses more).
"""
import os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))
import freeform1 as ff
import ssi1

OUT = []


def say(s=''):
    print(s); OUT.append(s)


def plane(c, half=60.0, tilt=(0.0, 0.0)):
    g = np.linspace(-half, half, 4)
    P = np.array([[(x, y, c + tilt[0] * x + tilt[1] * y) for y in g] for x in g])
    return ff.NurbsSurface(P, name='plane')


def cylinder(r=30.0, half_z=40.0):
    w = np.sqrt(2) / 2
    circ = np.array([[r, 0], [r, r], [0, r], [-r, r], [-r, 0], [-r, -r], [0, -r], [r, -r], [r, 0]], float)
    P = np.zeros((9, 2, 3)); P[:, 0, :2] = circ; P[:, 1, :2] = circ; P[:, 0, 2] = -half_z; P[:, 1, 2] = half_z
    W = np.tile(np.array([1, w, 1, w, 1, w, 1, w, 1.0])[:, None], (1, 2))
    return ff.NurbsSurface(P, W, np.array([0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1.]), np.array([0, 0, 1, 1.]), 2, 1, 'cyl')


def height_patch(h, half=50.0, n=41, name='h'):
    g = np.linspace(-half, half, n)
    Q = np.array([[(x, y, h(x, y)) for y in g] for x in g])
    return ff.interpolate_grid(Q, name=name, uniform=True)


def row(tag, truth, S1, S2, n, levels, tol):
    t = time.time()
    R = ssi1.intersect(S1, S2, n=n, tol=tol, levels=levels)
    dt = time.time() - t
    got = R['counts']['closed'] if R['status'] == 'OK' else None
    verdict = 'OK' if R['status'] == 'OK' else 'REFUSED'
    ok_and_wrong = (R['status'] == 'OK' and got != truth)
    say('  %-52s truth %d  %-8s closed %-4s near-miss %-4d thr %.3e  %.1f s  %s' %
        (tag, truth, verdict, got, len(R['near_miss']), R['threshold'], dt,
         'FALSIFIED' if ok_and_wrong else ('refused: ' + ','.join(sorted({r_['kind'] for r_ in R['refusals']})) if R['status'] != 'OK' else 'answered right')))
    return ok_and_wrong


def main():
    say('== F. falsification attempt: can the engine miss a loop and still say OK with zero near-miss pairs?')
    falsified = []
    k = 0.02
    para = height_patch(lambda x, y: -k * (x * x + y * y) / 2)
    falsified.append(row('F1 small loop far from any feature (delta 0.02 mm, R 1.41 mm)', 1, para, plane(-0.02), 48, (1, 2, 3), 0.01))
    CYL = cylinder()
    ang = np.tan(np.radians(0.3))
    falsified.append(row('F2 crossing at 0.3 deg (long thin loop)', 1, CYL, plane(5.0, tilt=(ang, 0.0)), 32, (1, 2), 0.02))
    falsified.append(row('F3 loop crossing the cylinder parameter seam', 1, CYL, plane(5.0, tilt=(0.0, 0.35)), 32, (1, 2), 0.02))
    say('  FALSIFIED: %d of 3 constructions answered OK with a wrong count. %s' %
        (sum(falsified), 'the claim is dead, the caller-declares-smallest-feature contract comes back' if any(falsified) else 'no falsifier found in these three; the claim survives this attempt only'))
    os.makedirs(os.path.join(HERE, '..', 'out'), exist_ok=True)
    open(os.path.join(HERE, '..', 'out', 'ssi1_falsify.txt'), 'w').write('\n'.join(OUT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
