#!/usr/bin/env python3
"""Aperture from a front normal buffer: the axis-facing band around the eye, at the pixel rule.

The lid margin is the free edge where the lid's underside meets its outer skin. The underside is the only surface
around the eye whose normal faces the eye axis, so in a front normal buffer the aperture's outline is the outer
boundary of the connected axis-facing band. Depth is resolved by a z-buffer, so nothing is sampled at vertex spacing
and no ray is fired into the pocket. The one free number is the radius bound that stops the fill running into the
nose's side wall; the answer is printed at three of them.
usage: python3 scripts/aperture_normalbuf.py [--ears] [--step MM]"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H

V, F = H.head(ears='--ears' in sys.argv)
step = 0.05
for i, a in enumerate(sys.argv):
    if a == '--step':
        step = float(sys.argv[i + 1])
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-30)
X0, X1, Z0, Z1 = 0.012, 0.050, 0.008, 0.034
nx = int((X1 - X0) / step * 1e3) + 1
nz = int((Z1 - Z0) / step * 1e3) + 1
gx = X0 + np.arange(nx) * step * 1e-3
gz = Z0 + np.arange(nz) * step * 1e-3
GX, GZ = np.meshgrid(gx, gz)
depth = np.full((nz, nx), np.inf)
fid = np.full((nz, nx), -1, int)
P = V[F]
sel = np.nonzero((P[:, :, 0].min(1) < X1) & (P[:, :, 0].max(1) > X0) &
                 (P[:, :, 2].min(1) < Z1) & (P[:, :, 2].max(1) > Z0))[0]
for k in sel:
    t = P[k]
    i0 = max(0, int((t[:, 0].min() - X0) / step * 1e3)); i1 = min(nx - 1, int((t[:, 0].max() - X0) / step * 1e3) + 1)
    j0 = max(0, int((t[:, 2].min() - Z0) / step * 1e3)); j1 = min(nz - 1, int((t[:, 2].max() - Z0) / step * 1e3) + 1)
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
    inside = (u >= -1e-9) & (v >= -1e-9) & (w >= -1e-9)
    if not inside.any():
        continue
    y = u * t[0, 1] + v * t[1, 1] + w * t[2, 1]
    blk_d = depth[j0:j1 + 1, i0:i1 + 1]; blk_f = fid[j0:j1 + 1, i0:i1 + 1]
    hit = inside & (y < blk_d)
    blk_d[hit] = y[hit]; blk_f[hit] = k
print('aperture from a front normal buffer, step %.2f mm, %d faces in the eye box' % (step, len(sel)))

def run(s, R):
    c = np.array(H.eye_center(s))
    rx = (GX - c[0]) * s
    rz = GZ - c[2]
    rho = np.hypot(rx, rz)
    face = np.clip(fid, 0, None)
    n = fn[face]
    ux = (GX - c[0]) / np.maximum(rho, 1e-12); uz = (GZ - c[2]) / np.maximum(rho, 1e-12)
    axisface = (n[:, :, 0] * ux + n[:, :, 2] * uz) < -0.45
    ok = axisface & (fid >= 0) & (rho < R) & (rho > 0.001)
    # seed on the upper lid's underside, straight above the globe centre
    seeds = np.argwhere(ok & (np.abs(GX - c[0]) < 0.003) & (GZ > c[2] + 0.002) & (GZ < c[2] + 0.006))
    if len(seeds) == 0:
        return None
    lab = np.zeros_like(ok, int); best = (0, 0); cur = 0
    for j in range(nz):
        for i in range(nx):
            if ok[j, i] and lab[j, i] == 0:
                cur += 1; st = [(j, i)]; lab[j, i] = cur; n_cells = 0
                while st:
                    a, b = st.pop(); n_cells += 1
                    for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        p, q = a + da, b + db
                        if 0 <= p < nz and 0 <= q < nx and ok[p, q] and lab[p, q] == 0:
                            lab[p, q] = cur; st.append((p, q))
                if n_cells > best[1]:
                    best = (cur, n_cells)
    m = lab == best[0]
    if not m.any():
        return None
    js, is_ = np.nonzero(m)
    # canthi: the extreme cells of the band, and the mesh vertices nearest them
    im, il = is_[np.argmin(gx[is_])], is_[np.argmax(gx[is_])]
    jm, jl = js[is_ == im][0], js[is_ == il][0]
    def near(x, z):
        w = (np.abs(V[:, 0] - x) < 0.0012) & (np.abs(V[:, 2] - z) < 0.0012) & (V[:, 1] < -0.065)
        return V[w][np.argmin(V[w, 1])] if w.any() else None
    am = near(gx[im], gz[jm]); al = near(gx[il], gz[jl])
    return dict(w=(gx[is_].max() - gx[is_].min()) * 1e3, h=(gz[js].max() - gz[js].min()) * 1e3,
                x0=gx[is_].min() * 1e3, x1=gx[is_].max() * 1e3, z0=gz[js].min() * 1e3, z1=gz[js].max() * 1e3,
                cells=int(m.sum()), am=am, al=al)

for s in (1, -1):
    for R in (0.013, 0.014, 0.015):
        r = run(s, R)
        if r is None:
            print('  side %+d R %.0f mm: no band' % (s, R * 1e3)); continue
        line = ('  side %+d R %.0f mm: aperture %.2f x %.2f mm (x %.2f to %.2f, z %.2f to %.2f), %d cells'
                % (s, R * 1e3, r['w'], r['h'], r['x0'], r['x1'], r['z0'], r['z1'], r['cells']))
        if r['am'] is not None and r['al'] is not None:
            line += '; canthus vertices (%.1f, %.1f, %.1f) to (%.1f, %.1f, %.1f) = %.2f mm' % (
                r['am'][0] * 1e3, r['am'][1] * 1e3, r['am'][2] * 1e3,
                r['al'][0] * 1e3, r['al'][1] * 1e3, r['al'][2] * 1e3,
                np.linalg.norm(r['am'] - r['al']) * 1e3)
        print(line)
