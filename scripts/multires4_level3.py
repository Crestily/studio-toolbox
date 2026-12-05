"""multires4: LEVEL 3 - surface detail - built, and the carrier it needs, priced before it is believed.

Run: python3 scripts/multires4_level3.py
Unit-free: every length is a model unit, every number a ratio or a count.

WHAT LEVEL 3 IS HERE. The document's four levels are primary form, secondary form, fine geometry, surface detail. Levels 0-2 are
built and measured in multires1/multires2; the band this script adds is the Level 3 band: wavelength 0.045, amplitude 0.0008,
which is half the wavelength and two thirds the amplitude of the Level 2 band already measured.

THE PREDICTION, stated before the run and from the rule, not from taste. A carrier holds a band at about six samples per
wavelength, and a piecewise-linear surface keeps (sin x / x)^2 of a sinusoid's amplitude:
  - at level 4 (mean edge 0.02857) the band is 1.57 samples per wavelength: UNDER Nyquist, so it should come out as an alias -
    relative error above 1.0 with correlation near zero - and any amplitude ratio there is noise, not attenuation;
  - at level 5 (0.01429) it is 3.15 samples per wavelength: above Nyquist, amplitude about 0.71, correlation above 0.85;
  - at level 6 (0.00714) it is 6.3 samples per wavelength: the rule's own target, amplitude about 0.92, correlation above 0.99.
COST, from the same arithmetic: a level is exactly 4x the triangles, so level 6 is 16x level 4 and 64x the level-2 base.
"""
import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import numpy as np
import multires1 as MR
import subdiv1 as SD
import bool1

_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(HERE, 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)
_spec2 = importlib.util.spec_from_file_location('multires2_chain', os.path.join(HERE, 'multires2_chain.py'))
M2 = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(M2)

WL3, A3 = 0.045, 0.0008
LEVELS = (4, 5, 6)
NS = 200000


def band3(P):
    """Level 3 surface detail: a standing wave at wavelength 0.045."""
    k = 2 * np.pi / WL3
    return A3 * np.sin(k * P[:, 0]) * np.cos(k * P[:, 1])


def main():
    t_all = time.time()
    V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
    bases, rows = {}, []
    for L in LEVELS:
        t0 = time.perf_counter()
        Vt, Ft = MR.base(V, Q, L)
        t_base = time.perf_counter() - t0
        bases[L] = (Vt, Ft)
        e = M2.mean_edge(Vt, Ft)['mean']
        rp = M2.representation(Vt, Ft, band3, n=NS)
        t0 = time.perf_counter()
        Vd, Fd = MR.apply(Vt, Ft, band3(Vt))
        rec = MR.displace(Vd, Vt, Ft)
        t_ar = time.perf_counter() - t0
        rows.append(dict(L=L, tris=int(Ft.shape[0]), verts=int(Vt.shape[0]), edge=e, spw=WL3 / e,
                         rp=rp, k=M2.kernel(WL3 / e), t_base=t_base, t_ar=t_ar,
                         kb=8.0 * Vt.shape[0] / 1024.0, mb=(24.0 * Vt.shape[0] + 24.0 * Ft.shape[0]) / 1024.0))
    print('LEVEL 3 band: wavelength %.3f, amplitude %.4f' % (WL3, A3))
    print('   level  tris     verts    mean edge  samples/wl  rel       corr    amplitude  kernel  field KB  mesh KB  base s   apply+recover s')
    for r in rows:
        print('   L%-5d %-8d %-8d %9.5f  %10.2f  %8.3f  %7.3f  %9.3f  %6s  %8.2f  %7.1f  %7.3f  %8.4f'
              % (r['L'], r['tris'], r['verts'], r['edge'], r['spw'], r['rp']['rel'], r['rp']['corr'],
                 r['rp']['amplitude'], ('%.3f' % r['k']) if r['k'] is not None else 'below', r['kb'], r['mb'],
                 r['t_base'], r['t_ar']), flush=True)
    print('')

    # Test 3 on the carrier the rule names, with the representation number beside the survival number
    L = 6
    Vb, Fb = bases[L]
    d = band3(Vb)
    Vd, Fd = MR.apply(Vb, Fb, d)
    r0 = bool1.check((Vd, Fd))
    V2, Q2 = M2.edit_cage(V, Q)
    t0 = time.perf_counter()
    Vb2, Fb2 = MR.base(V2, Q2, L)
    t_base2 = time.perf_counter() - t0
    Vd2, Fd2 = MR.apply(Vb2, Fb2, d)
    rec = MR.displace(Vd2, Vb2, Fb2)
    s = MR.survival(d, rec)
    r1 = bool1.check((Vd2, Fd2))
    rp = M2.representation(Vb, Fb, band3, n=NS)
    print('TEST 3 at level %d (%d tris): survival amplitude %.3f, rel %.2e, corr %.3f; representation rel %.3f, corr %.3f'
          % (L, Fb.shape[0], s['amplitude'], s['rel'], s['corr'], rp['rel'], rp['corr']), flush=True)
    print('bodies: undetailed-carrier detailed %s, after the primary-form edit %s; rebuild %.2f s'
          % (r0['verdict'], r1['verdict'], t_base2), flush=True)
    print('')
    print('NOT COVERED: one band shape, one edit, one carrier per row; the level-6 carrier is %d tris, so a boolean on it was '
          'NOT attempted (the level-4 carrier already refuses at 27,648); no unit.' % bases[6][1].shape[0])
    print('total %.2f s' % (time.time() - t_all))


if __name__ == '__main__':
    main()
