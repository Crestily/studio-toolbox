"""window1: a metric computed over a window must report what fraction of its population belongs to the feature.

Three measured precedents in one night, from three agents, all the same defect: a count taken over a window and
quoted as if the window were the whole story.
  1. coverage denominator collapsed to a 2.26 m argmax normal and would have printed 510 per cent coverage.
  2. a stair azimuth window missed each ring's crown after the mesh was resampled by arc length: 0.8810 m against
     a true 0.8996 m, uniform and wrong.
  3. a horse head-neck crease window held 72 of 106 creases on the head's own dorsal surface and 34 on the ears,
     with only 20 within 3 cells of the intersection curve. The conclusion drawn from it ("the collar beats the
     blend") was withdrawn. "20 of 106" would have stopped it being drawn.

  window(points, centre, radius, label)   points within radius; returns idx, n, total, fraction and a printed line
  window_mask(keep, label, total)         same for an existing boolean selection
  fraction_line(n, total, label)          the one sentence to print beside any count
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
