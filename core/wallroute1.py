"""wallroute1: THE WALL NUMBER BY TWO ROUTES, so a field that is not a distance cannot pass a wall off as one.

F33 in docs/FAULTS.md: a wall defined as f = -12 mm measured 2.6 to 4.6 mm at the gate edges and coves. A field offset is exact only
where the field IS a distance; under a fillet, a smooth subtract or a gate |grad f| != 1, so the level set f = -12 mm is not 12 mm from
the level set f = 0. The catalogue's entry for it ends with the sentence this module answers: "There is NO detector for 'this field is
not a distance'".

THE TWO ROUTES.

  route A - THE NUMBER THE FIELD CLAIMS. wall_A = |offset|, the level-set difference. This is the number that was quoted, and it is a
    distance only if |grad f| = 1 everywhere between the two sheets.
  route B - THE NUMBER THE FIELD'S OWN GRADIENT GIVES. wall_B = |offset| / |grad f| at the point, because two level sets of a field
    with |grad f| = L are |offset| / L apart along the normal.

They are computed from different things - A from the declared number alone, B from the field's local derivative - so a field that is a
distance makes them agree, and a field that is not makes them disagree. The disagreement IS the fault and it is refused, not averaged.

A second route that restates the first one catches nothing, so this is not a reformulation: test_wallroute1 asserts that route A is
unchanged when the field is scaled by 2 and route B halves. They share the offset and nothing else.

THE TOLERANCE IS DERIVED, AND A DERIVATION IS A RECORD. Route B carries two errors, both COMPUTED from the samples:

  truncation - the central difference at step d and at step d/2 give two readings of L; their difference is the leading error term
               (Richardson), so err_trunc = |L_d - L_d/2|. ONE STEP SIZE IS NOT ENOUGH and the check refuses rather than assume.
  rounding   - eps * |f| * sqrt(3) / d, the float noise of a difference of two values of size |f| over 2d.

  tol = |offset| * err / L^2 + eps * (|offset| / L): the first-order propagation of err in L through the wall (d(1/L) = -dL/L^2),
        plus the float error of the wall itself.

derive_tolerance() refuses a bare number: a tolerance has to name its kind, the terms it is made of, and what those terms mean, and
the value has to be exactly the sum of its own terms. A check whose tolerance is a constant is a check that has chosen its answer.

WHAT IS NOT COVERED. Route B reads the field's gradient, so a field whose GRADIENT is wrong but whose level sets are right is out of
reach, and a field that is not differentiable at the point (a crease exactly on the sample) is refused rather than measured. The
gradient is read by central differences at two step sizes, so a feature finer than d is invisible: d is a parameter of the call and
the refusal line prints it.
"""
import numpy as np

EPS = float(np.finfo(float).eps)
_KINDS = ('conditioning', 'truncation', 'discretisation', 'scale')


class UnderivedTolerance(ValueError):
    """A tolerance that cannot say where it came from."""


class WallRouteRefused(ValueError):
    """The two routes disagree, or one of them cannot be computed. Both are refusals, not numbers.

    `record` carries the two numbers, the tolerance and the derivation of the refusal, so a caller that catches it still has the
    evidence. A refusal without its numbers is a shrug."""

    def __init__(self, msg, record=None):
        ValueError.__init__(self, msg)
        self.record = record


def derive_tolerance(kind, value, terms, statement):
    """A tolerance as a record: the kind of error, the terms, and what they mean. Refuses anything else.

    `terms` are the individual error contributions, in the same unit as `value`; `value` must be exactly their sum, so a caller cannot
    state a number that its own derivation does not produce. `statement` has to say what the terms are, in words, because "conditioning"
    on its own is a label and not a derivation."""
    if kind not in _KINDS:
        raise UnderivedTolerance('tolerance kind %r is not one of %s: a tolerance has to say what kind of error it bounds'
                                 % (kind, ', '.join(_KINDS)))
    if not isinstance(statement, str) or len(statement.strip()) < 30:
        raise UnderivedTolerance('tolerance statement %r is not a derivation: say what the terms are, not just that there are some'
                                 % (statement,))
    try:
        val = float(value)
        ts = [float(t) for t in terms]
    except (TypeError, ValueError):
        raise UnderivedTolerance('tolerance value/terms must be numbers, got %r / %r' % (value, terms))
    if not np.isfinite(val) or any(not np.isfinite(t) for t in ts):
        raise UnderivedTolerance('tolerance value %r or a term is not finite: an infinite tolerance accepts everything' % (val,))
    if val < 0.0 or any(t < 0.0 for t in ts):
        raise UnderivedTolerance('a tolerance and its terms are magnitudes; got %r from %r' % (val, terms))
    if abs(sum(ts) - val) > 0.0:
        raise UnderivedTolerance('tolerance %.17g is not the sum of its own terms (%.17g): the number and its derivation disagree'
                                 % (val, sum(ts)))
    return dict(kind=kind, value=val, terms=ts, statement=statement)


def grad_mag(field, P, d):
    """|grad f| and the gradient at P, by central differences with step d. P is (3,) or (n,3); returns (n,) magnitudes."""
    P = np.atleast_2d(np.asarray(P, float))
    if P.shape[1] != 3:
        raise WallRouteRefused('grad_mag needs points as (n,3), got %r' % (P.shape,))
    if not (np.isfinite(d) and d > 0.0):
        raise WallRouteRefused('grad_mag needs a positive finite step, got %r' % (d,))
    g = np.empty_like(P)
    for i in range(3):
        e = np.zeros(3)
        e[i] = d
        g[:, i] = (np.asarray(field(P + e), float) - np.asarray(field(P - e), float)) / (2.0 * d)
    return np.linalg.norm(g, axis=1), g


def grad_with_error(field, P, d):
    """|grad f| at two step sizes, and the error of the finer one, as a computed number rather than an assumed one.

    Returns (L, err, parts). err = truncation + rounding, both computed here; `parts` carries them separately so a caller can print
    which one dominates."""
    P = np.atleast_2d(np.asarray(P, float))
    L1, _ = grad_mag(field, P, d)
    L2, _ = grad_mag(field, P, d / 2.0)
    f0 = np.abs(np.asarray(field(P), float))
    trunc = np.abs(L1 - L2)                 # Richardson: the leading error term is what changes when the step halves
    rnd = EPS * f0 * np.sqrt(3.0) / d       # float noise of (f(+d) - f(-d)) / 2d
    return L2, trunc + rnd, dict(L_d=float(L1[0]), L_d2=float(L2[0]), trunc=float(trunc[0]), round=float(rnd[0]))


def compare(name, a, b, tol):
    """Two numbers against one DERIVED tolerance. AGREE / DISAGREE / AT_THE_EDGE, with the edge refused as uninformative.

    The edge is decided on the decimals a reader sees (edge1), so an input that sits exactly on the tolerance is not pushed outside it
    by the representation of the subtraction - the fault this pair of checks was built on."""
    import edge1
    if not isinstance(tol, dict) or 'kind' not in tol or 'terms' not in tol or 'statement' not in tol:
        raise UnderivedTolerance('%s: the tolerance passed is %r, not a record from derive_tolerance(). A bare number here would be a '
                                 'fudge factor with no statement of where it came from' % (name, tol))
    derive_tolerance(tol['kind'], tol['value'], tol['terms'], tol['statement'])   # re-validate: a hand-built dict is not a derivation
    v = edge1.verdict(a, b, tol['value'])
    d = float(edge1.delta(a, b))
    out = dict(name=name, a=float(a), b=float(b), delta=d, tol=tol['value'], tolerance=tol,
               ratio=(d / tol['value']) if tol['value'] > 0 else float('inf'))
    if v == 'AT_THE_EDGE':
        out['verdict'] = 'AT_THE_EDGE'
        out['refused'] = ('%s: the two routes differ by %.6e, EXACTLY the derived tolerance %.6e. A value sitting on its own bound '
                          'cannot say which side it is on, so it is not a measurement of agreement: it is the edge of what this '
                          'comparison can resolve. State the convention that decides the edge, or make the tolerance smaller than the '
                          'difference the check has to see.' % (name, d, tol['value']))
    elif v == 'OUTSIDE':
        out['verdict'] = 'DISAGREE'
        out['refused'] = ('%s: the two routes DISAGREE - %.6f vs %.6f, a difference of %.6e against a derived tolerance of %.6e '
                          '(%.1f x the bound). %s' % (name, float(a), float(b), d, tol['value'],
                                                      (d / tol['value']) if tol['value'] > 0 else float('inf'), tol['statement']))
    else:
        out['verdict'] = 'AGREE'
    return out


def wall_two_routes(field, P, offset, d, name='wall'):
    """The wall at ONE point, by both routes, with a derived tolerance and a verdict.

    field   callable taking (n,3) and returning (n,) - the field the wall was declared in
    P       the point ON the outer sheet, (3,)
    offset  the declared offset in metres (the level set the inner sheet was taken from), a magnitude
    d       the central-difference step, in metres

    Returns dict(route_a_m, route_b_m, grad, tol_m, verdict, parts, line, refused?). Raises WallRouteRefused when a route cannot be
    computed at all (a flat field, a non-finite field, a non-positive step): no gradient is no measurement, not a zero wall."""
    P = np.atleast_2d(np.asarray(P, float))
    if P.shape != (1, 3):
        raise WallRouteRefused('wall_two_routes measures one point; got %r points' % (P.shape[0],))
    off = abs(float(offset))
    if not (np.isfinite(off) and off > 0.0):
        raise WallRouteRefused('%s: the declared offset is %r, so there is no level set to measure a wall to' % (name, offset))
    L, err, parts = grad_with_error(field, P, d)
    L = float(L[0])
    if not np.isfinite(L) or L <= 0.0:
        raise WallRouteRefused('%s: |grad f| is %r at the point, so the field has no level-set spacing there and the wall is '
                               'undefined. A flat field is a refusal, not a zero wall.' % (name, L))
    a = off
    b = off / L
    terms = [off * float(err[0]) / (L * L), EPS * b]
    tol = derive_tolerance(
        'conditioning', terms[0] + terms[1], terms,
        'propagation of the central-difference error %.3e in |grad f| = %.6f through wall = offset / L (first order, offset/L^2), '
        'plus the float error of the wall itself; truncation %.3e from the d / d/2 pair, rounding %.3e' % (float(err[0]), L, parts['trunc'], parts['round']))
    out = compare(name, a, b, tol)
    out.update(route_a_m=a, route_b_m=b, grad=L, tol_m=tol['value'], parts=parts, step_m=float(d), offset_m=off)
    out['line'] = ('%s: route A (the field\'s claim, |offset|) %.3f mm, route B (|offset| / |grad f|, |grad f| = %.4f) %.3f mm, '
                   'tolerance %.2e mm - %s' % (name, 1000.0 * a, L, 1000.0 * b, 1000.0 * tol['value'], out['verdict']))
    if out['verdict'] != 'AGREE':
        # THE VERDICT IS THE REFUSAL. A check that returns a dict a caller may or may not inspect is a check with a bypass.
        # THE LINE FIRST, so a caller that truncates the message keeps the two numbers and the route names, which are the evidence.
        raise WallRouteRefused(out['line'] + ' | ' + out['refused'], out)
    return out


def wall_two_routes_many(field, points, offset, d, name='wall', max_points=64):
    """The two routes at many points: EVERY point must agree, and the first disagreement refuses, naming the point it came from.

    Subsampled evenly to `max_points`, because one point costs six field evaluations and a scene's surface carries tens of thousands
    of them. The counts travel with the verdict and with the refusal, so 64 sampled points is never read as a statement about every
    point on the body. Returns dict(verdict='AGREE', n_points, n_supplied, grad_min, grad_max, worst, line)."""
    P = np.atleast_2d(np.asarray(points, float))
    if P.size == 0:
        raise WallRouteRefused('%s: no point was supplied, so the declared offset was checked nowhere. Silence here would read as '
                               'agreement' % name)
    n_supplied = len(P)
    if n_supplied > max_points:
        idx = np.linspace(0.0, n_supplied - 1.0, int(max_points)).round().astype(int)
        P = P[np.unique(idx)]
    recs = []
    for i, p in enumerate(P):
        try:
            recs.append(wall_two_routes(field, p, offset, d, name='%s at %s' % (name, np.round(p, 4).tolist())))
        except WallRouteRefused as e:
            raise WallRouteRefused('%s (point %d of %d sampled from %d): %s' % (name, i + 1, len(P), n_supplied, e), e.record)
    ratios = [r['ratio'] for r in recs]
    worst = recs[int(np.argmax(ratios))]
    grads = [r['grad'] for r in recs]
    return dict(verdict='AGREE', n_points=len(recs), n_supplied=n_supplied, grad_min=min(grads), grad_max=max(grads),
                worst=worst, worst_ratio=worst['ratio'],
                line=('%s: route A (the field\'s claim) %.3f mm and route B (|offset| / |grad f|) %.3f mm AGREE at %d of %d point(s) '
                      'sampled from %d, |grad f| %.4f to %.4f, worst difference %.2e mm against its derived tolerance %.2e mm'
                      % (name, 1000.0 * worst['a'], 1000.0 * worst['b'], len(recs), len(P), n_supplied,
                         min(grads), max(grads), 1000.0 * worst['delta'], 1000.0 * worst['tol'])))
