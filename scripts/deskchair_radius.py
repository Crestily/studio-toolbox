"""deskchair_radius: the REALISED blend radius of the arm-hub fillet, from a horizontal section through the arm's mid-height.
Two independent readings: (a) the field's own zero set, rays from the nominal ball centre, bisection on f (no mesh, no cell);
(b) the surface-nets mesh section at two cells. Both fitted with an algebraic least-squares circle, and the fit residual printed.
Arm 0 (theta 90 deg), plane z = 112 mm, nominal radius 10 mm. Also the h=3.0 duplicate run."""
import sys, os, numpy as np
sys.path[:0] = ['scripts', 'core']
import deskchair_junction as J, corner1, core12, bool1

def fit_circle(P):
    A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]; b = (P ** 2).sum(1)
    c = np.linalg.lstsq(A, b, rcond=None)[0]
    r = np.sqrt(c[2] + c[0] ** 2 + c[1] ** 2)
    res = np.abs(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) - r)
    return c[:2], r, res.max()

J.RAD = float(os.environ.get('RADV', J.RAD))
th = np.radians(90); ct, st = np.cos(th), np.sin(th)
def to_world(xl, yl): return np.array([xl * ct - yl * st, xl * st + yl * ct])
fs = [J.hub_field(), J.column_field()] + [J.arm_field(np.radians(90 + 72 * k)) for k in range(5)]
ZP = 112.0
def w_at(x): s = np.clip((x - 30) / 300, 0, 1); return 34 - 15 * s

def section_points(F, h):
    """points on the zero set in the plane ZP near the arm-0 / hub fillet, local arm coordinates, from the field by rays"""
    rho = J.RAD; xc = 60.0
    for _ in range(30): xc = np.sqrt((64 + rho) ** 2 - (w_at(xc) + rho) ** 2)
    c0 = np.array([xc, w_at(xc) + rho])
    a0 = np.arctan2(-(w_at(xc) + rho), -xc); a1 = -np.pi / 2   # directions: toward hub axis ... toward the arm wall
    lo, hi = sorted((a0, a1)); pts = []
    for a in np.linspace(lo + np.radians(6), hi - np.radians(6), 40):
        d = np.array([np.cos(a), np.sin(a)])
        def fv(r):
            xl, yl = c0 + r * d; W = to_world(xl, yl)
            return float(F(np.array([[W[0], W[1], ZP]]))[0])
        r0, r1 = 0.0, 1.8 * rho
        if not (fv(r0) > 0 and fv(r1) < 0): continue
        for _ in range(50):
            m = 0.5 * (r0 + r1)
            if fv(m) > 0: r0 = m
            else: r1 = m
        pts.append(c0 + 0.5 * (r0 + r1) * d)
    return np.array(pts), c0

import os
CASE = os.environ.get('CASE', 'all')
if CASE == 'two':
    fs = [J.hub_field(), J.arm_field(np.radians(90))]
if CASE == 'off':   # hub + arm 0 + ONE more arm at 90+OFF deg: does the section converge as the third field moves away?
    fs = [J.hub_field(), J.arm_field(np.radians(90)), J.arm_field(np.radians(90 + float(os.environ['OFF'])))]
    CASE = 'two'
Fb = corner1.fillet_union_n(fs, J.RAD)
if os.environ.get('OP') == 'rolling':   # HARNESS ONLY: R - d with the cone gate (scripts/deskchair_rolling.rolling_union), two fields
    import deskchair_rolling as DR
    Fb = (DR.rolling_union_C if os.environ.get('CV') else DR.rolling_union)(fs[0], fs[1], J.RAD); Fb.bmin = np.minimum(fs[0].bmin, fs[1].bmin); Fb.bmax = np.maximum(fs[0].bmax, fs[1].bmax)
print('CASE', CASE, 'fields', len(fs))
P, c0 = section_points(Fb, 0)
c, r, mx = fit_circle(P)
print('(a) field zero set: %d points, realised radius %.3f mm (nominal %.1f, %+.2f per cent), centre error vs nominal ball %.3f mm, circle fit residual max %.4f mm' % (len(P), r, J.RAD, 100 * (r / J.RAD - 1), np.hypot(*(c - c0)), mx))
# (b) mesh sections
for h in tuple(float(x) for x in os.environ.get('HS', '2.0,1.0').split(',')):
    if CASE == 'two':
        Fq = Fb; V, Fc, _ = core12.mesh_extract(Fq, Fq.bmin - 6, Fq.bmax + 6, h=h); V = np.asarray(V, float); Fc = np.asarray(Fc, np.int64)
    else:
        F, V, Fc = J.build(J.RAD, h)
    T = V[Fc]; z = T[..., 2] - ZP
    segs = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        m = (z[:, i] * z[:, j] < 0)
        t = z[m, i] / (z[m, i] - z[m, j])
        segs.append(T[m, i] + t[:, None] * (T[m, j] - T[m, i]))
    S = np.vstack(segs)
    xl = S[:, 0] * ct + S[:, 1] * st; yl = -S[:, 0] * st + S[:, 1] * ct
    # keep the fillet arc: away from the hub circle and from the arm wall, inside the fillet's tangent span
    rr = np.hypot(S[:, 0], S[:, 1]); wl = w_at(xl)
    sel = (np.abs(rr - 64) > 0.15 * J.RAD) & (np.abs(yl - wl) > 0.15 * J.RAD) & (xl > 40) & (xl < 90) & (yl > wl) & (yl < wl + J.RAD) & (rr > 64) & (rr < 64 + J.RAD)
    Q = np.c_[xl, yl][sel]
    c, r, mx = fit_circle(Q)
    print('(b) mesh section h %.1f: %d points, realised radius %.3f mm (%+.2f per cent), fit residual max %.4f mm' % (h, len(Q), r, 100 * (r / J.RAD - 1), mx), flush=True)
# h=3.0 twice
for k in range(0 if CASE == 'two' else 2):
    F, V, Fc = J.build(J.RAD, 3.0); Fp, Vp, Fcp = J.build(0.0, 3.0)
    print('h 3.0 run %d: verts %d tris %d vol blend %.3f plain %.3f added %.3f' % (k + 1, len(V), len(Fc), bool1.check((V, Fc))['volume'], bool1.check((Vp, Fcp))['volume'], bool1.check((V, Fc))['volume'] - bool1.check((Vp, Fcp))['volume']), flush=True)
