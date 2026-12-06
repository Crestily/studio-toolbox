"""Detail measured where it was edited and where it was not, as TWO numbers - because no topology check can tell the two
apart. Every body in the transfer measurement is SOLID before and after the edit, so bool1.check reads green over a body whose
detail died inside the edited region. This is the check that reads the thing it is supposed to guard.

The two numbers are relative errors of the transferred detail field against the authored band, computed on disjoint vertex sets:
  inside  - within r of the edit's centre: what the edit itself destroyed
  outside - everywhere else: what the projection and the carrier lost with no edit in the way
and the ratio between them, because "detail survived everywhere except where you edited" and "detail survived everywhere" are
different claims and only the two numbers together separate them.

THE LIMITS ARE SET FROM THE MEASURED SPREAD, not chosen for comfort. On the L2 broad band the measured numbers are 0.401 inside
and 0.048 outside, a separation of 8.4x. A body whose detail is genuinely destroyed inside the region reads about 1.0 there.
  INSIDE_LIMIT  0.60  - 1.5x the measured 0.401, and 40 per cent below the 1.0 a total loss gives
  OUTSIDE_LIMIT 0.15  - 3.1x the measured 0.048, and well below the same 1.0
  RATIO_LIMIT   3.0   - against a measured 8.4, so a body that loses detail EVERYWHERE passes neither the outside limit nor
                        this one, and a body that loses it only inside fails on the inside number alone.
WHAT THIS CHECK CANNOT SEE, stated here rather than discovered later: it fires on a loss that is large against the band. A
region that keeps half its amplitude reads 0.5 inside, which is under the 0.60 limit - the check is a guard against detail that
died, not a measure of detail that faded, and the number it prints is the measure.
"""
import numpy as np

import multires1 as MR

INSIDE_LIMIT = 0.60
OUTSIDE_LIMIT = 0.15
RATIO_LIMIT = 3.0


def split(V, detail, band, centre, r):
    """Two numbers on disjoint sets, plus the ratio. `detail` and `band` are per-vertex fields on the SAME vertices V."""
    V = np.asarray(V, float)
    detail = np.asarray(detail, float)
    band = np.asarray(band, float)
    m = np.linalg.norm(V - np.asarray(centre, float), axis=1) < r
    if m.sum() < 3 or (~m).sum() < 3:
        raise ValueError('region holds %d of %d vertices - too few on one side to measure either number' % (int(m.sum()), len(m)))
    si = MR.survival(band[m], detail[m])
    so = MR.survival(band[~m], detail[~m])
    return dict(inside=float(si['rel']), outside=float(so['rel']), corr_in=float(si['corr']), corr_out=float(so['corr']),
                amplitude_in=float(si['amplitude']), amplitude_out=float(so['amplitude']),
                ratio=float(si['rel'] / max(so['rel'], 1e-300)), n_in=int(m.sum()), n_out=int((~m).sum()), mask=m)


def verdict(res):
    """SURVIVED only when the inside number, the outside number and their separation all hold. The failed names are returned,
    so a red line says which of the three failed instead of only that something did."""
    bad = []
    if res['inside'] > INSIDE_LIMIT:
        bad.append('inside %.3f > %.2f' % (res['inside'], INSIDE_LIMIT))
    if res['outside'] > OUTSIDE_LIMIT:
        bad.append('outside %.3f > %.2f' % (res['outside'], OUTSIDE_LIMIT))
    if res['ratio'] < RATIO_LIMIT:
        bad.append('separation %.2fx < %.1fx' % (res['ratio'], RATIO_LIMIT))
    return dict(verdict='SURVIVED' if not bad else 'DETAIL LOST', failed=bad,
                inside=res['inside'], outside=res['outside'], ratio=res['ratio'])
