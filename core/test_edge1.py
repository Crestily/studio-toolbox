"""Pinned: A NUMERIC BOUNDARY IS DECIDED BY THE CONVENTION, NOT BY THE REPRESENTATION.

The fault, measured on core/precond1.py at 20:4x on 2026-12-05: `declared_vs_measured('wall', 0.010, 0.0095, 0.0005)` REFUSED a wall
sitting EXACTLY on its tolerance. The docstring says it refuses when |achieved - declared| > tol_m, so that boundary is a PASS; but
0.010 - 0.0005 is not representable, the difference lands at 5.000000000000004e-4, one ulp above the tolerance, and the boundary was
decided by the arithmetic instead of by the convention written down. That is F13's family in docs/FAULTS.md - a value landing exactly
on the boundary of what the arithmetic can produce, read as a finding - and it was found by writing the fixture, not by reading the
code.

FOUR FIXTURES, EACH ITS OWN SITE, plus the mechanism underneath them:

  1. EXACTLY ON THE BOUNDARY PASSES, and the pass is recorded as AT THE EDGE rather than as a comfortable margin. Seen RED on the old
     line first: `old_decision` below is that line, kept in the pin so the fixture can never quietly stop being able to fail.
  2. ONE ULP OUTSIDE THE BOUNDARY REFUSES.
  3. ONE ULP INSIDE PASSES.
  4. DEGENERATE: nan, inf, and a flatness tolerance with no cell. A comparison that cannot be made is a refusal, never a pass.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import edge1 as E
import precond1 as P

ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


DECL, TOL = 0.010, 0.0005          # a 10.000 mm wall against a 0.500 mm tolerance
ON = 0.0095                        # EXACTLY on the boundary: 10.000 - 0.500 mm
ULP_OUTSIDE = math.nextafter(ON, 0.0)   # one ulp further from the declared value
ULP_INSIDE = math.nextafter(ON, 1.0)    # one ulp closer to it


def old_decision(declared, achieved, tol):
    """THE LINE THAT STOOD IN precond1.declared_vs_measured UNTIL THIS PIN: a float difference against a float tolerance."""
    return 'REFUSED' if abs(float(achieved) - float(declared)) > float(tol) else 'PASS'


def run(name, achieved, tol=TOL, declared=DECL):
    try:
        P.declared_vs_measured(name, declared, achieved, tol, h_m=0.0015)
        return 'PASS'
    except P.PreconditionError as e:
        return 'REFUSED: %s' % str(e)[:90]


# 1. THE HISTORICAL RED, then the same input green. Both halves are asserted: a fixture that has never been observed red is a sentence.
chk('THE OLD LINE REFUSES a wall exactly on its tolerance (this is the fault, reproduced)',
    old_decision(DECL, ON, TOL) == 'REFUSED',
    'abs(0.0095 - 0.010) - 0.0005 = %.3e, one ulp past the tolerance' % (abs(ON - DECL) - TOL))
_r = run('edge exactly on tolerance', ON)
chk('EXACTLY ON THE BOUNDARY PASSES, which is what the convention always said', _r == 'PASS', _r)
chk('...and the pass is RECORDED as at_edge, so it cannot read as margin',
    P._MEASURED.get('edge exactly on tolerance', {}).get('at_edge') is True,
    'at_edge=%r' % (P._MEASURED.get('edge exactly on tolerance', {}).get('at_edge'),))
chk('...and it carries the line that says so, naming both numbers and the tolerance',
    'AT_THE_EDGE' in (P._MEASURED.get('edge exactly on tolerance', {}).get('edge_line') or ''),
    (P._MEASURED.get('edge exactly on tolerance', {}).get('edge_line') or '(no record: the call refused)')[:80])

# 2. ONE ULP OUTSIDE REFUSES. Without this arm, "passes at the boundary" could be a check that passes everything.
_r = run('one ulp outside', ULP_OUTSIDE)
chk('ONE ULP OUTSIDE THE BOUNDARY REFUSES', _r.startswith('REFUSED'), _r)

# 3. ONE ULP INSIDE PASSES, and it is NOT at the edge: the state has to distinguish the two sides.
_r = run('one ulp inside', ULP_INSIDE)
chk('ONE ULP INSIDE PASSES', _r == 'PASS', _r)
chk('...and it is not marked at_edge', P._MEASURED.get('one ulp inside', {}).get('at_edge') is False)

# 3b. THE TWO ULP FIXTURES ARE LOAD-BEARING, which is the only thing that makes them checks rather than sentences: each one sits
# close enough to a decision that a tolerance a billionth looser or tighter takes it the other way. So each can go red under a check
# that is off by a relative 1e-12, and neither would pass anything.
LOOSE = float(E.delta(DECL, ULP_OUTSIDE)) * (1.0 + 1e-12)
TIGHT = float(E.delta(DECL, ULP_INSIDE)) * (1.0 - 1e-12)
chk('...a tolerance 1e-12 relative LOOSER accepts the one-ulp-outside input, so that fixture can fail',
    old_decision(DECL, ULP_OUTSIDE, LOOSE) == 'PASS', 'delta %.17g against a loose %.17g' % (float(E.delta(DECL, ULP_OUTSIDE)), LOOSE))
chk('...a tolerance 1e-12 relative TIGHTER refuses the one-ulp-inside input, so that fixture can fail too',
    old_decision(DECL, ULP_INSIDE, TIGHT) == 'REFUSED', 'delta %.17g against a tight %.17g' % (float(E.delta(DECL, ULP_INSIDE)), TIGHT))

# 4. DEGENERATE INPUTS. nan > tol is False, so a nan used to read as PASS; the guard against it predates this pin and is asserted here
# so that a later edit cannot remove it while the boundary work is being read.
_r = run('nan measured', float('nan'))
chk('a nan measurement is REFUSED', _r.startswith('REFUSED'), _r)
_r = run('inf measured', float('inf'))
chk('an infinite measurement is REFUSED', _r.startswith('REFUSED'), _r)
try:
    P.declared_vs_measured('no cell', 0.0, 0.0001, 1e-6, flatness=True)
    chk('a flatness tolerance with no cell is REFUSED', False)
except P.PreconditionError as e:
    chk('a flatness tolerance with no cell is REFUSED', 'needs the cell' in str(e), str(e)[:70])

# 5. THE MECHANISM UNDER THE FOUR FIXTURES, asserted directly so a failure points at edge1 and not at a caller.
chk('edge1: exactly on the boundary is AT_THE_EDGE', E.verdict(0.010, ON, TOL) == 'AT_THE_EDGE', E.verdict(0.010, ON, TOL))
chk('edge1: one ulp outside is OUTSIDE', E.verdict(0.010, ULP_OUTSIDE, TOL) == 'OUTSIDE')
chk('edge1: one ulp inside is INSIDE', E.verdict(0.010, ULP_INSIDE, TOL) == 'INSIDE')
chk('edge1: a nan is OUTSIDE rather than an exception nobody reads', E.verdict(0.010, float('nan'), TOL) == 'OUTSIDE')
chk('edge1: a zero tolerance puts every non-zero difference outside it, so it cannot accept anything by accident',
    E.verdict(0.010, 0.010 + 1e-12, 0.0) == 'OUTSIDE' and E.verdict(0.010, 0.010, 0.0) == 'AT_THE_EDGE')

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
