#!/usr/bin/env python3
"""Lid margin thickness at three stations per lid: the local wall thickness of the lid at its free edge,
taken as the shortest distance between two surfaces facing each other inside a window around the margin.
Same opposite-facing-sheet test formcheck uses, restricted to the margin, so the number is comparable with
its thinnest-pair figure.
usage: python3 scripts/lid_margin2.py [--ears]"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H

V, F = H.head(ears='--ears' in sys.argv)
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
vn = np.zeros_like(V)
for i in range(3):
    np.add.at(vn, F[:, i], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

print('margin wall thickness, shortest opposite-facing pair within a 2 mm station window at the front of the lid (y < -81 mm), target 1.0-1.5 mm')
for s in (1, -1):
    c = np.array(H.eye_center(s))
    for lid, zc in (('upper', 0.0241), ('lower', 0.0169)):
        for tag, dx in (('medial', -0.009), ('centre', 0.0), ('lateral', 0.009)):
            xs = c[0] + s * dx
            w = (np.abs(V[:, 0] - xs) < 0.0035) & (np.abs(V[:, 2] - zc) < 0.0075) & (V[:, 1] < -0.080)
            idx = np.nonzero(w)[0]
            if len(idx) < 25:
                print('  side %+d %s %-7s: only %d vertices in the window' % (s, lid, tag, len(idx)))
                continue
            P = V[idx]
            N = vn[idx]
            best = np.inf; pair = None
            for a in range(len(idx)):
                d = np.linalg.norm(P - P[a], axis=1)
                opp = (N @ N[a]) < -0.5
                opp[a] = False
                same_lid = np.abs(P[:, 2] - P[a, 2]) < 0.0025        # same lid, not across the aperture
                face_on = np.abs(P[:, 1] - P[a, 1]) > 0.0003         # separated along the lid's own thickness
                cand = np.where(opp & same_lid & face_on & (d > 1e-5))[0]
                if len(cand) == 0:
                    continue
                k = cand[np.argmin(d[cand])]
                if d[k] < best:
                    best = d[k]; pair = (P[a], P[k])
            if pair is None:
                print('  side %+d %s %-7s: no opposite-facing pair in the window' % (s, lid, tag))
            else:
                print('  side %+d %s %-7s station x %6.2f mm: %.2f mm between (%.1f, %.1f, %.1f) and (%.1f, %.1f, %.1f)'
                      % (s, lid, tag, xs * 1e3, best * 1e3,
                         pair[0][0] * 1e3, pair[0][1] * 1e3, pair[0][2] * 1e3,
                         pair[1][0] * 1e3, pair[1][1] * 1e3, pair[1][2] * 1e3))
