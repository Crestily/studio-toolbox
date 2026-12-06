"""

OWNER: the toolbox agent. Two agents call this module now. Change it and update core/test_precond1.py in the
SAME commit, or the next agent's pull fails on a pin that describes a module that no longer exists.
precond1: declared numbers checked against the cell, before anything is built.

CELL CONVENTION, stated once: the surface kernel's cell EQUALS its h (core41.py prints h in the cell slot: h 0.0035 m ->
3.50 mm cell). CORRECTED 16:5x: this header used to say "the form agent's cell is 2.5 * h". That was never a convention - it was
a stale copy of core41 in one agent's tree whose warning printed 2.5h in the cell slot, and it seeded a wrong unit into that
agent's reports before anyone noticed. There is ONE cell: the spacing you actually mesh at, which for this kernel is h. Every
check here takes the cell AND the h, both in metres, and prints both, so a caller that passes a different convention gets a
visibly wrong message instead of a silently wrong verdict.

Three checks, one family: a declared number that is degenerate against the grid. Each takes the declared
number and the cell and prints BOTH in the message, so the fault is visible without a rebuild. Nothing
here computes anything expensive: these are divisions and comparisons on numbers the caller already has.

  feature_cells(name, smallest_m, cell_m, min_cells=2.0)
      REFUSES (PreconditionError) a feature thinner than min_cells cells across. Measured: a 1.2 mm vane at a
      6 mm cell extracts an EMPTY mesh (0.2 cells); a 24 mm post at h 0.0437 m is 0.55 cells and cannot be
      unioned into a 50 mm rail.

  wall_on_grid(name, wall_m, cell_m, tol=1e-6)
      WARNS when the declared wall/offset is an exact multiple of the cell: the isosurface passes through
      grid nodes. Measured: a 12 mm wall at h 0.0015 m (exactly 8 cells) produced 2712 degenerate faces,
      4 non-manifold edges and a 180 degree peak; the same field at h 0.0014 m (8.57 cells) is clean.
      Returns the ratio and how far it sits from the nearest integer.

  outline_normalisation(name, outline, w_m, h_m, tol=0.05)
      REFUSES a callable outline whose sampled half-extent is not 1.0 within tol on either axis. Measured: the
      eagle's wing was built 6.7x too thin (2.5 mm instead of a declared 34 mm) because its callable outline
      spanned 0.15 in the thickness axis where the kernel's contract expects +/-1, so the declared (w, h)
      scaled the wrong thing. The mesh was closed and manifold and its volume agreed with a reference computed
      from the same wrong coefficients - nothing else could see it. Message prints both measured extents
      against 1.000, what the declared w and h therefore actually produce, and the factor to fix.

  flatness_tol(cell_m, tol_m=0.0) / declared_vs_measured(..., flatness=True)
      The flatness tolerance FLOOR: EXTRACTOR_FLATNESS_FLOOR = 0.14 cells. Surface nets puts each vertex at the mean of
      its cell's edge crossings, so a perfectly flat plane measures 0.14 cells and cannot measure zero at any cell size.
      A zero tolerance is a zero no build can reach, and the honest answer then reads as a defect. Declared here once, as a
      floor (a larger caller tolerance wins), and the refusal message says the floor is what it measured against.

  nudge_off_grid(value_m, cell_m, name, frac=0.37)
      Returns the value, nudged off an exact multiple of the cell by frac of a cell and SAYING SO on the output.
      Exact coincidence between a declared number and the sampling is a degenerate configuration, not a special
      case, and it has no answer: the chair's 12 mm wall at exactly 8.000 cells produced 2712 degenerate faces and
      180-degree edges (8.571 cells was clean); the stair's plan section at z = 1.880 against a post cap at exactly
      1.8800 produced 22 unstitchable segments (5 mm off gave six clean loops). The nudge is not a fudge - it moves
      the query to a place that has an answer.

  coincident(name_a, name_b, gap_m, cell_m)
      WARNS when two solids' faces are within one cell of each other (gap_m is the signed separation;
      use solid_gap() on two AABBs if that is all the caller has). Coplanar faces at grid resolution
      produce non-manifold and flipped edges.

Call them with the scene's declared numbers, before the build. A scene cannot then be built on a
degenerate declaration without being told, in one place, by name.
"""
import warnings
import numpy as np
import edge1


class PreconditionError(ValueError):
    pass


def cells(feature_m, cell_m):
    """How many cells across a feature is."""
    return float(feature_m) / float(cell_m)


_MEASURED = {}       # name -> dict(declared_m, achieved_m, tol_m, h_m, cell_m), written by declared_vs_measured


def measured_names():
    """The names measured in THIS run. feature_cells refuses a name that is not here."""
    return sorted(_MEASURED)


def reset_measured():
    """Clear the run's measurement record (tests, and a scene that measures in two passes)."""
    _MEASURED.clear()


def feature_cells(name, smallest_m, cell_m, h_m, min_cells=2.0):
    """Refuse a declared feature thinner than min_cells cells across. Cell AND h are both required and both
    printed, so a caller's wrong convention (h vs 2.5h) is visible in the message.

    It also REFUSES unless declared_vs_measured has been called for the SAME NAME in the same run: a cell count for a declared
    dimension is a count for a wall that may not have been built. The capital's case is the reason - 1.74 cells on the measured
    wall against comfortably above two on the declared one, and the declared number is the one that flatters.
    """
    if name not in _MEASURED:
        raise PreconditionError(
            '%s: the cell count is for a wall that was not built - declared_vs_measured(%r, ...) has not been called in this '
            'run, so nothing here says the feature exists at the size being tested. Measure the build first, then ask whether '
            'the grid can represent it.' % (name, name))
    n = cells(smallest_m, cell_m)
    if n < min_cells:
        raise PreconditionError(
            '%s: feature %.3g mm, h = %.3g mm, cell = %.3g mm, %.2f cells (need >= %g). '
            'Below two cells the grid cannot represent the feature: a 1.2 mm vane at a 6 mm cell '
            'extracts an empty mesh; a 24 mm post at h 0.0437 m (0.55 cells) cannot be unioned into a '
            '50 mm rail. Thin the cell to <= %.3g mm or thicken the feature to >= %.3g mm.'
            % (name, 1000 * smallest_m, 1000 * h_m, 1000 * cell_m, n, min_cells,
               1000 * smallest_m / min_cells, 1000 * min_cells * cell_m))
    return n


def wall_on_grid(name, wall_m, cell_m, tol=1e-6):
    """Warn when a declared wall/offset is an exact multiple of the cell (the isosurface hits grid nodes).
    Returns dict(ratio, nearest_int, off_by_cells)."""
    r = float(wall_m) / float(cell_m)
    k = round(r)
    off = abs(r - k)
    if off <= tol:
        warnings.warn(
            '%s: wall %g m is exactly %g cells at h %g m - the isosurface passes through grid nodes. '
            'Measured at a 12 mm wall on h 0.0015 m (exactly 8 cells): 2712 degenerate faces, 4 non-manifold '
            'edges, a 180 degree peak; the same field at h 0.0014 m (8.57 cells) is clean. '
            'Move the wall or the cell by >= %g m.' % (name, wall_m, k, cell_m, 0.01 * cell_m))
    return dict(ratio=r, nearest_int=k, off_by_cells=off)


def _sample_outline(outline, n=65):
    """Sample a callable outline in its own parameter domain: outline(u)->(N,2) along a curve, or
    outline(U,V)->(N,2) over a grid. Returns the (N,2) points."""
    u = np.linspace(0.0, 1.0, n)
    try:
        P = np.asarray(outline(u), float)
        if P.ndim == 2 and P.shape[1] == 2 and P.shape[0] == len(u):
            return P
    except (TypeError, ValueError):
        pass
    U, V = np.meshgrid(u, u)
    P = np.asarray(outline(U.ravel(), V.ravel()), float)
    return P.reshape(-1, 2)


def outline_normalisation(name, outline, w_m, h_m, tol=0.05, n=65):
    """Refuse an outline whose half-extent is not 1.0 within tol: the kernel's section contract is +/-1, and an
    outline that spans something else silently rescales the declared (w, h). Returns dict(u, v, factor)."""
    P = _sample_outline(outline, n)
    half = (P.max(0) - P.min(0)) / 2.0
    bad = [i for i in (0, 1) if abs(half[i] - 1.0) > tol]
    if bad:
        i = bad[0]
        factor = 1.0 / max(half[i], 1e-12)
        raise PreconditionError(
            '%s: outline half-extent u %.3f, v %.3f (threshold 1.000 +/- %.2f). The declared section w %.4g mm x h %.4g mm '
            'therefore produce an actual %.4g mm x %.4g mm: the %s axis scales by %.3f of what the kernel expects, so the '
            'part is %.2fx too %s. Measured case: the eagle wing came out 6.7x too thin (2.5 mm instead of a declared '
            '34 mm) with a closed, manifold mesh and a volume that agreed with a reference computed from the same wrong '
            'coefficients. Fix the outline to span +/-1 on both axes (scale that axis by %.3f).'
            % (name, half[0], half[1], tol, 1000 * w_m, 1000 * h_m, 1000 * w_m * half[0], 1000 * h_m * half[1],
               'u' if i == 0 else 'v', half[i], factor if half[i] < 1 else 1.0 / max(half[i], 1e-12),
               'thin' if half[i] < 1 else 'thick', factor))
    return dict(u=float(half[0]), v=float(half[1]), factor=1.0)


def nudge_off_grid(value_m, cell_m, name='value', frac=0.37, tol=1e-6):
    """Move a declared query value off an exact multiple of the cell and say so. Returns the (possibly) nudged value."""
    r = float(value_m) / float(cell_m)
    k = round(r)
    if abs(r - k) <= tol:
        v2 = float(value_m) + frac * float(cell_m)
        print('%s: NUDGED off a degenerate configuration - %g m is exactly %g cells at cell %g m; using %g m '
              '(%.2f cells, %.3g m off). Exact coincidence with the sampling has no answer: measured 2712 '
              'degenerate faces at a 12 mm wall on exactly 8.000 cells, and 22 unstitchable section segments at a '
              'plane exactly on a cap z.' % (name, value_m, k, cell_m, v2, r + frac, frac * cell_m))
        return v2
    return float(value_m)


def solid_gap(lo_a, hi_a, lo_b, hi_b):
    """Signed separation of two AABBs along the axis of least separation: positive = gap, negative = overlap depth."""
    lo_a, hi_a, lo_b, hi_b = (np.asarray(x, float) for x in (lo_a, hi_a, lo_b, hi_b))
    sep = np.maximum(lo_b - hi_a, lo_a - hi_b)          # per axis, positive means apart
    if (sep > 0).any():
        return float(sep[sep > 0].min())                # least separation among the axes they are apart on
    return -float((np.minimum(hi_a, hi_b) - np.maximum(lo_a, lo_b)).min())  # negative overlap depth


def coincident(name_a, name_b, gap_m, cell_m):
    """Warn when two solids' faces are within one cell (gap_m signed: negative = overlapping by that much)."""
    g = float(gap_m)
    if abs(g) < cell_m:
        warnings.warn(
            '%s and %s: faces are within %.2f cells (gap %g m, cell %g m). Faces coincident within one cell '
            'produce non-manifold and flipped edges in the boolean. Separate the solids by >= %g m or fuse '
            'them as one declared solid.' % (name_a, name_b, abs(g) / cell_m, g, cell_m, cell_m))
    return g


EXTRACTOR_FLATNESS_FLOOR = 0.14      # cells. Surface nets puts each vertex at the mean of its cell's edge crossings.


def flatness_tol(cell_m, tol_m=0.0):
    """The tolerance a flatness measurement can actually reach: a perfectly flat plane measures 0.14 cells, never zero.

    Surface nets places each vertex at the mean of its cell's edge crossings, so a plane is sampled as a staircase whose vertices
    sit up to a fraction of a cell off it: measured 0.14 cells on a perfectly flat plane, and that number does not shrink with the
    cell - it is a property of the extractor, not of the sampling density. A tolerance of zero is therefore a zero no build can
    reach, and every scene that measures flatness fails against it while the honest answer reads as a defect.

    So the floor is declared here once, as a floor rather than a default: a caller's own tolerance is honoured when it is larger,
    and raised to EXTRACTOR_FLATNESS_FLOOR cells when it is smaller. Returns the tolerance in metres.
    """
    if float(cell_m) <= 0:
        raise PreconditionError('flatness_tol needs a positive cell, got %r: 0.14 cells of what?' % (cell_m,))
    return max(float(tol_m), EXTRACTOR_FLATNESS_FLOOR * float(cell_m))


def declared_vs_measured(name, declared_m, achieved_m, tol_m, h_m=None, cell_m=None, flatness=False):
    """A DECLARED DIMENSION IS A CLAIM ABOUT THE BUILD, and a claim is only true if something measured it.

    Every scene has at most a handful of declared dimensions that matter, and each one belongs in a measured-vs-declared line.
    Without this check a scene can declare a 10 mm wall, build 6.5 mm, and pass every other test, because every other test is
    asking a different question (is it closed, is it manifold, does it fold) and none of them is asking whether the wall is the
    wall that was asked for. Measured case: the hollow envelope's wall came out 6.538 mm against 10.000 mm declared, a 35%
    shortfall at a cove where the field's |grad| is not 1, and nothing in the validator noticed.

    Refuses when |achieved - declared| > tol_m, printing both in mm and in cells (cell = h when h is given).
    Returns the signed difference (achieved - declared) in metres when it passes.

    THE BOUNDARY IS DECIDED BY THIS CONVENTION AND NOT BY THE SUBTRACTION (2026-12-05). The comparison runs on the decimals the
    caller wrote, through core/edge1.py, so a wall sitting EXACTLY on its tolerance is INSIDE as this docstring says, rather than
    OUTSIDE because 0.010 - 0.0005 lands one ulp past 0.0005 in binary. Measured before the change: declared 10.000 mm against a
    measured 9.500 mm at a 0.500 mm tolerance REFUSED, at a difference of 5.000000000000004e-4. A pass AT the edge is recorded in
    _MEASURED[name]['at_edge'] and printed, so a wall that cleared its tolerance by nothing cannot read like one that cleared it by
    a mile. Pinned by core/test_edge1.py.

    flatness=True marks the measurement as a FLATNESS measurement, whose tolerance is floored at EXTRACTOR_FLATNESS_FLOOR cells:
    a perfectly flat plane measures 0.14 cells through this extractor and cannot measure zero at any cell size, so a tolerance
    below the floor is a zero the build cannot reach. The refusal message then says the floor is what it is measuring against,
    so nobody reads the floored tolerance as the caller's own number.
    """
    if not np.isfinite(float(achieved_m)):
        raise PreconditionError(
            '%s: measured value is not finite (%r) - no measurement was taken. A precondition satisfied by the absence of a '
            'measurement is the fault this check exists to catch: nan > tol is False, so a nan used to print PASS.'
            % (name, achieved_m))
    if not np.isfinite(float(declared_m)):
        raise PreconditionError('%s: declared value is not finite (%r)' % (name, declared_m))
    diff = float(achieved_m) - float(declared_m)
    c = float(cell_m if cell_m is not None else (h_m if h_m is not None else 0.0))
    floor_note = ''
    if flatness:
        if c <= 0:
            raise PreconditionError('%s: a flatness measurement needs the cell, to floor its tolerance at %g cells'
                                    % (name, EXTRACTOR_FLATNESS_FLOOR))
        floored = flatness_tol(c, tol_m)
        if floored > float(tol_m):
            floor_note = (' The tolerance was raised from %.3f mm to %.3f mm by EXTRACTOR_FLATNESS_FLOOR = %g cells: surface '
                          'nets puts each vertex at the mean of its cell\'s edge crossings, so a perfectly flat plane measures '
                          '%.2f cells and can never measure zero at any cell size.'
                          % (1000 * tol_m, 1000 * floored, EXTRACTOR_FLATNESS_FLOOR, EXTRACTOR_FLATNESS_FLOOR))
        tol_m = floored
    cells = (lambda v: ('%.2f cells' % (v / c)) if c > 0 else 'cells: h not given')
    _edge = edge1.verdict(achieved_m, declared_m, tol_m)
    if _edge == 'OUTSIDE':
        raise PreconditionError(
            '%s: DECLARED %.3f mm (%s) but MEASURED %.3f mm (%s), a difference of %+.3f mm (%s) against a tolerance of '
            '%.3f mm. The declared dimension is a claim about the build and this build does not support it: either the '
            'construction is wrong or the field is not a distance where the dimension was declared (|grad| != 1 gives a '
            'short wall at a cove: measured 6.53 mm for a declared 10.00 mm). Measure, do not declare.'
            % (name, 1000 * declared_m, cells(declared_m), 1000 * achieved_m, cells(achieved_m), 1000 * diff, cells(abs(diff)),
               1000 * tol_m) + floor_note)
    _MEASURED[name] = dict(declared_m=float(declared_m), achieved_m=float(achieved_m), tol_m=float(tol_m),
                           h_m=None if h_m is None else float(h_m), cell_m=None if cell_m is None else float(cell_m),
                           flatness=bool(flatness),
                           floor_m=(EXTRACTOR_FLATNESS_FLOOR * c) if flatness else None,
                           at_edge=(_edge == 'AT_THE_EDGE'),
                           edge_line=edge1.line(name, declared_m, achieved_m, tol_m) if _edge == 'AT_THE_EDGE' else None)
    if _edge == 'AT_THE_EDGE':
        # A PASS AT THE EDGE IS THE LEAST A CHECK CAN SAY, so it is printed rather than left for whoever reads _MEASURED.
        print('precond1 AT THE EDGE: ' + edge1.line(name, declared_m, achieved_m, tol_m)
              + '. This passes the stated convention and it is the boundary of what the comparison can resolve: it is not evidence of'
                ' margin.', file=__import__('sys').stderr)
    return diff
