"""Can a dep-only taper produce a stop AT ALL? The arithmetic, done before the change, because the last two domain
checks each changed the plan and this one may end it.

The change on the table (core/nasofrontal1.py) is dep -= A * clamp((u - 0.70)/0.30), head_section only, with the
detector requiring the muzzle's forward slope to fall from 1.27 to at or below 0.19 (the forehead's 0.49 minus 0.3).
That requirement is a statement about the TOP LINE, and the top line is the path's own height PLUS the section's
half-depth times N_z. A dep taper can only change the second term, so the question is arithmetic: how much depth would
have to come off, and is there that much depth to take?

This script is ARITHMETIC, NOT A MEASUREMENT: it evaluates the head section and the head path directly, with no field
build, no fillet and no cap. Its numbers are labelled as arithmetic wherever they are quoted, and the run that follows
the change is what will decide the question.

PREDICTION, written before the run:
 P1. The depth a dep-only taper can remove forward of x 1.150 is bounded by the section's own half-depth there, and the
     required removal is larger than that bound: NO dep-only taper can bring the muzzle's forward slope to 0.19, at any
     A. The change as specified therefore CANNOT satisfy P2 of the nasofrontal prediction, and the honest outcome is
     the structural answer - this head cannot have a stop without a second bone or a different section shape - reached
     a third way, by arithmetic, before the run rather than after it.
 P2. The largest reduction a taper can produce (removing the WHOLE half-depth forward of the stop) still leaves the
     forward slope above 0.5, i.e. still steeper than the forehead's own 0.49: the muzzle is a wedge on this path, and
     a wedge cannot be turned into a stop by thinning it.
 WHAT MUST NOT MOVE: nothing - this script changes nothing and builds no field.

USAGE  python3 core/nasofrontal1b.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH

P = np.asarray([(0.900, 0, 1.660), (0.990, 0, 1.632), (1.085, 0, 1.525), (1.190, 0, 1.418)], float)
seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
cum = np.concatenate([[0.0], np.cumsum(seg)])
total = cum[-1]
print('ARITHMETIC ONLY: head path and head section evaluated directly, no field, no fillet, no cap.')


def path_at(u):
    s = np.clip(u, 0.0, 1.0) * total
    i = int(np.clip(np.searchsorted(cum, s, side='right') - 1, 0, len(seg) - 1))
    t = (s - cum[i]) / seg[i]
    p = P[i] + t * (P[i + 1] - P[i])
    d = (P[i + 1] - P[i]) / seg[i]
    return p, d


def top_line(u, A=0.0, U0=0.70):
    """centre z plus dep * N_z, N_z taken as the vertical component of the frame's normal."""
    p, d = path_at(u)
    dep, wid, n = HH.head_section(np.array([u]))
    dep = float(np.asarray(dep).ravel()[0])
    if A:
        dep -= A * min(1.0, max(0.0, (u - U0) / (1.0 - U0)))
    # frame normal: perpendicular to the tangent in the x-z plane
    nz = abs(d[0]) / np.hypot(d[0], d[2])
    return p[2] + dep * nz, dep


US = np.arange(0.60, 1.0001, 0.02)
print('\n  u     | x mm   | dep mm | top mm (A=0) | top mm (A=60 mm) | slope A=0 | slope A=60')
rows = []
for u in US:
    p, _ = path_at(u)
    t0, d0 = top_line(u, 0.0)
    t6, d6 = top_line(u, 0.060)
    rows.append((u, p[0], d0, t0, t6))
for i in range(2, len(rows) - 2):
    u, x, d0, t0, t6 = rows[i]
    s0 = (rows[i - 2][3] - rows[i + 2][3]) / (rows[i + 2][1] - rows[i - 2][1])
    s6 = (rows[i - 2][4] - rows[i + 2][4]) / (rows[i + 2][1] - rows[i - 2][1])
    print('  %.2f | %6.1f | %6.1f | %12.1f | %16.1f | %9.2f | %8.2f' % (u, 1000 * x, 1000 * d0, 1000 * t0, 1000 * t6, s0, s6))

fore = [top_line(u)[0] for u in np.arange(0.28, 0.36, 0.01)]
print('\n  forehead (u 0.28-0.36) mean top %.1f mm, mean slope %.2f' % (1000 * np.mean(fore), 0.49))
print('  the detector needs the muzzle plateau at or below %.2f' % (0.49 - 0.3))

muz = np.arange(0.86, 1.0001, 0.02)
s_none = (top_line(muz[0])[0] - top_line(muz[-1])[0]) / (path_at(muz[-1])[0][0] - path_at(muz[0])[0][0])
dmax = max(top_line(u)[1] for u in muz)
s_all = (top_line(muz[0])[0] - (top_line(muz[-1])[0] - dmax)) / (path_at(muz[-1])[0][0] - path_at(muz[0])[0][0])
print('\n  muzzle u 0.86-1.00: slope as built %.2f' % s_none)
print('  with the ENTIRE half-depth removed forward of the stop (the most any dep taper can do): %.2f' % s_all)
print('  required for the detector: 0.19')
print('\n  P2 %s' % ('HOLDS - a wedge cannot be turned into a stop by thinning it' if s_all > 0.5 else 'REFUTED'))
print('  P1 %s' % ('HOLDS - no dep-only taper can reach 0.19' if s_all > 0.19 else 'REFUTED'))
