"""Terrace transition, vertex-based instrument (the face-area version in probe_step6 was contaminated by
the plates' own horizontal faces and by bins with no near-vertical face in them).

For a 0.05 m z band, the vertices of the wall in that band carry the radius directly: mean |xy| and the
p99 of |xy| both read the drum's wall, and neither is weighted by face orientation. The transition is
where the mean leaves the lower trend line and rejoins the upper one.
"""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

NPZ = '/downloads/exports/twr1_mesh_cut.npz'
DZ = 0.05
TERRACES = (30.0, 60.0, 90.0)
OUT = '/downloads/renders_adv1/twr_p69_ramp.png'

d = np.load(NPZ)
V = np.asarray(d['stone_V'], float)
r = np.linalg.norm(V[:, :2], axis=1)
z = V[:, 2]
print('[ramp] %d verts' % len(V))


def prof(z0, z1):
    k = np.floor((z - z0) / DZ).astype(int)
    keep = (z >= z0) & (z < z1)
    k, rr = k[keep], r[keep]
    nb = int(round((z1 - z0) / DZ))
    zs, mean, p99, cnt = [], [], [], []
    for i in range(nb):
        m = k == i
        if m.sum() < 20:
            continue
        zs.append(z0 + (i + 0.5) * DZ)
        mean.append(rr[m].max())
        p99.append(np.percentile(rr[m], 99))
        cnt.append(int(m.sum()))
    return np.array(zs), np.array(mean), np.array(p99), np.array(cnt)


fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
summary = []
for ax, T in zip(axes, TERRACES):
    zs, mu, p99, cnt = prof(T - 4.0, T + 4.0)
    below = (zs >= T - 4.0) & (zs <= T - 2.0)
    above = (zs >= T + 2.5) & (zs <= T + 4.0)
    pb = np.polyfit(zs[below], mu[below], 1)
    pa = np.polyfit(zs[above], mu[above], 1)
    # walk up from T-2.0: first bin off the lower line by > 0.02 m is where the ramp starts
    TOL = 0.02
    z_leave = None
    for zz, mm in zip(zs, mu):
        if T - 2.0 <= zz <= T + 1.0 and abs(mm - np.polyval(pb, zz)) > TOL:
            z_leave = zz
            break
    z_join = None
    for zz, mm in zip(zs[::-1], mu[::-1]):
        if T + 0.5 <= zz <= T + 2.5 and abs(mm - np.polyval(pa, zz)) > TOL:
            z_join = zz
            break
    print('[ramp] terrace %5.1f: trend below %+0.4f m/m, above %+0.4f m/m' % (T, pb[0], pa[0]))
    if z_leave and z_join:
        w = z_join - z_leave
        mid = 0.5 * (z_leave + z_join)
        drop = np.polyval(pb, z_leave) - np.polyval(pa, z_join)
        print('[ramp]   leaves lower line z=%.2f, rejoins upper z=%.2f, width %.2f m, drop %.3f m' %
              (z_leave, z_join, w, drop))
        print('[ramp]   mean slope over the transition %.3f m/m = %.1f deg, midpoint %.2f (%+0.2f above %.0f)' %
              (drop / w, np.degrees(np.arctan(drop / w)), mid, mid - T, T))
        summary.append((T, z_leave, z_join, w, drop, drop / w, mid))
    else:
        print('[ramp]   could not bracket the transition (leave=%s join=%s)' % (z_leave, z_join))
        summary.append((T, z_leave, z_join, float('nan'), float('nan'), float('nan'), float('nan')))
    ax.plot(zs, mu, 'k.-', ms=3, lw=0.8, label='max radius in band (outer wall)')
    ax.plot(zs, p99, color='0.6', marker='.', ms=2, lw=0.6, label='p99 radius')
    ax.plot(zs, np.polyval(pb, zs), 'b--', lw=0.9, label='trend below')
    ax.plot(zs, np.polyval(pa, zs), 'g--', lw=0.9, label='trend above')
    ax.axvline(T, color='0.55', ls=':', lw=1.3, label='declared TERRACE_Z %.0f' % T)
    if z_leave and z_join:
        ax.axvspan(z_leave, z_join, color='r', alpha=0.12)
        ax.axvline(0.5 * (z_leave + z_join), color='r', lw=1.0, label='midpoint %+0.2f m' % (0.5 * (z_leave + z_join) - T))
    ax.set_title('terrace %.0f m' % T, fontsize=9)
    ax.set_xlabel('z (m)'); ax.set_ylabel('radius (m)'); ax.grid(alpha=0.3); ax.legend(fontsize=6.5)

fig.suptitle('tower 1: terrace transition measured as a ramp (vertex instrument, 0.05 m bands)', fontsize=10)
fig.tight_layout()
fig.savefig(OUT, dpi=110)
print('[ramp] wrote %s' % OUT)
