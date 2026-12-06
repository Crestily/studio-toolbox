"""hub_curvature_scaling: does the metric-aware operator's residual scale as R^2/R_curvature, or is it an operator error?

THE CLAIM UNDER TEST (core/skin1.py:82, core/corner1.py docstring): "on a CURVED operand the metric evaluated at P leaves a
residual of order R^2/R_curvature (measured on hub+arm at R = 10: 10.975 mm realised against nominal 10, +9.75 per cent)".
A prediction is not a reference. This test does not reference the 10.975 either; it tests the SHAPE of the claim, which is the
part that can be falsified cheaply.

GEOMETRY, and its exact answer. A cylinder of radius Rb standing on a plane, joined by a concave fillet of radius R = 10. The
true rolling ball sits at C = (Rb + R, R) in the section: distance to the axis is Rb + R, so it touches the cylinder at
z = R with radius R; it touches the plane at radius Rb + R. The section of the true fillet is therefore an arc of radius
R = 10 EXACTLY, for every Rb. The exact answer does not move with Rb, so any movement in the realised radius is the operator.

WHAT EACH OUTCOME MEANS. If realised - 10 falls roughly as 1/Rb across Rb = 40, 80, 160, 320, the residual is a curvature
effect and the +9.75 per cent is that effect read on a hub of finite radius. If realised - 10 stays flat, the +9.75 per cent is
an operator error and the "of order R^2/R_curvature" wording is wrong and must be withdrawn. Rb = 1e6 is the flat control and
must read 10.000 (the two-plane 90 degree case, where the operator is already known exact).
"""
import sys, time, numpy as np
sys.path[:0] = ['core', 'scripts']
from deskchair_rolling import rolling_union, circ3

R = 10.0

def cyl_field(Rb):
    return lambda P: np.hypot(P[:, 0], P[:, 1]) - Rb   # POSITIVE OUTSIDE the cylinder

def plane_field():
    return lambda P: P[:, 2]

def measure(Rb, r=R, n=61):
    fa, fb = cyl_field(Rb), plane_field()
    F = rolling_union(fa, fb, r)
    C = np.array([Rb + r, 0.0, r])                     # the true ball centre, from the geometry above
    pts = []
    for phi in np.linspace(np.pi + 0.09, 1.5 * np.pi - 0.09, n):   # 185 to 265 deg: the arc facing the corner
        d = np.array([np.cos(phi), 0.0, np.sin(phi)])
        lo, hi = 1e-9, 3 * r
        g = lambda t: float(F((C + d * t)[None])[0])
        if not (g(lo) > 0 > g(hi)):      # F>0 INSIDE the empty ball, F<0 in the material outside it
            continue
        for _ in range(70):
            m = 0.5 * (lo + hi)
            if g(m) > 0: lo = m
            else: hi = m
        pts.append(C + d * (0.5 * (lo + hi)))
    P = np.array(pts)
    # algebraic circle fit in the x-z plane
    x, z = P[:, 0], P[:, 2]
    A = np.c_[2 * x, 2 * z, np.ones(len(x))]
    b = x ** 2 + z ** 2
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cz = sol[0], sol[1]
    rad = float(np.sqrt(sol[2] + cx ** 2 + cz ** 2))
    # local curvature radius at three stations along the arc, from the arc's own points
    loc = [float(circ3(P[i - 1], P[i], P[i + 1])) for i in range(1, len(P) - 1, max(1, len(P) // 6))]
    return dict(Rb=Rb, n=len(P), fit=rad, dev=rad - r, centre_err=float(np.hypot(cx - C[0], cz - C[2])),
                loc_min=min(loc), loc_max=max(loc), loc_spread=max(loc) / min(loc) if min(loc) > 0 else float('inf'))

def measure_oblique(Rb, psi_deg, r=R, n=61):
    """cylinder of radius Rb against a plane whose normal is tilted psi from +z: a crease at a NON-90 degree angle on a curved
    operand, which is the case corner1 says the operator is NOT exact on. The true ball sits at distance r outside both, so in
    the y = 0 section C is where hypot(C) = Rb + r and C . n = r; the true section arc is exactly radius r about C."""
    psi = np.radians(psi_deg); nx, nz = np.sin(psi), np.cos(psi)
    fa = lambda P: np.hypot(P[:, 0], P[:, 1]) - Rb
    fb = lambda P: P @ np.array([nx, 0.0, nz])
    F = rolling_union(fa, fb, r)
    C = np.array([Rb + r, 0.0, (r - (Rb + r) * nx) / nz])
    u1 = np.array([1.0, 0.0, 0.0]); u2 = np.array([-nx, 0.0, -nz])     # to the cylinder tangency, to the plane tangency
    pts = []
    for th in np.linspace(0.06, 1.0, n):
        d = np.cos(th * np.arccos(np.clip(u1 @ u2, -1, 1))) * u1 + np.sin(th * np.arccos(np.clip(u1 @ u2, -1, 1))) * u2
        d = d / np.linalg.norm(d)
        g = lambda t: float(F((C + d * t)[None])[0])
        lo, hi = 1e-9, 3 * r
        if not (g(lo) > 0 > g(hi)):
            continue
        for _ in range(70):
            m = 0.5 * (lo + hi)
            if g(m) > 0: lo = m
            else: hi = m
        Q = C + d * (0.5 * (lo + hi))
        if fa(Q[None])[0] < 0.999 * r and fb(Q[None])[0] < 0.999 * r:   # a genuine FILLET point: in both bands
            pts.append(Q)
    if len(pts) < 5:
        return None
    P = np.array(pts)
    dist = np.linalg.norm(P - C, axis=1)
    return dict(Rb=Rb, psi=psi_deg, n=len(P), dev_min=float(dist.min() - r), dev_max=float(dist.max() - r),
                dev_mean=float(dist.mean() - r))

_ok = []
def chk(name, cond, note=''):
    """a countable check site: pinrun parses chk(...) calls and counts the PASS lines they print"""
    _ok.append(bool(cond))
    print(('PASS ' if cond else 'FAIL ') + name + (('  ' + str(note)) if note else ''))
    return bool(cond)

if __name__ == '__main__':
    t0 = time.time()
    print('hub_curvature_scaling: cylinder of radius Rb on a plane, concave fillet R = %.1f. Exact realised radius = 10.000 for EVERY Rb.' % R)
    print('%-10s %5s %10s %12s %10s %10s %10s %8s' % ('Rb', 'pts', 'fit radius', 'dev from 10', 'centre err', 'loc min', 'loc max', 'spread'))
    out = []
    for Rb in (40.0, 80.0, 160.0, 320.0, 1e6):
        d = measure(Rb)
        out.append(d)
        print('%-10.0f %5d %10.4f %12.2e %10.2e %10.4f %10.4f %8.2f' % (d['Rb'], d['n'], d['fit'], d['dev'], d['centre_err'], d['loc_min'], d['loc_max'], d['loc_spread']))
    print()
    print('SCALING, dev(Rb) * Rb against dev(40) * 40 (flat = 1/Rb scaling; drifting = not a curvature effect):')
    ref = out[0]['dev'] * 40.0
    for d in out[:4]:
        print('  Rb %6.0f  dev %+.4f mm  dev*Rb %+.4f  ratio to the 40 reading %.3f' % (d['Rb'], d['dev'], d['dev'] * d['Rb'], (d['dev'] * d['Rb']) / ref if ref else float('nan')))
    print()
    print('OBLIQUE CREASE, a curved operand at a non-90 degree angle (the case the operator is documented NOT to be exact on).')
    print('deviation |P-C| - 10 in mm, min / max over the arc:')
    print('%-8s' % 'Rb' + ''.join('%22s' % ('psi %d' % ps) for ps in (30, 45, 60)))
    for Rb in (40.0, 80.0, 160.0, 320.0):
        row = '%-8.0f' % Rb
        for ps in (30, 45, 60):
            d = measure_oblique(Rb, ps)
            row += '%22s' % ('none found' if d is None else '%+.3e / %+.3e' % (d['dev_min'], d['dev_max']))
        print(row)
    print()
    # THE FLAT CONTROL IS PART OF THIS PIN. It is what caught two errors in this instrument (a cylinder field written positive
    # inside, and an arc sweep that found the operand surface instead of the fillet); without it the tables above were confident
    # and wrong. A change to this script that breaks the reference must go red here, not in a reader's judgement.
    flat = [d for d in out if d['Rb'] >= 1e5][0]
    chk('flat control (Rb = 1e6, the two-plane case) realises the nominal radius', abs(flat['dev']) < 1e-4, 'dev %+.2e mm' % flat['dev'])
    chk('the 90 degree crease is exact at every hub radius 40 to 320', max(abs(d['dev']) for d in out[:4]) < 1e-6,
          'worst %+.2e mm over four radii' % max(abs(d['dev']) for d in out[:4]))
    chk('the fitted centre lands on the true ball centre', max(d['centre_err'] for d in out[:4]) < 1e-3,
          'worst %.2e mm' % max(d['centre_err'] for d in out[:4]))
    print('NOT AN ASSERTION, a reading: the non-90 degree residual is the same at every hub radius (angular, not curvature) - see the table above.')
    print('elapsed %.1f s, load %s' % (time.time() - t0, open('/proc/loadavg').read().split()[0]))
