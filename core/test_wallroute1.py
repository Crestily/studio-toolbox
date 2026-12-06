"""Pinned: THE WALL NUMBER BY TWO ROUTES - the detector F33 says does not exist.

docs/FAULTS.md F33: "A field offset that is not a distance ... a wall defined as f = -12 mm measured 2.6 to 4.6 mm at the gate edges
and coves ... There is NO detector for 'this field is not a distance'". core/wallroute1.py is that detector, and this pin drives it.

WHAT THIS PIN ASSERTS, in the order the failure would matter:

  1. THE CONTROL: on a TRUE distance field (a sphere's exact SDF) the two routes agree to 12.000 mm, inside a tolerance derived from
     the central difference's own error - so the check is not a blanket refusal.
  2. THE HISTORICAL FAULT, RECONSTRUCTED: a field that is a distance on the flat and 3.2x a distance at the cove - the chair's coves,
     where a wall declared 12 mm measured 2.6 to 4.6 mm. Route A reads 12.000 mm, route B reads 3.75 mm, and the check REFUSES, naming
     both numbers. The measured wall lands inside the historical band, which is the evidence that the reconstruction is the fault and
     not a shape of my own.
  3. TODAY'S MACHINERY PASSES IT: the field's own number, 12.000 mm against a declared 12.000 mm, is a PASS through
     precond1.declared_vs_measured. That half of the claim is asserted here rather than argued in a report: the number that enters the
     wall verdict is read through the same field that produced it, so nothing in the tree compares it to the geometry.
  4. THE BOUNDARY, three ways: a difference EXACTLY at the derived tolerance is AT_THE_EDGE and refused as uninformative; one ulp
     either side decides. A comparison that cannot say which side its own edge is on is not a measurement.
  5. DEGENERATE: a flat field, a non-finite field, a zero step, and a tolerance with no derivation - each refused.
  6. THE TWO ROUTES ARE NOT ONE COMPUTATION RESTATED: scaling the field by 2 leaves route A at 12.000 mm and halves route B to 6.000.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import precond1 as P
import wallroute1 as W

ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


R = 0.020          # the body is a sphere of radius 20 mm
OFFSET = 0.012     # a wall declared 12 mm
STEP = 1e-4        # the central-difference step, 0.1 mm


def sphere_sdf(P, r=R):
    """A TRUE distance field: |grad f| = 1 everywhere off the centre."""
    P = np.atleast_2d(np.asarray(P, float))
    return np.linalg.norm(P, axis=1) - r


def cove_field(P, r=R, gain=3.2):
    """THE F33 SHAPE. The same sphere, but the field is scaled by a factor that ramps with the polar angle: 1.0 at the north pole (a
    flat) and `gain` at the south pole (a cove). f = s * d is not a distance wherever s != 1, and that is exactly the fault - the
    level set f = -12 mm is then 12/gain mm from f = 0, not 12 mm."""
    P = np.atleast_2d(np.asarray(P, float))
    rho = np.linalg.norm(P, axis=1)
    c = np.clip(P[:, 2] / np.maximum(rho, 1e-300), -1.0, 1.0)
    s = 1.0 + (gain - 1.0) * 0.5 * (1.0 - c)
    return s * (rho - r)


FLAT = np.array([0.0, 0.0, R])       # the north pole: s = 1, a true distance
COVE = np.array([0.0, 0.0, -R])      # the south pole: s = gain, the cove

# 1. THE CONTROL. A field that IS a distance makes the routes agree, and the agreement is inside a tolerance derived from the
# central difference's own truncation and rounding rather than from a constant.
o = W.wall_two_routes(sphere_sdf, FLAT, OFFSET, STEP, name='sphere flat')
chk('CONTROL: on a true distance field the two routes agree', o['verdict'] == 'AGREE', o['line'])
chk('...both read the declared 12.000 mm', abs(o['route_a_m'] - 0.012) < 1e-12 and abs(o['route_b_m'] - 0.012) < 1e-9, o['line'])
chk('...|grad f| is 1.0 to the printed precision', abs(o['grad'] - 1.0) < 1e-9, '|grad| = %.12f' % o['grad'])
chk('...and the tolerance is DERIVED and tiny, not a chosen slack', 0.0 <= o['tol_m'] < 1e-9,
    'tol %.3e m from truncation %.3e + rounding %.3e' % (o['tol_m'], o['parts']['trunc'], o['parts']['round']))

# 2. THE HISTORICAL FAULT. Same body, same declared wall, a field that is not a distance at the cove.
try:
    o2 = W.wall_two_routes(cove_field, COVE, OFFSET, STEP, name='chair cove')
    _caught = 'PASSED'
except W.WallRouteRefused as e:
    o2, _caught = e.record, 'REFUSED: %s' % str(e)[:170]
chk('F33 IS CAUGHT: the two routes disagree at the cove and the wall is REFUSED', _caught.startswith('REFUSED'), _caught)
chk('...route A reads the field\'s claim, 12.000 mm', abs(o2['route_a_m'] - 0.012) < 1e-12, '%.4f mm' % (1000 * o2['route_a_m']))
chk('...route B reads 2.6 to 4.6 mm, the band the chair actually measured', 0.0026 <= o2['route_b_m'] <= 0.0046,
    '%.3f mm at |grad f| = %.4f' % (1000 * o2['route_b_m'], o2['grad']))
chk('...so the disagreement is 7.4 mm or more, four orders past any derived tolerance',
    (o2['route_a_m'] - o2['route_b_m']) > 0.0074, '%.3f mm' % (1000 * (o2['route_a_m'] - o2['route_b_m'])))

# 3. TODAY'S MACHINERY PASSES THE FAULT. The achieved wall is read through the field that declared it - |f| on the surface is 12.000 mm
# by construction - so the declared-vs-measured chain sees a perfect wall on a body whose geometry is 3.75 mm thick.
try:
    P.declared_vs_measured('wall read through its own field', OFFSET, OFFSET, 0.0005, h_m=0.0015)
    _today = 'PASS'
except P.PreconditionError:
    _today = 'REFUSED'
chk('TODAY\'S CHAIN PASSES IT: 12.000 mm against a declared 12.000 mm is a PASS, on a 3.75 mm wall', _today == 'PASS', _today)

# 4. THE BOUNDARY OF THE COMPARISON ITSELF. Exactly at the derived tolerance, one ulp either side, all three states reached.
TOL = W.derive_tolerance('conditioning', 1e-6, [6e-7, 4e-7],
                         'two computed contributions of the same comparison, stated so the value is the sum of its own terms')
A = 0.012
ON = 0.011999                                    # |a - b| is exactly 1e-6, the tolerance
EDGE = W.compare('boundary', A, ON, TOL)
chk('EXACTLY ON THE TOLERANCE IS AT_THE_EDGE, not a pass and not a disagreement', EDGE['verdict'] == 'AT_THE_EDGE',
    EDGE['refused'][:110])
chk('...and the edge is REFUSED as uninformative rather than reported as agreement', 'refused' in EDGE)
ONE_ULP_OUT = W.compare('one ulp out', A, np.nextafter(ON, 0.0), TOL)
chk('ONE ULP OUTSIDE the tolerance is a DISAGREEMENT', ONE_ULP_OUT['verdict'] == 'DISAGREE', ONE_ULP_OUT['refused'][:80])
ONE_ULP_IN = W.compare('one ulp in', A, np.nextafter(ON, 1.0), TOL)
chk('ONE ULP INSIDE the tolerance is AGREEMENT', ONE_ULP_IN['verdict'] == 'AGREE', ONE_ULP_IN['refused'][:80] if 'refused' in ONE_ULP_IN else '')
# 4b. EACH OF THE TWO ULP FIXTURES CAN GO RED: a tolerance 1e-9 relative looser takes the one-ulp-outside input inside it, and one
# 1e-9 relative tighter takes the one-ulp-inside input outside. Without this arm the two fixtures would be sentences about a check
# nobody had seen disagree with itself.
_LOOSE = TOL['value'] * (1.0 + 1e-9)
_TIGHT = TOL['value'] * (1.0 - 1e-9)
_loose = W.derive_tolerance('conditioning', _LOOSE, [_LOOSE], 'the same comparison with a tolerance deliberately 1e-9 relative looser, to show the fixture can fail')
_tight = W.derive_tolerance('conditioning', _TIGHT, [_TIGHT], 'the same comparison with a tolerance deliberately 1e-9 relative tighter, to show the fixture can fail')
chk('...and a tolerance 1e-9 looser ACCEPTS the one-ulp-outside input, so that fixture is load-bearing',
    W.compare('loose', A, np.nextafter(ON, 0.0), _loose)['verdict'] == 'AGREE')
chk('...and a tolerance 1e-9 tighter REFUSES the one-ulp-inside input, so that fixture is load-bearing too',
    W.compare('tight', A, np.nextafter(ON, 1.0), _tight)['verdict'] == 'DISAGREE')

# 5. DEGENERATE AND UNDERIVED. No gradient is no measurement; a tolerance without a derivation is a fudge factor with a number on it.
try:
    W.wall_two_routes(lambda Q: np.full(len(np.atleast_2d(Q)), 0.012), FLAT, OFFSET, STEP)
    chk('a FLAT field is refused (no gradient, so no level-set spacing)', False)
except W.WallRouteRefused as e:
    chk('a FLAT field is refused (no gradient, so no level-set spacing)', 'grad' in str(e), str(e)[:70])
try:
    W.wall_two_routes(lambda Q: np.full(len(np.atleast_2d(Q)), np.nan), FLAT, OFFSET, STEP)
    chk('a NON-FINITE field is refused', False)
except W.WallRouteRefused as e:
    chk('a NON-FINITE field is refused', 'grad' in str(e), str(e)[:70])
try:
    W.wall_two_routes(sphere_sdf, FLAT, OFFSET, 0.0)
    chk('a ZERO step is refused', False)
except W.WallRouteRefused as e:
    chk('a ZERO step is refused', 'step' in str(e), str(e)[:70])
try:
    W.compare('bare tolerance', A, ON, 1e-6)
    chk('A BARE NUMBER AS A TOLERANCE IS REFUSED', False)
except W.UnderivedTolerance as e:
    chk('A BARE NUMBER AS A TOLERANCE IS REFUSED', 'derive_tolerance' in str(e), str(e)[:70])
try:
    W.derive_tolerance('conditioning', 1e-6, [6e-7, 3e-7], 'terms that do not add up to the value they are supposed to explain')
    chk('A TOLERANCE THAT IS NOT THE SUM OF ITS OWN TERMS IS REFUSED', False)
except W.UnderivedTolerance as e:
    chk('A TOLERANCE THAT IS NOT THE SUM OF ITS OWN TERMS IS REFUSED', 'sum of its own terms' in str(e), str(e)[:70])
try:
    W.derive_tolerance('fudge', 1e-6, [1e-6], 'a kind that names no error at all, which is what a fudge factor looks like')
    chk('A TOLERANCE WHOSE KIND IS NOT AN ERROR KIND IS REFUSED', False)
except W.UnderivedTolerance as e:
    chk('A TOLERANCE WHOSE KIND IS NOT AN ERROR KIND IS REFUSED', 'not one of' in str(e), str(e)[:70])

# 6. THE TWO ROUTES ARE NOT THE SAME COMPUTATION. Scale the field by 2: route A, which reads only the declared offset, does not move;
# route B, which reads the field's derivative, halves. A second route that restated the first one could not do this.
try:
    W.wall_two_routes(lambda Q: 2.0 * sphere_sdf(Q), FLAT, OFFSET, STEP, name='sphere scaled 2x')
    o3 = None
except W.WallRouteRefused as e:
    o3 = e.record
chk('THE ROUTES ARE INDEPENDENT: scaling the field leaves route A at 12.000 mm', o3 is not None and abs(o3['route_a_m'] - 0.012) < 1e-12,
    '%.4f mm' % (1000 * o3['route_a_m']))
chk('...and halves route B to 6.000 mm, so they are computed from different inputs',
    o3 is not None and abs(o3['route_b_m'] - 0.006) < 1e-9, '%.4f mm at |grad f| = %.4f' % (1000 * o3['route_b_m'], o3['grad']))
chk('...and that case is itself REFUSED rather than averaged', o3 is not None and o3['verdict'] == 'DISAGREE', o3['line'])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
