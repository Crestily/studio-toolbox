#!/usr/bin/env python3
"""Bizygomatic breadth: 2 x the most lateral point of the zygomatic arch, and the box's effect on that number.

The zygion is the most lateral point of the ZYGOMATIC ARCH, which is anterior of the temporal region and above the jaw. An
extremum is the extremum of whatever the box contains, so the box is stated and its effect printed: include the temporal
region and the number grows, include the ears and it grows more. The zygomatic reading is the one that is stable across the
box, which is what makes it a landmark rather than a chosen slice.

usage: python3 scripts/bizygo.py [--cell 0.0016]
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
    print('verts %d faces %d at h = %.2f mm' % (len(V), len(F), a.cell * 1e3))
    print('\nZYGOMATIC ARCH, y < -25 mm, -30 < z < 5 mm:')
    m = (V[:, 1] < -0.025) & (V[:, 2] > -0.030) & (V[:, 2] < 0.005)
    P = V[m]; w = np.abs(P[:, 0]); k = int(np.argmax(w))
    print('   %+.1f mm x at (%.1f, %.1f, %.1f) mm  ->  BIZYGOMATIC BREADTH %.1f mm' % (P[k, 0] * 1e3, *(P[k] * 1e3), 2 * w.max() * 1e3))
    print('\nstability, the point that makes it a landmark rather than a slice:')
    for yl in (-15, -20, -25, -30, -35, -40):
        mm = (V[:, 1] < yl * 1e-3) & (V[:, 2] > -0.045) & (V[:, 2] < 0.010)
        if mm.sum() == 0: continue
        print('   y < %+3d mm, -45 < z < 10: breadth %.1f mm' % (yl, 2 * np.abs(V[mm][:, 0]).max() * 1e3))
    print('\nwhat the box is excluding, so the number cannot be read as the widest thing on the head:')
    m2 = (V[:, 1] < 0.0) & (V[:, 2] > -0.075) & (V[:, 2] < 0.0)
    print('   y < 0 (temporal region included): %.1f mm' % (2 * np.abs(V[m2][:, 0]).max() * 1e3))
    m3 = (V[:, 2] > -0.075) & (V[:, 2] < 0.0)
    print('   ears included:                   %.1f mm' % (2 * np.abs(V[m3][:, 0]).max() * 1e3))
    print('\ntarget: ANSUR II men, bizygomatic breadth 142.62 +/- 6.22 mm (n = 4,082; Caton & Dixson 2022, Biology Letters,')
    print('reporting the ANSUR II sample; U.S. male average 140.67 +/- 6.02). Model is %+.1f mm = %+.2f SD.'
          % (2 * w.max() * 1e3 - 142.62, (2 * w.max() * 1e3 - 142.62) / 6.22))


if __name__ == '__main__':
    main()
