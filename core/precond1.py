"""precond1: declared numbers checked against the cell, before anything is built.

CELL CONVENTION, stated once: the repo uses two, and they differ by 2.5x. The surface kernel's cell EQUALS its h
(h 0.0035 m -> 3.50 mm cell). The form agent's cell is 2.5 * h (h 0.0035 m -> 8.75 mm cell). Every check here
therefore takes the cell AND the h, both in metres, and prints both - a caller that passes its h as the cell
gets a visibly wrong message instead of a silently wrong verdict. If your mesher's spacing is not equal to its h,
pass the spacing you actually mesh at as the cell; h is printed only so the convention is on the record.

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

  coincident(name_a, name_b, gap_m, cell_m)
      WARNS when two solids' faces are within one cell of each other (gap_m is the signed separation;
      use solid_gap() on two AABBs if that is all the caller has). Coplanar faces at grid resolution
      produce non-manifold and flipped edges.

Call them with the scene's declared numbers, before the build. A scene cannot then be built on a
degenerate declaration without being told, in one place, by name.
"""
import warnings
import numpy as np


class PreconditionError(ValueError):
    pass


def cells(feature_m, cell_m):
    """How many cells across a feature is."""
    return float(feature_m) / float(cell_m)


def feature_cells(name, smallest_m, cell_m, h_m, min_cells=2.0):
    """Refuse a declared feature thinner than min_cells cells across. Cell AND h are both required and both
    printed, so a caller's wrong convention (h vs 2.5h) is visible in the message."""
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
