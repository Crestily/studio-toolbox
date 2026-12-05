#!/usr/bin/env python3
"""Which mass controls the surface at a given (x, z)? Each mass is a signed field, so its own front surface
along -y can be found by bisection and the union's front is the most forward of them. Prints the masses in
order of how far forward their own surface is, so the controller is named instead of guessed.
usage: python3 scripts/rim_controller.py X_MM Z_MM [X_MM Z_MM ...]"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import mass1
import multiscale1
import head_masses as H

rec = []
_oE = H.E


def E(c, h, rot=(0, 0, 0), power=2.0, taper=None):
    f = _oE(c, h, rot, power, taper)
    rec.append((tuple(np.round(c, 5)), tuple(np.round(h, 5)), tuple(rot), power, f))
    return f


H.E = E
_ff = mass1.fillet_fuse
mass1.fillet_fuse = lambda J, R, h=0.0025, carve=None, post=None, **kw: (np.zeros((4, 3)), np.array([[0, 1, 2]]))
_ws = multiscale1.weld_short
multiscale1.weld_short = lambda V, F, tol: (V, F)
try:
    H._head(0.0016, False)
finally:
    mass1.fillet_fuse = _ff
    multiscale1.weld_short = _ws
print('%d masses' % len(rec))


def front(field, x, z):
    """Front y where the field crosses zero, bisected along y from -0.20 to 0."""
    lo, hi = -0.20, 0.0
    flo = field(np.array([[x, lo, z]]))[0]
    fhi = field(np.array([[x, hi, z]]))[0]
    if flo > 0 or fhi < 0:
        return None
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if field(np.array([[x, mid, z]]))[0] < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


for arg in sys.argv[1:]:
    pass
pts = [(float(sys.argv[i]) / 1e3, float(sys.argv[i + 1]) / 1e3) for i in range(1, len(sys.argv) - 1, 2)]
for x, z in pts:
    rows = []
    for c, h, rot, power, f in rec:
        y = front(f, x, z)
        if y is not None:
            rows.append((y, c, h, rot))
    rows.sort()
    print('probe x %.1f z %.1f mm: %d masses contain the point' % (x * 1e3, z * 1e3, len(rows)))
    for y, c, h, rot in rows[:4]:
        print('   front y %7.2f mm  centre %s  half %s  rot %s' % (y * 1e3, np.round(np.array(c) * 1e3, 1), np.round(np.array(h) * 1e3, 1), rot))
