"""edge1: A NUMERIC BOUNDARY IS DECIDED BY THE CONVENTION, NOT BY THE REPRESENTATION.

The fault this exists for, measured on core/precond1.py on 2026-12-05: `declared_vs_measured('wall', 0.010, 0.0095, 0.0005)` REFUSED a
wall that sits EXACTLY on its tolerance. Its own docstring says it refuses when |achieved - declared| > tol_m, so the boundary is a
PASS; but 0.010 - 0.0005 is not representable in binary, so the difference lands at 5.000000000000004e-4 - one ulp above the
tolerance - and the boundary case was decided by the arithmetic rather than by the convention that was written down. Both faces of a
boundary reading the same digit is how F13 in docs/FAULTS.md happened: a value landing exactly on the edge of what the arithmetic can
produce, read as a finding.

WHAT THIS DOES INSTEAD. The three numbers a boundary is made of are DECIMALS the caller wrote (10.000 mm, 9.500 mm, 0.500 mm), so the
comparison is made on those decimals, exactly, and the answer has three states rather than two:

    INSIDE       |achieved - declared| <  tol, exactly as written
    AT_THE_EDGE  |achieved - declared| == tol, exactly as written
    OUTSIDE      |achieved - declared| >  tol, exactly as written

AT_THE_EDGE is NOT a quiet pass. A check that passes at its own edge has said the least it can say, and a reader who is shown "PASS"
cannot tell a wall that cleared its tolerance by a mile from one that cleared it by nothing. So the edge is a state a caller has to
handle and report, not a rounding direction.

The decimal is the shortest representation that round-trips (repr), which is the number the caller typed for every literal, and for a
COMPUTED tolerance it is the number the check prints. That is a convention and it is stated here: the edge is the edge of the printed
values, which is the only edge two readers can agree on.
"""
from decimal import Decimal


def _d(x):
    """The decimal a reader sees: the shortest representation that round-trips, exact. float() first, because repr() of a numpy
    scalar is 'np.float64(0.01)' in numpy 2 and Decimal() of that string raises."""
    return Decimal(repr(float(x)))


def delta(a, b):
    """|a - b| as an exact decimal, for two values a caller wrote down."""
    return abs(_d(a) - _d(b))


def verdict(a, b, tol):
    """INSIDE / AT_THE_EDGE / OUTSIDE for two values against one tolerance, decided on the decimals rather than on the floats.

    A non-finite value is OUTSIDE by construction: a comparison that cannot be made is not a pass, which is the same rule
    precond1.declared_vs_measured already applies to nan one level up."""
    for v in (a, b, tol):
        try:
            f = float(v)
        except (TypeError, ValueError):
            return 'OUTSIDE'
        if f != f or f in (float('inf'), float('-inf')):
            return 'OUTSIDE'
    if float(tol) < 0.0:
        raise ValueError('edge1.verdict: a negative tolerance (%r) is not a tolerance; state the bound as a magnitude' % (tol,))
    d, t = delta(a, b), _d(tol)
    if d > t:
        return 'OUTSIDE'
    if d == t:
        return 'AT_THE_EDGE'
    return 'INSIDE'


def line(what, a, b, tol, unit=1000.0):
    """One sentence a verdict can print: both numbers, the difference, the tolerance, and WHICH EDGE it landed on.

    The unit default is 1000, i.e. metres in and millimetres out, because every wall number in this repo is quoted in mm."""
    v = verdict(a, b, tol)
    d = delta(a, b)
    return '%s: %.4f vs %.4f %s, difference %.4f against a tolerance of %.4f (%s)' % (
        what, unit * float(a), unit * float(b), 'mm' if unit == 1000.0 else '', unit * float(d), unit * float(tol), v)
