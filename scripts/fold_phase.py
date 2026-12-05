#!/usr/bin/env python3
"""Fold-back count against the sample grid's PHASE, and what a fold-back actually is.

A body built on a voxel grid can be sampled at a different alignment without changing its geometry: shift the grid box by a
fraction of a cell and every field is evaluated at the same shape from different points. That separates a fault in the
SHAPE from a readout of the sampler. A topological or winding fault is phase-independent - it is in the surface, so every
alignment sees it. A near-cusp (two surfaces converging to a wedge thinner than a cell) is phase-dependent: the sampler
either straddles the cusp and resolves a knife edge, or misses it and the surface comes out smooth.

For each phase this prints the count of edges whose adjacent faces TURN by more than each threshold (180 deg = the surface
doubling back), and for the folded set the location and the distance to the nearest facing wall (a vertex whose normal
opposes the edge's). A folded edge with a facing wall under a cell is a fin the mesher cannot separate; a folded edge with
no facing wall inside 4 mm is a crease in solid material.

usage: python3 scripts/fold_phase.py [--fracs 0,0.1,0.3,0.5,0.7,0.9] [--cell 0.0016] [--thresh 110,120,135,150,160,170]
"""
import argparse, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12, mass1
import head_masses as H
from scipy.spatial import cKDTree

_orig = mass1.fillet_fuse


def edges(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    ar = 0.5 * np.linalg.norm(fn, axis=1)
    nf = fn / np.maximum(2 * ar, 1e-30)[:, None]
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); FID = np.tile(np.arange(len(F)), 3)
    _, inv = np.unique(np.sort(E, 1), axis=0, return_inverse=True); o = np.argsort(inv, kind='stable'); s = inv[o]
    st = np.nonzero(np.r_[True, s[1:] != s[:-1]])[0]; c = np.diff(np.r_[st, len(s)]); t = st[c == 2]
    e0, e1 = o[t], o[t + 1]; f0, f1 = FID[e0], FID[e1]
    ang = np.degrees(np.arccos(np.clip((nf[f0] * nf[f1]).sum(1), -1, 1)))
    return E, e0, e1, f0, f1, ang, nf, ar


def build(cell, frac):
    def patch(fields, radii, h=0.0025, carve=None, post=None, **kw):
        d = frac * h
        for f in list(fields) + [p for p, _ in (post or [])] + [c for c, _ in (carve or [])]:
            f.bmin = np.asarray(f.bmin, float) - d
            f.bmax = np.asarray(f.bmax, float) + d
        return _orig(fields, radii, h=h, carve=carve, post=post, **kw)
    mass1.fillet_fuse = patch
    try:
        V, F = H._head(cell, True)
    finally:
        mass1.fillet_fuse = _orig
    return V, F


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fracs', default='0,0.1,0.3,0.5,0.7,0.9')
    ap.add_argument('--cell', type=float, default=0.0016)
    ap.add_argument('--thresh', default='110,120,135,150,160,170')
    ap.add_argument('--where', type=float, default=150.0, help='report the location and facing wall of edges over this turn')
    a = ap.parse_args()
    fr = [float(x) for x in a.fracs.split(',')]
    TH = [int(float(x)) for x in a.thresh.split(',')]
    print('cell h = %.2f mm;  turns are the angle between adjacent face normals (180 = the surface doubles back)' % (a.cell * 1e3))
    print('%-8s %-8s %s' % ('phase', 'verts', '  '.join('>%d' % k for k in TH)))
    keep = {}
    for f in fr:
        V, F = build(a.cell, f)
        E, e0, e1, f0, f1, ang, nf, ar = edges(V, F)
        print('+%.2f     %-8d %s' % (f, len(V), '  '.join('%4d' % int((ang > k).sum()) for k in TH)), flush=True)
        keep[f] = (V, F, E, e0, e1, f0, f1, ang, nf, ar)
    # what the folded edges are, at the worst phase
    worst = max(fr, key=lambda f: int((keep[f][7] > a.where).sum()))
    V, F, E, e0, e1, f0, f1, ang, nf, ar = keep[worst]
    idx = np.nonzero(ang > a.where)[0]
    if len(idx) == 0:
        print('\nno edge turns more than %.0f deg at any phase' % a.where)
        return
    VN = np.zeros_like(V)
    for k in range(3):
        np.add.at(VN, F[:, k], np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]))
    VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-30)[:, None]
    M = V[E[e0[idx]]].mean(1)
    N = nf[f0[idx]] + nf[f1[idx]]; N /= np.maximum(np.linalg.norm(N, axis=1), 1e-30)[:, None]
    tree = cKDTree(V)
    print('\nworst phase +%.2f: %d edges over %.0f deg' % (worst, len(idx), a.where))
    print('%-8s %-26s %-12s %s' % ('turn', 'at (mm)', 'facing wall', 'cells'))
    for j, i in enumerate(idx):
        nb = np.array(tree.query_ball_point(M[j], 0.004), int)
        own = set(F[f0[i]].tolist()) | set(F[f1[i]].tolist()) | set(E[e0[i]].tolist())
        nb = np.array([v for v in nb if v not in own], int)
        opp = nb[VN[nb] @ N[j] < -0.7] if len(nb) else nb
        d = np.linalg.norm(V[opp] - M[j], axis=1).min() if len(opp) else np.inf
        print('%6.1f   (%6.1f, %6.1f, %6.1f)   %-12s %s' % (ang[i], *(M[j] * 1e3),
              ('%.3f mm' % (d * 1e3)) if np.isfinite(d) else 'none in 4 mm', ('%.2f' % (d / a.cell)) if np.isfinite(d) else '-'))
    print('\nread it this way: a folded edge with a facing wall under one cell is a fin; no facing wall inside 4 mm is a crease in solid material.')
    print('A count that moves with the phase and a set that EMPTIES at one phase is a sampler readout of a near-cusp, not a fault in the shape:')
    print('a winding or topological fault would be present at every alignment.')


if __name__ == '__main__':
    main()
