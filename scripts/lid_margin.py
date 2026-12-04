#!/usr/bin/env python3
"""Lid margin thickness at three stations, from the sagittal section through each station.
A margin is a free edge: in the section its outer surface turns through the tip and comes back as the
inner (aperture) wall. The thickness is taken as the diameter of the circle that best fits the points
within 2.5 mm of the tip, and the tip is the section point nearest the aperture centre.
usage: python3 scripts/lid_margin.py [--ears]"""
import sys, os, numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H
V, F = H.head(ears='--ears' in sys.argv)
for s in (1, -1):
    c = np.array(H.eye_center(s)); xc = c[0]
    for name, dz in (('upper', 0.0045), ('lower', -0.0045)):
        zc = c[2] + dz
        for tag, dx in (('medial', -0.008), ('centre', 0.0), ('lateral', 0.008)):
            xs = xc + s * dx
            m = np.abs(V[:, 0] - xs) < 0.0006
            if m.sum() < 20:
                print('  %s %s: too few section points' % (name, tag)); continue
            P = V[m][:, 1:3] * 1e3                     # (y,z) mm
            tip = P[np.argmin(np.linalg.norm(P - np.array([c[1] * 1e3 - 12.0, zc * 1e3]), axis=1))]
            near = P[np.linalg.norm(P - tip, axis=1) < 2.5]
            if len(near) < 6:
                print('  %s %s: too few near the tip' % (name, tag)); continue
            A = np.c_[2 * near[:, 0], 2 * near[:, 1], np.ones(len(near))]
            b = (near ** 2).sum(1)
            sol, *_ = np.linalg.lstsq(A, b, rcond=None)
            r = float(np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2))
            print('  side %+d %s lid, %-7s station x %6.2f mm: tip y %7.2f z %6.2f, roll radius %.2f mm -> thickness %.2f mm (target 1.0-1.5)'
                  % (s, name, tag, xs * 1e3, tip[0], tip[1], r, 2 * r))
