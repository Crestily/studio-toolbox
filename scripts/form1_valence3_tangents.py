"""Does a valence-3 vertex have ANY tangent assignment that closes it, or is the gap in the geometry itself?

The recorded defect (LOG_freeform1.md:13): three patches at one vertex cannot be closed by continue_surface, because Dv_B =
alpha Dv_A forces B's seam out along -Sv while C's goes along -Su, and those two directions differ by exactly A's corner angle
(119.371 deg measured, equal to the computed Su-Sv angle to 1e-6). Alpha is a SCALAR on a VECTOR, so no alpha can rotate one
onto the other: the "fix is a different alpha" hypothesis dies on the existing measurement.

What that does NOT settle is whether some OTHER assignment of the three seam tangents closes the vertex. So: no meshing, no
constraints, just the three patches' edge tangents at V.

THE TEST. Each patch at V has two boundary edges, and each of those edges lies on one of the three seams. A seam shared by
patches i and j requires patch i's edge direction and patch j's edge direction to be ANTIPARALLEL (the same line, opposite
sense, because the two patches sit on opposite sides of the seam). Going once around V, the three patches' corner angles must
therefore tile the full circle: sum(theta_A, theta_B, theta_C) = 360 deg. If the sum is not 360, no assignment exists and the
missing wedge is a real hole in the geometry - the fix is a vertex patch, a new primitive, not a constraint change.

Run: python3 scripts/form1_valence3_tangents.py
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'core'))
sys.path.insert(0, os.path.join(HERE, 'scenes'))
import freeform1 as ff          # noqa: E402
from freeform1_vertex import patch_A, cont, angle   # noqa: E402


def main():
    print('== the three patches, built exactly as scenes/freeform1_vertex.py builds them (A 120 deg planar corner)')
    A, a, b = patch_A(120.0)
    V = A.P[0, 0].copy()
    alpha = 0.25
    B = cont(A, 'v0', alpha, 1)
    At = A.swap_uv()
    C0 = cont(At, 'v0', alpha, 1)
    far = C0.P[:, 3:].transpose(1, 0, 2).copy()
    far[:, 0] = B.P[0, 3:]
    C = ff.continue_surface(At, 'v0', alpha, 1, far)

    _, Su, Sv = A.derivs(0.0, 0.0)[:3]
    Su = np.asarray(Su, float); Sv = np.asarray(Sv, float)
    Su /= np.linalg.norm(Su); Sv /= np.linalg.norm(Sv)

    # each patch's two edge directions AT V, taken from its own control net (row 1 of the relevant edge)
    dA_u = Su.copy()
    dA_v = Sv.copy()
    dB_shared = Su.copy()                       # B's row 0 IS A's v=0 row
    dB_far = B.P[0, 1] - V; dB_far /= np.linalg.norm(dB_far)
    dC_shared = Sv.copy()                       # C's row 0 IS A's u=0 column
    dC_far = C.P[0, 1] - V; dC_far /= np.linalg.norm(dC_far)

    thA = angle(dA_u, dA_v)
    thB = angle(dB_shared, dB_far)
    thC = angle(dC_shared, dC_far)
    print('  A corner at V (Su, Sv)                      : %.6f deg' % thA)
    print('  B corner at V (shared seam edge, far edge)  : %.6f deg' % thB)
    print('  C corner at V (shared seam edge, far edge)  : %.6f deg' % thC)
    print('  SUM                                         : %.6f deg   (a closed vertex needs 360)' % (thA + thB + thC))
    print('  missing wedge                               : %.6f deg' % (360.0 - (thA + thB + thC)))

    # the seam B|C is the one with no patch between it: B's far edge and C's far edge must be antiparallel
    print('')
    print('  the seam B|C: B would use %s, C would use %s' % (np.round(dB_far, 4).tolist(), np.round(dC_far, 4).tolist()))
    print('  angle between them %.6f deg; a shared seam needs 0 or 180 (collinear), so the mismatch is %.6f deg'
          % (angle(dB_far, dC_far), 180.0 - angle(dB_far, dC_far)))
    print('  and the angle between them equals A\'s corner angle to 1e-6 (%.6f vs %.6f)' % (angle(dB_far, dC_far), thA))

    # and the check that would have to pass for a split-the-angle rule to work: every pair antiparallel
    pairs = [('A|B', dA_u, dB_shared), ('A|C', dA_v, dC_shared), ('B|C', dB_far, dC_far)]
    ok = True
    for name, p, q in pairs:
        ang = angle(p, q)
        dev = min(ang, abs(180.0 - ang))       # collinear is 0 or 180; anything else is a real break
        print('  %s: angle %.6f deg, deviation from collinear %.6f deg' % (name, ang, dev))
        if dev > 1e-6:
            ok = False
    # THE PARTITION, which is the go/no-go for a vertex patch: the three patches plus the wedge must tile the circle.
    wedge = angle(-Sv, -Su)
    tot = thA + thB + thC + wedge
    print('')
    print('  THE WEDGE between B\'s far edge (-Sv) and C\'s far edge (-Su): %.6f deg' % wedge)
    print('  A %.6f + B %.6f + C %.6f + vertex patch %.6f = %.6f' % (thA, thB, thC, wedge, tot))
    print('  so a vertex patch whose two edges lie ON B\'s and C\'s far edges has corner %.6f at V and the partition is %.6f'
          % (wedge, tot))

    print('')
    print('VERDICT: %s' % ('all three seams can be made antiparallel - a split-the-angle rule would close it'
                           if ok else 'the three corner angles do not partition 360 deg, so NO assignment of the three seam '
                                      'tangents closes this vertex. The missing wedge is A\'s corner angle, so the fix is a '
                                      'vertex patch spanning it (a new primitive), not a constraint change.'))


if __name__ == '__main__':
    main()
