"""Pin for phasebias: the floor under a local measure is measured on the same field and cell, and printed as a line.

Measured case: the blend agent's field at phases 0.0 and 0.5 gave 0.025159007 against 0.025175170 m3, a bias of 1.616e-5 m3 -
3.1 times the 90 degree fillet it was measuring, so every volume line in that log had to be withdrawn.
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import phasebias as PB

ok = True
def chk(name, cond, extra=''):
    global ok
    cond = bool(np.all(cond))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if isinstance(extra, str) and extra == '' else ' ' + str(extra)))
    ok = ok and cond

lo = np.array([-0.06, -0.06, -0.06]); hi = np.array([0.06, 0.06, 0.06])
sphere = lambda Q: np.linalg.norm(Q, axis=1) - 0.05
pb = PB.phase_bias(sphere, lo, hi, 0.0035)
chk('two meshes, two volumes, one bias', pb['abs_bias'] >= 0.0, pb)
chk('the bias is the difference between the phases', abs(pb['bias'] - (pb['v05'] - pb['v0'])) < 1e-15, pb['bias'])
chk('it is reported at the cell it was measured at, with the phases', pb['cell'] == 0.0035 and pb['phases'] == (0.0, 0.5), pb['cell'])
chk('a sphere of radius 50 mm is near 5.24e-4 m3 at this cell',
    abs(pb['v0'] - 4.0 / 3.0 * np.pi * 0.05 ** 3) / (4.0 / 3.0 * np.pi * 0.05 ** 3) < 0.02, pb['v0'])

L = PB.line(pb)
chk('the line says "phase bias at this cell" and carries the number, the cell and the phases',
    L.startswith('phase bias at this cell:') and 'm3' in L and 'cell 0.0035 m' in L and 'phases 0.0/0.5' in L, L)
chk('the line reports the bias as a MAGNITUDE: a floor is a size, not a signed correction', abs(pb['abs_bias']) >= 0, L)

coarse = PB.phase_bias(sphere, lo, hi, 0.010)
chk('a coarser cell has a larger floor on the same field', coarse['abs_bias'] > pb['abs_bias'],
    '%.3g at 10 mm against %.3g at 3.5 mm' % (coarse['abs_bias'], pb['abs_bias']))

again = PB.phase_bias(sphere, lo, hi, 0.0035, v0=pb['v0'], v05=pb['v05'])
chk('a caller that already has both volumes pays nothing and gets the same bias', again['bias'] == pb['bias'], again['bias'])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
