#!/usr/bin/env python3
"""Lid margin thickness at three stations per lid.

A margin is a free edge, so its thickness is measured across the edge: the distance between the last
front-facing point of the outer skin and the first point of the inner (aperture) wall, both taken inside a
station window. An opposite-facing-pair test does not work here, because the two faces of a lid margin are
about 90 deg apart, not 180.
usage: python3 scripts/lid_margin3.py [--ears]"""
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

FWD = np.array([0.0, -1.0, 0.0])
print('margin thickness across the free edge: front-facing skin to the inner wall, station window 4 x 10 mm')
print('  target 1.0-1.5 mm (a tarsal-backed margin); roll diameter = 2 x this if the edge is round')
for s in (1, -1):
    c = np.array(H.eye_center(s))
    for lid, zc, updown in (('upper', 0.0241, -1.0), ('lower', 0.0169, 1.0)):
        INNER = np.array([0.0, 0.0, updown])          # upper lid's inner wall faces down, lower lid's faces up
        for tag, dx in (('medial', -0.009), ('centre', 0.0), ('lateral', 0.009)):
            xs = c[0] + s * dx
            w = (np.abs(V[:, 0] - xs) < 0.002) & (np.abs(V[:, 2] - zc) < 0.005) & (V[:, 1] < -0.082)
            idx = np.nonzero(w)[0]
            if len(idx) < 10:
                print('  side %+d %s %-7s: only %d vertices in the window' % (s, lid, tag, len(idx)))
                continue
            front = idx[(vn[idx] @ FWD) > 0.8]
            inner = idx[(vn[idx] @ INNER) > 0.7]
            if len(front) == 0 or len(inner) == 0:
                print('  side %+d %s %-7s: front %d, inner %d - no pair' % (s, lid, tag, len(front), len(inner)))
                continue
            D = np.linalg.norm(V[front][:, None, :] - V[inner][None, :, :], axis=2)
            k = np.unravel_index(np.argmin(D), D.shape)
            a, b = V[front[k[0]]], V[inner[k[1]]]
            gap = np.linalg.norm(a - c) - H.EYE_R          # margin point to the globe surface, target 0-1.5 mm
            print('  side %+d %s %-7s station x %6.2f mm: margin %.2f mm, gap to the globe %5.2f mm  from (%.1f, %.1f, %.1f) to (%.1f, %.1f, %.1f)'
                  % (s, lid, tag, xs * 1e3, D[k] * 1e3, gap * 1e3,
                     a[0] * 1e3, a[1] * 1e3, a[2] * 1e3, b[0] * 1e3, b[1] * 1e3, b[2] * 1e3))
