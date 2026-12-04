#!/usr/bin/env python3
"""Planar section of a mesh as ordered closed loops, not a heap of loose segments.

Every triangle crossing the plane contributes one segment; the segments are then paired through shared
crossing points and walked into polylines, so each contour comes out as one closed loop with its own
orientation. Outer loops are drawn heavy, inner loops (aperture, mouth slit, ear canal) thin and coloured,
so a section through a closed volume reads as surfaces rather than line spam.

usage: python3 scripts/section_plot.py OUT.png AXIS VALUE_MM [--globes] [--ears] [XMIN XMAX YMIN YMAX]
  AXIS x|y|z, VALUE in mm, the two in-plane axes are the other two in x,y,z order.
  --globes also sections the two eyeballs (from scenes/eyes.py) in a second colour.
  --ears uses the mesh with ears (default: no ears).
examples:  axis x value 31 (a sagittal cut through one eye),  axis z value -40 (a coronal cut through the mouth).
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import head_masses as H
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

out, axis, val = sys.argv[1], sys.argv[2], float(sys.argv[3])
GLOBES = '--globes' in sys.argv
EARS = '--ears' in sys.argv
num = [float(x) for x in sys.argv[4:] if not x.startswith('--')]
a = {'x': 0, 'y': 1, 'z': 2}[axis]
i, j = [k for k in range(3) if k != a]


def loops(V, F, plane_mm):
    """Crossing points paired through shared points, walked into ordered loops (mm, in-plane axes)."""
    P = V[F] * 1e3                                   # (n,3,3) mm
    d = P[:, :, a] - plane_mm
    pts, key = [], {}
    def pid(x, y):
        k = (round(x, 5), round(y, 5))
        if k not in key:
            key[k] = len(pts); pts.append(k)
        return key[k]
    edges = []
    for e0, e1 in ((0, 1), (1, 2), (2, 0)):
        cr = d[:, e0] * d[:, e1] < 0
        if not cr.any():
            continue
        t = (d[cr, e0] / (d[cr, e0] - d[cr, e1]))[:, None]
        q = P[cr, e0][:, [i, j]] + t * (P[cr, e1][:, [i, j]] - P[cr, e0][:, [i, j]])
        edges.append(q)
    if not edges:
        return []
    Q = np.vstack(edges)
    # pair consecutive crossings that come from the same triangle: recompute per triangle instead
    P2 = P
    tri_pts = []
    for f in range(len(P2)):
        d3 = d[f]
        if not (d3.min() < 0 < d3.max()):
            continue
        hit = []
        for e0, e1 in ((0, 1), (1, 2), (2, 0)):
            if d3[e0] * d3[e1] < 0:
                t = d3[e0] / (d3[e0] - d3[e1])
                p = P2[f, e0, [i, j]] + t * (P2[f, e1, [i, j]] - P2[f, e0, [i, j]])
                hit.append((pid(p[0], p[1]), p))
        if len(hit) == 2:
            tri_pts.append((hit[0][0], hit[1][0]))
    adj = {}
    for u, v in tri_pts:
        adj.setdefault(u, []).append(v); adj.setdefault(v, []).append(u)
    P3 = np.array(pts)
    seen = set(); out_loops = []
    for u0 in adj:
        if u0 in seen:
            continue
        loop = [u0]; seen.add(u0); prev = None; cur = u0
        while True:
            nxt = [w for w in adj[cur] if w != prev and (w not in seen or w == u0)]
            if not nxt:
                break
            w = nxt[0]
            if w == u0:
                loop.append(u0); break
            loop.append(w); seen.add(w); prev, cur = cur, w
        if len(loop) > 3:
            out_loops.append(P3[loop])
    return out_loops


fig, ax = plt.subplots(figsize=(7.4, 7.4))
V, F = H.head(ears=EARS)
L = loops(V, F, val)
segs, widths, cols = [], [], []
for lp in L:
    area = 0.5 * abs(np.dot(lp[:-1, 0], lp[1:, 1]) - np.dot(lp[1:, 0], lp[:-1, 1]))
    segs.append(lp); widths.append(1.6 if area > 25 else 0.7); cols.append('k')
if GLOBES:
    import eyes as E
    for s in (1, -1):
        gv, gf, _ = E.eyeball(H.eye_center(s), H.EYE_R, level=4)
        for lp in loops(gv, gf, val):
            segs.append(lp); widths.append(1.1); cols.append('tab:red')
for k in range(len(segs)):
    ax.add_collection(LineCollection([segs[k]], colors=cols[k], linewidths=widths[k]))
allp = np.vstack(segs)
if len(num) == 4:
    ax.set_xlim(num[0], num[1]); ax.set_ylim(num[2], num[3])
else:
    ax.set_xlim(allp[:, 0].min() - 5, allp[:, 0].max() + 5)
    ax.set_ylim(allp[:, 1].min() - 5, allp[:, 1].max() + 5)
ax.set_aspect('equal'); ax.grid(alpha=0.25)
ax.set_xlabel('xyz'[i] + ' (mm)'); ax.set_ylabel('xyz'[j] + ' (mm)')
ax.set_title('section %s = %.1f mm  (%d loops%s)' % (axis, val, len(segs), ', globes red' if GLOBES else ''))
fig.tight_layout(); fig.savefig(out, dpi=115)
print('saved', out, 'loops', len(segs), 'largest area mm2 %.1f' % max(0.5 * abs(np.dot(lp[:-1, 0], lp[1:, 1]) - np.dot(lp[1:, 0], lp[:-1, 1])) for lp in segs))
