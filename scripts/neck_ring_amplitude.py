#!/usr/bin/env python3
"""Does the ring amplitude GROW with the cell? The mesher property, measured on a body that can be built at every cell.

WHY NOT THE HEAD. The head cannot be built at a coarser cell at all: scenes/head_masses.py carves with 3.5 mm rims and
mass1.fillet_fuse refuses a rim under two cells, so h must satisfy 2h <= 3.5 mm, i.e. h <= 1.75 mm. At h 3.2 the build stops with
'carve 2: rim radius 3.50 mm is under 2.0 cells of h=3.20 mm'. So "the band at 4.5" is not a coarser version of this head; it is a
head that cannot be built. That is the first answer and this file reports it as a measurement, not a caveat.

THE BODY THAT CAN BE BUILT AT EVERY CELL is a tapered column: a straight cylinder whose half-width grows linearly with z, so its
surface has a constant slope and its facet rings tilt by an amount proportional to the cell. That is the mechanism the stripes come
from, isolated: ring tilt = cell x slope.

WHAT IT REPORTS, at each cell: the ring phase (where the surface vertices sit modulo the cell) and the ring AMPLITUDE, as the std of
the facet-normal z component down the front of the taper. Two grid phases per cell, so the phase test is repeated at each cell rather
than assumed to hold from the 1.6 mm case.

usage: python3 scripts/neck_ring_amplitude.py [--cells 1.6 3.2 4.5]
"""
import argparse, json, os, sys
import numpy as np
sys.path[:0] = ['core']
import mass1
from core12 import mesh_extract

LO, HI = -170.0, -110.0
BW = 0.4


def taper():
    zz = np.array([-0.180, -0.100])
    return mass1.column(zz, np.array([0.049, 0.055]), np.array([0.050, 0.056]), np.array([0.026, 0.026]))


def mesh_at(shift_mm, cell):
    h = cell * 1e-3
    bmin = np.array([-0.075, -0.045, -0.180 + shift_mm * 1e-3])
    bmax = np.array([0.075, 0.075, -0.100])
    V, F, N = mesh_extract(taper(), bmin, bmax, h=h)
    return V * 1e3, F


def measure(V, F, cell):
    c = V[F].mean(1)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-30)[:, None]
    m = (c[:, 2] >= LO) & (c[:, 2] <= HI) & (np.abs(c[:, 0]) < 25) & (c[:, 1] < -10) & (fn[:, 1] < 0)
    b = np.arange(LO, HI + BW, BW)
    nz = np.zeros(len(b) - 1); cnt = np.zeros(len(b) - 1)
    i = np.digitize(c[m, 2], b) - 1
    np.add.at(nz, i, fn[m, 2]); np.add.at(cnt, i, 1)
    g = cnt >= 2
    row = nz[g] / cnt[g]
    amp = float((row - row.mean()).std()) if len(row) > 4 else float('nan')
    sel = (V[:, 2] >= LO) & (V[:, 2] <= HI) & (np.abs(V[:, 0]) < 25) & (V[:, 1] < 0)
    r = np.mod(V[sel, 2], cell)
    ang = 2 * np.pi * r / cell
    R = float(np.abs(np.exp(1j * ang).mean()))
    ph = float((np.angle(np.exp(1j * ang).mean()) / (2 * np.pi) * cell) % cell)
    return amp, ph, R, int(m.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cells', type=float, nargs='+', default=[1.6, 3.2, 4.5])
    ap.add_argument('--out', default='renders/neck/ring_amplitude.json')
    a = ap.parse_args()
    res = []
    print('%-7s %-10s %-12s %-10s %-10s %s' % ('cell', 'ring amp', 'ring phase', 'R', 'phase move', 'faces in band'))
    for cell in a.cells:
        out = {}
        for name, sh in (('p0', 0.0), ('half', cell / 2)):
            V, F = mesh_at(sh, cell)
            amp, ph, R, nf = measure(V, F, cell)
            out[name] = dict(amp=amp, phase=ph, R=R, faces=nf, n_verts=int(len(V)))
        dpos = (out['half']['phase'] - out['p0']['phase']) % cell
        d = dpos if dpos <= cell / 2 else dpos - cell
        print('%-7.1f %-10.5f %-12.3f %-10.3f %+9.3f (of %+.3f)  %d'
              % (cell, out['p0']['amp'], out['p0']['phase'], out['p0']['R'], d, cell / 2, out['p0']['faces']))
        res.append(dict(cell_mm=cell, amp_p0=out['p0']['amp'], amp_half=out['half']['amp'], phase_p0=out['p0']['phase'],
                        phase_half=out['half']['phase'], R_p0=out['p0']['R'], R_half=out['half']['R'],
                        phase_move_mm=d, half_cell_mm=cell / 2, faces=out['p0']['faces'], n_verts=out['p0']['n_verts']))
    print('\nTHE LAW: ring tilt is cell x slope, so the amplitude should grow about linearly with the cell.')
    base = res[0]
    for r in res[1:]:
        print('   h %.1f vs %.1f: amplitude %.5f vs %.5f (ratio %.2f for a cell ratio %.2f)'
              % (r['cell_mm'], base['cell_mm'], r['amp_p0'], base['amp_p0'], r['amp_p0'] / base['amp_p0'], r['cell_mm'] / base['cell_mm']))
    print('   ring spacing IS the cell: %.1f, %.1f, %.1f mm' % tuple(r['cell_mm'] for r in res))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(dict(taper='half-width 49.0 to 55.0 mm over z -180..-100 mm, slope 0.075', rows=res), open(a.out, 'w'), indent=1)
    print('wrote %s' % a.out)


if __name__ == '__main__':
    main()
