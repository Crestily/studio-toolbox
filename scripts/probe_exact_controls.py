"""The exact self-intersection test's own controls: what makes it PASS, what makes it FAIL, and whether either can move.

WHY: core/test_formcheck_selfx.py is a PIN and it already carries four controls (a pass-through, an exact duplicate, three
clean solids, and a concave union edge that plane-straddle alone counted 18 times). What it does NOT carry is the control
for the half of the design that the pierce condition exists for - a pair that STRADDLES both planes and does NOT pierce -
and it never compares exact=True against exact=False, so "the verdict is unchanged" is a claim about one arm of a switch
that has two. An unchecked control on a test that reports PASS is the same hazard as the crossing rule that false-positived
18 pairs.

THE CONTROLS, each with the verdict it must produce or the control is not a control:
  1  clean sphere                       PASS   (negative: nothing to find)
  2  two triangles that pierce           FAIL   (positive: the fault is present)
  3  two triangles that straddle but do NOT pierce   PASS with exact, FAIL without  <- the pierce condition, isolated
  4  shallow-angle pierce                FAIL   (positive at the edge of the tolerance)
  5  exact duplicate face                FAIL   (the duplicate half, not the crossing half)
  6  tol_factor 0.005 / 0.02 / 0.05      the verdicts of 1, 2 and 3 must NOT move with the tolerance
WHAT IT DOES NOT COVER: coplanar partial overlap that is not an exact duplicate (a stated limit of the test, needs a 2D
polygon clip), and meshes at real scene scale - these are hand-built pairs and one sphere.

Run: python3 scripts/probe_exact_controls.py
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import formcheck1 as FC
from probe_triindex import sphere


def mesh(V, F):
    return FC.Mesh(np.asarray(V, float), np.asarray(F, np.int64))


def show(tag, r):
    print('   %-34s %-4s  crossing %3d  dup %2d   plane-straddle-only %3d  (before pierce %3d)'
          % (tag, r['verdict'], r['n_crossing_pairs'], r['n_duplicate_faces'],
             r['n_plane_straddle_pairs'], r['n_straddle_pairs_before_pierce']))
    return r


def main():
    ok = True

    def want(name, cond, note=''):
        nonlocal ok
        ok &= bool(cond)
        print(('PASS ' if cond else 'FAIL ') + name + (('  ' + note) if note else ''))

    V, F = sphere(30, 60, 0.02)
    M_clean = mesh(V, F)
    print('1. negative control: a clean closed sphere, %d triangles' % len(M_clean.F))
    r1 = show('clean sphere', FC.self_intersections(M_clean))
    want('clean sphere is PASS', r1['verdict'] == 'PASS', 'and the OLD test would have read %d straddle pairs'
         % r1['n_plane_straddle_pairs'])

    # 2. a pair that genuinely pierces
    A = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    Bp = np.array([[0.3, 0.1, -1.0], [0.5, 0.4, -1.0], [0.4, 0.25, 1.0]], float)
    Vp = np.vstack([A, Bp]); Fp = np.array([[0, 1, 2], [3, 4, 5]])
    print('2. positive control: two triangles that pierce')
    r2 = show('piercing pair', FC.self_intersections(mesh(Vp, Fp)))
    want('piercing pair is FAIL', r2['verdict'] == 'FAIL' and r2['n_crossing_pairs'] >= 1)

    # 3. THE PIERCE CONDITION, ISOLATED: straddles both planes, crosses the other's plane OUTSIDE its area
    Bn = np.array([[0.5, 0.8, -1.0], [0.9, 0.8, -1.0], [0.7, 0.8, 1.0]], float)
    Vn = np.vstack([A, Bn]); Fn = Fp
    print('3. the control the pin does not have: straddles both planes, does not pierce')
    r3 = show('near miss, exact', FC.self_intersections(mesh(Vn, Fn), exact=True))
    r3p = show('near miss, plane-straddle only', FC.self_intersections(mesh(Vn, Fn), exact=False))
    want('near miss is PASS with the exact test', r3['verdict'] == 'PASS')
    want('near miss is FAIL without it (so the condition is load-bearing)',
         r3p['verdict'] == 'FAIL' and r3p['n_crossing_pairs'] >= 1,
         'the switch changes the verdict, which is the whole point of having it')

    # 4. a shallow-angle pierce: the fault is present but the crossing is nearly tangential
    Bs = np.array([[0.2, 0.2, -0.02], [0.6, 0.2, 0.02], [0.4, 0.3, 0.0]], float)
    Vs = np.vstack([A, Bs])
    print('4. shallow-angle pierce (4 deg)')
    r4 = show('shallow pierce', FC.self_intersections(mesh(Vs, Fs := Fp)))
    want('shallow pierce is FAIL', r4['verdict'] == 'FAIL' and r4['n_crossing_pairs'] >= 1)

    # 5. the duplicate half
    Vd = np.vstack([V, V[F[0]]]); Fd = np.vstack([F, [[len(V), len(V) + 1, len(V) + 2]]])
    print('5. duplicate half: the sphere plus one copied face')
    r5 = show('sphere + one duplicate', FC.self_intersections(mesh(Vd, Fd)))
    want('duplicate is FAIL', r5['verdict'] == 'FAIL' and r5['n_duplicate_faces'] >= 1)

    # 6. does the verdict move with the tolerance?
    print('6. tol_factor sweep: a verdict that moves with the tolerance is about the tolerance, not the geometry')
    for tf in (0.005, 0.02, 0.05):
        a = FC.self_intersections(M_clean, tol_factor=tf)
        b = FC.self_intersections(mesh(Vp, Fp), tol_factor=tf)
        c = FC.self_intersections(mesh(Vn, Fn), tol_factor=tf)
        print('   tol_factor %.3f  clean %-4s  pierce %-4s  near-miss %-4s   (tol %.3e m, median edge %.3e m)'
              % (tf, a['verdict'], b['verdict'], c['verdict'], a['tol'], a['median_edge']))
        want('verdicts hold at tol_factor %.3f' % tf,
             a['verdict'] == 'PASS' and b['verdict'] == 'FAIL' and c['verdict'] == 'PASS')

    print('ALL OK' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
