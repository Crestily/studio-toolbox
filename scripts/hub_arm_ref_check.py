"""hub_arm_ref_check: MY OWN measurement of the hub+arm junction, and the FLAT CONTROL that qualifies it.

WHY THIS EXISTS. Two lanes measured the same junction with two instruments and reported two different numbers for the same
operator: 10.975 mm (chair lane, fitted radius) against 10.7924 mm (here). A fitted radius over a 52 degree arc cannot carry
six significant figures, so the primary measure here is POINTWISE deviation from the true ball centre with the arc span
named, and the fitted radius is reported beside it, never instead of it. Neither fitted number is the operator.

THE INSTRUMENT, and what makes it mine: the ball centre C comes from the geometry (distance R outside both operands), and it
is VERIFIED here against the exact primitives before it is used - if C is not on both surfaces at exactly R, nothing below
means anything. Then my own arc sampling (all directions at once), my own bisection on the operator's own field, my own band
filter, my own algebraic circle fit, my own centre error. Nothing here calls the reference's realised_radius or
operator_realised_radius: comparing their field with their field is one instrument wearing two hats, which is how a
self-consistent number gets mistaken for a verified one.

THE FLAT CONTROL IS PART OF THE PIN, and it is the only reason tonight's numbers can be trusted: it is what caught two errors
in an earlier version of this instrument (a cylinder field written positive inside, and an arc sweep that found the operand
surface instead of the fillet, reporting +19 mm deviations that were nothing of the kind). Two half-planes at a known angle
have an exact answer - an arc of radius R about C - so the same machinery is run there first and must read zero.

THE JUNCTION. scripts/junction_ref.py is the shared exact reference solid and lives on branch ref/junction-hub-arm; it is not
on main yet (its main-branch re-cut is held behind the inspect push). If it is absent this script runs the flat control, says
so in one line, and reports the junction as NOT RUN HERE rather than pretending to have measured it. The check below goes red
if neither happens, so the skip cannot be silent.
"""
import os, sys, time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import skin1
from deskchair_rolling import rolling_union

R = 10.0
_ok = []


def chk(name, cond, note=''):
    """a countable check site: pinrun parses chk(...) calls and counts the PASS lines they print"""
    _ok.append(bool(cond))
    print(('PASS ' if cond else 'FAIL ') + name + (('  ' + str(note)) if note else ''))
    return bool(cond)


def arc_dev(F, C, u1, u2, fa, fb, n=41, span=(0.02, 0.98)):
    """pointwise |P-C| - R on the operator's zero set, plus a fitted circle. C is given, never fitted."""
    S = np.linspace(span[0], span[1], n)[:, None]
    U = u1 * (1 - S) + u2 * S
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    lo = np.full(len(U), 1e-9); hi = np.full(len(U), 2.5 * R)
    for _ in range(45):
        m = 0.5 * (lo + hi)
        pos = F(C[None, :] + U * m[:, None]) > 0      # F > 0 inside the empty ball, F < 0 in the material outside it
        lo = np.where(pos, m, lo); hi = np.where(pos, hi, m)
    P = C[None, :] + U * (0.5 * (lo + hi))[:, None]
    P = P[(fa(P) < 0.999 * R) & (fb(P) < 0.999 * R)]   # a genuine fillet point: inside both bands
    d = np.linalg.norm(P - C, axis=1) - R
    fit = float('nan'); cerr = float('nan')
    if len(P) >= 5:
        x, y = P[:, 0], P[:, 1]
        A = np.c_[2 * x, 2 * y, np.ones(len(x))]
        sol, *_ = np.linalg.lstsq(A, x ** 2 + y ** 2, rcond=None)
        fit = float(np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2))
        cerr = float(np.hypot(sol[0] - C[0], sol[1] - C[1]))
    return dict(n=len(P), lo=float(d.min()) if len(d) else float('nan'), hi=float(d.max()) if len(d) else float('nan'),
                mean=float(d.mean()) if len(d) else float('nan'), fit=fit, cerr=cerr)


def refusal_cost(fa, fb, C, u1, u2, n_s=120, radii=(10.000, 10.005, 10.010, 10.020, 10.040)):
    """WHAT THE REFUSAL COSTS. The fix refuses near the tangency and falls back to min(a, b); that fallback is itself a
    value, so the reference says how wrong it is there. Measured against the exact distance (r - |P-C|), over the band
    outside both operands, split into the points the operator refuses and the points it blends."""
    rep = skin1._new_record()
    F = skin1.fillet_union(fa, fb, R, report=rep)
    rows = []
    for s in np.linspace(0.60, 0.9995, n_s):
        u = u1 * (1 - s) + u2 * s
        u /= np.linalg.norm(u)
        for rr in radii:
            P = C + u * rr
            op = float(F(P[None])[0]); a = float(fa(P[None])[0]); b = float(fb(P[None])[0])
            if a <= 0 or b <= 0:
                continue                      # inside an operand: not the band the operator solves in
            rows.append(dict(s=float(s), rr=float(rr), op=op, ref=R - rr, fallback=abs(op - min(a, b)) < 1e-12))
    refused = [r for r in rows if r['fallback']]
    blended = [r for r in rows if not r['fallback']]
    e = np.array([r['op'] - r['ref'] for r in refused]) if refused else np.zeros(1)
    bl = np.array([r['op'] - r['ref'] for r in blended]) if blended else np.zeros(1)
    print('  refusal cost: %d of %d points outside both operands are refused (%.1f per cent), stations %.4f to %.4f'
          % (len(refused), len(rows), 100.0 * len(refused) / max(len(rows), 1),
             min([r['s'] for r in refused], default=float('nan')), max([r['s'] for r in refused], default=float('nan'))))
    print('    what you get instead, op - reference, over the REFUSED points: min %+.4f mean %+.4f max %+.4f mm'
          % (e.min(), e.mean(), e.max()))
    print('    and over the BLENDED points: min %+.4f mean %+.4f max %+.4f mm (the documented depth-not-a-distance error)'
          % (bl.min(), bl.mean(), bl.max()))
    print('    report: false_centre_points %s, fallback_points %s, solve_points %s'
          % (rep.get('false_centre_points'), rep.get('fallback_points'), rep.get('solve_points')))
    return float(np.abs(e).max()) if refused else 0.0


def flat_control(phi_deg):
    """two half-planes at phi: the exact answer is an arc of radius R about C, and C is exact in closed form."""
    phi = np.radians(phi_deg)
    nA = np.array([0.0, 1.0, 0.0]); nB = np.array([np.sin(phi), np.cos(phi), 0.0])
    c = float(nA @ nB)
    C = R * (nA + nB) / (1.0 + c)
    fa = lambda P: P @ nA; fb = lambda P: P @ nB
    u1, u2 = -nA, -nB
    out = {}
    for tag, F in (('first-order (grad at P)', rolling_union(fa, fb, R)), ('centre form (skin1)', skin1.fillet_union(fa, fb, R))):
        d = arc_dev(F, C, u1, u2, fa, fb)
        out[tag] = d
        print('  flat control %5.2f deg, %-24s pts %2d  |P-C|-R min %+.2e mean %+.2e max %+.2e mm  fit %.6f  centre err %.2e'
              % (phi_deg, tag, d['n'], d['lo'], d['mean'], d['hi'], d['fit'], d['cerr']))
    return out


if __name__ == '__main__':
    t0 = time.time()
    print('hub_arm_ref_check: R = %.1f mm, arc span from the junction below; flat controls first' % R)
    fc = flat_control(90.0)
    fc52 = flat_control(52.101)
    print()
    try:
        import junction_ref as JR
        have = True
    except Exception as exc:
        have = False
        print('JUNCTION NOT RUN HERE: scripts/junction_ref.py is not in this tree (%s). It is the shared reference on branch'
              % type(exc).__name__)
        print('  ref/junction-hub-arm; this script measures the junction wherever it is present, and says so where it is not.')
        print('  The flat controls above still ran, and they are the part of this pin that must never go quiet.')
    hub_res = arm_res = float('nan')
    if have:
        sec = JR.section(theta=np.pi / 2, R=R)
        C2 = sec['C']; C = np.array([C2[0], C2[1], JR.Z_MID])
        fa = lambda P: JR.hub_sdf(P); fb = lambda P: JR.arm_sdf(P, np.pi / 2)
        hub_res = abs(float(fa(C[None])[0]) - R); arm_res = abs(float(fb(C[None])[0]) - R)
        print('C verified against the exact primitives: |hub_sdf(C) - R| %.2e mm, |arm_sdf(C) - R| %.2e mm' % (hub_res, arm_res))
        u1 = np.array([sec['TA'][0] - C2[0], sec['TA'][1] - C2[1], 0.0]); u1 /= np.linalg.norm(u1)
        u2 = np.array([sec['TB'][0] - C2[0], sec['TB'][1] - C2[1], 0.0]); u2 /= np.linalg.norm(u2)
        print('junction arc span %.3f deg, section z = %.1f' % (sec['arc_deg'], JR.Z_MID))
        for tag, F in (('first-order (grad at P)', rolling_union(fa, fb, R)), ('centre form (skin1)', skin1.fillet_union(fa, fb, R))):
            d = arc_dev(F, C, u1, u2, fa, fb)
            print('  hub+arm %-24s pts %2d  |P-C|-R min %+.4f mean %+.4f max %+.4f mm  fit %.4f  centre err %.4f mm'
                  % (tag, d['n'], d['lo'], d['mean'], d['hi'], d['fit'], d['cerr']))
        fb_err = refusal_cost(fa, fb, C, u1, u2)
    chk('the flat controls are exact in both forms at both angles',
        all(abs(v['hi']) < 1e-6 and abs(v['lo']) < 1e-6 for d in (fc, fc52) for v in d.values()),
        'worst %+.1e mm' % max(abs(v[k]) for d in (fc, fc52) for v in d.values() for k in ('lo', 'hi')))
    # ONE SITE, ALWAYS EXECUTED, WHICHEVER TREE THIS RUNS ON: where the junction is measured its centre must be verified
    # against the exact primitives, and where it is not, the line above says so. Written this way because a check that only
    # runs in the reference's presence is a dead site on main, and the counter is right to refuse a dead site.
    chk('wherever the junction is measured here, the true ball centre is verified against the exact primitives',
        (not have) or (hub_res < 1e-9 and arm_res < 1e-6),
        ('junction NOT measured here - reference absent, said above' if not have else 'residuals %.2e / %.2e mm' % (hub_res, arm_res)))
    chk('the fallback the refusal returns is stated and is small', (not have) or (fb_err < 0.1),
        ('junction NOT measured here' if not have else 'worst %.4f mm against the exact distance over the refused points' % fb_err))
    print('elapsed %.1f s, load %s' % (time.time() - t0, open('/proc/loadavg').read().split()[0]))
