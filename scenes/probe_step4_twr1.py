"""The terrace step from the ENCLOSED AREA of each horizontal slice, which is the one scale measure that does not care about
the twist, the superellipse corners or where the vertices sit.

The mean radius of a slice is rotation-invariant in principle but in practice weighted by the number of edge crossings per
azimuth, and the slab lips near a terrace add crossings unevenly. The enclosed area has neither problem: sort the crossings
by azimuth, take the shoelace area, and R = sqrt(A/pi) is the radius of the circle with the same area. Then fit a line to R
below the step and another above it and extrapolate both to the step plane.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
E = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
za, zb = V[E[:, 0], 2], V[E[:, 1], 2]
def req(zz):
    m = (za - zz) * (zb - zz) < 0
    if m.sum() < 50: return np.nan
    t = (zz - za[m]) / (zb[m] - za[m])
    P = V[E[m, 0], :2] + t[:, None] * (V[E[m, 1], :2] - V[E[m, 0], :2])
    th = np.arctan2(P[:, 1], P[:, 0]); o = np.argsort(th); Q = P[o]
    x, y = Q[:, 0], Q[:, 1]
    A = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    return float(np.sqrt(A / np.pi))
zs = np.arange(1.0, 119.0, 0.25)
R = np.array([req(zz) for zz in zs])
ok = ~np.isnan(R)
print('[step] %d of %d slices measured; R from %.3f to %.3f m' % (ok.sum(), len(zs), np.nanmin(R), np.nanmax(R)))
for zt in (30.0, 60.0, 90.0):
    w = ok & (zs > zt - 5) & (zs < zt + 5)
    d = -np.gradient(R[w], zs[w])
    zp = float(zs[w][np.argmax(d)])
    mb = ok & (zs > zp - 4.0) & (zs < zp - 1.0)
    ma = ok & (zs > zp + 1.0) & (zs < zp + 4.0)
    pb = np.polyfit(zs[mb], R[mb], 1); pa = np.polyfit(zs[ma], R[ma], 1)
    rb = np.polyval(pb, zp); ra = np.polyval(pa, zp)
    print('[step] terrace %.0f: step plane z = %.2f m | taper below %+.4f m/m, above %+.4f m/m | R below %.4f, above %.4f | STEP %.4f m | declared 2.200, residual %+.4f'
          % (zt, zp, pb[0], pa[0], rb, ra, rb - ra, rb - ra - 2.200))
    print('         at the nominal %.0f: R below %.4f, above %.4f, step %.4f'
          % (zt, np.polyval(pb, zt), np.polyval(pa, zt), np.polyval(pb, zt) - np.polyval(pa, zt)))
print('[step] the taper the scene declares is 0.038 m/m; the fitted tapers above and below are the check that the lines are')
print('       being fitted to the drum and not to the terrace transition')
