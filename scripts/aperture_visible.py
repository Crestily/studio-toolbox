#!/usr/bin/env python3
"""The visible opening: how much of the eyeball the skin actually lets through, by depth test on the mesh.

The lid margin is NOT a free edge in this model. The eye slot is carved with a 4.5 mm rim, so the surface runs from
the skin into the pocket and back out as one continuous sheet: scripts/margin_loop.py finds 0 interior boundary edges
at h 0.40 (710 of 710 are the box clip). A loop instrument therefore has nothing to trace, which is the real reason
five of them failed, not the threshold alone. What can be measured with no threshold at all is the thing anyone sees:
rasterise the skin over the (x, z) front window with a z-buffer, put the globe's front surface in front of it, and the
opening is the set of pixels where the ball is in front of the skin. Pixel size is the only free number and it is
printed, with a second, finer raster as the gate.

Prediction, recorded before the run: x extent at or below 25.0 mm, because the globe is 12.5 mm in radius and the
carve slot is 30.6 mm wide, so the BALL caps the visible width and the skin cannot be the limiter; z extent 7-9 mm;
and the result must move less than 0.5 mm between h 0.40 and h 0.20.
Falsifier: x extent above 25.0 mm (then the skin edge is the limiter and the slot, not the ball, defines the opening),
or a change of 0.5 mm or more between cells (then it is cell-limited and not quotable).
usage: python3 scripts/aperture_visible.py H_MM [side] [PIXEL_MM]
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12
import head_masses as H

h = float(sys.argv[1]) * 1e-3
side = int(sys.argv[2]) if len(sys.argv) > 2 else 1
px = (float(sys.argv[3]) if len(sys.argv) > 3 else 0.2) * 1e-3
lo = np.array((0.008 if side > 0 else -0.054, -0.105, 0.004))
hi = np.array((0.054 if side > 0 else -0.008, -0.030, 0.036))
orig = core12.mesh_extract
core12.mesh_extract = lambda f, bmin, bmax, **kw: orig(f, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
V, F = H._head(h, ears=False)
core12.mesh_extract = orig
c = np.array(H.eye_center(side)); R = 0.0125
x0, x1 = (0.012, 0.050) if side > 0 else (-0.050, -0.012)
z0, z1 = 0.008, 0.034
nx, nz = int((x1 - x0) / px), int((z1 - z0) / px)
xs = x0 + (np.arange(nx) + 0.5) * px
zs = z0 + (np.arange(nz) + 0.5) * px
X, Z = np.meshgrid(xs, zs)
zbuf = np.full(X.shape, 1e9)
tri = V[F]
for t in tri:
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
    np.copyto(sub, np.minimum(sub, np.where(m, yy, 1e9)))
d2 = (X - c[0]) ** 2 + (Z - c[2]) ** 2
onsil = d2 < R * R
yb = np.where(onsil, c[1] - np.sqrt(np.maximum(R * R - d2, 0.0)), 1e9)
vis = onsil & (yb < zbuf) & (zbuf < 1e8)
area = vis.sum() * px * px * 1e6
def label(mask):
    lab = np.zeros(mask.shape, int); n = 0
    for j, i in zip(*np.nonzero(mask)):
        if lab[j, i]:
            continue
        n += 1; lab[j, i] = n; stack = [(j, i)]
        while stack:
            a, b = stack.pop()
            for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                y, x = a + da, b + db
                if 0 <= y < mask.shape[0] and 0 <= x < mask.shape[1] and mask[y, x] and not lab[y, x]:
                    lab[y, x] = n; stack.append((y, x))
    return lab, n


if vis.any():
    lab, nlab = label(vis)                                  # ISLANDS MATTER: the ball can poke through a lid and that sliver is a
    sizes = [(lab == k).sum() for k in range(1, nlab + 1)]  # separate visible island, not part of the opening
    main = int(np.argmax(sizes)) + 1
    m = lab == main
    vx = X[m] * 1e3; vz = Z[m] * 1e3
    print('h %.2f mm  eye %+d  raster %.2f mm  verts %d  faces %d' % (h * 1e3, side, px * 1e3, len(V), len(F)))
    print('  visible opening (largest island): x %.2f..%.2f (extent %.2f mm), z %.2f..%.2f (extent %.2f mm), area %.1f mm2, %d px'
          % (vx.min(), vx.max(), vx.max() - vx.min(), vz.min(), vz.max(), vz.max() - vz.min(), m.sum() * px * px * 1e6, m.sum()))
    print('  islands: %d; all-visible extent x %.2f, z %.2f (the whole mask, islands included)'
          % (nlab, (X[vis].max() - X[vis].min()) * 1e3, (Z[vis].max() - Z[vis].min()) * 1e3))
    for k in range(1, nlab + 1):
        if k == main:
            continue
        mm_ = lab == k
        print('    island %d: %d px, area %.2f mm2, x %.2f..%.2f, z %.2f..%.2f'
              % (k, mm_.sum(), mm_.sum() * px * px * 1e6, X[mm_].min() * 1e3, X[mm_].max() * 1e3, Z[mm_].min() * 1e3, Z[mm_].max() * 1e3))
    print('  ball silhouette in the window: %.2f mm wide, %.2f mm tall; slot x half-axis 15.3 mm (30.6 mm wide)'
          % (2 * np.sqrt(R ** 2 - max(0.0, (c[2] - z0)) ** 2) * 1e3 if False else 2 * R * 1e3, 2 * R * 1e3))
else:
    print('h %.2f mm  eye %+d: no visible ball pixels' % (h * 1e3, side))
