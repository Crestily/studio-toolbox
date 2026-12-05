#!/usr/bin/env python3
"""The two borders of the mandibular angle, extracted INDEPENDENTLY, before any intersection is attempted.

Pre-registered conditions (parent, 20:03): the inferior border and the posterior ramus border are each extracted by a rule
that never refers to the other, and only then intersected. The corner's angle is reported beside the point, because a
shallow corner moves a long way for a small extraction error. Falsifiers, written before the run: if the two extracted
borders do not meet, or meet outside the angle box, or the corner angle is under about 60 degrees, the finder reports NO
LANDMARK rather than a point.

This stage prints the two curves and does not claim a gonion. usage: python3 scripts/gonion_borders.py [--cell 0.0016]
"""
import argparse, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=0.0016)
    a = ap.parse_args()
    V, F = H._head(a.cell, True)
    print('h = %.2f mm, %d verts' % (a.cell * 1e3, len(V)))
    for s, side in ((-1, 'left'), (1, 'right')):
        P = V[np.sign(V[:, 0]) == s]
        print('\n%s side' % side)
        # BORDER 1: the INFERIOR border of the mandible. Rule: for each y bin, the lowest z on the lateral shell. It refers to
        # nothing but "lowest", so it cannot be defined by where it meets the ramus.
        lat = P[np.abs(P[:, 0]) > 0.045]
        ys, zs = [], []
        for y0 in range(-100, 25, 5):
            m = (lat[:, 1] >= y0 * 1e-3) & (lat[:, 1] < (y0 + 5) * 1e-3) & (lat[:, 2] < -0.040)
            if m.sum() < 5: continue
            ys.append(y0 + 2.5); zs.append(lat[m, 2].min() * 1e3)
        print('  INFERIOR border (y bin -> lowest z, mm): ' + ' '.join('%+.0f:%.0f' % (y, z) for y, z in zip(ys, zs)))
        # BORDER 2: the POSTERIOR border of the ramus. Rule: for each z bin, the most posterior y at the ramus's own lateral
        # position (|x| between 45 and 62 mm, which excludes the ear and the mastoid), again referring to nothing but "most
        # posterior" - never to the inferior border.
        ram = P[(np.abs(P[:, 0]) > 0.045) & (np.abs(P[:, 0]) < 0.062)]
        rz, ry = [], []
        for z0 in range(-80, -40, 4):
            m = (ram[:, 2] >= z0 * 1e-3) & (ram[:, 2] < (z0 + 4) * 1e-3)
            if m.sum() < 5: continue
            rz.append(z0 + 2); ry.append(ram[m, 1].max() * 1e3)
        print('  POSTERIOR ramus border (z bin -> most posterior y, mm): ' + ' '.join('%+.0f:%.0f' % (z, y) for z, y in zip(rz, ry)))
    print('\nno gonion is claimed here: the two curves above are printed so the intersection can be built on them next run,')
    print('and so a wrong extraction is visible as a curve that runs off the jaw rather than as a point that looks plausible.')


if __name__ == '__main__':
    main()
