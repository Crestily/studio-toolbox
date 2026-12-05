"""subdiv1 chain, link by link: freeform cage -> subdivision limit mesh -> proved body.

Run: python3 scripts/subdiv1_chain.py
Prints one table per density and the chord-error history that chose the density. Unit-free: the repo declares no physical
unit, so every length here is a model unit and the density targets are fractions of the cage's own bbox diagonal.

The cage is authored by the freeform layer, not hand-built: six freeform1 patches (a rounded box with one freeform bump)
are interpolated from designed point grids, and the cage is their stitched CONTROL NET. Nothing in core/subdiv1.py knows
this shape; the numbers live here.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import numpy as np
import freeform1 as FF
import subdiv1 as SD
import bool1

# ---------------------------------------------------------------- the shape (numbers only, no object)
EXT = (1.00, 0.72, 0.55)      # half extents of the rounded box, model units
P_EXP = 4.0                   # superellipsoid exponent: 4 is a rounded box, 2 an ellipsoid
N_FACE = 5                    # 5 x 5 designed points per patch (the freeform fit's data grid)
M_CAGE = 4                    # cage resolution: 4 x 4 samples per patch -> 3 x 3 quads per face
BUMP = dict(face=2, sign=+1, u0=0.58, v0=0.42, h=0.16)   # one freeform bump, vanishes on the patch boundary


def _rounded(p):
    """Cube-surface point in [-1,1]^3 -> rounded box: scale each point onto the superellipsoid, then to the half extents."""
    p = np.asarray(p, float)
    s = (np.abs(p) ** P_EXP).sum(-1) ** (1.0 / P_EXP)
    return p / s[..., None] * np.asarray(EXT)


def face_grid(axis, sign, n=N_FACE):
    """(n, n, 3) designed points on one face: the cube face parameterised by its two free axes, rounded, plus the bump."""
    i, j = [a for a in range(3) if a != axis]
    t = np.linspace(0.0, 1.0, n)
    G = np.zeros((n, n, 3))
    for a, u in enumerate(t):
        for b, v in enumerate(t):
            p = np.zeros(3)
            p[axis] = sign * 1.0
            p[i] = 2 * u - 1
            p[j] = 2 * v - 1
            q = _rounded(p)
            if axis == BUMP['face'] and sign == BUMP['sign']:
                w = 16.0 * u * (1 - u) * v * (1 - v)          # 1 at the centre, 0 with zero slope on the boundary
                g = np.exp(-((u - BUMP['u0']) ** 2 + (v - BUMP['v0']) ** 2) / (2 * 0.22 ** 2))
                q = q + np.eye(3)[axis] * sign * BUMP['h'] * (w ** 2) * g
            G[a, b] = q
    return G


def build_patches():
    out = []
    for axis in range(3):
        for sign in (+1, -1):
            G = face_grid(axis, sign)
            S = FF.interpolate_grid(G, p=3, q=3, name='face%d%s' % (axis, '+' if sign > 0 else '-'), uniform=True)
            out.append(S)
    return out


def main():
    t_cage = time.time()
    patches = build_patches()
    V, Q, crep = SD.cage_from_patches(patches, m=M_CAGE)
    cage = SD.cage_check(V, Q)
    t_cage = time.time() - t_cage
    print('CAGE  %d quads, %d verts, euler %d, extraordinary %d, closed %s, manifold %s, flipped %d, boundary %d'
          % (cage['quads'], cage['verts'], cage['euler'], cage['extraordinary'], cage['closed'], cage['manifold'],
             cage['flipped_edges'], cage['boundary_edges']))
    print('CAGE  %d patches sampled at %d x %d, %d vertices merged across patch boundaries, max merged gap %.3e, dedup tol %.1e, bbox diag %.4f'
          % (crep['patches'], crep['m'], crep['m'], crep['merged_vertices'], crep['max_shared_gap'], crep['dedup_tol'], cage['bbox_diag']))
    print('CAGE  valence histogram: %s' % np.bincount(cage['valence']).tolist())
    print('CAGE  built in %.3f s' % t_cage)

    print('')
    print('LEVEL  tgt_rel    tgt_units   quads    tris    chord_max  err/diag   search s  build s  check s  verdict  volume')
    rows = []
    for rel in (1.0 / 50, 1.0 / 200, 1.0 / 800):
        target = SD.target_rel(V, Q, rel)
        t0 = time.time()
        r = SD.to_target(V, Q, target, max_levels=6)
        t1 = time.time()
        Vc, Qc = r['V'], r['Q']
        t2 = time.time()
        Vt, Ft = SD.triangles(Vc, Qc)
        t3 = time.time()
        verdict = bool1.check((Vt, Ft))
        t4 = time.time()
        if not (verdict['closed'] and verdict['manifold']):
            raise SystemExit('REFUSED: level %d limit mesh is not a solid: %s' % (r['level'], verdict))
        rows.append(dict(rel=rel, level=r['level'], target=target, error=r['error'], verdict=verdict,
                         search=t1 - t0, build=(t2 - t1) + (t3 - t2), check=t4 - t3, history=r['history'],
                         tris=len(Ft), volume=verdict['volume']))
        print('%5d  %8.3e  %9.4f  %7d  %7d  %10.4e  %9.2e  %8.3f  %7.3f  %7.3f  %-7s  %8.4f'
              % (r['level'], rel, target, r['history'][-1]['quads'], len(Ft), r['error']['max'],
                 r['error']['max'] / cage['bbox_diag'], t1 - t0, (t2 - t1) + (t3 - t2), t4 - t3,
                 verdict['verdict'], verdict['volume']))
    print('')
    for row in rows:
        print('HISTORY rel %.4g: ' % row['rel'] + '  '.join('L%d %.3e (%d quads)' % (h['level'], h['error'], h['quads'])
                                                           for h in row['history']))
    print('')
    print('NOT COVERED: the chord error is sampled at the refined vertices, not a proven maximum; the cage is all-quad, so '
          'quad-dominant triangles-at-poles cages are not exercised; no creases are used, so a creased cage is untested here.')
    return rows


if __name__ == '__main__':
    main()
