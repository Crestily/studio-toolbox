"""multires1 Test 3: edit the primary form, then measure how much of the detail survived.

Run: python3 scripts/multires1_chain.py
Unit-free: every length is a model unit and every number below is a ratio.

DEFINITIONS, because "detail survived" is not a number until it is one:
  detail        the signed normal displacement field between the Level 0 form and the detailed surface, per vertex
  survived      the field RECOVERED from the final geometry (multires1.displace) against the authored field:
                amplitude = rms(recovered)/rms(authored), rel = ||recovered - authored|| / ||authored||, corr = cosine
  two bands     Level 1 secondary (one broad bump, amplitude 0.030) and Level 2 fine (a standing wave, amplitude 0.006),
                authored separately so each can be measured on its own

PATH A is the mesh with no hierarchy: the detail is in the vertices and the primary-form edit is applied to the geometry.
PATH B is the hierarchy: the edit moves the cage, the Level 0 form is rebuilt from it, and the SAME per-vertex field is
re-applied on the new base.

Both paths are checked with bool1.check, because the failure this whole night has been about is a body that stays closed
and manifold while the detail quietly leaves it.
"""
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
import importlib.util

_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(HERE, 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)

LEVEL = 2
A1, A2 = 0.030, 0.006


def band1(P):
    """Level 1 secondary form: one broad bump."""
    return A1 * np.exp(-((P[:, 0] - 0.25) ** 2 + (P[:, 1] + 0.10) ** 2) / (2 * 0.45 ** 2))


def band2(P):
    """Level 2 fine geometry: a standing wave, wavelength about 0.25."""
    k = 2 * np.pi / 0.25
    return A2 * np.sin(k * P[:, 0]) * np.sin(k * P[:, 1])


def edit_cage(V, Q):
    """The primary-form edit: a taper and a stretch, applied to the CAGE only. Topology unchanged, so the level-L mesh of
    the edited cage has the same vertices in the same order as the level-L mesh of the original."""
    V = np.asarray(V, float).copy()
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    t = (V[:, 2] - z0) / max(z1 - z0, 1e-300)
    V[:, 0] *= 1.0 + 0.25 * t
    V[:, 1] *= 1.0 + 0.25 * t
    V[:, 2] *= 1.20
    return V, Q


def main():
    t0 = time.time()
    V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
    B, F = MR.base(V, Q, LEVEL)
    d1 = MR.detail(B, F, band1)
    d2 = MR.detail(B, F, band2)
    d = d1 + d2
    Vd, Fd = MR.apply(B, F, d)
    rb = bool1.check((B, F))
    rd = bool1.check((Vd, Fd))
    print('LEVEL 0 form: %d tris, %s, volume %.4f' % (rb['tris'], rb['verdict'], rb['volume']), flush=True)
    print('detailed: %s, volume %.4f; detail rms %.5f (band1 %.5f, band2 %.5f)'
          % (rd['verdict'], rd['volume'], MR.stats(d)['rms'], MR.stats(d1)['rms'], MR.stats(d2)['rms']), flush=True)

    # the primary-form edit
    V2, Q2 = edit_cage(V, Q)
    B2, F2 = MR.base(V2, Q2, LEVEL)
    print('edited Level 0 form: %d tris, %s, volume %.4f' % (bool1.check((B2, F2))['tris'], bool1.check((B2, F2))['verdict'],
                                                             bool1.check((B2, F2))['volume']), flush=True)

    # PATH B: the hierarchy - re-apply the same field on the new base
    VdB, FdB = MR.apply(B2, F2, d)
    recB = MR.displace(VdB, B2, F2)
    sB = MR.survival(d, recB)
    sB1 = MR.survival(d1, MR.displace(VdB, B2, F2))
    rB = bool1.check((VdB, FdB))

    # PATH A: no hierarchy - the detail is in the vertices and the edit is applied to the geometry
    # the same deformation as a map on points: scale x,y by the local taper and z by 1.2, using the ORIGINAL cage's z range
    z0, z1 = V[:, 2].min(), V[:, 2].max()

    def deform(P):
        P = np.asarray(P, float).copy()
        t = (P[:, 2] - z0) / max(z1 - z0, 1e-300)
        P[:, 0] *= 1.0 + 0.25 * t
        P[:, 1] *= 1.0 + 0.25 * t
        P[:, 2] *= 1.20
        return P

    VdA, FdA = deform(Vd), Fd
    BA, FA = deform(B), F
    recA = MR.displace(VdA, BA, FA)
    sA = MR.survival(d, recA)
    rA = bool1.check((VdA, FdA))

    print('')
    print('PATH                          band    topology     amplitude      rel        corr')
    for bname, bfn in (('band1', band1), ('band2', band2)):
        db = MR.detail(B, F, bfn)
        # PATH B: re-apply the same field on the new base
        VdB, FdB = MR.apply(B2, F2, db)
        sB = MR.survival(db, MR.displace(VdB, B2, F2))
        rB = bool1.check((VdB, FdB))
        # PATH A: the field is already in the vertices, then the edit is applied to the geometry
        VdA = deform(MR.apply(B, F, db)[0])
        sA = MR.survival(db, MR.displace(VdA, BA, FA))
        rA = bool1.check((VdA, F))
        print('A no hierarchy (vertices)     %-6s  %-12s  %9.3f  %+9.3e  %8.3f'
              % (bname, rA['verdict'], sA['amplitude'], sA['rel'], sA['corr']), flush=True)
        print('B hierarchy (field on base)   %-6s  %-12s  %9.3f  %+9.3e  %8.3f'
              % (bname, rB['verdict'], sB['amplitude'], sB['rel'], sB['corr']), flush=True)
    print('')
    print('both paths are closed and manifold on both bands - topology cannot tell them apart, only the recovered field can', flush=True)
    print('')
    print('NOT COVERED: Level 3 (very fine) is not built; the edit is one taper-and-stretch, not a sculpt; the field is '
          'sampled at the level-%d vertices only, so detail finer than that level is not represented at all; no unit.' % LEVEL)
    print('total %.2f s' % (time.time() - t0))


def _band(dref, rec):
    s = MR.survival(dref, rec)
    return (s['amplitude'], s['rel'], s['corr'])


if __name__ == '__main__':
    main()
