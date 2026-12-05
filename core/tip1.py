"""SHEET TIP probe: what a tip actually is at the built cell, and what a ring-terminated tip would need.

Kept in the tree: a claim's evidence must not live in /tmp. Run from the repo root with EH=0.013.
"""
import sys
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
import scenes.eagle as E

def tri_angles(t):
    out = []
    for i in range(3):
        u = t[(i + 1) % 3] - t[i]; w = t[(i + 2) % 3] - t[i]
        cs = u @ w / (np.linalg.norm(u) * np.linalg.norm(w) + 1e-30)
        out.append(float(np.degrees(np.arccos(np.clip(cs, -1, 1)))))
    return out

def analyse(name, V, F, cell=0.013):
    V = np.asarray(V, float); F = np.asarray(F, np.int64)
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    uk, cnt = np.unique(np.sort(e, axis=1), axis=0, return_counts=True)
    bnd = int((cnt == 1).sum()); nm = int((cnt > 2).sum())
    c = V.mean(0); U, S, Wt = np.linalg.svd(V - c, full_matrices=False)
    axis = Wt[0]
    root = np.array(getattr(E, 'TAIL_BASE', c))
    if (c - root) @ axis < 0:
        axis = -axis
    proj = (V - c) @ axis
    tipsel = np.where(proj > proj.max() - 1.5e-3)[0]
    P = V[tipsel]
    span = float(np.linalg.norm(P.max(0) - P.min(0)))
    inc = np.where(np.isin(F, tipsel).any(1))[0]
    tri = V[F[inc]]
    ar = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    mn = min(min(tri_angles(t)) for t in tri)
    d = np.linalg.norm(V[tipsel][:, None, :] - V[None, :, :], axis=2)
    d[:, tipsel] = np.inf
    nearest = float(d.min())
    print('%-12s %4d V %4d F | boundary %d nonMan %d | TIP: %d verts within 1.5 mm of the far end, span %.2f mm, '
          '%d faces, smallest face %.4f mm2, min tri angle %.2f deg, nearest other vertex %.2f mm'
          % (name, len(V), len(F), bnd, nm, len(tipsel), 1000 * span, len(inc), 1e6 * ar.min(), mn, 1000 * nearest))
    print('             RING-TERMINATED alternative, smallest edge 2 r sin(pi/k), r = %.2f mm:' % (500 * span))
    for k in (2, 3, 4, 6, 8, 12):
        edge = span * np.sin(np.pi / k)
        print('               k=%2d  apex %5.1f deg  smallest edge %6.2f mm = %.2f cells  %s'
              % (k, 180.0 / k, 1000 * edge, edge / cell, 'OK' if edge >= cell else 'BELOW ONE CELL'))

rects = E.tail_fan_carrier()
for i in (0, 4, 8):
    analyse('rectrix %d' % i, rects[i][0], rects[i][1])
pr = E.wing_primaries()
analyse('primary 0', pr[0][0], pr[0][1])
analyse('primary %d' % (len(pr) - 1), pr[-1][0], pr[-1][1])
