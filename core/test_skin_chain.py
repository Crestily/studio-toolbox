"""Chain joints: a child that continues from the end of its parent.

Two cases, and the point of the test is that they are NOT the same case:

  A. the child is much thinner than the parent (a skull and a neck). The child PIERCES the parent's surface and
     the two surfaces cross in a circle whatever the angle - at a straight joint that circle is a hard edge,
     because the sphere's normal is radial and the tube's is across. A fillet is needed here at every angle.
  B. the child is the same size as the parent and continues straight. The two round caps coincide and the union
     is already smooth; a fillet there inflates the whole cap (measured 18% on a straight tube). No fillet.

So the gate must be conditioned on whether the caps coincide (rc ~ rp), not on the angle alone.

Run: python3 core/test_skin_chain.py
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import skin1 as S


def chain(rp, rc, ang=0.0, h=0.005, fillet=0.75):
    sec = lambda r: (lambda u: (r, r, 2.0))
    b1 = S.Bone('parent', [(0.0, 0, 0), (0.30, 0, 0)], sec(rp))
    b2 = S.Bone('child', [(0.30, 0, 0), (0.60, 0, 0)], sec(rc), parent='parent')
    net = S.Network([b1, b2], h=h, fillet=fillet, cap='round')
    if ang:
        net.pose({'child': ((0, 1, 0), -ang)})
    V, F = net.mesh()
    j = net.joints[0]
    q, rm = j[3], j[7]
    angs, ca, mid = S.edge_dihedral(V, F)
    d = np.linalg.norm(mid - q, axis=1) < 1.6 * rm
    return net, V, F, (float(ca[d].max()) if d.any() else 0.0), j


def main():
    print('case A - child thinner than parent, STRAIGHT (a skull on a neck)')
    net, V, F, a, j = chain(0.10, 0.05)
    print('  gate %.2f rho %.4f | sharpest concave near the joint %.1f deg' % (j[5], j[2], a))

    print('case B - equal radii, STRAIGHT (the control: the caps coincide, no fillet wanted)')
    net, V, F, b, j = chain(0.08, 0.08)
    print('  gate %.2f rho %.4f | sharpest concave near the joint %.1f deg' % (j[5], j[2], b))

    print('case C - child thinner, 60 deg bend (should stay good)')
    net, V, F, c, j = chain(0.10, 0.05, ang=60.0)
    print('  gate %.2f rho %.4f | sharpest concave near the joint %.1f deg' % (j[5], j[2], c))

    ok = a < 20.0 and b < 20.0 and c < 25.0
    print('CHAIN TEST:', 'PASS' if ok else 'FAIL', ' (A %.1f, B %.1f, C %.1f)' % (a, b, c))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
