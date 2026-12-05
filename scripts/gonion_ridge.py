#!/usr/bin/env python3
"""The mandibular border as a CURVATURE RIDGE, with its own falsifier pre-registered.

The border is where the surface turns from the body's lateral face to its inferior face, which is a property of the surface
and not of a box: a level set of the normal's downward component. The rule has one parameter, t = -n_z (how far the surface
has turned toward the floor), and THE FALSIFIER IS A SWEEP OF THAT PARAMETER OVER A FACTOR OF THREE: the border must come
back as the same curve within 2 mm at every y bin. If the curve jumps as t moves, the threshold is doing the work and the
gonion is not findable this way - which is the reported finding, not a reason for a fourth rule.

usage: python3 scripts/gonion_ridge.py [--cell 0.0016]
"""
import argparse, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H

TOL = 2.0e-3            # mm -> m: the same curve means within 2 mm at every y bin


def border(V, N, side, t, ybins):
    """For each y bin, the z where the surface's normal reaches -n_z = t on the jaw's lateral shell, interpolated."""
    m = (np.sign(V[:, 0]) == side) & (np.abs(V[:, 0]) > 0.045) & (V[:, 2] > -0.085) & (V[:, 2] < -0.040)
    P, Nn = V[m], N[m]
    out = []
    for y0 in ybins:
        b = (P[:, 1] >= y0 * 1e-3) & (P[:, 1] < (y0 + 5) * 1e-3)
        if b.sum() < 20:
            out.append(np.nan); continue
        s = -Nn[b, 2] - t                      # zero crossing of the downward component
        z = P[b, 2]
        o = np.argsort(z)
        s, z = s[o], z[o]
        k = np.nonzero(np.sign(s[:-1]) * np.sign(s[1:]) < 0)[0]
        if len(k) == 0:
            out.append(np.nan); continue
        i = k[np.argmax(np.abs(s[k]))]         # the crossing nearest the threshold, taken at the widest gap
        w = s[i] / (s[i] - s[i + 1])
        out.append(z[i] + w * (z[i + 1] - z[i]))
    return np.array(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=0.0016)
    a = ap.parse_args()
    V, F = H._head(a.cell, True)
    N = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3):
        np.add.at(N, F[:, i], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-30)
    yb = list(range(-70, 20, 5))
    print('PARAMETER SWEEP, a factor of three: t = -n_z from 0.25 to 0.75. The border must be the same curve within %.0f mm.' % (TOL * 1e3))
    for side, name in ((-1, 'left'), (1, 'right')):
        curves = {}
        for t in (0.25, 0.50, 0.75):
            curves[t] = border(V, N, side, t, yb)
            print('  %s t=%.2f: ' % (name, t) + ' '.join('%+.0f:%s' % (y, ('%.0f' % (z * 1e3)) if np.isfinite(z) else '-') for y, z in zip(yb, curves[t])))
        a1, a2 = curves[0.25], curves[0.75]
        both = np.isfinite(a1) & np.isfinite(a2)
        if both.sum() < 3:
            print('  %s: fewer than 3 bins where both thresholds give a border - no curve to compare' % name)
            continue
        d = np.abs(a1[both] - a2[both])
        print('  %s: %d bins comparable, max |difference| between t 0.25 and 0.75 = %.1f mm  ->  %s'
              % (name, int(both.sum()), d.max() * 1e3, 'SAME CURVE' if d.max() <= TOL else 'THE THRESHOLD IS DOING THE WORK'))
    print('\nIf either side reads THE THRESHOLD IS DOING THE WORK, the finding is: the gonion is not findable by this rule,')
    print('and no fourth rule is spent on it. The head already has one proved landmark: bizygomatic 147.4 mm, +0.77 SD.')


if __name__ == '__main__':
    main()
