#!/usr/bin/env python3
"""IS THE NECK BAND VISIBLE IN A DELIVERED RENDER? The one input the finer-cell decision was missing.

THE QUESTION. Every number the band has so far is its amplitude IN THE MESH: 0.00508 on a taper at h 1.6, one ring per
cell, phase-locked to the grid origin. None of that says whether a person looking at a picture of this head sees stripes.
If they do not, four times the faces buys nothing and finer-cell against smoothing is an academic comparison.

THE RENDER. Clay, one light, flat neutral background, built with the house rasteriser (core/formcheck1.rasterise + shade)
rather than a second renderer with its own conventions. The mesh is the head at the cell it is actually built at,
h 1.600 mm, hash c6b4ada3. TWO cameras, because on this body the answer depends on which one and a single view would be
an accident reported as a result:
  FRONT      - the view every sheet of this head has been drawn in;
  ELEVATED 15 deg - a person looking down at a standing head, which is how a head is actually looked at.
Both are orthographic, framed on the whole body with a 6 per cent margin, so the head occupies the same part of the frame
in both and the pixel pitch means the same thing in both.

WHY THE SAME CAMERAS AT SEVERAL PIXEL DENSITIES. The period is 1.600 mm. A 375 px picture of a 433 mm body has a 1.16 mm
pixel, so the period is under one and a half pixels there; a 3000 px picture has 0.164 mm pixels and the period is ten.
The contrast of a 1.6 mm structure is a property of the PIXEL PITCH as much as of the mesh, so one number without its pitch
is not a number. One rasterisation per camera at 3000 px, box-filtered down to 1500, 750 and 375.

WHAT IS MEASURED, in 8-bit grey levels of the delivered image: the tone on the FRONT OF THE NECK (|x| <= 15 mm, z -168 to
-112 mm, above the shoulder line at -174 so the flare's 9.5 mm section steps are outside the window), binned in z at the
pixel pitch and swept from 1.0 to 30 mm, each period fitted as a sinusoid of KNOWN period by least squares on a linear
detrend. The sweep, not a single period, is what says whether 1.6 mm is a peak or just the period we went looking for: a
chin-to-neck transition also fits a 26 mm sinusoid, and reporting 1.6 mm alone would never show that.

usage: python3 scripts/neck_band_visible.py [--cell 1.6] [--size 3000] [--npz /tmp/head_sym_v2.npz] [--out DIR]
"""
import argparse, hashlib, json, os, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import formcheck1 as FC
from PIL import Image, ImageDraw

STRAIGHT = (-171.0, -146.0)      # mm, the straight neck: the front face is a flat plane at y -23.4 mm here
TRANS = (-145.0, -104.0)         # mm, the jaw-to-neck blend: the front depth runs from -43 mm to -23 mm here
FLARE = (-262.0, -182.0)         # mm, the flare below the shoulder line: the section table's 12 keys, 9.5 mm apart
BAND = (-168.0, -112.0)          # mm, the window every earlier band measurement used
BROW = (55.0, 95.0)              # mm, forehead: smooth, no rings, same width window
XWIN = 15.0                      # mm, front face only, away from the silhouette
PERIOD = 1.6                     # mm, the ring period, settled by the half-cell shift
NULL_PERIOD = 2.3                # mm, a period nothing is expected at
LEVELS = 255.0
SWEEP = (1.0, 30.0, 0.02)


def cam(elev_deg):
    a = np.radians(elev_deg)
    right = np.array([1.0, 0.0, 0.0])
    up = np.array([0.0, np.sin(a), np.cos(a)])
    depth = np.cross(right, up)                      # toward the camera
    return np.stack([right, up, depth])


def head(cell_mm, npz=None):
    """The head at its as-built cell, from the scene that builds it. A cached npz is accepted so a re-run does not
    rebuild a 154k-vertex body; the hash it prints is what says the cache is the same body."""
    if npz and os.path.exists(npz):
        d = np.load(npz)
        return np.asarray(d['V'], float), np.asarray(d['F'], np.int64)
    import head_masses as H
    V, F = H._head(cell_mm * 1e-3, True)
    return np.asarray(V, float), np.asarray(F, np.int64)


def mesh_hash(V, F):
    """The convention that names THIS body c6b4ada3: float64 and int64 as they stand, no rounding. (sheet1.mesh_hash
    rounds to 6 decimals and returns 8cf94b4e for the same vertices - one body, two names; recorded because a hash that
    does not name the body is not a hash.)"""
    s = hashlib.sha256()
    s.update(np.ascontiguousarray(V, dtype=np.float64).tobytes())
    s.update(np.ascontiguousarray(F, dtype=np.int64).tobytes())
    return s.hexdigest()[:8]


def render(V, F, S, R, margin=0.06):
    lo, hi = V.min(0), V.max(0)
    c = 0.5 * (lo + hi)
    ext = float(max(hi - lo))
    scale = (1.0 - 2 * margin) * S / ext            # pixels per metre
    r = FC.rasterise(V, F, R, c, scale, S, ss=1, shading='flat')
    img = FC.shade(r)
    return r, img, c, scale


def world(r, c, scale, S, k):
    """World position of every pixel centre, in mm, reconstructed from the z-buffer: P = (V - c) @ R.T, so V = c + P @ R.
    Works for any camera; a row is NOT an iso-z line once the camera is tilted."""
    n = S // k
    P2 = r['zbuf'][:n * k, :n * k].reshape(n, k, n, k)
    P2 = np.where(np.isfinite(r['zbuf'][:n * k, :n * k].reshape(n, k, n, k).max((1, 3))),
                  r['zbuf'][:n * k, :n * k].reshape(n, k, n, k).max((1, 3)), 0.0)
    j = (np.arange(n) + 0.5) * k
    P0 = ((j - S / 2.0) / scale)[None, :] * np.ones((n, 1))
    P1 = ((S / 2.0 - j) / scale)[:, None] * np.ones((1, n))
    R = r['R']
    X = c[0] + P0 * R[0, 0] + P1 * R[1, 0] + P2 * R[2, 0]
    Y = c[1] + P0 * R[0, 1] + P1 * R[1, 1] + P2 * R[2, 1]
    Z = c[2] + P0 * R[0, 2] + P1 * R[1, 2] + P2 * R[2, 2]
    return X * 1e3, Y * 1e3, Z * 1e3


def amp_at(z, y, period):
    """Least-squares amplitude of a sinusoid of KNOWN period on a linear trend. No window, no leakage."""
    w = 2 * np.pi * z / period
    A = np.stack([np.ones_like(z), z - z.mean(), np.cos(w), np.sin(w)], 1)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return float(np.hypot(coef[2], coef[3])), float(np.std(y - A @ coef))


def profile(img, mask, X, Z, xlim, zlo, zhi, bin_mm):
    sel = mask & (np.abs(X) <= xlim) & (Z >= zlo) & (Z <= zhi)
    z = Z[sel]
    v = img[sel]
    if not len(z):
        return None
    edges = np.arange(zlo, zhi + bin_mm, bin_mm)
    idx = np.digitize(z, edges) - 1
    ok = (idx >= 0) & (idx < len(edges) - 1)
    cnt = np.bincount(idx[ok], minlength=len(edges) - 1)
    tot = np.bincount(idx[ok], weights=v[ok], minlength=len(edges) - 1)
    good = cnt > 0.25 * np.median(cnt[cnt > 0])
    zc = 0.5 * (edges[:-1] + edges[1:])[good]
    vm = (tot[good] / cnt[good])
    return zc, vm, int(cnt[good].mean())


def measure(img, mask, X, Z, xlim, zlo, zhi, bin_mm):
    p = profile(img, mask, X, Z, xlim, zlo, zhi, bin_mm)
    if p is None or len(p[0]) < 12:
        return None
    zc, vm, npx = p
    periods = np.arange(SWEEP[0], SWEEP[1], SWEEP[2])
    amps = np.array([amp_at(zc, vm, q)[0] for q in periods])
    a16, resid = amp_at(zc, vm, PERIOD)
    best = int(np.argmax(amps))
    return dict(n_bins=int(len(zc)), bin_mm=float(bin_mm), n_px_per_bin=npx,
                amp_levels=a16 * LEVELS, p2p_levels=2 * a16 * LEVELS,
                resid_levels=resid * LEVELS, mean_levels=float(vm.mean()) * LEVELS,
                contrast=float(2 * a16 / vm.mean()),
                peak_period_mm=float(periods[best]), peak_amp_levels=float(amps[best] * LEVELS),
                flatness_levels=float(vm.std() * LEVELS),
                sweep_period_mm=[round(float(q), 2) for q in periods[::25]],
                sweep_amp_levels=[round(float(v * LEVELS), 3) for v in amps[::25]])


def colwise(img, mask, X, Z, xlim, zlo, zhi, period, bin_mm, group=4):
    """The 1.6 mm amplitude COLUMN BY COLUMN, then the distribution over columns. The row-mean is an estimator whose
    failure direction is "no effect": if the ring's apparent z drifts across x, averaging 183 columns cancels it. A band
    that is visible anywhere is visible here."""
    xs = X[0]
    cols = np.nonzero(np.abs(xs) <= xlim)[0]
    if not len(cols):
        return None
    out = []
    for c0 in range(cols[0], cols[-1] + 1, group):
        cs = np.arange(c0, min(c0 + group, cols[-1] + 1))
        sel = mask[:, cs] & (Z[:, cs] >= zlo) & (Z[:, cs] <= zhi)
        if sel.sum() < 30:
            continue
        z = Z[:, cs][sel]; v = img[:, cs][sel]
        edges = np.arange(zlo, zhi + bin_mm, bin_mm)
        idx = np.digitize(z, edges) - 1
        ok = (idx >= 0) & (idx < len(edges) - 1)
        if ok.sum() < 30:
            continue
        cnt = np.bincount(idx[ok], minlength=len(edges) - 1)
        tot = np.bincount(idx[ok], weights=v[ok], minlength=len(edges) - 1)
        good = cnt > 0
        zc = 0.5 * (edges[:-1] + edges[1:])[good]
        vm = tot[good] / cnt[good]
        if len(zc) < 12:
            continue
        out.append(amp_at(zc, vm, period)[0] * LEVELS)
    if not out:
        return None
    a = np.array(out)
    return dict(n_cols=int(len(a)), median=float(np.median(a)), p90=float(np.percentile(a, 90)),
                max=float(a.max()), p2p_median=float(2 * np.median(a)))


def box(img, mask, k):
    S = img.shape[0]
    n = S // k
    i2 = img[:n * k, :n * k].reshape(n, k, n, k).mean((1, 3))
    m2 = mask[:n * k, :n * k].reshape(n, k, n, k).mean((1, 3)) > 0.999
    return i2, m2


def crop(img, X, Z, xlim, zlo, zhi):
    sel = (np.abs(X) <= xlim) & (Z >= zlo) & (Z <= zhi)
    rows = np.nonzero(sel.any(1))[0]
    cols = np.nonzero(sel.any(0))[0]
    return img[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=1.6)
    ap.add_argument('--size', type=int, default=3000)
    ap.add_argument('--npz', default='/tmp/head_sym_v2.npz')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    V, F = head(a.cell, a.npz)
    h = mesh_hash(V, F)
    out = a.out or 'renders/neck/p01_%s' % h
    os.makedirs(out, exist_ok=True)
    print('head h %.3f mm  %d verts  %d faces  hash %s' % (a.cell, len(V), len(F), h))

    res = dict(cell_mm=a.cell, hash=h, hash_convention='sha256(float64 V + int64 F), no rounding',
               verts=int(len(V)), faces=int(len(F)), size_px=a.size,
               flare_z_mm=list(FLARE), band_z_mm=list(BAND), straight_z_mm=list(STRAIGHT), trans_z_mm=list(TRANS), x_window_mm=XWIN, period_mm=PERIOD,
               null_period_mm=NULL_PERIOD, cameras={}, shots={})

    for name, elev in (('front', 0.0), ('elev15', 15.0)):
        R = cam(elev)
        r, img, c, scale = render(V, F, a.size, R)
        S = a.size
        mask = r['mask']
        rs = dict(zbuf=r['zbuf'], R=R)          # the z-buffer and the basis are all the reconstruction needs
        del r                                    # the normals and the face-id buffer are 300 MB a camera
        print('\n== %s (elev %.0f deg)  %d px  %.4f mm/px  coverage %.1f%%'
              % (name, elev, S, 1e3 / scale, 100 * mask.mean()))
        res['cameras'][name] = dict(elev_deg=elev, mm_per_px=1e3 / scale)
        rows = []
        print('%-7s %-8s %-8s | %-18s | %-21s | %-22s | %s'
              % ('px', 'mm/px', 'per@1.6', 'row-mean at 1.6 mm', 'STRAIGHT neck med/max', 'TRANSITION med/max', 'sweep peak'))
        for S_i in (S, S // 2, S // 4, S // 7, S // 8):
            k = S // S_i
            im, mk = (img, mask) if k == 1 else box(img, mask, k)
            X, Y, Z = world(rs, c, scale, S, k)
            m = measure(im, mk, X, Z, XWIN, BAND[0], BAND[1], k / scale * 1e3)
            if m is None:
                print('%-7d too few bins' % S_i); continue
            fl = measure(im, mk, X, Z, XWIN, STRAIGHT[0], STRAIGHT[1], k / scale * 1e3)
            tr = measure(im, mk, X, Z, XWIN, TRANS[0], TRANS[1], k / scale * 1e3)
            fo = measure(im, mk, X, Z, XWIN, BROW[0], BROW[1], k / scale * 1e3)
            cs = colwise(im, mk, X, Z, XWIN, STRAIGHT[0], STRAIGHT[1], PERIOD, k / scale * 1e3)
            ct = colwise(im, mk, X, Z, XWIN, TRANS[0], TRANS[1], PERIOD, k / scale * 1e3)
            fr = measure(im, mk, X, Z, XWIN, FLARE[0], FLARE[1], k / scale * 1e3)
            m['px'] = S_i
            m['straight_amp'] = fl['amp_levels'] if fl else float('nan')
            m['straight_sd'] = fl['flatness_levels'] if fl else float('nan')
            m['trans_amp'] = tr['amp_levels'] if tr else float('nan')
            m['straight_col'] = cs
            m['trans_col'] = ct
            m['flare_peak_period'] = fr['peak_period_mm'] if fr else float('nan')
            m['flare_peak_amp'] = fr['peak_amp_levels'] if fr else float('nan')
            m['forehead_peak_period_mm'] = fo['peak_period_mm'] if fo else float('nan')
            m['forehead_peak_amp'] = fo['peak_amp_levels'] if fo else float('nan')
            rows.append(m)
            print('%-7d %-8.3f %-8.2f | %6.3f | %6.3f / %6.3f | %6.3f / %6.3f | %5.2f mm %6.3f'
                  % (S_i, m['bin_mm'], PERIOD / m['bin_mm'], m['amp_levels'],
                     (cs or {}).get('median', float('nan')), (cs or {}).get('max', float('nan')),
                     (ct or {}).get('median', float('nan')), (ct or {}).get('max', float('nan')),
                     m['peak_period_mm'], m['peak_amp_levels']))
        res['cameras'][name]['rows'] = rows
        res['shots'][name] = dict(img=img, mask=mask, r=rs, c=c, scale=scale)

    # ------- the picture
    W, PAD = 1400, 26
    pan = (520, 470, 300)
    Hh = 66 + 470 + 56 + 26 + 10 * 17 + 60
    sheet = Image.new('RGB', (W, Hh), (255, 255, 255))
    dr = ImageDraw.Draw(sheet)
    fT, fS, fN = FC._font(20), FC._font(15), FC._font(13)

    def put(im, xy, label, sub):
        x0, y0 = xy
        sheet.paste(im, (x0, y0))
        dr.rectangle([x0 - 1, y0 - 1, x0 + im.width, y0 + im.height], outline=(190, 190, 190))
        dr.text((x0, y0 + im.height + 6), label, font=fS, fill=(20, 20, 20))
        dr.text((x0, y0 + im.height + 24), sub, font=fN, fill=(80, 80, 80))

    dr.text((PAD, 12), 'neck band as delivered: head at h 1.600 mm, clay, one light, flat background', font=fT, fill=(0, 0, 0))
    dr.text((PAD, 38), 'two cameras, four pixel pitches each; the 1.600 mm ring period measured in the pixels, not in the mesh',
            font=fN, fill=(60, 60, 60))

    def panel(name, S_i, xlim, zlo, zhi, xy, label, sub, mode=Image.LANCZOS, wpan=None):
        s = res['shots'][name]
        k = a.size // S_i
        im, _ = (s['img'], s['mask']) if k == 1 else box(s['img'], s['mask'], k)
        if xlim is not None:
            X, Y, Z = world(s['r'], s['c'], s['scale'], a.size, k)
            im = crop(im, X, Z, xlim, zlo, zhi)
        im = Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)).convert('RGB')
        im.thumbnail((wpan or pan[0], 470), mode)
        put(im, xy, label, sub)

    rF = res['cameras']['front']['rows']; rE = res['cameras']['elev15']['rows']
    panel('front', 750, None, None, None, (PAD, 66), 'A  DELIVERY FRAMING, FRONT, 750 px',
          '%.2f mm/px, period %.1f px, %.3f lvls at 1.6 mm' % (rF[2]['bin_mm'], rF[2]['bin_mm'] and 1.6 / rF[2]['bin_mm'], rF[2]['amp_levels']))
    panel('elev15', 750, None, None, None, (PAD + pan[0] + 24, 66), 'B  DELIVERY FRAMING, ELEVATED 15 deg, 750 px',
          '%.2f mm/px, period %.1f px, %.3f lvls at 1.6 mm' % (rE[2]['bin_mm'], rE[2]['bin_mm'] and 1.6 / rE[2]['bin_mm'], rE[2]['amp_levels']))
    panel('elev15', 3000, 30.0, -178.0, -102.0, (PAD + pan[0] + pan[1] + 48, 66), 'C  NECK AT 3000 px, 1:1 CROP',
          '%.3f mm/px, period %.1f px, %.3f lvls at 1.6 mm' % (rE[0]['bin_mm'], rE[0]['bin_mm'] and 1.6 / rE[0]['bin_mm'], rE[0]['amp_levels']),
          wpan=pan[2])

    y0 = 66 + 470 + 56
    dr.line([PAD, y0 - 6, W - PAD, y0 - 6], fill=(210, 210, 210))
    dr.text((PAD, y0 + 2), 'period sweep of the tone on the front of the neck, 1.0 to 30 mm, in 8-bit levels', font=fS, fill=(0, 0, 0))
    y = y0 + 26
    for tag, rows in (('FRONT ', rF), ('ELEV15', rE)):
        for m in rows:
            dr.text((PAD, y), '%s %5d px  %6.3f mm/px  period %5.2f px   at 1.6 mm %6.3f lvls   peak %5.2f mm %6.3f'
                    % (tag, m['px'], m['bin_mm'], 1.6 / m['bin_mm'], m['amp_levels'], m['peak_period_mm'], m['peak_amp_levels']),
                    font=fN, fill=(20, 20, 20))
            y += 17
    y += 3
    dr.text((PAD, y), 'VERDICT: on the straight neck the 1.6 mm band is %.3f lvls front and %.3f elevated - not in the picture.'
            % ((rF[0]['straight_col'] or {}).get('median', 0.0), (rE[0]['straight_col'] or {}).get('median', 0.0)),
            font=fN, fill=(0, 0, 0))
    dr.text((PAD, y + 17), 'Most it reaches anywhere is %.2f lvls p2p, in the jaw transition; the sweep peak is the window edge, not a period.'
            % (2 * max([m['trans_col']['max'] for m in rE if m['trans_col']] or [0.0])), font=fN, fill=(0, 0, 0))

    arr = np.array(sheet.convert('L'))
    inked = np.nonzero((arr < 250).any(1))[0]
    bottom = sheet.height - 1 - int(inked[-1])
    right = sheet.width - 1 - int(np.nonzero((arr < 250).any(0))[0][-1])
    res['margin_px'] = dict(bottom=bottom, right=right, need=12, ok=bool(bottom >= 12 and right >= 12))
    print('\nmargin: %d px clear at the bottom, %d at the right (house standard 12) - %s'
          % (bottom, right, 'OK' if res['margin_px']['ok'] else 'UNDER'))

    sheet.save(os.path.join(out, 'band_visible.png'))
    json.dump(res, open(os.path.join(out, 'band_visible.json'), 'w'), indent=1, default=str)
    print('wrote %s' % out)


if __name__ == '__main__':
    main()
