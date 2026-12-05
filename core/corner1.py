"""corner1: a MULTI-SURFACE corner blend, and why the pairwise chain is not one.

THE PROBLEM. `skin1.fillet_union(a, b, r)` replaces the concave crease between TWO surfaces with an arc of radius r. Where
THREE or more surfaces meet at a corner there is no such arc: the corner is a patch of the ball of radius r tangent to all of
them, and the toolbox had no operator for it. The available answer was to chain the two-surface operator, which is what
`blend1.blend(blend(A, B), C)` and `fuse(op='smin')` do, and a chain is order-dependent by construction: the last pair is
rounded against an already-rounded surface.

THE OPERATOR. The two-surface rounded union is, in distance space,

    d = max(r, min(a, b)) - hypot(max(r - a, 0), max(r - b, 0))

and its generalisation to N surfaces is the same expression with an N-norm:

    d = max(r, min_i a_i) - || max(r - a_i, 0) ||_2

For N = 2 it is algebraically identical to `fillet_union`. For N = 3 with three orthogonal planes it is EXACTLY the ball of
radius r centred at distance r from all three, which is the rolling-ball corner. The operator is a symmetric function of its
arguments, so it has no order to depend on.

PREDICTIONS, WRITTEN BEFORE THE MEASUREMENT (and one of them was refuted - see RESULTS):

  P1  N = 2 reproduces `skin1.fillet_union` to machine precision (it is the same expression).
  P2  For three orthogonal planes the added material in the corner cube is the cube minus the ball octant,
      r^3 (1 - pi/6) = 0.476401 r^3. The extracted volume should match that to the mesher's accuracy, which is O(h^2)
      relative to r^3, so a few per cent at h = r/8, and it should CONVERGE at the mesher's rate as h falls.
  P3  The chained pairwise blend is ORDER DEPENDENT: the six orders give six different volumes, and their deviations from the
      analytic corner are O(r^3) - a property of the operator, not of the grid - so refining h does not bring them together.
  P4  Away from the corner (every field more than r from the join) the operator is exactly min_i a_i: the flat faces are not
      lifted. That is the property that makes this a cove and not a polynomial smooth-min.

Nothing here is chair-specific and nothing is typed in: N fields and a radius go in.

RESULTS (measured after the predictions above; the predictions are not edited)

  P1 CONFIRMED, exactly: N = 2 against `skin1.fillet_union` on 300k random points, max difference 0.0.
  P2 CONFIRMED: the corner volume by quadrature over the corner cube [0,r]^3 against the closed form 0.476401 r^3 reads
     0.059547 (-0.006 per cent), 0.059557 (+0.012), 0.059545 (-0.009) at 40^3, 80^3, 160^3 samples of the cube for r = 0.5.
     The operator IS the ball, to the quadrature's own accuracy.
  P3 REFUTED, and this is the useful part: THE CHAIN IS NOT ORDER DEPENDENT AT A UNIFORM RADIUS. All six orders agree with the
     symmetric N-way form to 4.4e-16 over 300k points, and the six chains give the same corner volume to six figures. The
     operator is associative - for a point where every field is within r, the two-surface form reduces to
     r - hypot(...) and hypot composes, so the chain reconstructs the same ball. So the premise that a pairwise chain is the
     problem was wrong, and the toolbox's existing chained blend already produces the exact uniform-radius corner.
  P4 CONFIRMED, exactly: on the 75241 of 200000 random points where at most one field is within r, the N-way field equals
     min_i a_i with max difference 0.0 - the flat faces are not lifted.
  Mesh: closed, 0 boundary, 0 non-manifold, 0 flipped at r/h = 2 and 4, and the corner vertices sit off the analytic ball by
     at most 0.0445 at h = 0.25 and 0.0107 at h = 0.125, i.e. under h/2 both times.

  WHAT IS ACTUALLY MISSING, and it is not the chain: UNEQUAL RADII. The chair needs a 75 mm seat-back blend and a 50 mm leg
  blend meeting at one corner, and with per-junction radii the operator does NOT compose. Measured on the same three
  orthogonal planes with r(A,B) = 0.50, r(A,C) = 0.25, r(B,C) = 0.50, the six orders give THREE different corner volumes -
  0.059557, 0.045039 and 0.036165 - a spread of 39 per cent of the largest and a ratio of 1.65 between the extremes, and the
  corner surface is not a ball of any single radius (|P| from 0.27 to 0.68 through the corner). No ordering of the chain is
  the answer to that, and this file does not pretend to have one: the missing thing is a RULE for the corner ball when the
  three meeting fillets have different radii (the candidates are the smallest meeting radius, the largest that fits inside the
  three fillet surfaces, or the ball tangent to the three fillet surfaces at their own tangency points), and choosing it is a
  design decision above this file.
"""
import numpy as np
import skin1 as SK


def fillet_union_n(fields, r):
    """min over N fields with the concave junction replaced by a ball of radius r tangent to all of them.

    N = 2 IS THE CENTRE FORM (skin1.fillet_union: exact rolling-ball radius at every dihedral angle, guarded to solve only
    outside both operands). N >= 3 IS STILL THE EUCLIDEAN N-NORM BELOW, on purpose: the chair lane measured 0 of 196,939
    candidate points in three or more pair cones, so the chair has no true triple point and an N-way rule is not required
    for this body; it is refused where required rather than guessed.

    FOR N >= 3: THE r IS A DISTANCE-SPACE SETBACK, NOT A ROLLING-BALL RADIUS, AND IT EQUALS ONE ONLY AT 90 DEGREES. Measured on the
    two-plane control: a nominal 10 realises 10.000 at a 90 degree wall angle, 15.07 at 75, 24.88 at 59.5, 44.58 at 45 and
    101.95 at 30, and the realised section is an ellipse whose curvature radius varies by 1.6x to 4.1x along one fillet. The
    equal-radii corner verification r^3(1-pi/6) = 0.059550 is a statement about THREE ORTHOGONAL PLANES, the one case where
    this operator is exact; it says nothing about a non-orthogonal junction.
    The metric-aware form, its cone gate and its exact scope (zero set and sign exact, depth band up to 34 per cent of R, so
    no offset or shell on top) are stated in skin1.fillet_union, which carries the derivation. On a CURVED operand the metric
    evaluated at P leaves a residual of order R^2 / R_curvature (measured on hub+arm at R = 10: 10.975 mm realised against
    nominal 10, +9.75 per cent, against 35.380 for the Euclidean form), so no exactness is claimed off planes.
        """
    fields = list(fields)
    if not fields:
        raise ValueError('fillet_union_n needs at least one field')
    if r <= 0:
        return _plain(fields)
    if len(fields) == 2:
        return _two(fields[0], fields[1], r)

    def f(P):
        d = fields[0](P)
        for g in fields[1:]:
            d = np.minimum(d, g(P))
        if r <= 0:
            return d
        # sum of max(r - a_i, 0)^2 over all fields, then sqrt
        s = np.zeros_like(d)
        for g in fields:
            t = np.maximum(r - g(P), 0.0)
            s += t * t
        return np.maximum(r, d) - np.sqrt(s)

    f.bmin = np.min([g.bmin for g in fields], 0)
    f.bmax = np.max([g.bmax for g in fields], 0)
    return f


def _plain(fields):
    def f(P):
        d = fields[0](P)
        for g in fields[1:]:
            d = np.minimum(d, g(P))
        return d
    f.bmin = np.min([g.bmin for g in fields], 0)
    f.bmax = np.max([g.bmax for g in fields], 0)
    return f


def _two(a, b, r):
    """two callables go to the CENTRE form (exact radius at every dihedral angle, guarded); the wrapper keeps the bounds"""
    f = SK.fillet_union(a, b, r)
    f.bmin = np.minimum(a.bmin, b.bmin)
    f.bmax = np.maximum(a.bmax, b.bmax)
    return f


def _two_euclid(a, b, r):
    """the pairwise step of a CHAIN. Its left operand is an already-blended field, NOT a distance, and a centre solve fed a
    non-distance solves for a FALSE centre, so the Euclidean array step is the only honest thing here. Kept on purpose."""
    def f(P):
        return SK.fillet_union(a(P), b(P), r)
    f.bmin = np.minimum(a.bmin, b.bmin)
    f.bmax = np.maximum(a.bmax, b.bmax)
    return f


def chained(fields, r, order):
    """the pairwise chain in a given order: ((f[o0] (+) f[o1]) (+) f[o2]) ... - what the toolbox could do before this file"""
    fs = [fields[i] for i in order]
    acc = fs[0]
    for g in fs[1:]:
        acc = _two_euclid(acc, g, r)
    return acc


def corner_volume_analytic(r, n=3, orthogonal=True):
    """The material a rolling-ball corner of radius r adds inside the corner cube.

    For n orthogonal planes the ball's 1/2^n octant is inside the cube, so the added volume is r^n (1 - V_octant) with
    V_octant = the unit-ball fraction (4/3 pi r^3 / 2^n) for n = 3; only n = 3 is implemented because that is the case the
    measurement uses. Stated here so the number in the test is a closed form and not a recorded run.
    """
    if n != 3 or not orthogonal:
        raise ValueError('only the three-orthogonal-planes corner is closed form here')
    return r ** 3 * (1.0 - np.pi / 6.0)
