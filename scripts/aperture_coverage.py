#!/usr/bin/env python3
"""Aperture as the uncovered part of the front projection - no ray.

A ray fired from the front into the eye hits the socket pocket's back wall and stops, so it cannot find the canthus.
This asks the question the other way round: rasterise the lid skin (faces in front of the pocket wall) onto the xz
plane and read the aperture as the part of the eye box that no lid skin covers. The extent of that region is the
aperture, and its two extreme points are the canthi. The depth threshold is the only free number, so the answer is
printed at three of them and the spread is the error bound.
usage: python3 scripts/aperture_coverage.py [--ears] [--step MM]"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H

V, F = H.head(ears='--ears' in sys.argv)
step = 0.05
for i, a in enumerate(sys.argv):
    if a == '--step':
        step = float(sys.argv[i + 1])
X0, X1, Z0, Z1 = 0.010, 0.052, 0.006, 0.036
nx = int((X1 - X0) / step * 1e3) + 1
nz = int((Z1 - Z0) / step * 1e3) + 1
gx = X0 + np.arange(nx) * step * 1e-3
gz = Z0 + np.arange(nz) * step * 1e-3
GX, GZ = np.meshgrid(gx, gz)

def aperture(thresh):
    cov = np.zeros((nz, nx), bool)
    P = V[F]
    keep = P[:, :, 1].min(1) < thresh
    for t in P[keep]:
        x0, x1 = t[:, 0].min(), t[:, 0].max()
        z0, z1 = t[:, 2].min(), t[:, 2].max()
        i0 = max(0, int((x0 - X0) / step * 1e3)); i1 = min(nx - 1, int((x1 - X0) / step * 1e3) + 1)
        j0 = max(0, int((z0 - Z0) / step * 1e3)); j1 = min(nz - 1, int((z1 - Z0) / step * 1e3) + 1)
        if i1 < i0 or j1 < j0:
            continue
        sx = GX[j0:j1 + 1, i0:i1 + 1]; sz = GZ[j0:j1 + 1, i0:i1 + 1]
        (ax, az), (bx, bz), (cx, cz) = (t[0, 0], t[0, 2]), (t[1, 0], t[1, 2]), (t[2, 0], t[2, 2])
        d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if abs(d) < 1e-18:
            continue
        u = ((bz - cz) * (sx - cx) + (cx - bx) * (sz - cz)) / d
        v = ((cz - az) * (sx - cx) + (ax - cx) * (sz - cz)) / d
        w = 1 - u - v
        cov[j0:j1 + 1, i0:i1 + 1] |= (u >= -1e-9) & (v >= -1e-9) & (w >= -1e-9)
    free = ~cov
    lab = np.zeros_like(free, int); cur = 0; best = (0, 0)
    for j in range(nz):
        for i in range(nx):
            if free[j, i] and lab[j, i] == 0:
                cur += 1; stack = [(j, i)]; lab[j, i] = cur; n = 0
                while stack:
                    a, b = stack.pop(); n += 1
                    for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        p, q = a + da, b + db
                        if 0 <= p < nz and 0 <= q < nx and free[p, q] and lab[p, q] == 0:
                            lab[p, q] = cur; stack.append((p, q))
                if n > best[1]:
                    best = (cur, n)
    m = lab == best[0]
    if not m.any():
        return None
    js, is_ = np.nonzero(m)
    return dict(x0=gx[is_].min(), x1=gx[is_].max(), z0=gz[js].min(), z1=gz[js].max(),
                w=(gx[is_].max() - gx[is_].min()) * 1e3, h=(gz[js].max() - gz[js].min()) * 1e3,
                area=m.sum() * step * step)

print('aperture = uncovered part of the front projection (step %.2f mm); lid skin defined by depth threshold' % step)
print('  target 27.0 x 8.0 mm (adult male palpebral fissure)')
res = {}
for th in (-0.0700, -0.0705, -0.0710):
    r = aperture(th)
    res[th] = r
    if r is None:
        print('  threshold y < %.4f: no free region' % th); continue
    print('  threshold y < %.4f: %.2f x %.2f mm, x %.2f to %.2f, z %.2f to %.2f, area %.1f mm2'
          % (th, r['w'], r['h'], r['x0'] * 1e3, r['x1'] * 1e3, r['z0'] * 1e3, r['z1'] * 1e3, r['area']))
w = [r['w'] for r in res.values() if r]
h = [r['h'] for r in res.values() if r]
if w:
    print('  spread over the three thresholds: width %.2f-%.2f mm, height %.2f-%.2f mm' % (min(w), max(w), min(h), max(h)))
