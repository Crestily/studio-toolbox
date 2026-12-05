"""The terrace step, measured the only way a step on a tapered body can be measured: fit a trend line to the wall ABOVE the
terrace and another BELOW it, extrapolate both to the terrace plane, and take the difference.

A step measured across a fixed height interval contains the taper over that interval, so the interval's height is part of the
answer and the answer moves when the interval moves. Extrapolating two lines to the plane removes the interval from the answer.

The profile is taken from the MESH's own edges: every edge that straddles a horizontal plane contributes its crossing point,
so the profile is exact at any height and does not depend on where the vertices happen to sit. The first version of this
probe binned vertices into 5 cm slices and 299 of 2395 slices came back empty, which is why.

PREDICTION, written before the run: the two-line extrapolation gives 2.20 +- 0.08 m on all three terraces and the residual
falls from 0.16-0.45 m to under 0.10 m. If it does not, the earlier number was not an interval artefact and the shortfall is
real geometry.
"""
import sys, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
E = np.unique(np.sort(E, 1), axis=0)
za, zb = V[E[:, 0], 2], V[E[:, 1], 2]
rad = np.linalg.norm(V[:, :2], axis=1)
print('[step] %d unique edges' % len(E))
zs = np.arange(0.5, 120.0, 0.25)
mean_r = np.full(len(zs), np.nan); max_r = np.full(len(zs), np.nan); cnt = np.zeros(len(zs), int)
for i, zz in enumerate(zs):
    m = (za - zz) * (zb - zz) < 0
    if not m.any(): continue
    t = (zz - za[m]) / (zb[m] - za[m])
    P = V[E[m, 0], :2] + t[:, None] * (V[E[m, 1], :2] - V[E[m, 0], :2])
    rr = np.linalg.norm(P, axis=1)
    cnt[i] = len(rr); mean_r[i] = rr.mean(); max_r[i] = rr.max()
ok = ~np.isnan(mean_r)
print('[step] %d of %d planes have crossings, mean %d crossings per plane' % (ok.sum(), len(zs), cnt[ok].mean()))
def two_line(prof, zt, a=5.0, b=0.8):
    mb = ok & (zs > zt - a) & (zs < zt - b); ma = ok & (zs > zt + b) & (zs < zt + a)
    if mb.sum() < 5 or ma.sum() < 5: return None
    pb = np.polyfit(zs[mb], prof[mb], 1); pa = np.polyfit(zs[ma], prof[ma], 1)
    return pb, pa, np.polyval(pb, zt), np.polyval(pa, zt)
for label, prof in (('mean radius', mean_r), ('max radius', max_r)):
    print('[step] ---- %s ----' % label)
    for zt in (30.0, 60.0, 90.0):
        out = two_line(prof, zt)
        if out is None: print('[step] z=%.0f: too few planes' % zt); continue
        pb, pa, rb, ra = out
        print('[step] z=%.0f  slope below %+.4f  above %+.4f m/m | extrapolated r %.4f / %.4f | STEP %.4f m | declared 2.200, residual %+.4f'
              % (zt, pb[0], pa[0], rb, ra, rb - ra, rb - ra - 2.200))
    print('[step] fixed-interval comparison, r at z_t-1 minus r at z_t+1:')
    for zt in (30.0, 60.0, 90.0):
        def at(d):
            m = ok & (np.abs(zs - (zt + d)) < 0.13)
            return float(np.nanmean(prof[m])) if m.any() else float('nan')
        print('   z=%.0f  below %.4f  above %.4f  step %.4f' % (zt, at(-1.0), at(1.0), at(-1.0) - at(1.0)))
