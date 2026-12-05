"""Pin: skin1.fillet_union is the CENTRE FORM (a rolling ball of radius r at every dihedral angle), guarded, and countable.

1. CORNER: at a = b = 0 the field is -R(sec(phi/2) - 1) (NOT the arc point, which is 0), at 90/75/59.5/45/30 degrees.
2. ARC: the point of the ball nearest the crease is on the zero set (|f| < 1e-3 R).
3. FIELD vs a reference that INCLUDES the crease: in the cone, f == min(min(a,b), R - |P - C|) with C analytic; outside it
   f == min(a,b). Both directions: material is added (f < 0 where min(a,b) > 0) and none is removed (f <= min(a,b)).
4. CONTINUITY across the CONE boundary, staying outside both operands, at all five angles. (Across an operand surface f is
   discontinuous in value with the same sign: the stated depth band, not a continuity claim.)
5. THE GUARD: a point inside both operands returns the Euclidean min and no solve is attempted (solve and fallback points 0).
6. THE RECORD: zeros, not missing keys, when nothing was blended; an array caller falls back and the record says
   p-gradient-approx; phi above 165 is a named domain refusal; a Network joint reads centre-exact with K and a residual.
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skin1 as SK

R = 10.0
ANG = (90.0, 75.0, 59.5, 45.0, 30.0)


def planes(phi):
    ph = math.radians(phi)
    na = np.array([1.0, 0, 0]); nb = np.array([math.cos(ph), math.sin(ph), 0])
    return (lambda P: np.asarray(P) @ na), (lambda P: np.asarray(P) @ nb), na, nb


ALL = []


def chk(name, ok, detail=''):
    ALL.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + name + (' ' + detail if detail else ''))
    return ok


def main():
    rng = np.random.default_rng(7)
    for phi in ANG:
        a, b, na, nb = planes(phi)
        rep = SK._new_record()
        f = SK.fillet_union(a, b, R, report=rep)
        ph = math.radians(phi)
        want = -R * (1 / math.cos(ph / 2) - 1)
        got = float(f(np.zeros((1, 3)))[0])
        chk('corner %.1f' % phi, abs(got - want) < 1e-3, '%.4f vs %.4f' % (got, want))
        bis = (na + nb) / np.linalg.norm(na + nb)
        C = R / math.cos(ph / 2) * bis
        arc = C - R * bis
        chk('arc %.1f' % phi, abs(float(f(arc[None])[0])) < 1e-3 * R)
        P = rng.uniform(-15, 15, (20000, 3)); P[:, 2] = 0
        A, B = a(P), b(P)
        F = np.asarray(f(P)).ravel(); m = np.minimum(A, B)
        c = float(na @ nb)
        ua, ub = A - R, B - R
        cone = (ua - c * ub <= 0) & (ub - c * ua <= 0) & (A >= 0) & (B >= 0) & (A < R) & (B < R)
        d = np.linalg.norm(P - C, axis=1)
        ref = np.where(cone, np.minimum(m, R - d), m)
        chk('field vs reference incl. crease %.1f' % phi, np.abs(F - ref).max() < 1e-3,
            'max %.2e over %d points, %d in the cone' % (np.abs(F - ref).max(), len(P), cone.sum()))
        chk('adds material, removes none %.1f' % phi, (F <= m + 1e-9).all() and ((F < 0) & (m > 0)).sum() > 0,
            '%d points filled' % ((F < 0) & (m > 0)).sum())
        M = np.array([na, nb])[:, :2]
        ua_line = np.linspace(-(R - 0.05), 0.5, 4001)
        AB = np.stack([ua_line + R, np.full_like(ua_line, R - 3.0)], 1)
        L = np.zeros((len(AB), 3)); L[:, :2] = np.linalg.solve(M, AB.T).T
        FL = np.asarray(f(L)).ravel()
        step = np.abs(np.diff(FL)).max()
        chk('continuity across the cone boundary %.1f' % phi, step < 0.02,
            'max step %.2e over a line of %d points' % (step, len(L)))
    a, b, na, nb = planes(60.0)
    rep = SK._new_record()
    f = SK.fillet_union(a, b, R, report=rep)
    Q = rng.uniform(-30, -1, (500, 3))
    Q = Q[(a(Q) < 0) & (b(Q) < 0)]
    FQ = np.asarray(f(Q)).ravel()
    chk('guard: inside both = Euclidean min', np.array_equal(FQ, np.minimum(a(Q), b(Q))) and len(Q) > 20, '%d points' % len(Q))
    chk('guard: no solve attempted', rep['solve_points'] == 0 and rep['fallback_points'] == 0,
        'solve %d fallback %d' % (rep['solve_points'], rep['fallback_points']))
    rep2 = SK._new_record()
    SK.fillet_union(np.array([1.0, 2.0]), np.array([2.0, 1.0]), R, report=rep2)
    chk('array caller falls back and says so', rep2['blend_form'] == 'p-gradient-approx' and rep2['fell_back'] == 1)
    rep3 = SK._new_record()
    need = ('blend_form', 'blends', 'fell_back', 'solve_points', 'fallback_points', 'worst_phi', 'worst_resid',
            'domain_refusals', 'K', 'radius')
    chk('fresh record has every key', all(k in rep3 for k in need) and rep3['blends'] == 0 and rep3['fell_back'] == 0)
    a, b, na, nb = planes(170.0)
    rep4 = SK._new_record()
    f = SK.fillet_union(a, b, R, report=rep4)
    f(np.array([[0.1, 1.0, 0.0], [0.05, 0.8, 0.0], [0.2, 2.0, 0.0]]))
    chk('phi 170 is a named refusal', rep4['domain_refusals'] > 0 and rep4['blends'] == 0, 'refusals %d' % rep4['domain_refusals'])
    one = SK.Network([SK.Bone('t', [[0, 0, 0], [0, 0, 0.5]], lambda u: (0.05, 0.05, 2.0))], h=0.01)
    r0 = one.blend_report()
    chk('blend_report zeros, not missing keys', all(k in r0 for k in ('blends', 'fell_back', 'fallback_ids', 'worst_phi',
        'domain_refusals', 'refusal_ids', 'blend_form')) and r0['blends'] == 0 and r0['fell_back'] == 0
        and r0['fallback_ids'] == [] and r0['domain_refusals'] == 0, 'form %s' % r0['blend_form'])
    net = SK.Network([SK.Bone('trunk', [[0, 0, 0], [0, 0, 0.6]], lambda u: (0.06, 0.06, 2.0)),
                      SK.Bone('arm', [[0, 0, 0.3], [0.35, 0, 0.45]], lambda u: (0.03, 0.03, 2.0), parent='trunk')], h=0.006)
    net.mesh(h=0.006)
    r1 = net.blend_report()
    chk('network joint is centre-exact, blended, none fell back', r1['blend_form'] == 'centre-exact' and r1['K'] == 3
        and r1['blends'] == 1 and r1['fell_back'] == 0 and r1['joints'][0]['worst_resid'] < 1e-6,
        'form %s K %d phi %.1f' % (r1['blend_form'], r1['K'], r1['worst_phi']))
    ok = all(ALL)
    print('ALL PASS (%d checks)' % len(ALL) if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
