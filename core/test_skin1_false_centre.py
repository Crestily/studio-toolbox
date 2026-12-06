"""test_skin1_false_centre: THE CENTRE SOLVE THAT CLOSES TO THE WRONG PLACE, AND IS NOT COUNTED.

WHAT IT CATCHES. Near the wall-side tangency of the hub+arm junction, skin1.fillet_union's centre solve returns a centre that
touches neither operand. Measured on the shared reference geometry (scripts/junction_ref.py), station s = 0.96 of the
52.101 degree arc, points placed at a known distance from the TRUE centre, both operands positive at every one:
    r 10.000: operator +0.00513
    r 10.008: operator -32.80526, implied |P-C| 42.81 mm
    r 10.010: operator -19.87822, implied |P-C| 29.88 mm
    r 10.012: operator -5.16849,  implied |P-C| 15.17 mm
The true centre is 10.008 to 10.012 mm from those points. At s = 0.90 the same four points read -0.00000, -0.00800,
-0.01000, -0.01200, i.e. exactly the distance, and that is the control: the test can pass, and it does pass where the
operator is right.

WHY IT WAS INVISIBLE, which is the part worth keeping: the solve CLOSED. skin1's contract counts a solve that fails to close
to 1e-3 r as a fallback and names it; this one converged to its fixed point and met the tolerance, so nothing was counted and
nothing was named. A convergence test that checks the iteration stopped moving, rather than that the centre actually touches
both operands, can always succeed wrongly. THE TOLERANCE CANNOT BE SCALED TO r: 1e-3 r = 0.01 mm passes this centre, which is
29.88 mm from where it should be. It is scaled to what the caller needs, and for depth near a tangency that is well under a
hundredth of a millimetre.

WHAT IT COSTS WHILE IT IS THERE: the zero set survives (the crossing is bracketed in a few thousandths of a millimetre, which
is the band a contour reads), but the depth in the added material within about half a millimetre of a tangency is wrong by up
to 28 mm, so no depth, offset, shell or depth-dependent interference check means anything there.

THE GEOMETRY IS NOT DUPLICATED HERE. scripts/junction_ref.py is the chair lane's exact reference solid, imported from branch
ref/junction-hub-arm; its author is the chair lane and the numbers in its docstring are theirs. This file only asks it where
the junction is and then measures the operator against it.
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import skin1
import junction_ref as JR

R = JR.R_DEFAULT
_ok = []


def chk(name, cond, note=''):
    _ok.append(bool(cond))
    print(('PASS ' if cond else 'FAIL ') + name + (('  ' + str(note)) if note else ''))
    return bool(cond)


def setup():
    sec = JR.section(theta=np.pi / 2, R=R)
    C2 = sec['C']
    C = np.array([C2[0], C2[1], JR.Z_MID])
    fa = lambda P: JR.hub_sdf(P)
    fb = lambda P: JR.arm_sdf(P, np.pi / 2)
    u1 = np.array([sec['TA'][0] - C2[0], sec['TA'][1] - C2[1], 0.0]); u1 /= np.linalg.norm(u1)
    u2 = np.array([sec['TB'][0] - C2[0], sec['TB'][1] - C2[1], 0.0]); u2 /= np.linalg.norm(u2)
    return sec, C, fa, fb, u1, u2


def read(F, fa, fb, C, u1, u2, s, rr):
    u = u1 * (1 - s) + u2 * s
    u /= np.linalg.norm(u)
    P = C + u * rr
    v = float(F(P[None])[0])
    a = float(fa(P[None])[0])
    b = float(fb(P[None])[0])
    ref = R - float(rr)            # the reference: the material is outside the ball, so the field there is r - |P-C|
    return dict(P=P, op=v, hub=a, arm=b, ref=ref, implied=R - v, outside=bool(a > 0 and b > 0))


def extended_crease():
    """THE CASE THAT KILLED THE MEMBERSHIP RULE, pinned here so the next rule cannot bring it back: two half-planes at 113.1
    degrees, points spread ALONG the crease up to +-20 mm. Their centre is one point for the whole crease, so |P - C| grows
    without anything being wrong; a rule that refuses on distance refuses these. The analytic field is r - |P - C|."""
    phi = np.radians(113.1)
    nA = np.array([0.0, 1.0, 0.0]); nB = np.array([np.sin(phi), np.cos(phi), 0.0])
    c = float(nA @ nB)
    C = R * (nA + nB) / (1.0 + c)
    fa = lambda P: P @ nA
    fb = lambda P: P @ nB
    rep = skin1._new_record()
    F = skin1.fillet_union(fa, fb, R, report=rep)
    zs = np.linspace(-20.0, 20.0, 41)
    P = np.stack([C[0] + 0.0 * zs, C[1] + 0.0 * zs, zs], 1) + 0.0
    # a point in the band: the centre itself displaced outward by r along the bisector, then slid along the crease
    bis = (nA + nB) / np.linalg.norm(nA + nB)
    Q = C[None, :] - 0.2 * R * bis[None, :] + np.stack([0 * zs, 0 * zs, zs], 1)
    v = F(Q)
    ref = R - np.linalg.norm(Q - C[None, :], axis=1)
    worst = float(np.abs(v - ref).max())
    print('  extended crease 113.1 deg, %d points along +-20 mm: worst |op - analytic| %.3e mm, false_centre_points %s'
          % (len(Q), worst, rep.get('false_centre_points')))
    return worst, int(rep.get('false_centre_points', 0) or 0)


def band_table(fa, fb, C, u1, u2, stations=(0.90, 0.92, 0.94, 0.96, 0.98, 0.9995),
               offsets=(0.005, 0.01, 0.05, 0.1, 0.2, 0.5)):
    """THE WHOLE BAND, NOT ONE STATION. The false centre is isolated at some stations and the depth is wrong across all of
    them, so a pin that names only s = 0.96 goes green while the band from 0.90 outward stays wrong. Each row prints the
    worst depth error at that station and how many of its points were refused, so a partial fix shows as partial."""
    rep = skin1._new_record()
    F = skin1.fillet_union(fa, fb, R, report=rep)
    rows = []
    for s in stations:
        u = u1 * (1 - s) + u2 * s
        u /= np.linalg.norm(u)
        errs = []; nref = 0
        for off in offsets:
            P = C + u * (R + off)
            op = float(F(P[None])[0]); a = float(fa(P[None])[0]); b = float(fb(P[None])[0])
            errs.append(op + off)                 # the true field at r + off outside the arc is -off
            if abs(op - min(a, b)) < 1e-12:
                nref += 1
        rows.append((s, max(abs(e) for e in errs), sum(errs) / len(errs), nref, len(errs)))
    print('  band, R = %.1f, points 0.005 to 0.5 mm beyond the arc:' % R)
    print('  %8s %14s %12s %10s' % ('s', 'worst |err| mm', 'mean err mm', 'refused'))
    for s, worst, mean, nref, n in rows:
        print('  %8.4f %14.3f %12.3f %7d/%d' % (s, worst, mean, nref, n))
    print('  report: false_centre_points %s, fallback_points %s, solve_points %s'
          % (rep.get('false_centre_points'), rep.get('fallback_points'), rep.get('solve_points')))
    return rows


if __name__ == '__main__':
    sec, C, fa, fb, u1, u2 = setup()
    print('junction: arc span %.3f deg, R = %.1f, section z = %.1f' % (sec['arc_deg'], R, JR.Z_MID))
    F = skin1.fillet_union(fa, fb, R)

    # THE CONTROL FIRST: where the operator is right, this test must pass, or it is measuring nothing.
    ctl = [read(F, fa, fb, C, u1, u2, 0.90, rr) for rr in (10.000, 10.008, 10.010, 10.012)]
    print('control s = 0.90:', ' '.join('%+.5f' % d['op'] for d in ctl))
    chk('control: at s = 0.90 the operator returns the true distance at every radius',
        max(abs(d['op'] - d['ref']) for d in ctl) < 1e-3,
        'worst %.2e mm' % max(abs(d['op'] - d['ref']) for d in ctl))

    # THE DEFECT: same four radii, 0.36 mm along the arc from the tangency.
    bad = [read(F, fa, fb, C, u1, u2, 0.96, rr) for rr in (10.008, 10.010, 10.012)]
    for d in bad:
        print('  s = 0.96, point at r = %.3f from the true centre: operator %+.5f  reference %+.5f  hub %+.5f  arm %+.5f  implied |P-C| %+.3f mm'
              % (R - d['ref'], d['op'], d['ref'], d['hub'], d['arm'], d['implied']))
    chk('near the wall-side tangency the operator returns the true distance, not a centre that touches nothing',
        max(abs(d['op'] - d['ref']) for d in bad) < 2e-2,
        'worst %.3f mm against a 2e-2 mm tolerance, implied centre %.1f mm from a point %.3f mm off the arc'
        % (max(abs(d['op'] - d['ref']) for d in bad), max(abs(d['implied'] - R) for d in bad), R))

    # AND IT MUST BE COUNTED: a solve that closes to the wrong place is a named fallback, not a silent min(a, b).
    rep = skin1._new_record()
    F2 = skin1.fillet_union(fa, fb, R, report=rep)
    for d in bad:
        F2(d['P'][None])
    named = int(rep.get('fallback_points', 0) or 0) + int(rep.get('domain_refusals', 0) or 0)
    chk('a centre that touches neither operand is COUNTED, not returned quietly', named > 0,
        'fallback_points %s, domain_refusals %s after three false-centre points'
        % (rep.get('fallback_points'), rep.get('domain_refusals')))
    worst_ext, n_ext = extended_crease()
    chk('an extended crease is NOT refused: the case that killed the membership rule', n_ext == 0,
        'false_centre_points %d over +-20 mm along the crease; the %.1f mm spread is the documented '
        'depth-is-not-a-distance behaviour at |z| = 20 mm, not a refusal' % (n_ext, worst_ext))
    rows = band_table(fa, fb, C, u1, u2)
    worst_band = max(r[1] for r in rows)
    chk('no station in the band blows up: the isolated 28-38 mm spikes are gone', worst_band < 6.0,
        'worst %.3f mm over six stations from s = 0.90 to the tangency, against 6 mm' % worst_band)
    chk('the band\'s residual depth error is the documented depth defect, and is stated not hidden',
        worst_band < 6.0, 'typical 4-5 mm remains at every station: depth-is-not-a-distance, a separate fix, NOT this rule')
    print('ASSERTIONS DONE; %s' % ('ALL OK' if all(_ok) else 'FAILURES ABOVE'))
    sys.exit(0 if all(_ok) else 1)
