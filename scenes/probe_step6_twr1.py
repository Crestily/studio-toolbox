"""The terrace transition measured as a RAMP, not a peak.

Main's instruction: the formula declares a discontinuity at 30/60/90; a mesh has to close it over some
height, so the radius profile is a ramp and a peak detector reports the middle of the ramp. Sample the
area-equivalent radius against z at fine spacing, fit the drum's trend line below and the drum's trend
line above, and report where the profile LEAVES the lower line and where it REJOINS the upper one.
The distance between those two heights is the transition's own width; the midpoint is where the
discontinuity actually landed.

Radius instrument: for each 0.05 m z bin, the shell's projected (xy) area in that bin is pi*r^2 for a
ring, so r = sqrt(sum|A_xy| / pi). Same area-equivalent instrument as probe_step4, at 10x the
resolution.
"""
import sys, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

NPZ = '/downloads/exports/twr1_mesh_cut.npz'
DZ = 0.05
TERRACES = (30.0, 60.0, 90.0)
OUT = '/downloads/renders_adv1/twr_p69_ramp.png'

d = np.load(NPZ)
V = np.asarray(d['stone_V'], float)
F = np.asarray(d['stone_F'], int)
print('[ramp] mesh %d verts %d faces' % (len(V), len(F)))

a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
cz = (a[:, 2] + b[:, 2] + c[:, 2]) / 3.0
# projected (xy) area of each triangle
n = np.cross(b - a, c - a)
axy = np.abs(n[:, 2]) / 2.0
nl = np.linalg.norm(n, axis=1) + 1e-12
wall = (np.abs(n[:, 2]) / nl) < 0.25          # near-vertical faces only: the wall, not the plates or decks
rc = np.linalg.norm(V[F].mean(axis=1)[:, :2], axis=1)
af = 0.5 * nl


def profile(z0, z1):
    """area-equivalent radius per DZ bin over [z0, z1)"""
    k = np.floor((cz - z0) / DZ).astype(int)
    keep = (cz >= z0) & (cz < z1) & wall
    k = k[keep]
    A = af[keep]
    R = rc[keep]
    nb = int(np.ceil((z1 - z0) / DZ))
    zs, rs = [], []
    for i in range(nb):
        m = k == i
        if not m.any():
            continue
        zs.append(z0 + (i + 0.5) * DZ)
        rs.append(float((A[m] * R[m]).sum() / A[m].sum()))
    return np.array(zs), np.array(rs)


def trend(zs, rs, lo, hi):
    m = (zs >= lo) & (zs <= hi)
    if m.sum() < 4:
        return None
    p = np.polyfit(zs[m], rs[m], 1)
    return p


rows = []
fig, axes = plt.subplots(1, 3, figsize=(15, 5.0))
for ax, T in zip(axes, TERRACES):
    zs, rs = profile(T - 4.0, T + 4.0)
    lo = trend(zs, rs, T - 4.0, T - 1.6)
    hi = trend(zs, rs, T + 2.0, T + 4.0)
    if lo is None or hi is None:
        print('[ramp] z=%.1f: not enough trend points' % T)
        continue
    # residual against the LOWER line, walking up: leave = first bin whose residual exceeds TOL
    # residual against the UPPER line, walking down: rejoin = last bin still off the upper line
    TOL = 0.02
    r_lo = np.polyval(lo, zs)
    r_hi = np.polyval(hi, zs)
    below = zs < T + 0.2
    above = zs > T - 0.2
    leave = None
    for i in range(len(zs)):
        if zs[i] < T - 1.0 and abs(rs[i] - r_lo[i]) > TOL:
            leave = zs[i]
            break
    rejoin = None
    for i in range(len(zs) - 1, -1, -1):
        if zs[i] > T + 1.2 and abs(rs[i] - r_hi[i]) > TOL:
            rejoin = zs[i]
            break
    # the ramp: bins whose slope is steeper than 0.5 m/m
    slopes = np.diff(rs) / DZ
    steep = np.abs(slopes) > 0.4
    ridx = np.where(steep)[0]
    if len(ridx):
        z_start = zs[ridx[0]] - DZ / 2.0
        z_end = zs[ridx[-1]] + DZ / 2.0
        drop = rs[ridx[0]] - rs[ridx[-1] + 1]
        slope = drop / (z_end - z_start)
        ang = np.degrees(np.arctan(abs(slope)))
    else:
        z_start = z_end = slope = ang = float('nan')
    mid = 0.5 * (z_start + z_end)
    print('[ramp] terrace %5.1f  trend below %+0.5f m/m  above %+0.5f m/m' % (T, lo[0], hi[0]))
    print('[ramp]   leaves lower line at z=%.2f, rejoins upper at z=%.2f, width %.2f m'
          % (leave if leave else float('nan'), rejoin if rejoin else float('nan'),
             (rejoin - leave) if (leave and rejoin) else float('nan')))
    print('[ramp]   steep band z %.2f..%.2f (width %.2f m), drop %.3f m, slope %.3f m/m = %.1f deg, midpoint %.2f'
          % (z_start, z_end, z_end - z_start, drop, slope, ang, mid))
    print('[ramp]   midpoint sits %+0.2f m above the declared terrace %.1f' % (mid - T, T))
    rows.append((T, leave, rejoin, z_start, z_end, drop, slope, ang, mid))

    ax.plot(zs, rs, 'k.-', ms=3, lw=0.8, label='wall radius (area-weighted)')
    ax.plot(zs, r_lo, 'b--', lw=0.8, label='trend below')
    ax.plot(zs, r_hi, 'g--', lw=0.8, label='trend above')
    ax.axvline(T, color='0.6', ls=':', lw=1.2, label='declared TERRACE_Z')
    ax.axvline(mid, color='r', ls='-', lw=1.0, label='measured midpoint')
    ax.set_title('terrace %.0f m: ramp %.2f m, %+.2f m high' % (T, z_end - z_start, mid - T), fontsize=9)
    ax.set_xlabel('z (m)'); ax.set_ylabel('wall radius (m)')
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7)

fig.suptitle('tower 1: terrace transition measured as a ramp (0.05 m bins)', fontsize=10)
fig.tight_layout()
fig.savefig(OUT, dpi=110)
print('[ramp] wrote %s' % OUT)
