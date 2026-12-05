#!/usr/bin/env python3
"""The lid-edge opening: the skin's own aperture, measured where the surface turns away from the viewer.

aperture_visible.py measures the BALL's visible silhouette, 24.90 x 9.40 mm, and that is capped by the globe at 25.0 mm,
so it is not the palpebral fissure: the fissure is a lid-edge measurement and the canthi lie beyond the ball. This
measures the skin's opening instead. Front rays rasterised over the (x, z) window with a z-buffer that also keeps the
frontmost FACE, so the normal of the surface actually seen is known per pixel; the opening is where that surface has
turned away from the viewer (normal y above a threshold), i.e. where you are looking into the pocket rather than at
skin. The normal threshold is the one free number and it is printed at three values; the spread across them is the
error bound. Gated by h like every other number here.

Prediction, recorded before the run: x extent 28-31 mm, because the carve slot is 30.6 mm wide and the 4.5 mm rim
pushes the skin's turn outward, not inward; z extent near the 9.40 mm already measured. Falsifier: a spread across the
three thresholds above 1.5 mm, or a change above 0.5 mm between h 0.40 and h 0.20 - either and the number is not
quotable.
usage: python3 scripts/aperture_lidedge.py H_MM [side] [PIXEL_MM]
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12
import head_masses as H

h = float(sys.argv[1]) * 1e-3
side = int(sys.argv[2]) if len(sys.argv) > 2 else 1
px = (float(sys.argv[3]) if len(sys.argv) > 3 else 0.1) * 1e-3
lo = np.array((0.008 if side > 0 else -0.054, -0.105, 0.004))
hi = np.array((0.054 if side > 0 else -0.008, -0.030, 0.036))
orig = core12.mesh_extract
core12.mesh_extract = lambda f, bmin, bmax, **kw: orig(f, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
V, F = H._head(h, ears=False)
core12.mesh_extract = orig
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-30)
x0, x1 = (0.012, 0.050) if side > 0 else (-0.050, -0.012)
z0, z1 = 0.008, 0.034
nx, nz = int((x1 - x0) / px), int((z1 - z0) / px)
X, Z = np.meshgrid(x0 + (np.arange(nx) + 0.5) * px, z0 + (np.arange(nz) + 0.5) * px)
zbuf = np.full(X.shape, 1e9)
fbuf = np.full(X.shape, -1)
for k, t in enumerate(V[F]):
    ax, ay, az = t[0]; bx, by, bz = t[1]; cx_, cy, cz = t[2]
    i0 = max(0, int((min(ax, bx, cx_) - x0) / px) - 1); i1 = min(nx, int((max(ax, bx, cx_) - x0) / px) + 2)
    j0 = max(0, int((min(az, bz, cz) - z0) / px) - 1); j1 = min(nz, int((max(az, bz, cz) - z0) / px) + 2)
    if i1 <= i0 or j1 <= j0:
        continue
    d = (bz - cz) * (ax - cx_) + (cx_ - bx) * (az - cz)
    if abs(d) < 1e-18:
        continue
    sx = X[j0:j1, i0:i1]; sz = Z[j0:j1, i0:i1]
    l1 = ((bz - cz) * (sx - cx_) + (cx_ - bx) * (sz - cz)) / d
    l2 = ((cz - az) * (sx - cx_) + (ax - cx_) * (sz - cz)) / d
    l3 = 1.0 - l1 - l2
    m = (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
    if not m.any():
        continue
    yy = l1 * ay + l2 * by + l3 * cy
    sub = zbuf[j0:j1, i0:i1]
    win = m & (yy < sub)
    sub[win] = yy[win]
    fbuf[j0:j1, i0:i1][win] = k
print('h %.2f mm  eye %+d  raster %.2f mm  verts %d  faces %d' % (h * 1e3, side, px * 1e3, len(V), len(F)))
for thr in (-0.7, -0.5, -0.3):
    m = (fbuf >= 0) & (fn[np.maximum(fbuf, 0), 1] > thr)
    if not m.any():
        print('  normal y > %.1f: nothing' % thr); continue
    vx = X[m] * 1e3; vz = Z[m] * 1e3
    print('  normal y > %.1f: x %.2f..%.2f (extent %.2f mm), z %.2f..%.2f (extent %.2f mm), area %.1f mm2, %d px'
          % (thr, vx.min(), vx.max(), vx.max() - vx.min(), vz.min(), vz.max(), vz.max() - vz.min(), m.sum() * px * px * 1e6, m.sum()))
