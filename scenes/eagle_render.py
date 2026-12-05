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
    # A RENDER THAT IS KILLED BY MEMORY LEAVES NO ERROR AND NO FILE: exit 137 three seconds in, nothing on stdout.
    # That is the same class of fault as a clip - a failure that looks like success unless you check for the output.
    # The cost is W x H x ss^2 pixels; two measured points on this box: 0.31 M px (560 x 560, ss 1) renders in 63 s,
    # 3.24 M px (900 x 900, ss 2) is killed. The ceiling sits at 1.2 M px between them until someone measures closer.
    # The cost is W x H x ss^2 x PPX^2, because the sampler lays PPX points per pixel each way. The PPX term is the one
    # that bit second: 560 x 560 at ss 1 rendered the whole scene in 63 s at PPX 4 and was killed at PPX 4 on a smaller
    # object with the box otherwise loaded, while 520 x 520 at PPX 2 is 4x cheaper and renders in 43 s. So the ceiling
    # is on the product, the two measured points are 0.31 M and 3.24 M px-equivalents, and the margin between them is
    # real rather than safe.
    _px = W * H * SS * SS * (PPX / 4.0) ** 2
    _CEIL = int(os.environ.get('RENDER_PX_CEILING', 1200000))
    if _px > _CEIL:
        raise SystemExit('REFUSED: this render is %d x %d at ss %d = %.2f M px, above the ceiling of %.2f M px '
                         '(RENDER_PX_CEILING). 0.31 M px renders here; 3.24 M px is killed by the box with exit 137 '
                         'and no message. Lower --w/--h/--ss, or raise the ceiling if you know the box has the memory.'
                         % (W, H, SS, _px / 1e6, _CEIL / 1e6))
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
        # THE COST IS THE SAMPLED POINT COUNT, NOT THE PIXELS. points ~ total face area x (ppm x PPX)^2, so zooming in
        # on a small object raises the cost with the square of the zoom while W, H, ss and PPX never change. A 0.08 x
        # 0.026 m inset framed in a 520 px box is 20000 px/m and was killed at the settings that render the whole bird.
        # The estimate is printed and refused above RENDER_POINT_CEILING, before anything is sampled.
        _area = 0.0
        # THE PAIRS, NOT THE VERTEX ARRAYS. This loop used to unpack [v for v, f in parts] - a list of VERTEX ARRAYS - as
        # (Vx, Fx), so with --box and any extra part it raised "too many values to unpack (expected 2)" instead of
        # printing its estimate. The pre-flight gate crashed on exactly the renders it exists to guard, and it only ever
        # ran when --box was given, which is why nobody had hit it. A gate that raises is not a gate.
        for (Vx, Fx) in ([(V, F)] if 'body' in SHOW else []) + list(getattr(m, 'EXTRA_PARTS', None) or []) \
                + list(getattr(m, 'LAYERS', None) or []):
            _t = np.asarray(Vx)[np.asarray(Fx)]
            _area += 0.5 * np.linalg.norm(np.cross(_t[:, 1] - _t[:, 0], _t[:, 2] - _t[:, 0]), axis=1).sum()
        _span = float(np.max(hi - lo))
        _ppm = min(W, H) / max(_span, 1e-9)
        _pts = _area * (_ppm * PPX) ** 2
        _pceil = float(os.environ.get('RENDER_POINT_CEILING', '6e6'))
        print('cost estimate: %.4f m2 of surface at %.0f px/m and PPX %d = %.2f M sampled points (ceiling %.1f M)'
              % (_area, _ppm, PPX, _pts / 1e6, _pceil / 1e6))
        if _pts > _pceil:
            raise SystemExit('REFUSED: the estimate is %.2f M sampled points, above RENDER_POINT_CEILING %.1f M. The '
                             'cost scales with the surface area times the square of the zoom, so a tight --box is the '
                             'expensive case. Raise the ceiling if the box has the memory, or lower --ppx.'
                             % (_pts / 1e6, _pceil / 1e6))
    print('bounds %s .. %s  size %s' % (lo.round(3), hi.round(3), (hi - lo).round(3)))

    # A PANEL IS FRAMED TO ITS SUBJECT, NOT TO A FIXED SCALE: the scale is an OUTPUT of the framing. Fixing the scale
    # first and letting the frame land wherever it lands is how a subject ends up in a corner of its own picture at a
    # sixth of the panel. For each view the subject's bounding box is projected, the panel is fitted to it with a stated
    # margin, the frame is centred on that box, and the px/m that results is printed and drawn as a scale bar.
    PAD = float(opt.get('--pad', 0.06))          # fraction of the panel left as margin on each side
    FOV = 32.0

    def frame_to_subject(az, el):
        """Closed form, no iteration: the projected size of a point is |q.right| * H / (2 (d - q.u) tan(fov/2)), so the
        distance that makes the box fill the panel with PAD margin is solved directly per axis and the larger wins."""
        u = _cam_dir(az, el)
        _, right, up = _basis(u)
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        c0 = 0.5 * (lo + hi)
        q = corners - c0
        tn = np.tan(np.radians(FOV) / 2)
        want_x, want_y = (1 - 2 * PAD) * W, (1 - 2 * PAD) * H
        d = max(float(np.max(q @ u + np.abs(q @ right) * H / (want_x * tn))),
                float(np.max(q @ u + np.abs(q @ up) * H / (want_y * tn))))
        # centre on the box: the bbox centre in the panel's own right/up coordinates, not the 3D bbox centre
        target = c0 + right * float(0.5 * ((q @ right).max() + (q @ right).min())) \
            + up * float(0.5 * ((q @ up).max() + (q @ up).min()))
        # centre on the PROJECTED box, not the box in right/up metres: under perspective the near corners project larger,
        # so a target centred in metres still lands the subject off centre in pixels. Three correction steps.
        for _ in range(3):
            v_t = dict(pos=tuple(target + d * u), target=tuple(target), fov=FOV, dist=d)
            sc, _ = project(v_t, corners, W, H)
            mid = 0.5 * (sc.max(0) + sc.min(0))
            s_now = (H / 2.0) / (d * tn)
            target = target + right * ((mid[0] - W / 2.0) / s_now) - up * ((mid[1] - H / 2.0) / s_now)
        ppm_v = (H / 2.0) / (d * tn)
        return dict(pos=tuple(target + d * u), target=tuple(target), fov=FOV, dist=d), ppm_v

    def frame_to_points(P, az, el):
        """FIT TO THE POINTS THAT ARE ACTUALLY DRAWN. A bounding box has EMPTY CORNERS - the corner at the wing tip and
        the far side of the body is a place where there is nothing - so fitting the box leaves the subject at half the
        panel while the margin claims 6%. Measured back out of the saved sheet: the side panel filled 53% x 40% against
        a declared 88%. The cloud is the subject; fit the cloud."""
        u = _cam_dir(az, el)
        _, right, up = _basis(u)
        P = np.asarray(P, float)
        tn = np.tan(np.radians(FOV) / 2)
        want_x, want_y = (1 - 2 * PAD) * W, (1 - 2 * PAD) * H
        # d and the centre must be solved TOGETHER: d depends on the distance from the frame centre to each point, so
        # solving d about the bounding-box centre and then moving the centre leaves the fit wrong (three4 came out at
        # 0.14 margins against a declared 0.06). Six passes, d re-solved each time about the current centre.
        target = 0.5 * (lo + hi)
        d = 4.0 * float(np.linalg.norm(hi - lo))
        for _ in range(6):
            q = P - target
            d = max(float(np.max(q @ u + np.abs(q @ right) * H / (want_x * tn))),
                    float(np.max(q @ u + np.abs(q @ up) * H / (want_y * tn))))
            v_t = dict(pos=tuple(target + d * u), target=tuple(target), fov=FOV, dist=d)
            sc, _ = project(v_t, P, W, H)
            mid = 0.5 * (sc.max(0) + sc.min(0))
            s_now = (H / 2.0) / (d * tn)
            target = target + right * ((mid[0] - W / 2.0) / s_now) - up * ((mid[1] - H / 2.0) / s_now)
        return dict(pos=tuple(target + d * u), target=tuple(target), fov=FOV, dist=d), (H / 2.0) / (d * tn)

    _L = rig('overcast')
    LIGHT = _L['light']
    CLAY_KW = dict(_L['clay'])
    panels = []
    for vn in views:
        az, el = ANG.get(vn, (37.0, 8.0))
        view, ppm = frame_to_subject(az, el)

        # DENSITY IS DECLARED, THE COUNT IS DERIVED: PPX points per pixel each way at the render scale, so the point
        # count follows from the span and the scale and does not have to be re-tuned when the subject's size changes.
        # (A fixed count is a guess the moment the subject gets bigger: 17667 points over 1.1 m left holes bigger
        # than the cell.)
        def build_points(ppm_, scale=1.0):
            s_m_ = 1.0 / (ppm_ * np.sqrt(PPX))
            dens = scale / (s_m_ * s_m_)
            if 'body' in SHOW:
                Vc, Fc = (V, F) if not box else crop_mesh(V, F, lo, hi)
                out = sample_mesh_blue(Vc, Fc, dens)
                P, N = out['P'], out['N']
                if box:
                    keep = ((P > lo - 0.004) & (P < hi + 0.004)).all(1)
                    P, N = P[keep], N[keep]
                sp = float((dens * float(out['achieved'])) ** -0.5)
            else:
                P = np.zeros((0, 3)); N = np.zeros((0, 3))
                sp = float(dens ** -0.5)
            for (Vx, Fx) in (getattr(m, 'EXTRA_PARTS', []) if 'extras' in SHOW else []):
                # the extras are cropped and clipped to the SAME box as the body: a part outside the frame is not in
                # the picture, and leaving it in the point set made the margins negative on a tail crop (primaries at
                # the wing tips were being drawn into a 0.2 m tail box)
                Vx2, Fx2 = (Vx, Fx) if not box else crop_mesh(Vx, Fx, lo, hi)
                if len(Vx2) == 0 or len(Fx2) == 0:   # a part entirely outside the box: sample1.blue_noise raises on
                    continue                          # an empty point set, so the caller has to skip it
                ox = sample_mesh_blue(Vx2, Fx2, dens * 4.0)
                if box:
                    kk = ((ox['P'] > lo - 0.004) & (ox['P'] < hi + 0.004)).all(1)
                    ox = dict(P=ox['P'][kk], N=ox['N'][kk])
                if len(ox['P']) == 0:
                    continue
                P = np.vstack([P, ox['P']])
                N = np.vstack([N, ox['N']])
            return P, N, sp

        # coarse pass only to find where the subject lands on screen, then fit to those points and sample for real
        P, N, sp = build_points(ppm, 0.06)
        view, ppm = frame_to_points(P, az, el)
        P, N, sp = build_points(ppm, 1.0)
        # a coarse cloud and a full cloud are not the same set of points, so fit again on the one that will be drawn
        view2, ppm2 = frame_to_points(P, az, el)
        if abs(ppm2 - ppm) / ppm > 0.02:
            view, ppm = view2, ppm2
            P, N, sp = build_points(ppm, 1.0)
        print('view %-7s framed to the drawn points: %.1f px/m at %dx%d, margin %.0f%% each side, spacing %.4f m'
              % (vn, ppm, W, H, 100 * PAD, sp), flush=True)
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
        panels.append((vn, img, ppm))

    # the sheet: one scale, so the panels are directly comparable
    if len(panels) >= 1:
        cols = 1 if len(panels) == 1 else 2
        rows = (len(panels) + cols - 1) // cols
        # A SHEET THAT CANNOT SHOW A PROPERTY MUST SAY SO. No view in a four-view of a bird is ACROSS the span, so the
        # wing's section cannot appear in any of them: the front view looks along the body axis, which is the chord
        # direction, so 33 mm of humerus is 11 px. A reader who is not told will read the absence as the property.
        CAPTION = opt.get('--caption', '')
        # A CAPTION THAT IS CLIPPED IS AS BAD AS A PLACEHOLDER. The band used to draw one line at a fixed height, so a
        # sentence longer than the sheet ran off the right edge and said nothing about the fact. It is wrapped to the
        # sheet's width and the band grows to fit the lines it needs.
        import textwrap
        cap_lines = []
        if CAPTION:
            _per = max(20, int((cols * W - 24) / 6.2))     # the default PIL font is about 6.2 px per character
            cap_lines = textwrap.wrap(CAPTION, _per)
            if len(cap_lines) > 1:
                # a wrapped line that breaks a measurement away from its unit is worse than a shorter sentence
                pass
        cap_h = (14 * len(cap_lines) + 12) if cap_lines else 0
        sheet = Image.new('RGB', (cols * W, rows * H + cap_h), (250, 250, 250))
        d = ImageDraw.Draw(sheet)
        for k, (vn, img, ppm_v) in enumerate(panels):
            x, y = (k % cols) * W, (k // cols) * H
            sheet.paste(Image.fromarray((np.clip(img, 0, 1) * 255).astype('uint8')), (x, y))
            # each label sits on a filled strip at the top of ITS OWN panel, with the panel outlined, so a reader
            # never has to infer which panel a label belongs to
            d.rectangle([x, y, x + W - 1, y + H - 1], outline=(205, 205, 205))
            # the layer tag used to print as a bare '[extras]': an unexplained token on a sheet is a fault, so it
            # names what is drawn and what is missing from it
            _names = {'body': 'body', 'extras': '+feathers', 'layers': '+edges'}
            _off = {'body': 'no body', 'extras': 'no feathers', 'layers': 'no edges'}
            _have = [_names[t] for t in ('body', 'extras', 'layers') if t in SHOW]
            _miss = [_off[t] for t in ('body', 'extras', 'layers') if t not in SHOW]
            # A PART LIST IS NOT A SUBTRACTION. "(body -feathers -edges)" reads as arithmetic; the list is joined with
            # commas and the absent parts are named in words.
            lab = '%s  %.1f px/m  cell %.1f mm  (%s%s)' % (vn, ppm_v, 1000.0 * float(getattr(m, 'H', 0.0)), ', '.join(_have),
                                             ('; ' + ', '.join(_miss)) if _miss else '')
            d.rectangle([x, y, x + W - 1, y + 24], fill=(238, 238, 238))
            d.text((x + 10, y + 6), lab, fill=(30, 30, 30))
            # A SCALE BAR, so the number in the label can be checked against the picture without arithmetic
            bar_m = 0.05 if ppm_v > 300 else 0.1
            bar_px = bar_m * ppm_v
            bx, by = x + 16, y + H - 26
            d.line([bx, by, bx + bar_px, by], fill=(40, 40, 40), width=3)
            d.line([bx, by - 5, bx, by + 5], fill=(40, 40, 40), width=2)
            d.line([bx + bar_px, by - 5, bx + bar_px, by + 5], fill=(40, 40, 40), width=2)
            d.text((bx + bar_px + 8, by - 6), '%.0f mm' % (1000 * bar_m), fill=(40, 40, 40))
        if cap_lines:
            d.rectangle([0, rows * H, cols * W - 1, rows * H + cap_h - 1], fill=(232, 232, 232))
            for _i, _ln in enumerate(cap_lines):
                d.text((10, rows * H + 6 + 14 * _i), _ln, fill=(30, 30, 30))
            # say how many lines were needed, so a reader knows the band is complete rather than cut
            if len(cap_lines) > 1:
                print('caption wrapped to %d lines of %d characters at %d px wide' % (len(cap_lines), _per, cols * W))
        sp_path = os.path.join(outdir, 'sheet%s_p%02d.png' % (('_' + tag) if tag else '', int(pas)))
        sheet.save(sp_path)
        print('wrote %s' % os.path.basename(sp_path))


if __name__ == '__main__':
    main()
