#!/usr/bin/env python3
"""Aperture from the boundary of the lid's inner-wall patch - no ray.

The lid's underside is a connected patch whose normal faces the eye axis; its outer boundary is the free edge, i.e.
the lid margin. The aperture is that margin loop, and its two extreme points along x are the canthi. The patch is
taken by connectivity from the point straight above the globe, so the nose's side wall and the socket's back wall,
which also face the axis, cannot join it.
usage: python3 scripts/aperture_patch.py [--ears]"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H

V, F = H.head(ears='--ears' in sys.argv)
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
vn = np.zeros_like(V)
for i in range(3):
    np.add.at(vn, F[:, i], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
adj = {}
for a, b in E:
    adj.setdefault(a, []).append(b)
    adj.setdefault(b, []).append(a)

print('aperture = boundary of the lid inner-wall patch (target 27.0 x 8.0 mm, adult male fissure)')
for s in (1, -1):
    c = np.array(H.eye_center(s))
    d = V - c
    rho = np.hypot(d[:, 0], d[:, 2])
    u = np.stack([d[:, 0] / np.maximum(rho, 1e-12), np.zeros(len(V)), d[:, 2] / np.maximum(rho, 1e-12)], 1)
    inner = ((vn * u).sum(1) < -0.55) & (rho < 0.015) & (np.abs(d[:, 1]) < 0.008) & (V[:, 1] < -0.066)
    # seed: the inner-wall vertex straight above the globe centre
    cand = np.nonzero(inner & (np.abs(d[:, 0]) < 0.004) & (d[:, 2] > 0.002) & (d[:, 2] < 0.006))[0]
    if len(cand) == 0:
        print('  side %+d: no seed' % s); continue
    seed = cand[np.argmin(np.abs(d[cand, 2] - 0.004))]
    seen = {int(seed)}; stack = [int(seed)]
    while stack:
        k = stack.pop()
        for nb in adj.get(k, ()):
            if nb not in seen and inner[nb]:
                seen.add(nb); stack.append(nb)
    patch = np.array(sorted(seen))
    bnd = [k for k in patch if any(nb not in seen for nb in adj.get(k, ()))]
    P = V[np.array(bnd)]
    if len(P) < 8:
        print('  side %+d: patch %d vertices, boundary %d' % (s, len(patch), len(P))); continue
    i_m = int(np.argmin(P[:, 0] * s)); i_l = int(np.argmax(P[:, 0] * s))
    a, b = P[i_m], P[i_l]
    print('  side %+d: patch %d vertices, margin loop %d' % (s, len(patch), len(P)))
    print('    medial canthus (%6.2f, %7.2f, %6.2f)  lateral canthus (%6.2f, %7.2f, %6.2f) mm'
          % (a[0] * 1e3, a[1] * 1e3, a[2] * 1e3, b[0] * 1e3, b[1] * 1e3, b[2] * 1e3))
    print('    APERTURE %.2f mm canthus to canthus (x %.2f, z %.2f)'
          % (np.linalg.norm(a - b) * 1e3, abs(a[0] - b[0]) * 1e3, abs(a[2] - b[2]) * 1e3))
    band = np.abs(P[:, 0] - c[0]) < 0.002
    if band.sum() > 1:
        print('    height at the globe centre: %.2f mm (margin z %.2f to %.2f)'
              % ((P[band, 2].max() - P[band, 2].min()) * 1e3, P[band, 2].min() * 1e3, P[band, 2].max() * 1e3))
