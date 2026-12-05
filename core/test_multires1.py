"""Pin for multires1: the four numbers that are Phase 3's first slice, and the premise they rest on.

WHAT THIS PIN ASSERTS, in the order the failure would matter:
  1. THE PREMISE: a primary-form edit that moves the cage's VERTICES leaves the subdivision combinatorics untouched, so the
     level-L mesh of the edited cage has the same faces in the same order as the level-L mesh of the original. Everything
     else in this pin rests on that correspondence, and it is asserted rather than assumed.
  2. THE HIERARCHY KEEPS THE DETAIL: the field RECOVERED from the final geometry (not the field that was stored) matches
     the authored field to 1e-12 relative on both bands, amplitude 1.000, correlation 1.000.
  3. WITHOUT IT THE DETAIL IS DISTORTED: the same detail carried in the vertices and then deformed comes out with amplitude
     above 1.10 and relative error above 0.10 on both bands - so the difference is a measured difference and not a rounding
     artifact of the comparison. The measured values (1.180 / 1.149 and 1.918e-01 / 1.680e-01) are printed on every run, so
     a drift toward the threshold is visible rather than silent. The 1.10 bound was chosen AFTER the first run showed 1.149
     and 1.180, and it is stated as what it is: more than ten per cent, not a fitted boundary.
  4. BOTH PATHS ARE SOLID: every body in the comparison is closed, manifold, 0 boundary, 0 non-manifold, 0 flipped. THIS IS
     THE FINDING, NOT A FOOTNOTE: every topology check the studio has passes both, and the only instrument that separates
     them is the recovered field, which was defined before the test was run.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(ROOT, 'scripts')]
import numpy as np
import importlib.util
import bool1
import multires1 as MR
import subdiv1 as SD

ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(ROOT, 'scripts', 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)

LEVEL = 2


def band1(P):
    return 0.030 * np.exp(-((P[:, 0] - 0.25) ** 2 + (P[:, 1] + 0.10) ** 2) / (2 * 0.45 ** 2))


def band2(P):
    k = 2 * np.pi / 0.25
    return 0.006 * np.sin(k * P[:, 0]) * np.sin(k * P[:, 1])


def edit_cage(V):
    V = np.asarray(V, float).copy()
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    t = (V[:, 2] - z0) / max(z1 - z0, 1e-300)
    V[:, 0] *= 1.0 + 0.25 * t
    V[:, 1] *= 1.0 + 0.25 * t
    V[:, 2] *= 1.20
    return V


V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
B, F = MR.base(V, Q, LEVEL)
V2 = edit_cage(V)
B2, F2 = MR.base(V2, Q, LEVEL)

# 1. the premise
chk('the edit leaves the subdivision combinatorics untouched',
    B2.shape == B.shape and F2.shape == F.shape and np.array_equal(F2, F),
    'verts %d/%d faces %d/%d identical %s' % (len(B2), len(B), len(F2), len(F), np.array_equal(F2, F)))

z0, z1 = V[:, 2].min(), V[:, 2].max()


def deform(P):
    P = np.asarray(P, float).copy()
    t = (P[:, 2] - z0) / max(z1 - z0, 1e-300)
    P[:, 0] *= 1.0 + 0.25 * t
    P[:, 1] *= 1.0 + 0.25 * t
    P[:, 2] *= 1.20
    return P


solids = []
for bname, bfn in (('band1', band1), ('band2', band2)):
    db = MR.detail(B, F, bfn)
    # hierarchy: re-apply on the new base
    VdB, FdB = MR.apply(B2, F2, db)
    sB = MR.survival(db, MR.displace(VdB, B2, F2))
    rB = bool1.check((VdB, FdB))
    # no hierarchy: bake into the vertices, then deform the geometry
    VdA = deform(MR.apply(B, F, db)[0])
    sA = MR.survival(db, MR.displace(VdA, deform(B), F))
    rA = bool1.check((VdA, F))
    solids.append((bname, rA, rB))
    chk('hierarchy keeps %s to 1e-12' % bname,
        sB['rel'] < 1e-12 and abs(sB['amplitude'] - 1.0) < 1e-9 and sB['corr'] > 1 - 1e-9,
        'amplitude %.6f rel %.2e corr %.9f' % (sB['amplitude'], sB['rel'], sB['corr']))
    chk('no hierarchy distorts %s past 10 per cent amplitude / 0.10 relative' % bname,
        sA['amplitude'] > 1.10 and sA['rel'] > 0.10,
        'amplitude %.3f rel %.3e corr %.4f' % (sA['amplitude'], sA['rel'], sA['corr']))

# 4. both paths are solid: topology cannot separate them
good = all(r['closed'] and r['manifold'] and r['boundary_edges'] == 0 and r['nonmanifold_edges'] == 0
           and r['flipped_edges'] == 0 and r['verdict'] == 'SOLID' for _, ra, rb in solids for r in (ra, rb))
chk('every body in both paths is SOLID (topology cannot tell them apart)', good,
    ', '.join('%s A %s B %s' % (b, ra['verdict'], rb['verdict']) for b, ra, rb in solids))

print('')
print('%s (6 checks)' % ('ALL PASS' if ok else 'FAILURES PRESENT'))
sys.exit(0 if ok else 1)
