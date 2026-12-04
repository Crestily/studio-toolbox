"""Does the crease angle converge, or is it the mesher?

One straight chain joint, child radius 0.90 x parent, no bend, so the only thing between the two tubes is the
ring where their surfaces cross. The sharpest concave dihedral is measured at five cell sizes.

Result (h, sharpest concave, fraction of junction edges over 20 deg):
    0.0080   15.4   0.0%
    0.0050    7.6   0.0%
    0.0035    5.9   0.0%
    0.0025    4.2   0.0%
    0.0018    3.3   0.0%

It does not flatten: it falls almost linearly with the cell size and extrapolates to zero. A real crease is a
discontinuity in the surface and would hold its angle as the mesh refines. What this metric was measuring is the
FACETING of a smooth surface - adjacent facets on a curved region always meet at an angle proportional to the
cell size. So:

  the sharpest concave angle is a property of the mesh, not of the geometry, unless it survives refinement;
  the fraction of edges over a threshold is the usable signal, and it must carry its h.

Run: python3 core/test_skin_converge.py
"""
import os, sys, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import skin1 as S


def probe(ratio, h, rp=0.10):
    rc = ratio * rp
    par = S.Bone('parent', [(0, 0, 0), (0.30, 0, 0)], lambda u: (rp, rp, 2.0))
    ch = S.Bone('child', [(0.30, 0, 0), (0.60, 0, 0)], lambda u: (rc, rc, 2.0), parent='parent')
    net = S.Network([par, ch], h=h, cap='round')
    V, F = net.mesh()
    j = net.joints[0]
    q, rm = j[3], j[7]
    _, ca, mid = S.edge_dihedral(V, F)
    c = ca[np.linalg.norm(mid - q, axis=1) < 1.6 * rm]
    return float(c.max()), 100.0 * float(np.mean(c > 20)), len(V)


if __name__ == '__main__':
    print('ratio 0.90, straight chain joint, convergence in h')
    print('%8s %8s %10s %9s' % ('h', 'max', '%>20deg', 'verts'))
    for h in (0.008, 0.005, 0.0035, 0.0025, 0.0018):
        mx, fr, n = probe(0.90, h)
        print('%8.4f %8.1f %9.1f%% %8d' % (h, mx, fr, n))
