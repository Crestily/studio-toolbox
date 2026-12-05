"""The audit's own gate: known-clean and known-broken meshes, counted.

A repair list is only worth reading if the tool that prints it is right on cases whose answer is arithmetic.
  closed cube            chi +2, boundary 0, non-manifold 0, degenerate 0, 1 component
  cube minus one face    boundary 3, 1 boundary loop (twelve triangles, so the hole is a triangle)
  fin on an edge         non-manifold 1
  collapsed triangle     degenerate 1
  two cubes              components 2
Run: python3 core/test_audit1.py
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import audit1 as A


def cube(o=(0, 0, 0)):
    o = np.asarray(o, float)
    V = o + np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]], float)
    F = np.array([[0,3,2],[0,2,1],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[2,3,7],[2,7,6],
                  [1,2,6],[1,6,5],[0,4,7],[0,7,3]], int)
    return V, F


def main():
    ok = True
    V, F = cube()
    r = A.audit(V, F, 'cube', quiet=True)
    good = (r['boundary'] == 0 and r['nonmanifold'] == 0 and r['degenerate'] == 0 and r['components'] == 1)
    print('  cube                 boundary %d non-manifold %d degenerate %d comps %d  %s'
          % (r['boundary'], r['nonmanifold'], r['degenerate'], r['components'], 'PASS' if good else 'FAIL'))
    ok &= good

    r = A.audit(V, F[1:], 'cube-open', quiet=True)
    # THE CUBE IS TWELVE TRIANGLES, NOT SIX QUADS: removing one leaves a TRIANGULAR hole, so 3 boundary edges in 1
    # loop. The first version of this test expected 4, the tool said 3, and the tool was right - which is the only
    # reason the test is worth having.
    good = (r['boundary'] == 3 and r['holes'] == 1)
    print('  cube minus a face    boundary %d loops %d (limit 3 and 1)  %s' % (r['boundary'], r['holes'], 'PASS' if good else 'FAIL'))
    ok &= good

    Vf = np.vstack([V, [[0.5, 0.5, 1.5]]])
    Ff = np.vstack([F, [[4, 5, 8]]])           # a triangle on the edge 4-5, which two faces already use
    r = A.audit(Vf, Ff, 'cube-fin', quiet=True)
    good = r['nonmanifold'] >= 1
    print('  fin on an edge       non-manifold %d (limit >= 1)  %s' % (r['nonmanifold'], 'PASS' if good else 'FAIL'))
    ok &= good

    Fd = np.vstack([F, [[0, 0, 1]]])
    r = A.audit(V, Fd, 'cube-degenerate', quiet=True)
    good = r['degenerate'] >= 1
    print('  collapsed triangle   degenerate %d (limit >= 1)  %s' % (r['degenerate'], 'PASS' if good else 'FAIL'))
    ok &= good

    V2, F2 = cube((3, 0, 0))
    r = A.audit(np.vstack([V, V2]), np.vstack([F, F2 + 8]), 'two-cubes', quiet=True)
    good = r['components'] == 2
    print('  two cubes            components %d (limit 2)  %s' % (r['components'], 'PASS' if good else 'FAIL'))
    ok &= good

    print('\nALL OK' if ok else '\nFAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
