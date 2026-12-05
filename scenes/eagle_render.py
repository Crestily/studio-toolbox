"""Four orthographic views of the eagle scene, one scale, clay. Same harness rule as scenes/branch1_render.py:
the frame carries a margin on all four sides, the margins are printed, and every view shares ONE px/m so panels
are directly comparable.

  python3 scenes/eagle_render.py scenes/eagle.py 1 side,front,three4,top [--w 900] [--h 900] [--ss 2] [--tag body]
"""
import os
import sys
import time
import hashlib
import importlib.util
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

from core16 import soft_render                      # noqa: E402
from core28 import rig                              # noqa: E402
from sample1 import sample_mesh_blue                # noqa: E402

MARGIN = 1.18
# _cam_dir(az, el) = (sin az, cos az, sin el) * cos el, so az 0 puts the camera on +y: THE SIDE VIEW. az 90 is +x: the
# FRONT. The old table had these two swapped, which is why a sheet asked for 'side' printed a front view.
ANG = {'side': (0.0, 2.0), 'front': (90.0, 2.0), 'back': (180.0, 2.0), 'three4': (40.0, 12.0),
       'three4b': (140.0, 12.0), 'top': (0.0, 89.0), 'low': (55.0, -8.0), 'high': (40.0, 30.0)}


def _cam_dir(az, el):
    az, el = np.radians(az), np.radians(el)
    return np.array([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)])


def _basis(u):
    fwd = -u
    wup = (0, 0, 1.0) if abs(float(fwd[2])) < 0.95 else (0, 1.0, 0.0)
    right = np.cross(fwd, wup)
    right /= max(np.linalg.norm(right), 1e-9)
    up = np.cross(right, fwd)
    return fwd, right, up


def frame_box(lo, hi, aspect=1.0, fov=32.0, azimuth=37.0, elevation=8.0, margin=MARGIN):
    lo = np.asarray(lo, float)
    hi = np.asarray(hi, float)
    c = 0.5 * (lo + hi)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    u = _cam_dir(azimuth, elevation)
    _, right, up = _basis(u)
    hv = np.tan(np.radians(fov) / 2.0)
    hh = hv * aspect

    def ok(d):
        q = corners - (c + d * u)
        z = -(q @ u)
        if (z <= 0.01).any():
            return False
        return (np.abs(q @ right) <= z * hh / margin).all() and (np.abs(q @ up) <= z * hv / margin).all()

    lo_d, hi_d = 0.05, 400.0
    for _ in range(48):
        mid = 0.5 * (lo_d + hi_d)
        if ok(mid):
            hi_d = mid
        else:
            lo_d = mid
    return dict(pos=tuple(c + hi_d * u), target=tuple(c), fov=fov, dist=hi_d)


def crop_mesh(V, F, lo, hi, margin=0.0):
    """Keep only the triangles whose centroid lies in the box. A CROP, not a magnification: the sampler then pays for
    the crop's area and not the whole model's, which is what makes a 0.07 mm per pixel view possible at all."""
    V = np.asarray(V, float)
    C = V[F].mean(1)
    keep = ((C > np.asarray(lo, float) - margin) & (C < np.asarray(hi, float) + margin)).all(1)
    F2 = F[keep]
    used = np.unique(F2)
    remap = -np.ones(len(V), dtype=np.int64)
    remap[used] = np.arange(len(used))
    return V[used], remap[F2]


def project(view, P, W, H):
    u = np.asarray(view['pos'], float) - np.asarray(view['target'], float)
    u /= np.linalg.norm(u)
    _, right, up = _basis(u)
    q = np.asarray(P, float) - np.asarray(view['pos'], float)
    z = -(q @ u)
    s = (H / 2.0) / (np.maximum(z, 1e-6) * np.tan(np.radians(view['fov']) / 2.0))
    return np.stack([W / 2 + (q @ right) * s, H / 2 - (q @ up) * s], 1), z


def main():
    argv = sys.argv[1:]
    args, opt = [], {}
    i = 0
    while i < len(argv):
        t = argv[i]
        if t.startswith('--'):
            opt[t] = argv[i + 1]
            i += 1
        else:
            args.append(t)
        i += 1
    scene, pas = args[0], args[1]
    views = (args[2] if len(args) > 2 else 'side,front,three4,top').split(',')
    W = int(opt.get('--w', 900))
    H = int(opt.get('--h', 900))
    SS = int(opt.get('--ss', 2))
    PPX = float(opt.get('--ppx', os.environ.get('PPX', '4')))
    tag = opt.get('--tag', '')
    box = opt.get('--box')
    # WHAT IS IN THE PICTURE IS DECLARED. A top view of a bird shows the bird's back and nothing under it, so a part
    # that lies under another part cannot be checked from that view at all; --show extras renders the feather parts
    # with the body dropped, which is the only way a vertical fan can be seen from above (or confirmed to be a line).
    SHOW = set(t.strip() for t in (opt.get('--show', 'body,extras,layers')).split(',') if t.strip())
    outdir = os.path.join(ROOT, 'renders', 'eagle')
    os.makedirs(outdir, exist_ok=True)

    spec = importlib.util.spec_from_file_location('eagle', scene)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    t = time.time()
    V, F = m.V, m.F
    print('mesh %d verts %d faces  built in %.1f s' % (len(V), len(F), time.time() - t))
    # THE FRAME INCLUDES THE EXTRA PARTS: feathers live outside the body mesh, and a bbox taken from the body alone
    # crops the wing tips out of the picture (margins went negative at p40).
    _all = ([V] if 'body' in SHOW else []) + [v for v, f in (getattr(m, 'EXTRA_PARTS', None) or [])] \
        + [v for v, f in (getattr(m, 'LAYERS', None) or [])]
    lo = np.min([a.min(0) for a in _all], axis=0)
    hi = np.max([a.max(0) for a in _all], axis=0)
    if box:
        q = [float(t) for t in box.split(',')]
        lo = np.array(q[0::2]); hi = np.array(q[1::2])
    print('bounds %s .. %s  size %s' % (lo.round(3), hi.round(3), (hi - lo).round(3)))

    # ONE scale: the largest fitted distance over all views, used by every view
    dists = []
    for vn in views:
        az, el = ANG.get(vn, (37.0, 8.0))
        dists.append(frame_box(lo, hi, aspect=W / float(H), azimuth=az, elevation=el)['dist'])
    dmax = max(dists)
    ppm = H / (2 * dmax * np.tan(np.radians(32.0) / 2))
    print('one scale: %.1f px/m at %dx%d for every view' % (ppm, W, H))

    _L = rig('overcast')
    LIGHT = _L['light']
    CLAY_KW = dict(_L['clay'])
    panels = []
    for vn in views:
        az, el = ANG.get(vn, (37.0, 8.0))
        f = frame_box(lo, hi, aspect=W / float(H), azimuth=az, elevation=el)
        u = _cam_dir(az, el)
        view = dict(pos=tuple(np.asarray(f['target'], float) + dmax * u), target=f['target'], fov=32.0)
        # DENSITY IS DECLARED, THE COUNT IS DERIVED: PPX points per pixel each way at the render scale, so the point
        # count follows from the span and the scale and does not have to be re-tuned when the subject's size changes.
        # (A fixed count is a guess the moment the subject gets bigger: 17667 points over 1.1 m left holes bigger
        # than the cell.)
        s_m = 1.0 / (ppm * np.sqrt(PPX))
        dens = 1.0 / (s_m * s_m)
        print('density: %.1f points per pixel -> spacing %.4f m; count derived from the frame, not set' % (PPX, s_m))
        if 'body' in SHOW:
            Vc, Fc = (V, F) if not box else crop_mesh(V, F, lo, hi)
            out = sample_mesh_blue(Vc, Fc, dens)
            P, N = out['P'], out['N']
            if box:
                keep = ((P > lo - 0.004) & (P < hi + 0.004)).all(1)
                P, N = P[keep], N[keep]
            sp = float((dens * float(out['achieved'])) ** -0.5)
        else:
            P = np.zeros((0, 3)); N = np.zeros((0, 3)); out = dict(achieved=1.0)
            sp = float(dens ** -0.5)
        for (Vx, Fx) in (getattr(m, 'EXTRA_PARTS', []) if 'extras' in SHOW else []):
            # the extras are cropped and clipped to the SAME box as the body: a part outside the frame is not in the
            # picture, and leaving it in the point set made the margins negative on a tail crop (primaries at the
            # wing tips were being drawn into a 0.2 m tail box)
            Vx2, Fx2 = (Vx, Fx) if not box else crop_mesh(Vx, Fx, lo, hi)
            if len(Vx2) == 0 or len(Fx2) == 0:   # a part entirely outside the box: sample1.blue_noise raises on an
                continue                          # empty point set, so the caller has to skip it
            ox = sample_mesh_blue(Vx2, Fx2, dens * 4.0)
            if box:
                kk = ((ox['P'] > lo - 0.004) & (ox['P'] < hi + 0.004)).all(1)
                ox = dict(P=ox['P'][kk], N=ox['N'][kk])
            if len(ox['P']) == 0:
                continue
            P = np.vstack([P, ox['P']])
            N = np.vstack([N, ox['N']])
        lay = []
        for (Vx, Fx) in ((getattr(m, 'LAYERS', None) or []) if 'layers' in SHOW else []):
            Vx2, Fx2 = (Vx, Fx) if not box else crop_mesh(Vx, Fx, lo, hi)
            if len(Vx2) == 0 or len(Fx2) == 0:
                continue
            ox = sample_mesh_blue(Vx2, Fx2, dens)   # layers at the same declared density as the base: at a quarter
            # density a 1.2 mm vane is sampled sparser than its own thickness and the row reads as speckle
            if box:
                kk = ((ox['P'] > lo - 0.004) & (ox['P'] < hi + 0.004)).all(1)
                ox = dict(P=ox['P'][kk], N=ox['N'][kk])
            if len(ox['P']) == 0:
                continue
            lay.append(dict(verts=ox['P'], normals=ox['N'], colors=np.tile((0.66, 0.66, 0.65), (len(ox['P']), 1)),
                            alpha=1.0, spacing=sp, rough=0.0))
        sc, _ = project(view, P, W, H)
        mg = (sc[:, 1].min() / H, 1 - sc[:, 1].max() / H, sc[:, 0].min() / W, 1 - sc[:, 0].max() / W)
        print('view %-7s %7d pts  spacing %.4f  margins T/B/L/R %.3f %.3f %.3f %.3f'
              % (vn, len(P), sp, *mg), flush=True)
        if min(mg) < 0.03:
            print('  WARNING: subject within 3%% of the frame edge')
        t = time.time()
        img = soft_render(P, N, np.tile((0.66, 0.66, 0.65), (len(P), 1)), np.zeros(len(P), int), view, W, H,
                          LIGHT, spacing=sp, ss=SS, layers=lay, **CLAY_KW)
        print('  clay %.1f s' % (time.time() - t), flush=True)
        tmp = os.path.join(outdir, '_tmp.png')
        Image.fromarray((np.clip(img, 0, 1) * 255).astype('uint8')).save(tmp)
        h8 = hashlib.sha256(open(tmp, 'rb').read()).hexdigest()[:8]
        nm = 'eagle%s_p%02d_%s_%s.png' % (('_' + tag) if tag else '', int(pas), vn, h8)
        os.replace(tmp, os.path.join(outdir, nm))
        print('  wrote %s' % nm, flush=True)
        panels.append((vn, img))

    # the sheet: one scale, so the panels are directly comparable
    if len(panels) >= 1:
        cols = 1 if len(panels) == 1 else 2
        rows = (len(panels) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * W, rows * H), (250, 250, 250))
        d = ImageDraw.Draw(sheet)
        for k, (vn, img) in enumerate(panels):
            x, y = (k % cols) * W, (k // cols) * H
            sheet.paste(Image.fromarray((np.clip(img, 0, 1) * 255).astype('uint8')), (x, y))
            # each label sits on a filled strip at the top of ITS OWN panel, with the panel outlined, so a reader
            # never has to infer which panel a label belongs to
            d.rectangle([x, y, x + W - 1, y + H - 1], outline=(205, 205, 205))
            lab = '%s  %.1f px/m  [%s]' % (vn, ppm, '+'.join(sorted(SHOW)))
            d.rectangle([x, y, x + W - 1, y + 24], fill=(238, 238, 238))
            d.text((x + 10, y + 6), lab, fill=(30, 30, 30))
        sp_path = os.path.join(outdir, 'sheet%s_p%02d.png' % (('_' + tag) if tag else '', int(pas)))
        sheet.save(sp_path)
        print('wrote %s' % os.path.basename(sp_path))


if __name__ == '__main__':
    main()
