"""Planar section of a mesh as a line drawing: every triangle crossing the plane contributes a segment, so the
section is exact, not a band of nearby vertices. General: any axis, any value.
usage: python3 scripts/section_plot.py OUT.png AXIS VALUE_MM [XMIN XMAX ZMIN ZMAX]  (AXIS x|y|z, extents in mm, the
two in-plane axes are the other two in order x,y,z). Example, a section through the eye: axis x, value 31.
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import head_masses as H
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

out, axis, val = sys.argv[1], sys.argv[2], float(sys.argv[3]) / 1e3
V, F = H.head(ears=False)
V = V * 1e3
a = {'x': 0, 'y': 1, 'z': 2}[axis]
i, j = [k for k in range(3) if k != a]
P = V[F]
d = P[:, :, a] - val * 1e3
seg = []
for e0, e1 in ((0, 1), (1, 2), (2, 0)):
    cross = (d[:, e0] * d[:, e1] < 0)
    if not cross.any(): continue
    t = (d[cross, e0] / (d[cross, e0] - d[cross, e1]))[:, None]
    seg.append(P[cross, e0][:, [i, j]] + t * (P[cross, e1][:, [i, j]] - P[cross, e0][:, [i, j]]))
fig, ax = plt.subplots(figsize=(7, 7))
ax.add_collection(LineCollection(seg, colors='k', linewidths=0.6))
lo = min(s[:, 0].min() for s in seg); hi = max(s[:, 0].max() for s in seg)
lo2 = min(s[:, 1].min() for s in seg); hi2 = max(s[:, 1].max() for s in seg)
ax.set_xlim(lo - 5, hi + 5); ax.set_ylim(lo2 - 5, hi2 + 5); ax.set_aspect('equal')
ax.set_xlabel('xyz'[i] + ' (mm)'); ax.set_ylabel('xyz'[j] + ' (mm)')
ax.set_title('section %s = %.1f mm' % (axis, val * 1e3)); ax.grid(alpha=0.25)
fig.tight_layout(); fig.savefig(out, dpi=110); print('saved', out, 'segments', sum(len(s) for s in seg))
