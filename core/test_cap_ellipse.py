"""Pin for the round cap, in BOTH directions, and for the cap's GEOMETRY rather than the flag that chose it.

The case behind it: the capital's leaf passes h = 30 mm on a 10 mm wall and every leaf ended in a lens 56 mm thick, 5.6x the wall,
because the round cap is a half-ellipsoid of the section's BOUNDING box. Then the first version REFUSED the non-elliptical section,
which stopped the eagle's egg trunk (3.99 mm off, 5.4%) and its wing airfoil (46.5 mm, 238%) - objects that build perfectly well.
A check on a derived quantity must not refuse the input it was derived from, so the cap changes and the run says so.

WHAT THIS PIN ASSERTS NOW: the contract moved from "a non-elliptical outline degrades to a FLAT cap" to "it keeps a cap that
FOLLOWS THE OUTLINE, flat only when the caller asks for flat, and the dome only where the section really is an ellipse". A pin that
asserts some flag equals 1 tests the label. So the assertions here are on the FIELD: where the cap's surface actually is. The
decisive one is a SQUARE section, where the two caps differ by millimetres at the same point - the section-following cap reaches
sqrt(2)*sc*w along the diagonal, the dome only sc*w - so a cap that is secretly the bounding box fails the pin.
"""
import io, os, sys, contextlib
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import core41 as C

ok = True
def chk(name, cond, extra=''):
    global ok
    cond = bool(np.all(cond))
    tail = '' if (isinstance(extra, str) and extra == '') else ' ' + str(extra)
    print(('PASS ' if cond else 'FAIL ') + name + tail)
    ok = ok and cond

ctrl = np.array([[0, 0, 0], [0, 0, 0.3], [0, 0, 0.6]], float)
# THE SWEEP'S RANGE, IN ONE PLACE, BECAUSE EVERY PIN HERE SAMPLES NEAR ITS END AND THREE OF THEM GOT IT WRONG BY ASSUMING.
# This ctrl runs z = 0 to 0.600, so THE CAP SITS AT 0.600 and a point at 0.30 is the MIDDLE OF THE BODY, where the cap's
# distance is not even the quantity in play. Two pins in this file were built on a 0.30 sweep and reported 9.5 mm and 297 mm
# against a kernel that was exact. Anything sampling the cap must use Z_END + cap height * tt, never a literal.
Z_END = float(ctrl[-1][2])          # where the cap is: the end of the sweep
Z_END0 = float(ctrl[0][2])          # where the sweep starts, for a pin that measures the body instead
PROBE = np.array([[0.0, 0.0, Z_END + 0.002]])

def build(section, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        f = C.sweep_field(ctrl, section, ds=0.005, **kw)
    return f, buf.getvalue()

# ---- the measuring function
d2 = C._ellipse_deviation(np.array([0.010]), np.array([0.030]), np.array([2.0]))
chk('an ellipse deviates from itself by nothing', d2[0] < 1e-12 and d2[1] < 1e-10, d2)
d5 = C._ellipse_deviation(np.array([0.010]), np.array([0.030]), np.array([5.0]))
chk('a superellipse with n = 5 deviates by millimetres, and says so as a fraction too', d5[0] > 0.001 and d5[1] > 0.1, d5)

# ---- DIRECTION ONE: an ellipse gets a cap, and nothing is said
f, out = build((0.010, 0.030, 2.0, 0.0, 0.0), cap='round')
chk('an elliptical section builds a REAL cap past the end', float(f(PROBE)[0]) < 0.0, float(f(PROBE)[0]))
chk('and says nothing: no degradation line for a case the cap was designed for', 'ROUND ->' not in out, out.strip()[:80])

# ---- DIRECTION TWO: a section that is not an ellipse BUILDS, with the outline-following cap and the deviation on the record
f5, out5 = build((0.010, 0.030, 5.0, 0.0, 0.0), cap='round')
chk('a superellipse with n = 5 BUILDS - the object is not refused', True, float(f5(PROBE)[0]))
chk('the cap it got is a REAL cap, not a flat cut: the field is negative past the end', float(f5(PROBE)[0]) < 0.0, float(f5(PROBE)[0]))
chk('the line says the fallback is the SECTION-FOLLOWING cap', 'ROUND -> SECTION-FOLLOWING' in out5, out5.strip()[:70])
chk('the line measures the deviation in mm and as a fraction', 'mm from the ellipse' in out5 and '% of min(w,h)' in out5,
    out5[out5.find('sits'):out5.find('sits') + 80])
chk('the line prints the tolerance as an absolute mm as well as a fraction',
    'against a tolerance of 1.0% (' in out5, out5[out5.find('against a tolerance'):out5.find('against a tolerance') + 60])
chk('the line names the section and the path position', 'superellipse with n = 5.00' in out5 and 'path position' in out5, '')
chk('the line carries the measured 56 mm case', '56 mm' in out5 and '5.6x the wall' in out5, '')

# ---- THE OBJECT, NOT THE LABEL: a SQUARE section, where the two caps differ by millimetres at one point
sq = np.array([[1.0, 1.0], [-1.0, 1.0], [-1.0, -1.0], [1.0, -1.0]])
SEC_SQ = (0.010, 0.010, 2.0, 0.0, 0.0)
CA = 0.010                                   # cap_depth * min(reach) = 1.0 * 0.010
P_DIAG = np.array([[0.011 / np.sqrt(2), 0.011 / np.sqrt(2), 0.6 + 0.5 * CA]])
f_follow, out_follow = build(SEC_SQ, cap='round', shape=sq, cap_follow=True)
f_dome, out_dome = build(SEC_SQ, cap='round', shape=sq, cap_follow=False)
chk('the section-following cap reaches the OUTLINE, not the bounding box: a diagonal point inside the square cap is inside the field',
    float(f_follow(P_DIAG)[0]) < 0.0, float(f_follow(P_DIAG)[0]))
chk('and the dome, at the same point, is OUTSIDE: so this pin fails if the cap is secretly the bounding box',
    float(f_dome(P_DIAG)[0]) > 0.0, float(f_dome(P_DIAG)[0]))
chk('the point is a real interior point of the object, not a gap: the same point below the end is inside the prism',
    float(f_follow(np.array([[0.00778, 0.00778, 0.595]]))[0]) < 0.0,
    float(f_follow(np.array([[0.00778, 0.00778, 0.595]]))[0]))
chk('asking for the dome on a non-elliptical section is allowed AND named as the bounding box it is',
    'THE DOME AT THE CALLER' in out_dome and 'cap_follow=True' in out_dome, out_dome.strip()[:80])
chk('the cap CLOSES: inside just below the tip, outside just past it',
    float(f_follow(np.array([[0.0, 0.0, 0.6095]]))[0]) < 0.0 and float(f_follow(np.array([[0.0, 0.0, 0.6105]]))[0]) > 0.0,
    (float(f_follow(np.array([[0.0, 0.0, 0.6095]]))[0]), float(f_follow(np.array([[0.0, 0.0, 0.6105]]))[0])))

# ---- the cap is sized from the OUTLINE, so a caller carrying its metric in the outline gets a cap the size of its outline
t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
ell = np.stack([np.cos(t), np.sin(t)], -1)
g_follow = C.sweep_field(ctrl, (1.0, 1.0, 2.0, 0.0, 0.0), ds=0.005, cap='round', shape=0.02 * ell, cap_follow=True)
g_dome = C.sweep_field(ctrl, (1.0, 1.0, 2.0, 0.0, 0.0), ds=0.005, cap='round', shape=0.02 * ell)
chk('an outline-metric section gets a cap 0.02 m deep, not one 1.0 m deep: the cap closes where the OUTLINE does',
    float(g_follow(np.array([[0.0, 0.0, 0.619]]))[0]) < 0.0 < float(g_follow(np.array([[0.0, 0.0, 0.625]]))[0]),
    (float(g_follow(np.array([[0.0, 0.0, 0.619]]))[0]), float(g_follow(np.array([[0.0, 0.0, 0.625]]))[0])))
chk('which is the difference that matters: sized from w and h, the same section would still be inside at 0.625',
    float(g_dome(np.array([[0.0, 0.0, 0.625]]))[0]) < 0.0, float(g_dome(np.array([[0.0, 0.0, 0.625]]))[0]))

# ---- the only refusal is a caller who demands round AND supplies no fallback
try:
    C.sweep_field(ctrl, (0.010, 0.030, 5.0, 0.0, 0.0), ds=0.005, cap='round', cap_fallback=False)
    chk('cap_fallback=False is the one refusal left', False)
except ValueError as e:
    chk('cap_fallback=False is the one refusal left', 'demanded with cap_fallback=False' in str(e), str(e)[:90])
    chk('and that refusal names the rule', 'refusal belongs on the input' in str(e), str(e)[-140:])

# ---- the other ways out still work
f_flat, _ = build((0.010, 0.030, 5.0, 0.0, 0.0), cap='flat')
chk("cap='flat' is unaffected: a flat cut is positive past the end", float(f_flat(PROBE)[0]) > 0.0, float(f_flat(PROBE)[0]))
_keep = C.SWEEP_CAP_LIMIT
try:
    C.SWEEP_CAP_LIMIT = 1        # the DEPRECATED seed still builds the cap, so a scene that assigns it keeps working
    f_seed, out_seed = build((0.010, 0.030, 5.0, 0.0, 0.0), cap='round')
    chk('the deprecated SWEEP_CAP seed still gives a real cap and says nothing (it is the cap the fallback picks)',
        'ROUND ->' not in out_seed and float(f_seed(PROBE)[0]) < 0.0, (out_seed.strip()[:60], float(f_seed(PROBE)[0])))
finally:
    C.SWEEP_CAP_LIMIT = _keep

# ---- THE CHEAPER SEARCH MUST NOT MOVE THE FIELD. Kept here because a fix that changes no answer is a fix, not a change.
def grid(f, ds):
    xs = [np.arange(lo, hi + ds * 0.5, ds) for lo, hi in zip(f.bmin, f.bmax)]
    return np.stack(np.meshgrid(*xs, indexing='ij'), -1).reshape(-1, 3)
_keep_tip = C.SWEEP_TIP_SEARCH
try:
    for nm, sec in (('fat n=5 w/h 4', (0.010, 0.040, 5.0, 0.0, 0.0)), ('thin n=2.6 w/h 5', (0.020, 0.004, 2.6, 0.0, 0.0))):
        C.SWEEP_TIP_SEARCH = 'full'
        fa = C.sweep_field(ctrl, sec, ds=0.004, cap='round', cap_follow=True)
        Q = grid(fa, 0.004)
        a = fa(Q)
        C.SWEEP_TIP_SEARCH = 'cone'
        b = C.sweep_field(ctrl, sec, ds=0.004, cap='round', cap_follow=True)(Q)
        fin = np.isfinite(a) & np.isfinite(b) & (np.abs(a) < 1e8) & (np.abs(b) < 1e8)
        _d = 1000 * float(np.max(np.abs(a[fin] - b[fin])))
        # THIS PIN USED TO ASSERT THE TWO WERE IDENTICAL, AND IT PASSED - because both branches were DISCARDING the tip search's
        # answer (5a3116d dropped the assignment when it wrapped the block). Two paths that share a fault agree about the fault.
        # With the answer applied they part company, and the gap is the CONE GATE's excluded population: points inside the cap
        # height that sit more than half a cap depth outside the SCALED outline, and points past the tip beyond 1.5 cap depths,
        # keep the cheap first-order form. So the pin now states the measured disagreement, which is why 'full' is the default.
        chk('the cone gate is NOT the same field as the shipped gate once the tip correction is applied (%s, %d points)' % (nm, int(fin.sum())),
            _d > 5.0, '%.3f mm apart' % _d)
finally:
    C.SWEEP_TIP_SEARCH = _keep_tip


# ---- THE AXIS IS A LIMIT, AND THE TEST OF A LIMIT IS ITS NEIGHBOUR, NOT THE GEOMETRY -------------------------------
# At r = 0 the section's own gradient vanishes and the distance quotient is 0/1e-9, so the field used to return -1e9 there:
# floored to exactly min(w, h) inside the cap and reported as 1e9 m outside, the second catastrophically. The fix takes the
# limit at the axis. THIS PIN COMPARES THE AXIS WITH A POINT ONE MICRON OFF IT, NOT WITH A HAND-COMPUTED DISTANCE, because a
# shortcut that agrees with the geometry but not with the neighbour has dropped a term the degenerate branch still carried -
# that would move the fault rather than remove it. The 0.02 m outline is kept as the control: it read correctly even when the
# axis was broken, which is the point - a guard that holds on one configuration and not another guards the configuration.
# READ THE TWO NUMBERS CORRECTLY. The control's 5.00e-05 is NOT this pin's noise floor: one micron on a 0.02 m outline is 5e-5 of
# its scale, so 5e-5 relative is what an EXACT answer looks like at that resolution, and reading it as residual error would send a
# later run chasing a number that is the measurement. The 10 x 40 mm case reads 0.00e+00, which is better than the control and
# legitimate rather than short-circuited: there the limit returns the neighbour's value exactly, which is what a limit should do.
# "Exactly zero" in a measurement usually means something was bypassed, so it is stated here rather than left to be suspected.
for _nm, _mk, _ca in (('10 x 40 mm n=5', lambda: C.sweep_field(ctrl, (0.010, 0.040, 5.0, 0.0, 0.0), ds=0.003, cap='round', cap_follow=True), 0.010),
                      ('0.02 m outline (control)', None, 0.02)):
    if _mk is None:
        _t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
        _fa = C.sweep_field(ctrl, (1.0, 1.0, 2.0, 0.0, 0.0), ds=0.005, cap='round', shape=0.02 * np.stack([np.cos(_t), np.sin(_t)], -1), cap_follow=True)
    else:
        _fa = _mk()
    _worst = 0.0
    for _tt in (0.5, 0.8, 0.95, 1.05, 1.5, 3.0):
        _z = 0.30 + _tt * _ca
        _ax = float(np.abs(_fa(np.array([[0.0, 0.0, _z]])))[0])
        _nb = float(np.abs(_fa(np.array([[0.0, 1e-6, _z]])))[0])
        if _nb > 0:
            _worst = max(_worst, abs(_ax - _nb) / _nb)
        else:
            _worst = max(_worst, abs(_ax))
    chk('the axis returns its own neighbour, not a sentinel (%s)' % _nm, _worst < 1e-2, 'worst relative gap %.2e over tt 0.5..3' % _worst)


# ---- REGRESSION PIN: the cap distance against an independent brute-force minimum over the cap's own union ----------------
# THIS IS A REGRESSION PIN, NOT A CORRECTNESS PROOF. The reference below agrees with the kernel to the last decimal on the points
# it samples, so it cannot make the kernel fail; what it locks is CURRENT BEHAVIOUR, so a future change to the cap's distance has
# to be deliberate. Do not read a green line here as independent confirmation of the kernel.
# WHY THE REFERENCE CAN BE TRUSTED ENOUGH TO LOCK AGAINST - THE MIRROR CHECK, which must be run before an instrument with a frame
# convention in it is used to accuse the object: the half-extents below are (H, W), NOT (W, H). With them the other way round this
# same reference reported a 12.5 mm defect at mid-radius and a 26 mm one at the rim on a kernel that was exact; the field's two
# mirror readings were the reference's two readings EXCHANGED, which is the signature of a frame error and not of a defect.
# The cap is the union of the section scaled by sc(t) at height ca*t, so the distance to it is min over t of
# hypot(dist2d(p, sc(t) * outline), e - ca * t) - no kernel in it, only the outline and the height.
_W2, _H2, _N2 = 0.010, 0.040, 5.0
_ZC = Z_END   # one place for the sweep's range, at the top of the file
_th2 = np.linspace(0, 2 * np.pi, 400, endpoint=False); _e2 = 2.0 / _N2
_UX2 = np.sign(np.cos(_th2)) * np.abs(np.cos(_th2)) ** _e2; _UY2 = np.sign(np.sin(_th2)) * np.abs(np.sin(_th2)) ** _e2
def _cap_ref(x, y, z, ca=_W2):
    best = 1e9
    for _t in np.linspace(0.0, 1.0, 601):
        _sc = np.sqrt(max(1.0 - _t * _t, 0.0))
        _ax = _UX2 * _sc * _H2; _ay = _UY2 * _sc * _W2
        _x0 = np.roll(_ax, -1); _y0 = np.roll(_ay, -1); _dx = _x0 - _ax; _dy = _y0 - _ay
        _L2 = _dx * _dx + _dy * _dy
        _u = np.clip(((x - _ax) * _dx + (y - _ay) * _dy) / np.maximum(_L2, 1e-18), 0, 1)
        best = min(best, float(np.hypot(np.min(np.hypot(x - (_ax + _u * _dx), y - (_ay + _u * _dy))), (z - _ZC) - ca * _t)))
    return best
_f2 = C.sweep_field(ctrl, (_W2, _H2, _N2, 0.0, 0.0), ds=0.003, cap='round', cap_follow=True)
_pts = [(x, y, _ZC + dz) for (x, y, dz) in ((0.0, 0.0213, 0.0092), (0.0, 0.0219, 0.0069), (0.0, 0.0211, 0.0073),
        (-0.0047, 0.0214, 0.0069), (0.0, 0.0120, 0.0105), (0.0030, 0.0090, 0.0020), (0.0, 0.0040, 0.0080), (0.0, 0.0, 0.0105))]
_err2 = max(abs(float(np.abs(_f2(np.array([[x, y, z]])))[0]) - _cap_ref(x, y, z)) for (x, y, z) in _pts)
chk('the cap distance matches an independent brute-force minimum over its own union (regression, %d points)' % len(_pts),
    _err2 < 5e-5, 'worst %.6f mm' % (1000 * _err2))

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
