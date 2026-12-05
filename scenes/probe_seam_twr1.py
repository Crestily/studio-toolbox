"""The module at the seam: how many openings a drum holds, and what module makes every pier equal.

The rule this implements replaced a decision. floor(perimeter / module) chooses the count from the perimeter and then
dumps whatever is left into one seam pier - on this tower that made the seam pier 3.205 m against a 0.600 m normal pier,
a 5.3x defect that reads as an error. The count has to come from FEASIBILITY (can a pier exist at all), and then the
module has to be set so the seam pier equals the normal pier exactly. Then every pier on the drum is identical and the
residue is absorbed by a sub-per-cent change in the module instead of by one visible pier.

  n = largest count with a non-negative pier at the nominal module:   n <= (P - OPEN_W) / MODULE + 1
  m = (P - OPEN_W - PIER) / (n - 1)        so the seam pier equals PIER exactly

Both modes are reported for every drum, because the constant-module mode (nominal module, one closure pier) is the one
that keeps a module a module, and a tool that can only do one of them is a tool with a hidden decision in it.
A drum whose module has to move more than 2 per cent takes the constant-module mode instead, and says so.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
ns = {}
exec(open('/downloads/scenes/probe_module_twr1.py').read().split("print('[module] module")[0], ns)
loop_at = ns['loop_at']
MODULE, OPEN_W, PIER = 3.00, 2.40, 0.60
SEAM_AZ = -141.0          # one azimuth for every drum: the least-visible face, chosen once and applied to all four
TOL = 0.02

print('[seam] rule: n = largest count with a non-negative pier at the %.3f m nominal module, then m = (P - %.3f - %.3f)/(n-1)' % (MODULE, OPEN_W, PIER), flush=True)
print('[seam] one seam azimuth for all four drums: %+.1f deg; each drum\'s walk datum is rotated to put its seam there' % SEAM_AZ, flush=True)
print('[seam] %-7s %9s %4s %9s %9s %8s %9s %8s %s' % ('drum', 'perim m', 'n', 'module m', 'dev %', 'pier m', 'fixed-mode', 'pier m', 'mode'), flush=True)
for Z, nm in ((15, 'drum 1'), (45, 'drum 2'), (75, 'drum 3'), (105, 'drum 4')):
    P = loop_at(float(Z)); sg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
    per = float(sg.sum())
    n = int(np.floor((per - OPEN_W) / MODULE + 1.0 + 1e-9))
    m = (per - OPEN_W - PIER) / (n - 1)
    dev = 100.0 * (m - MODULE) / MODULE
    pier_stretch = per - (n - 1) * m - OPEN_W
    n0 = int(np.floor(per / MODULE))
    pier_fixed = per - (n0 - 1) * MODULE - OPEN_W
    mode = 'stretched module' if abs(dev) <= 100 * TOL else 'constant module, closure pier'
    print('[seam] %-7s %9.3f %4d %9.4f %+8.3f %8.3f %9.3f %8.3f %s' % (nm, per, n, m, dev, pier_stretch, n0, pier_fixed, mode), flush=True)
    # the seam azimuth the walk produces, and the datum rotation that puts it at SEAM_AZ
    c = P.mean(0); az0 = np.degrees(np.arctan2(P[0][1] - c[1], P[0][0] - c[0]))
    arc = np.r_[0, np.cumsum(sg)]; s = (n - 1) * m
    i = np.searchsorted(arc, s, side='right') - 1; t = (s - arc[i]) / max(sg[i], 1e-12)
    pt = P[i] + t * (P[(i + 1) % len(P)] - P[i])
    az = np.degrees(np.arctan2(pt[1] - c[1], pt[0] - c[0]))
    print('[seam]         seam now at %+7.2f deg, datum %+7.2f deg -> rotate the datum by %+7.2f deg to put the seam at %+.1f'
          % (az, az0, (SEAM_AZ - az) % 360.0, SEAM_AZ), flush=True)
