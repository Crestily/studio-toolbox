"""The terrace step at a FIXED AZIMUTH, from two trend lines extrapolated to the step plane.

The mean radius of a whole slice is not the right instrument here: the plan is a superellipse and the tower twists, so a slice
mean mixes a scale change with a shape rotation, and the slab lips near a terrace add faces that bias it. At one azimuth the
question is unambiguous: how far does the wall move in between the drum below and the drum above.
The step plane is not at the nominal terrace z either - the profile shows the wall moving at z = 31.2 / 63.0 / 93.2 - so the
probe FINDS the plane as the height of steepest radial movement in a +-4 m window round the nominal terrace, then fits the two
lines either side of it.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
E = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
za, zb = V[E[:, 0], 2], V[E[:, 1], 2]
def slice_at(zz):
    m = (za - zz) * (zb - zz) < 0
    if not m.any(): return None
    t = (zz - za[m]) / (zb[m] - za[m])
    P = V[E[m, 0], :2] + t[:, None] * (V[E[m, 1], :2] - V[E[m, 0], :2])
    return P, np.linalg.norm(P, axis=1), np.degrees(np.arctan2(P[:, 1], P[:, 0]))
AZ = (0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0)
zs = np.arange(1.0, 119.0, 0.25)
prof = np.full((len(AZ), len(zs)), np.nan)
for i, zz in enumerate(zs):
    s = slice_at(zz)
    if s is None: continue
    P, r, th = s
    for j, a in enumerate(AZ):
        d = np.abs((th - a + 180) % 360 - 180)
        m = d < 1.5
        if m.sum() >= 3: prof[j, i] = r[m].mean()
print('[step] profile at %d azimuths over %d heights' % (len(AZ), len(zs)))
for j, a in enumerate(AZ):
    ok = ~np.isnan(prof[j])
    if ok.sum() < 20: continue
    print('[step] az %5.1f: %d heights, r %.3f .. %.3f' % (a, ok.sum(), np.nanmin(prof[j]), np.nanmax(prof[j])))
for zt in (30.0, 60.0, 90.0):
    win = (zs > zt - 4) & (zs < zt + 4)
    # the step plane: steepest drop of the azimuth-mean profile in the window
    pm = np.nanmean(prof[:, win], axis=0); zw = zs[win]
    d = -np.gradient(pm, zw)
    zp = float(zw[np.nanargmax(d)])
    print('[step] ---- terrace %.0f: steepest radial movement at z = %.2f m (%.3f m/m), nominal %.0f ----' % (zt, zp, np.nanmax(d), zt))
    steps = []
    for j, a in enumerate(AZ):
        mb = ~np.isnan(prof[j]) & (zs > zp - 4.0) & (zs < zp - 1.0)
        ma = ~np.isnan(prof[j]) & (zs > zp + 1.0) & (zs < zp + 4.0)
        if mb.sum() < 8 or ma.sum() < 8: continue
        pb = np.polyfit(zs[mb], prof[j][mb], 1); pa = np.polyfit(zs[ma], prof[j][ma], 1)
        steps.append(np.polyval(pb, zp) - np.polyval(pa, zp))
    steps = np.array(steps)
    if len(steps):
        print('[step]      step at %d azimuths: median %.4f  min %.4f  max %.4f  (declared 2.200, residual %+.4f)'
              % (len(steps), np.median(steps), steps.min(), steps.max(), np.median(steps) - 2.200))
