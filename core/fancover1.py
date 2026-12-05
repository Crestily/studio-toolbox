"""FAN COVERAGE PROBE: the view-independent gate. Blades projected onto the fan's own plane;

A PROBE, kept in the tree because the evidence for retiring a gate must not live in /tmp.
Run from the repo root: python3 core/fancover1.py (EH=0.013 for the eagle's cell).
"""
import sys
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
import scenes.eagle as E
from scipy import ndimage
# THE PIXEL IS A PARAMETER, because a claim carries its floor: 0.4 mm/px has a 0.16 mm2 floor, 0.1 mm/px has 0.01.
PXM = float(os.environ.get('FPXM', '0.4')) * 1e-3

def plane_of(rects):
    p0 = np.array(E.TAIL_BASE)
    p1 = np.array([-0.410, 0.0, 0.108]); p1 = p0 + (p1 - p0) * E.TAIL_SCALE
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    up = np.array([0.0, 0.0, 1.0])
    lat = np.cross(up, ax); lat /= np.linalg.norm(lat)
    wid = up - (up @ ax) * ax; wid /= np.linalg.norm(wid)
    ax = ax * np.cos(np.radians(E.TAIL_DROOP)) + wid * (-np.sin(np.radians(E.TAIL_DROOP)))
    ax /= np.linalg.norm(ax)
    return ax, lat, np.cross(ax, lat)

def coverage(rects, ax, lat):
    allV = np.vstack([V for V, F in rects])
    u = allV @ ax; v = allV @ lat
    u0 = u.min() - 0.008; v0 = v.min() - 0.008; s = 1 / PXM
    W = int(np.ceil((u.max() + 0.008 - u0) * s)) + 1; H = int(np.ceil((v.max() + 0.008 - v0) * s)) + 1
    mask = np.zeros((H, W), bool); off = 0
    for V, F in rects:
        n = len(V); px = (u[off:off + n] - u0) * s; py = (v[off:off + n] - v0) * s; off += n
        for t in F:
            xs = np.array([px[t[0]], px[t[1]], px[t[2]]]); ys = np.array([py[t[0]], py[t[1]], py[t[2]]])
            xmin = max(int(np.floor(xs.min())), 0); xmax = min(int(np.ceil(xs.max())), W - 1)
            ymin = max(int(np.floor(ys.min())), 0); ymax = min(int(np.ceil(ys.max())), H - 1)
            if xmax < xmin or ymax < ymin: continue
            gx, gy = np.meshgrid(np.arange(xmin, xmax + 1) + .5, np.arange(ymin, ymax + 1) + .5)
            d00 = (xs[1] - xs[0]) * (ys[2] - ys[0]) - (ys[1] - ys[0]) * (xs[2] - xs[0])
            if abs(d00) < 1e-12: continue
            w1 = ((gx - xs[0]) * (ys[2] - ys[0]) - (gy - ys[0]) * (xs[2] - xs[0])) / d00
            w2 = ((xs[1] - xs[0]) * (gy - ys[0]) - (ys[1] - ys[0]) * (gx - xs[0])) / d00
            mask[ymin:ymax + 1, xmin:xmax + 1] |= (w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1)
    outline = ndimage.binary_fill_holes(mask)
    unc = outline & ~mask
    return int(mask.sum()), int(outline.sum()), int(unc.sum()), ndimage.label(unc)[1]

rects = E.tail_fan_carrier()
ax, lat, nrm = plane_of(rects)
print('COVERAGE GATE, view-independent: blades projected onto the FAN\'S OWN PLANE, %.1f mm/px (floor = %.2f mm2 per' % (1000 * PXM, 1e6 * PXM ** 2))
print('pixel). Uncovered = inside the fan\'s outline and covered by no blade. Same instrument for both bodies.')
for name, rs in (('the fan as it stands', rects),):
    cov, out, unc, nh = coverage(rs, ax, lat)
    print('%-22s covered %7d px = %8.1f mm2   outline %7d px = %8.1f mm2   UNCOVERED %5d px = %6.1f mm2 in %d pieces (%.3f %%)'
          % (name, cov, cov * PXM ** 2 * 1e6, out, out * PXM ** 2 * 1e6, unc, unc * PXM ** 2 * 1e6, nh, 100.0 * unc / max(out, 1)))
# CONTROL: the same blades scaled 1.5x in y about their own centres - neighbours overlap far more than they do now
ctrl = []
for V, F in rects:
    V = np.asarray(V, float).copy()
    yc = 0.5 * (V[:, 1].min() + V[:, 1].max())
    V[:, 1] = yc + (V[:, 1] - yc) * 1.5
    ctrl.append((V, F))
cov, out, unc, nh = coverage(ctrl, ax, lat)
print('%-22s covered %7d px = %8.1f mm2   outline %7d px = %8.1f mm2   UNCOVERED %5d px = %6.1f mm2 in %d pieces (%.3f %%)'
      % ('CONTROL 1.5x wide', cov, cov * PXM ** 2 * 1e6, out, out * PXM ** 2 * 1e6, unc, unc * PXM ** 2 * 1e6, nh, 100.0 * unc / max(out, 1)))
