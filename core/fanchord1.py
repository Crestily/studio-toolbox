"""FAN CHORD PROBE: rays inside the fan's footprint, air gap between consecutive surfaces.

A PROBE, kept in the tree because the evidence for retiring a gate must not live in /tmp.
Run from the repo root: python3 core/fanchord1.py (EH=0.013 for the eagle's cell).
"""
import sys
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
import scenes.eagle as E
from scipy import ndimage
PXM = 0.4e-3; STEP = 4
THRESH = 3.0e-3
rects = E.tail_fan_carrier()

def frame(d):
    d = np.asarray(d, float); d /= np.linalg.norm(d)
    up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([0, 1.0, 0])
    right = np.cross(up, d); right /= np.linalg.norm(right); up2 = np.cross(d, right)
    return right, up2

def footprint(allV, right, up2, z):
    u = allV @ right; v = allV @ up2
    u0 = u.min() - 0.008; v0 = v.min() - 0.008
    s = 1 / PXM
    W = int(np.ceil((u.max() + 0.008 - u0) * s)) + 1; H = int(np.ceil((v.max() + 0.008 - v0) * s)) + 1
    return u0, v0, W, H

def cast(d):
    d = np.asarray(d, float); d /= np.linalg.norm(d)
    right, up2 = frame(d)
    allV = np.vstack([V for V, F in rects])
    # TRIANGLES IN THE VIEW FRAME, not in world: the ray origins are frame coordinates, and mixing the two was why
    # every ray missed. A point's frame coordinates are (P.right, P.up2, P.(-d)).
    def to_frame(V):
        V = np.asarray(V, float)
        return np.stack([V @ right, V @ up2, V @ (-d)], 1)
    T = np.vstack([to_frame(V)[np.asarray(F, int)] for V, F in rects])
    u0, v0, W, H = footprint(allV, right, up2, None)
    # the fan's own projected mask, at 0.4 mm/px, to restrict rays to its footprint
    u = allV @ right; v = allV @ up2; w = allV @ (-d)
    s = 1 / PXM
    mask = np.zeros((H, W), bool)
    off = 0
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
    foot = ndimage.binary_fill_holes(mask)
    ys, xs = np.where(foot[::STEP, ::STEP])
    ys = ys * STEP; xs = xs * STEP
    U = xs / s + u0; Vv = ys / s + v0
    o = np.stack([U, Vv, np.full_like(U, w.min() - 0.05)], 1)
    A, B, C = T[:, 0, :], T[:, 1, :], T[:, 2, :]
    e1, e2 = B - A, C - A
    dv = np.array([0.0, 0.0, 1.0])
    h = np.cross(dv[None, :], e2); a = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(a) > 1e-14
    A, e1, e2, h, a = A[ok], e1[ok], e2[ok], h[ok], a[ok]
    inv = 1.0 / a
    gap = np.full(len(o), np.nan)
    for st in range(0, len(o), 400):
        oo = o[st:st + 400]
        sA = oo[:, None, :] - A[None, :, :]
        uu = np.einsum('ijk,jk->ij', sA, h) * inv
        q = np.cross(sA, e1[None, :, :])
        vv = np.einsum('ijk,k->ij', q, dv) * inv
        tt = np.einsum('ijk,jk->ij', q, e2) * inv
        hit = (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (tt > 0)
        tt = np.where(hit, tt, np.nan)
        ts = np.sort(tt, axis=1)
        with np.errstate(invalid='ignore'):
            g = np.nanmax(np.diff(ts, axis=1), axis=1)
        gap[st:st + 400] = g
    return len(o), int(np.isnan(gap).sum()), gap[~np.isnan(gap)]

print('CHORD GATE v2: rays cast only INSIDE the fan\'s own projected footprint (0.4 mm/px mask, every 4th pixel =')
print('1.6 mm spacing). Air gap = largest distance between consecutive surfaces along the ray. Floor = %.1f mm' % (PXM * 1000))
print('(one pixel). Threshold fixed before any change: %.1f mm.' % (THRESH * 1000))
for lab, d in (('side', (0, -1, 0)), ('top', (0, 0, -1)), ('front', (1, 0, 0)), ('three-quarter', (1, -1, -0.45))):
    n, miss, g = cast(d)
    print('%-14s rays in footprint %6d   see-through (no surface) %6d = %5.1f %%' % (lab, n, miss, 100.0 * miss / n))
    if len(g):
        print('               air gap: median %5.2f  p90 %5.2f  max %5.2f mm  |  over %.1f mm: %d rays (%.1f %%)'
              % (1000 * np.median(g), 1000 * np.percentile(g, 90), 1000 * g.max(), THRESH * 1000,
                 int((g > THRESH).sum()), 100.0 * (g > THRESH).mean()))
