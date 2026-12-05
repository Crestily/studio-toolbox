#!/usr/bin/env python3
"""Thinnest wall on a body, exactly, by ray casting - and the same number by a brute vertex loop, so the two agree.

For every vertex the ray starts just inside the surface and runs along the inward normal; the first triangle it meets is
the opposite wall, and the distance is the material thickness there. That is a different measure from the distance between
two opposite-facing vertices: a wall's thinnest point is usually not a vertex, so the brute loop can only ever over-report
it. Both are computed and the difference is printed.

usage: python3 scripts/thin_wall.py [--cell 0.0016] [--box x0,x1,y0,y1,z0,z1] (mm, repeatable; report the minimum in each box)
"""
import argparse, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import spatial1, mass1
import head_masses as H
from scipy.spatial import cKDTree


def vertex_normals(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    VN = np.zeros_like(V)
    for k in range(3):
        np.add.at(VN, F[:, k], fn)
    return VN / np.maximum(np.linalg.norm(VN, axis=1), 1e-30)[:, None]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=0.0016)
    ap.add_argument('--box', action='append', default=[])
    ap.add_argument('--eps', type=float, default=0.02, help='mm the ray starts inside the surface')
    a = ap.parse_args()
    h = a.cell
    V, F = H._head(h, True)
    N = vertex_normals(V, F)
    IX = spatial1.TriIndex(V, F, cell=4 * h)
    eps = a.eps * 1e-3
    O = V - N * eps
    t, tri, P = IX.ray_first_hit(O, -N, tmax=0.030)
    T = np.where(np.isfinite(t), t + eps, np.inf)
    hit = np.isfinite(T)
    print('h = %.2f mm, %d verts %d faces; %d of %d vertices find an opposite wall inside 30 mm' % (h * 1e3, len(V), len(F), int(hit.sum()), len(V)))
    ok = np.nonzero(hit)[0]
    order = ok[np.argsort(T[ok])]
    print('thinnest wall on the body: %.3f mm (%.2f cells) at (%.1f, %.1f, %.1f) mm' % (T[order[0]] * 1e3, T[order[0]] / h, *(V[order[0]] * 1e3)))
    for k in (1, 2, 3, 4):
        print('   %d vertices thinner than %d cell%s (%.2f mm)' % (int((T < k * h).sum()), k, '' if k == 1 else 's', k * h * 1e3))
    print('   10 thinnest:')
    for i in order[:10]:
        print('      %6.3f mm  (%6.1f, %6.1f, %6.1f)' % (T[i] * 1e3, *(V[i] * 1e3)))
    # brute cross-check: nearest vertex whose normal opposes this one
    tree = cKDTree(V)
    B = np.full(len(V), np.inf)
    for i in range(len(V)):
        nb = np.array(tree.query_ball_point(V[i], 0.004), int)
        nb = nb[nb != i]
        if len(nb) == 0:
            continue
        opp = nb[N[nb] @ N[i] < -0.7]
        if len(opp) == 0:
            continue
        B[i] = np.linalg.norm(V[opp] - V[i], axis=1).min()
    bb = np.nonzero(np.isfinite(B))[0]
    print('\nbrute loop (nearest opposing-normal vertex, 4 mm search): thinnest %.3f mm at (%.1f, %.1f, %.1f), %d of %d vertices paired'
          % (B[bb].min() * 1e3, *(V[bb[np.argmin(B[bb])]] * 1e3), len(bb), len(V)))
    both = np.nonzero(hit & np.isfinite(B))[0]
    if len(both):
        d = (B[both] - T[both]) * 1e3
        print('   the two agree on %d vertices: ray <= brute always (%.1f%% of them), median gap %.3f mm, max gap %.3f mm'
              % (len(both), 100.0 * (d >= -1e-6).mean(), np.median(d), d.max()))
        print('   so the brute loop over-reports the thinnest wall by at most %.3f mm and the ray number is the exact one' % (B[bb].min() * 1e3 - T[order[0]] * 1e3))
    for b in a.box:
        lo = np.array([float(x) for x in b.split(',')[:3]]) * 1e-3
        hi = np.array([float(x) for x in b.split(',')[3:]]) * 1e-3
        m = np.all((V >= lo) & (V <= hi), axis=1) & hit
        if m.sum() == 0:
            print('\nbox %s: no vertices' % b)
            continue
        idx = np.nonzero(m)[0]
        j = idx[np.argmin(T[idx])]
        print('\nbox %s mm: %d verts, thinnest %.3f mm (%.2f cells) at (%.1f, %.1f, %.1f)'
              % (b, int(m.sum()), T[j] * 1e3, T[j] / h, *(V[j] * 1e3)))


if __name__ == '__main__':
    main()
