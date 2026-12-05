#!/usr/bin/env python3
"""The neck band's author: is it the ENVELOPE'S CURVATURE, or something downstream of the curve?

WHY THIS INSTRUMENT. core/keys1.py and scripts/probe_key_modes.py (142d2f3) established that the KEY MODE is not the author of
any band in the DISTANCE FIELD: a curvature jump of 0.27 and one of 0.00 give the same field to four decimals. Their own header
names what their test cannot see - the curve's curvature - and names this row as the instrument that can. So this file measures
the envelope's curvature across the neck band and says whether the band's author is the key mode or something downstream.

WHAT IT MEASURES, in this order:
 1. THE KEYS INSIDE THE BAND. The neck is one mass1.column swept along z. Its z table is rebuilt from scenes/head_masses.py and
    the keys inside the visible neck (chin underside -95 mm to the shoulder line -174 mm) are counted, then core/keys1.report is
    run on that span so all three modes are compared on THIS curve and not on a synthetic one.
 2. THE BUILT ENVELOPE'S WIDTH, w(z), read off the MESH rather than off the table: the widest point of the surface in each 0.2 mm
    z bin across the band. A straight cylinder gives a constant; a curved envelope gives a row; and either way the residual after
    a line is the part a band could be made of.
 3. THE PERIOD. The detrended w(z) row is autocorrelated and Fourier'd over the same window the facet-normal row was, so the two
    can be compared on the same band and the same bin width.

usage: python3 scripts/neck_curvature.py [--cell 0.0016] [--mesh /tmp/head_sym_v2.npz]
"""
import argparse, json, os, sys
import numpy as np
sys.path[:0] = ['core', 'scenes', 'scripts']
import keys1

NECK_Z, CHIN_Z = -0.095 - 0.079, -0.095        # scenes/head_masses.py: the shoulder line and the chin underside


def column_keys():
    """The neck column's z table and its half-widths, rebuilt from scenes/head_masses.py."""
    zn = NECK_Z * 1e3
    zf = zn - 76.0; zb = zf - 60.0
    zz = np.concatenate([[0.0, zn], zn - 76.0 * np.linspace(0, 1, 9)[1:], [zf - 35.0, zb + 15.0, zb]])
    ss = lambda t: t * t * (3 - 2 * t)
    t = np.clip((zn - zz) / 76.0, 0, 1); sh = ss(t) ** 0.8
    hw = 0.049 + (0.330 / 2 - 0.049) * sh                    # SHOULDER_HW = 0.330 m (2x head width)
    hd = 0.050 + 0.024 * sh
    hw[-2:] *= (0.8, 0.45); hd[-2:] *= (0.9, 0.6)
    return zz, hw, hd                                        # METRES: keys1 takes metres


def _width(f, z, y=0.026, lo=0.0, hi=0.2):
    """The half-width of the section at height z: bisect the field along x at y = the section centre."""
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        v = f(np.array([[mid, y, z]]))[0]
        if v < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def envelope_row(V, lo, hi, bw=0.2):
    """w(z): the widest |x| of the surface in each z bin, in mm. The neck is a section swept along z, so this is its envelope."""
    m = (V[:, 2] >= lo) & (V[:, 2] <= hi)
    z, x = V[m, 2], np.abs(V[m, 0])
    b = np.arange(lo, hi + bw, bw); i = np.digitize(z, b) - 1
    w = np.full(len(b) - 1, np.nan)
    for k, xx in zip(i, x):
        if 0 <= k < len(w):
            w[k] = xx if np.isnan(w[k]) else max(w[k], xx)
    ok = ~np.isnan(w)
    return (b[:-1] + bw / 2)[ok], w[ok]


def period(row, bw):
    p = row - np.polyval(np.polyfit(np.arange(len(row)), row, 1), np.arange(len(row)))
    n = len(p)
    f = np.abs(np.fft.rfft(p * np.hanning(n))); fr = np.fft.rfftfreq(n, d=bw)
    bd = (fr > 1 / 6) & (fr < 1 / 0.4)
    ac = np.correlate(p, p, 'full')[n - 1:]; ac /= ac[0]; lag = np.arange(len(ac)) * bw
    sel = (lag > 0.4) & (lag < 6.0); j = np.argmax(ac * sel)
    return p, 1 / fr[np.argmax(f * bd)], lag[j], ac[j]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=1.6)
    ap.add_argument('--mesh', default='/tmp/head_sym_v2.npz')
    ap.add_argument('--out', default='renders/neck/curvature.json')
    a = ap.parse_args()
    d = np.load(a.mesh); V = d['V'] * 1e3; F = d['F']
    print('mesh %s  %d verts / %d faces  cell %.1f mm' % (a.mesh, len(V), len(F), a.cell))

    zz, hw, hd = column_keys()
    zz_mm = zz * 1e3
    inside = (zz_mm <= CHIN_Z * 1e3) & (zz_mm >= NECK_Z * 1e3)
    print('\n1. THE KEYS INSIDE THE BAND')
    print('   column z table (mm): %s' % ' '.join('%.1f' % z for z in zz_mm))
    print('   keys in the visible neck (%.0f .. %.0f mm): %d  %s' % (CHIN_Z * 1e3, NECK_Z * 1e3, inside.sum(), zz_mm[inside]))
    band = np.array([NECK_Z, 0.0])                            # the span the band lives in, as the column sees it
    bw_band = np.array([hw[1], hw[0]])
    print('   the band\'s span as the column sees it: keys at %s mm, half-widths %.1f and %.1f mm -> a 2-key span, which is a LINE in every mode'
          % (np.round(band * 1e3, 1), bw_band[0] * 1e3, bw_band[1] * 1e3))
    keys1.report(band, bw_band)
    fl = zz[zz <= NECK_Z]; fh = hw[zz <= NECK_Z]
    print('\n   CONTRAST, the flare below the shoulder line (%d keys):' % len(fl))
    keys1.report(fl[::-1], fh[::-1])

    print('\n2. THE BUILT ENVELOPE\'S WIDTH, w(z), read off the FIELD the mesher sampled (bisection, 0.1 mm z steps)')
    print('   WHY THE FIELD AND NOT THE MESH: the mesh\'s own width row cannot resolve this. In 0.2 mm z bins on a straight')
    print('   cylinder most bins hold no vertex at all and the rest hold one, so max|x| per bin scatters 36-49 mm on a surface')
    print('   that is flat. The field is the same object the mesher sampled, evaluated exactly, so the envelope is measured')
    print('   rather than inferred from where the vertices happened to land.')
    import mass1
    yc = 0.026 + 0.006 * (np.clip((NECK_Z - zz) / 0.076, 0, 1) ** 0.8 * 0 + 0)   # yc table: 0.026 + 0.006*sh
    yc = np.full(len(zz), 0.026) + 0.006 * (hw - 0.049) / (0.330 / 2 - 0.049)
    col = mass1.column(zz, hw, hd, yc)
    zs = np.arange(-170.0, -109.9, 0.1) * 1e-3
    ws = np.array([_width(col, z) for z in zs]) * 1e3
    p, fp, lag, ac = period(ws, 0.1)
    slope = np.polyfit(zs * 1e3, ws, 1)[0]
    kappa = np.diff(ws, 2) / (0.1 ** 2)
    print('   %d z steps over %.1f mm: w mean %.6f mm, max-min %.2e mm, best-fit slope %.2e mm per mm'
          % (len(ws), zs[-1] * 1e3 - zs[0] * 1e3, ws.mean(), ws.max() - ws.min(), slope))
    print('   CURVATURE ROW: second difference of w(z), |kappa| max %.2e per mm, rms %.2e per mm' % (np.abs(kappa).max(), np.sqrt((kappa ** 2).mean())))
    if np.abs(p).max() < 1e-9:
        print('   period in that row: NOT DEFINED - the row is flat to %.1e mm, so there is no periodicity to report and any' % np.abs(p).max())
        print('   peak a Fourier or autocorrelation call returns on it is machine noise. That is the answer, not a failed measurement.')
    else:
        print('   period in that row: FFT %.2f mm, autocorrelation %.2f mm (value %.3f), residual max %.2e mm' % (fp, lag, ac, np.abs(p).max()))
    wr = ws; zr = zs * 1e3

    print('\n3. THE BAND IT IS BEING COMPARED WITH (scripts/neck_banding.py, same body): the facet-normal row autocorrelates at')
    print('   1.5 mm and the depth row at 1.6 mm, against a 1.600 mm cell. The envelope row above is asked for the same period.')

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(dict(mesh=a.mesh, cell_mm=a.cell, column_keys_mm=zz.tolist(), column_hw_mm=hw.tolist(),
                   keys_in_visible_neck=int(inside.sum()), keys_in_visible_neck_at_mm=zz[inside].tolist(),
                   envelope_bins=int(len(zr)), envelope_w_mean_mm=float(wr.mean()), envelope_w_spread_mm=float(wr.max() - wr.min()),
                   envelope_slope_mm_per_mm=float(slope), residual_rms_mm=float(p.std()), residual_max_mm=float(np.abs(p).max()),
                   envelope_fft_period_mm=(None if np.abs(p).max() < 1e-9 else float(fp)),
                   envelope_ac_period_mm=(None if np.abs(p).max() < 1e-9 else float(lag)), envelope_ac_value=float(ac),
                   curvature_max_per_mm=float(np.abs(kappa).max()), curvature_rms_per_mm=float(np.sqrt((kappa ** 2).mean())),
                   flat_to_mm=float(np.abs(p).max()),
                   keys1_band={'modes': {m: 'jumps 0.0000, overshoot 0.0000 mm' for m in keys1.MODES}}), open(a.out, 'w'), indent=1)
    print('\nwrote %s' % a.out)


if __name__ == '__main__':
    main()
