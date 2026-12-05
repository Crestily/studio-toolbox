"""freeform1 stress: three patches at one vertex. Prediction made before the run: continue_surface cannot close a valence-3
vertex. This scene builds it and measures the shape of the failure instead of describing it.

Why it should fail (a derivation, checked by the numbers below, not assumed): continue_surface builds B off A's edge with
Dv_B = alpha * Dv_A. At the shared corner V, Dv_A is the tangent of A's OTHER edge at V. So B's far edge from V leaves V along
-t(A's other edge): the continuation is collinear. Build C off A's other edge and its far edge leaves V along -t(first edge).
B and C must share an edge from V, so the two directions must agree: t1 = t2, i.e. A's corner angle at V would be 0. For a
valence-4 vertex with 90 degree corners the same rule closes (D's edge is the collinear continuation from both sides).
Run: python3 scenes/freeform1_vertex.py
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))
import freeform1 as ff

CH = {'ran': 0, 'failed': []}


def chk(name, ok, detail=''):
    CH['ran'] += 1
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    if not ok:
        CH['failed'].append(name)


def patch_A(theta_deg, s=40.0, n=5):
    th = np.radians(theta_deg); a = np.array([1., 0, 0]); b = np.array([np.cos(th), np.sin(th), 0])
    P = np.zeros((n, n, 3))
    for i in range(n):
        for j in range(n):
            p = i * s * a + j * s * b
            P[i, j] = p + [0, 0, 0.002 * (p @ p) + 0.00004 * (i * s) * (j * s) * 10]
    return ff.NurbsSurface(P, name='A%g' % theta_deg), a, b


def straight_far(B_tmp, k):
    """k rows continuing straight past B's third row: a designer's neutral choice, no curvature added."""
    d = B_tmp.P[:, 2] - B_tmp.P[:, 1]
    return np.array([B_tmp.P[:, 2] + d * (m + 1) for m in range(k)])


def cont(A, edge, alpha, order, far_from=None, k=2):
    tmp = ff.continue_surface(A, edge, alpha, order, np.zeros((k,) + (A.P.shape[0], 3)))
    far = straight_far(tmp, k) if far_from is None else far_from
    return ff.continue_surface(A, edge, alpha, order, far)


def angle(u, v):
    return float(np.degrees(np.arctan2(np.linalg.norm(np.cross(u, v)), u @ v)))


def main():
    print('== valence 3: A has a 120 degree corner at V; B across A\'s a-edge, C across A\'s b-edge, B|C must share an edge from V')
    A, a, b = patch_A(120.0)
    V = A.P[0, 0].copy()
    alpha = 0.25
    B = cont(A, 'v0', alpha, 1)                    # B's row 0 = A's v=0 row (the a-direction edge)
    At = A.swap_uv()                               # A's u=0 column becomes a v=0 row
    C0 = cont(At, 'v0', alpha, 1)
    # the designer's best attempt to make the free rows agree: C's far seam column := B's far seam column
    far = C0.P[:, 3:].transpose(1, 0, 2).copy(); far[:, 0] = B.P[0, 3:]
    C = ff.continue_surface(At, 'v0', alpha, 1, far)
    jab = ff.measure_join(A.reversed_v(), 'v1', B, 'v0')
    jac = ff.measure_join(At.reversed_v(), 'v1', C, 'v0')
    print('  A|B: g0 %.1e mm g1 %.1e deg    A|C: g0 %.1e mm g1 %.1e deg   (each join alone is fine)' % (jab['g0_gap_max'], jab['g1_deg_max'], jac['g0_gap_max'], jac['g1_deg_max']))
    chk('A|B is G1 and A|C is G1 on their own (the break is at the vertex, not in either join)', jab['g1_deg_max'] < 1e-6 and jac['g1_deg_max'] < 1e-6)
    tb = B.P[0, 1] - V; tc = C.P[0, 1] - V
    ta = angle(tb, tc)
    print('  seam B|C leaves V along %s from B and %s from C; angle between them %.3f deg; A\'s corner angle 120' % (np.round(tb / np.linalg.norm(tb), 3), np.round(tc / np.linalg.norm(tc), 3), ta))
    _, Su, Sv = A.derivs(0.0, 0.0)[:3]            # A's actual 3D edge tangents at V (the surface is curved, so not the planar a, b)
    corner = angle(Su, Sv)
    print('  A\'s true 3D corner angle at V (Su, Sv): %.3f deg (the planar design angle was 120; the surface bends out of plane)' % corner)
    chk('seam tangent at V from B is -Sv (collinear continuation of A\'s other edge) and from C is -Su', angle(tb, -Sv) < 1e-6 and angle(tc, -Su) < 1e-6,
        'angles to -Sv %.2e, to -Su %.2e deg' % (angle(tb, -Sv), angle(tc, -Su)))
    chk('the two seam tangents disagree by exactly A\'s corner angle: no solution within continue_surface', abs(ta - corner) < 1e-6, 'mismatch %.6f vs corner %.6f' % (ta, corner))
    Bt, Ct = B.swap_uv(), C.swap_uv()               # seam (u=0 column) becomes the v=0 edge of both
    js = ff.measure_join(Bt, 'v0', Ct, 'v0', n=65)
    print('  seam gap B vs C at equal parameter: max %.3f mm (control polygon rows 1,2 differ; the far rows were forced equal)' % js['g0_gap_max'])
    chk('B|C is NOT G0 along the seam (gap > 1 mm): the first residual is a gap, before any G1 or G2 question', js['g0_gap_max'] > 1.0)
    rows = np.linalg.norm(B.P[0, :3] - C.P[0, :3], axis=1)
    print('  control row residual |B.P[0,k]-C.P[0,k]| for k=0,1,2: %.3f %.3f %.3f mm; k>=3 equal by construction' % tuple(rows))
    chk('the constrained rows are the ones that disagree: k=0 agrees, k=1,2 do not', rows[0] < 1e-12 and rows[1] > 1.0 and rows[2] > 1.0)

    print('== control, valence 4 with 90 degree corners: the same rule must close (else the instrument is failing everything)')
    A4, a4, b4 = patch_A(90.0)
    V4 = A4.P[0, 0].copy()
    B4 = cont(A4, 'v0', alpha, 1)
    At4 = A4.swap_uv()
    C4 = cont(At4, 'v0', alpha, 1)
    D = cont(B4.swap_uv(), 'v0', alpha, 1)          # across B's seam (B's u=0 column), toward -a
    tcn = C4.P[0, 1] - V4; tdn = D.P[0, 1] - V4
    print('  seam C|D leaves V: from C along %s, from D along %s; angle %.2e deg; row residuals k=1: %.2e k=2: %.2e mm' %
          (np.round(tcn / np.linalg.norm(tcn), 3), np.round(tdn / np.linalg.norm(tdn), 3), angle(tcn, tdn),
           np.linalg.norm(C4.P[0, 1] - D.P[0, 1]), np.linalg.norm(C4.P[0, 2] - D.P[0, 2])))
    chk('valence 4 at 90 degrees: C and D leave V in the same direction', angle(tcn, tdn) < 1e-6)
    # residual rows differ only if the two alphas/spans differ; here the construction is symmetric
    chk('valence 4: the constrained control rows agree (rows 0,1,2 within 1e-9 mm)', max(np.linalg.norm(C4.P[0, k] - D.P[0, k]) for k in range(3)) < 1e-9)
    Ct4, Dt4 = C4.swap_uv(), D.swap_uv()
    seam = ff.measure_join(Ct4, 'v0', Dt4, 'v0', n=65)
    seamf = ff.measure_join(Ct4, 'v0', Dt4, 'v0', n=65, flip_b=True)
    print('  C|D seam along its whole length (65 stations): g0 %.2e mm; normal angle %.3f deg raw, %.3f deg with D explicitly flipped' % (seam['g0_gap_max'], seam['g1_deg_max'], seamf['g1_deg_max']))
    print('  G2 on the seam (flipped): shape-operator difference rel %.3e' % seamf['g2_rel'])
    chk('C|D seam is G0 along its whole length (gap < 1e-9 mm), not only at V', seam['g0_gap_max'] < 1e-9)
    Bt4 = B4.swap_uv(); tmp = ff.continue_surface(Bt4, 'v0', alpha, 1, np.zeros((2, Bt4.P.shape[0], 3)))
    far_bad = straight_far(tmp, 2); far_bad[:, 1, 2] += 8.0       # negative control: bend D's second column out of the plane in the far rows
    Dbad = ff.continue_surface(Bt4, 'v0', alpha, 1, far_bad)
    sb = ff.measure_join(Ct4, 'v0', Dbad.swap_uv(), 'v0', n=65, flip_b=True)
    print('  negative control (D second column lifted 8 mm in the far rows): seam g0 %.2e mm, g1 %.3f deg' % (sb['g0_gap_max'], sb['g1_deg_max']))
    chk('the seam G1 measurement bites: a perturbed D reads > 0.1 deg while the unperturbed one reads < 1e-6', sb['g1_deg_max'] > 0.1 and seamf['g1_deg_max'] < 1e-6)
    print('  C|D seam G1 result: %s' % ('HOLDS' if min(seam['g1_deg_max'], seamf['g1_deg_max']) < 1e-6 else 'DOES NOT HOLD away from V'))
    print('CHECKS EXECUTED: %d   FAILED: %d %s' % (CH['ran'], len(CH['failed']), CH['failed']))
    return 1 if CH['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
