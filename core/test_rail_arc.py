"""THE RAIL'S ARC ACCESSOR, AND THE INDEX-BASED ONE IT REPLACES.

rail1.catmull(pts, n) divides n over the curve's SEGMENTS, so an index fraction i/n is a different point for every n. Measured on four
control points: index fraction 0.75 sits 0.126 m apart between n=300 and n=20001, while 0.5 agrees to 0.001 m. Every consumer that
interpolates the rail by index therefore depends on how finely somebody else sampled it - a parameter that is not a parameter.

rail1.at_arc(pts, u, n) maps u through ARC LENGTH instead, so u = 0.75 is three quarters of the way along the curve for any n. The pin
asserts both halves: the two accessors agree on arc position at a stated tolerance across several n, AND the index-based one is shown
to be the one that moves. A deprecation without a pin is a comment.

Measured, 2026-12-05, four control points, total length 45.5039 m:
  at_arc   n=300 vs n=20001   worst over u in {0.1, 0.25, 0.5, 0.75, 0.9}   0.00032 m
  at_arc   n=1200 vs n=20001  worst over the same u                         0.00002 m
  index    n=300 vs n=20001   at u = 0.75                                   0.126 m
The tolerances below are set from those numbers with their margin stated: 3e-4 for n=1200 is 19x its measured 0.000016 m, 1e-3 for
n=300 is 3.2x its 0.00032 m, so a real regression fails and floating point does not.

Run it with --prove to check the pin itself: it re-runs all three assertions against a deliberately broken rail1 (at_arc replaced by
the index mapping; catmull made n-independent, the change the deprecation forbids) and requires each to fire.
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import rail1 as R

PTS = [(0.0, 0.0, 0.0), (10.0, 4.0, 1.0), (25.0, -3.0, 2.0), (40.0, 6.0, 3.0)]
US = (0.1, 0.25, 0.5, 0.75, 0.9)


def _by_index(P, u):
    return P[min(len(P) - 1, int(round(u * (len(P) - 1))))]


def pin():
    """Every assertion, in order. Returns the numbers it measured, so --prove and a human read the same run."""
    ref = {u: R.at_arc(PTS, u, 20001) for u in US}
    worst_fine, worst_coarse = 0.0, 0.0
    for u in US:
        worst_fine = max(worst_fine, float(np.linalg.norm(R.at_arc(PTS, u, 1200) - ref[u])))
        worst_coarse = max(worst_coarse, float(np.linalg.norm(R.at_arc(PTS, u, 300) - ref[u])))
    print('arc accessor across n: n=1200 worst %.6f m, n=300 worst %.6f m' % (worst_fine, worst_coarse))
    assert worst_fine < 3e-4, 'at_arc moved with n between 1200 and 20001 by %.6f m' % worst_fine
    assert worst_coarse < 1e-3, 'at_arc moved with n between 300 and 20001 by %.6f m' % worst_coarse

    # THE OTHER HALF: the index-based mapping is the one that moves, and by enough to matter. Without this the pin would pass on a rail
    # whose two accessors both ignored the sampling and both happened to agree.
    #
    # The threshold is 0.05 m and it is chosen against a MEASURED floor, not a feeling: with catmull replaced by an n-independent sampler
    # (the change the deprecation forbids) the index gap still shows 0.038 m at n=300, because index 0.75 rounds to sample 224 of 299 and
    # that is 0.00084 of the length. The defect itself shows 0.126 m. 0.05 sits between the two, so the assertion separates them; both
    # numbers come from --prove, which runs all three cases.
    A, B = R.catmull(PTS, 300), R.catmull(PTS, 20001)
    gap_index = float(np.linalg.norm(_by_index(A, 0.75) - _by_index(B, 0.75)))
    gap_arc = float(np.linalg.norm(R.at_arc(PTS, 0.75, 300) - R.at_arc(PTS, 0.75, 20001)))
    print('at u=0.75: index-based gap %.4f m, arc-based gap %.6f m' % (gap_index, gap_arc))
    assert gap_index > 0.05, ('the index-based mapping did NOT move (%.4f m): either catmull changed its parameterization - which is the '
                              'thing deprecation forbids - or this pin is no longer testing what it says' % gap_index)
    assert gap_arc < 1e-3, 'the arc-based gap at 0.75 is %.6f m, not the sub-millimetre it is supposed to be' % gap_arc

    # THE ENDS ARE THE ENDS, and u is clamped: a caller that overshoots gets the end of the rail, not a nan and not an extrapolation.
    e0, e1 = R.at_arc(PTS, 0.0), R.at_arc(PTS, 1.0)
    assert float(np.linalg.norm(e0 - np.asarray(PTS[0], float))) < 1e-9, 'u=0 is not the first control point'
    assert float(np.linalg.norm(e1 - np.asarray(PTS[-1], float))) < 1e-9, 'u=1 is not the last control point'
    assert float(np.linalg.norm(R.at_arc(PTS, -3.0) - e0)) < 1e-12, 'u below 0 is not clamped'
    assert float(np.linalg.norm(R.at_arc(PTS, 7.0) - e1)) < 1e-12, 'u above 1 is not clamped'

    # MONOTONE IN ARC LENGTH: consecutive samples along u are the arc steps they claim to be, and they sum to the curve's length.
    s, _P = R.arc_table(PTS, 4000)
    total = float(s[-1])
    steps = [float(np.linalg.norm(R.at_arc(PTS, (i + 1) / 20.0, 4000) - R.at_arc(PTS, i / 20.0, 4000))) for i in range(20)]
    # A CHORD IS SHORTER THAN ITS ARC, so the sum of the twenty chords must sit just BELOW the curve length and never above it: the gap
    # is the curvature the chords cut off, and 1 per cent of a 45 m rail is 0.45 m against a measured 0.054 m.
    assert 0.0 <= total - sum(steps) < 0.01 * total, ('twenty equal-u chords sum to %.4f m against a curve length of %.4f m: a chord sum '
                                                      'above the length means u is not being mapped through arc length'
                                                      % (sum(steps), total))
    evenness = max(steps) / max(1e-12, min(steps))
    assert evenness < 4.0, ('the arc steps along equal u are not even: max/min = %.2f, so u is not being mapped through arc length'
                            % evenness)
    return dict(fine=worst_fine, coarse=worst_coarse, gap_index=gap_index, gap_arc=gap_arc, total=total, evenness=evenness)


def _prove():
    """DOES THE PIN ACTUALLY FIRE? Two broken rails, each of which the pin names, and the real one. A pin whose assertion has never
    executed is not a pin."""
    real_arc, real_catmull = R.at_arc, R.catmull

    def _index_arc(pts, u, n=4096):
        P = real_catmull(pts, n)
        return np.asarray(_by_index(P, min(1.0, max(0.0, float(u)))), float)

    def _fixed_catmull(pts, n=200):
        P = real_catmull(pts, 20001)
        s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        us = np.linspace(0.0, 1.0, n)
        return np.stack([np.interp(us * s[-1], s, P[:, k]) for k in range(P.shape[1])], axis=1)

    def _run(label, expect):
        try:
            pin()
        except AssertionError as e:
            ok = expect in str(e)
            print('%-26s FIRED %s: %s' % (label, 'as intended' if ok else 'WRONG ASSERTION', str(e)[:130]))
            return ok
        print('%-26s DID NOT FIRE - this pin would pass on the defect it names' % label)
        return False

    caught = 0
    try:
        R.at_arc = _index_arc
        caught += _run('at_arc = index mapping', 'at_arc moved with n')
        R.at_arc = real_arc
        R.catmull = _fixed_catmull
        caught += _run('catmull = n-independent', 'the index-based mapping did NOT move')
    finally:
        R.at_arc, R.catmull = real_arc, real_catmull
    n = pin()
    print('unbroken rail              PASSES (index gap %.4f m, arc gap %.6f m)' % (n['gap_index'], n['gap_arc']))
    ok = caught == 2
    print('RAIL PIN PROOF %s - %d of 2 failure modes caught, unbroken rail still passes' % ('PASS' if ok else 'FAIL', caught))
    return 0 if ok else 1


if __name__ == '__main__':
    if '--prove' in sys.argv:
        sys.exit(_prove())
    n = pin()
    print('RAIL ARC PASS - %d u values across three n, ends clamped, steps even to %.2fx' % (len(US), n['evenness']))
