"""window1: a metric computed over a window must report what fraction of its population belongs to the feature.

Three measured precedents in one night, from three agents, all the same defect: a count taken over a window and
quoted as if the window were the whole story.
  1. coverage denominator collapsed to a 2.26 m argmax normal and would have printed 510 per cent coverage.
  2. a stair azimuth window missed each ring's crown after the mesh was resampled by arc length: 0.8810 m against
     a true 0.8996 m, uniform and wrong.
  3. a horse head-neck crease window held 72 of 106 creases on the head's own dorsal surface and 34 on the ears,
     with only 20 within 3 cells of the intersection curve. The conclusion drawn from it ("the collar beats the
     blend") was withdrawn. "20 of 106" would have stopped it being drawn.
  4. a RANGE, not a count: the chair's back panel spans 25.8 grey levels inside a view that spans 137, and the 137
     was read as if it were about the panel. A range has the same obligation as a count: report the ratio to the
     population under test.

  window(points, centre, radius, label)   points within radius; returns idx, n, total, fraction and a printed line
  window_mask(keep, label, total)         same for an existing boolean selection
  fraction_line(n, total, label)          the one sentence to print beside any count
  range_line(inner, outer, label)         the same sentence for a RANGE measured inside a larger population
  sorted_unique(values)                   deterministic ordering for anything that would otherwise go through a set
                                          (a count that depends on set iteration order disagrees with itself: 112
                                          of 3556 edges against 110 of 3552 for the same config and inputs)

Rule: any metric that counts something inside a window prints fraction_line beside the count.
"""
import numpy as np


def fraction_line(n, total, label='window'):
    """The sentence a windowed count must carry: how many were selected, out of how many, and what share."""
    total = int(total)
    n = int(n)
    share = (100.0 * n / total) if total else float('nan')
    return '%s: %d of %d selected (%.1f%% of the candidate population)' % (label, n, total, share)


def range_line(inner, outer, label='range'):
    """The sentence a windowed RANGE must carry: the inner span, the population's span, and the share.
    Measured case: 25.8 grey levels of a 137-level view is 18.8% of it - quoting the 137 as the panel's own range
    is the fault this line prevents."""
    inner, outer = float(inner), float(outer)
    share = (100.0 * inner / outer) if outer else float('nan')
    return dict(inner=inner, outer=outer, fraction=(inner / outer if outer else float('nan')),
                line='%s: %.4g of %.4g (%.1f%% of the population range)' % (label, inner, outer, share))


def window(points, centre, radius, label='window'):
    """Select points within `radius` of `centre`. Returns dict(idx, n, total, fraction, line)."""
    P = np.asarray(points, float)
    d = np.linalg.norm(P - np.asarray(centre, float), axis=1)
    idx = np.nonzero(d <= float(radius))[0]
    total = len(P)
    return dict(idx=idx, n=len(idx), total=total, fraction=(len(idx) / total if total else float('nan')),
                line=fraction_line(len(idx), total, label))


def window_mask(keep, label='window', total=None):
    """Same report for a boolean selection that already exists. Returns dict(idx, n, total, fraction, line)."""
    keep = np.asarray(keep, bool)
    idx = np.nonzero(keep)[0]
    total = int(total) if total is not None else len(keep)
    return dict(idx=idx, n=len(idx), total=total, fraction=(len(idx) / total if total else float('nan')),
                line=fraction_line(len(idx), total, label))


def sorted_unique(values):
    """Deterministic dedupe: sort first, so counts and tie-breaks do not depend on set iteration order."""
    return sorted(set(values))
