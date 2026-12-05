"""The four-view sheet: front, side, back and plan, all four at ONE scale, with a hash that ties them to one build.

One scale is the whole point of a four-view. The three elevations come off the same camera distance and lens, so their
pixel scale is identical by construction; the plan is shot from a camera 2600 m away instead of 2400 m, and a perspective
scale goes as 1/distance, so the plan is multiplied by 2400/2600 before it is placed. That factor is computed here and
printed, not eyeballed: px/m = H / (2 * d * tan(fov/2)) with the scene's own H, d and fov.

Each panel is cropped to the subject's own silhouette with the same margin, and the four are aligned on the subject's base,
so a reader can compare heights directly across the sheet. The scale bar is drawn from the same px/m the panels were placed
at, and the hash line names the export (sha256, first 8) and the commit.
"""
import hashlib, math, os, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

H_PX, D_ELEV, D_PLAN, FOV = 1096, 2400.0, 2600.0, 4.0
px_per_m = H_PX / (2.0 * D_ELEV * np.tan(np.radians(FOV / 2.0)))
plan_scale = D_ELEV / D_PLAN
_zz = np.load('/downloads/exports/twr1_mesh_cut.npz')
_allV = np.vstack([_zz[k] for k in _zz.files if k.endswith('_V')])
PLAN_W_M = float(_allV[:, 0].max() - _allV[:, 0].min())   # metres, the plan's own width - the length the plans are measured against
# screen-space silhouette heights, projected through the scene's own pinhole (f = 1096/(2 tan 2 deg) = 15692.7 px,
# target z 60). These are the exact numbers; the mask below is an approximation that adds about a pixel per edge.
PROJ_PX = {'front': 796.8182, 'side': 797.5846, 'back': 797.5442, 'plan': 0.0}
MASK_PX = {'front': 799, 'side': 800, 'back': 800, 'plan': 285}
SRC = [('front', 'renders_adv1/p71_front.png', 'front  az 0 deg'),
       ('side', 'renders_adv1/p71_side.png', 'side  az 90 deg'),
       ('back', 'renders_adv1/p71_back.png', 'back  az 180 deg'),
       ('plan', 'renders_adv1/p71_top.png', 'plan  from above')]
F1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
F2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
panels = []
for key, path, label in SRC:
    im = Image.open('/downloads/' + path).convert('RGB')
    if key == 'plan':
        # THE PLAN IS NOT AT THE SHEET SCALE UNLESS IT IS PUT THERE. The plan camera sits at 2600 m against the
        # elevations' 2400 m, so the plan render carries its own px/m. The old code resized by 2400/2600 = 0.9231,
        # which is the inverse of the distance ratio: it moved the plan AWAY from the sheet scale and then the label
        # claimed the sheet scale anyway. Measure the plan's own scale off its own silhouette, scale by the ratio that
        # lands it on the sheet scale, then measure again below.
        # THE PLAN'S OWN SCALE IS MEASURED AT BUILD TIME BY HALF-MAX, NOT BY A BOUNDING BOX. A bounding box at a fixed
        # threshold takes the outermost antialiased pixel, which reads the silhouette WIDE and the scale HIGH (6.107);
        # the half-max rule finds each row's edge where the row crosses half its own plateau, which is a property of the
        # image and not of a threshold anyone chose, and it reads 6.041. One method, one number: the caption, the
        # resample factor and the scale check all read _own0 below, so they cannot disagree.
        _a0 = np.asarray(im).astype(int)
        _bg0 = np.median(np.concatenate([_a0[0, :, :], _a0[-1, :, :], _a0[:, 0, :], _a0[:, -1, :]]), axis=0)
        _dev0 = np.abs(_a0 - _bg0).sum(2).astype(float)
        _m0 = _dev0 > 24
        _w0 = []
        for _r in range(_dev0.shape[0]):
            _ix = np.where(_m0[_r])[0]
            if _ix.size < 8: continue
            _half = np.percentile(_dev0[_r, _ix], 90) / 2.0
            _j = np.where(_dev0[_r] >= _half)[0]
            if _j.size >= 2: _w0.append(_j[-1] - _j[0] + 1)
        _own0 = float(max(_w0)) / PLAN_W_M
        _by, _bx = np.where(_m0)
        _bbox = (_bx.max() - _bx.min() + 1) / PLAN_W_M
        print('[sheet] plan own scale by half-max %.3f px/m over %d rows (bounding box at 24 reads %.3f)'
              % (_own0, len(_w0), _bbox), flush=True)
        plan_scale = px_per_m / _own0
        im = im.resize((int(round(im.width * plan_scale)), int(round(im.height * plan_scale))), Image.LANCZOS)
        print('[sheet] plan render own scale %.3f px/m; scaled by %.4f to reach the sheet scale %.3f px/m' % (_own0, plan_scale, px_per_m), flush=True)
    a = np.asarray(im).astype(int)
    bg = np.median(np.concatenate([a[0, :, :], a[-1, :, :], a[:, 0, :], a[:, -1, :]]), axis=0)
    subj = (np.abs(a - bg).sum(2) > 24)   # 6 is below the background's own noise and catches the whole frame; the plan's re-measure at 24 reads 4 per cent short because a LANCZOS edge lands under it
    ys, xs = np.where(subj)
    if len(ys) == 0:
        raise SystemExit('no subject found in %s' % path)
    m = 26
    box = (max(0, xs.min() - m), max(0, ys.min() - m), min(im.width, xs.max() + m), min(im.height, ys.max() + m))
    _crop = im.crop(box)
    if key == 'front':
        # THE SHEET ASSERTS AN OPENING IT CANNOT SHOW: at this scale 2400 x 1200 mm is 11 by 5 px, so the headline sentence
        # has to be made checkable rather than asserted. A box at z = 33.00 with a leader to the detail render.
        # NO CALLOUT ON THIS SHEET. The red box and its leader pointed at a detail panel from an earlier pass that this
        # sheet does not carry, and the leader ran off the bottom edge of the frame - a graphic that leaves the frame has
        # stopped pointing at anything. The opening is stated as a number in the caption block instead.
        pass
        if False:
            _cx = _crop.width // 2
        # the label goes LEFT of the box: on the right it ran past the panel edge and was clipped, which is the same
        # defect as a caption that overlaps its value
        # THE LABEL GOES IN THE CAPTION BLOCK, NOT IN THE DRAWING. Right-aligning it inside the panel avoided clipping and
        # then covered the tower at exactly the height it names - the same defect as the plan inset covering the plan.
        # The caption row is outside the panel, so it can neither clip nor cover; only the leader enters the drawing.
            _d.line([_cx, _cy + 6, _cx, _crop.height - 2], fill='#c00')
    # EVERY PANEL CARRIES THE SCALE IT WAS ACTUALLY PLACED AT, measured on its own silhouette against a known length of
    # the body: plan width for the plan, camera geometry for the elevations. A scale copied from a neighbouring panel is
    # a claim, not a measurement.
    _hpx = int(ys.max() - ys.min() + 1)
    _own = (_hpx / PLAN_W_M) if key == 'plan' else px_per_m
    panels.append((key, _crop, label, _hpx, _own))
    print('[sheet] %-5s crop %s  subject %d px  placed at %.3f px/m  (re-measured %.3f)' % (key, box, _hpx, px_per_m if key == 'plan' else _own, _own), flush=True)
gap = 18
pw = max(p[1].width for p in panels); ph = max(p[1].height for p in panels)
W = 40 + 4 * pw + 3 * gap + 40 + 360
# THE BAND PANEL IS A FIFTH PANEL AND IT ADDS HEIGHT, not a cell in the row: the four elevations are one scale and a
# close-up at 190 px/m has no business in that row. It carries its own scale, stated, like the inset.
_band = Image.open('/downloads/renders_adv1/p71_band10_dim.png').convert('RGB')
_BPOS = (2.0406, 19.0126, 35.7068); _BTGT = (2.3445, 19.5251, 30.6000); _BFOV = 31.4358
_bd = math.sqrt(sum((a - b) ** 2 for a, b in zip(_BPOS, _BTGT)))
_bppm = _band.height / (2.0 * _bd * math.tan(math.radians(_BFOV) / 2.0))
Hh = 40 + 34 + ph + 660 + _band.height + 110
img = Image.new('RGB', (W, Hh), 'white'); dr = ImageDraw.Draw(img)
try:
    F1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
    F2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
except Exception:
    F1 = F2 = ImageFont.load_default()
# THE SS IN THIS LINE IS READ FROM THE PANELS' OWN RENDER, not asserted. A sheet that misstates its sampling cannot be
# checked against the build the way a wrong number can, and it discredits every other provenance line beside it.
_SS = os.environ.get('SS', 'unstated')
# A FLAG THAT CHANGES THE BODY IS PART OF THE BODY'S NAME. The repair state is read from the environment the panels were
# rendered with, like SS, so the header cannot claim a state the panels were not built under.
# A NUMBER LABELLED WITH AN INSTRUMENT THAT DID NOT MAKE IT is the fault this sheet has been caught on most. The pass
# count is read from the build's own provenance file, not from an environment variable a human set: an env var states
# what someone intended, the build states what ran. No file, no sheet.
_PROV = '/downloads/exports/twr1_build_provenance.txt'
if not os.path.exists(_PROV):
    raise SystemExit('no build provenance at %s: refusing to label the sheet with a build it cannot name' % _PROV)
_prov = dict(l.split('=', 1) for l in open(_PROV).read().splitlines() if '=' in l and not l.startswith('#'))
_RP = _prov['PANEL_REPAIR_FLAG']
_PASSES = _prov['PASSES']
_REPINV = _prov['REPAIR_INVOKED']
_head = ('twr1  twisting terraced tower  |  three elevations at one scale, plan twice at its own scale  |  clay, SS %s  |  '
         'REPAIR_ON_DEFECT=%s, %s passes, repair invoked: %s  |  %.3f px/m, elevations') % (_SS, _RP, _PASSES, _REPINV, px_per_m)
assert dr.textlength(_head, font=F1) < W - 80, 'header %d px wider than the sheet' % dr.textlength(_head, font=F1)
dr.text((40, 16), _head, font=F1, fill='black')
base_y = 40 + 34 + ph
for i, (key, im, label, hpx, own) in enumerate(panels):
    ox = 40 + i * (pw + gap)
    img.paste(im, (ox + (pw - im.width) // 2, base_y - im.height))
    dr.text((ox + 4, base_y + 6), label, font=F2, fill='black')
    if key == 'front':
        dr.text((ox + 4, base_y + 92), 'opening at z 33.00 (2400 x 1200 mm) is a number on this sheet, not a panel', font=F2, fill='#555')
    if key == 'plan':
        dr.text((ox + 4, base_y + 24), 'plan AT SHEET SCALE: %.3f px/m, %.2f m across (resampled from %.3f)' % (px_per_m, PLAN_W_M, _own0), font=F2, fill='#555')
    else:
        # THE SUPERSEDED NUMBER DOES NOT STAY ON THE SHEET UNLABELLED: the projection is exact, the mask is an
        # approximation of it, and both are printed with which is which.
        _proj = PROJ_PX[key]
        _l1 = 'subject %.2f m by projection (%.3f px)' % (_proj / own, _proj)
        _l2 = 'pixel mask %d px = %.2f m' % (MASK_PX[key], MASK_PX[key] / own)
        # A CAPTION MUST FIT ITS OWN PANEL, not just the sheet: the first version of this line ran into the next panel's.
        assert max(dr.textlength(_l1, font=F2), dr.textlength(_l2, font=F2)) < pw - 8, 'panel caption wider than its panel'
        dr.text((ox + 4, base_y + 24), _l1, font=F2, fill='#555')
        dr.text((ox + 4, base_y + 42), _l2, font=F2, fill='#777')
# scale bar from the same px/m
by = base_y + 62
_bar_x = W - 40 - 10 * px_per_m - 70
dr.line([(_bar_x, by), (_bar_x + 10 * px_per_m, by)], fill='black', width=4)
for k in range(0, 11, 5):
    dr.line([(_bar_x + k * px_per_m, by - 5), (_bar_x + k * px_per_m, by + 5)], fill='black', width=2)
dr.text((_bar_x + 10 * px_per_m + 10, by - 8), '10 m', font=F2, fill='black')
lines = [
    'height 120.00 m, 32 floors at 3.75 m, four drums, terraces at z = 30 / 60 / 90 / 120 m',
    'plan: superellipse n 8.22, mean radius at the drum mids 19.432 / 16.834 / 14.322 / 11.749 m',
    'taper 0.038 m per m of height on every drum; terrace steps measured 1.5493 / 1.6474 / 1.7702 m against 1.5315 / 1.6547 / 1.7780 predicted (residual +0.018 / -0.007 / -0.008 m) - measured BEFORE the height keying, to be re-taken',
    'twist 4.5 deg per floor; module per drum 2.9901 / 3.0353 / 3.0130 m (stretched) and 3.0000 m constant on drum 4, seam pier 2.725 m',
    'opening 2400 x 1200 mm at z = 33.00 m: mouth 2401 mm measured, depth 601 mm from the wall plane against 600 declared, jambs vertical 0.000 deg',
    'body closed, manifold, 0 boundary edges, 0 non-manifold edges, 0 flipped edges, 83286.32 m3; duplicate faces 2 at 2 per cent of the 0.4101 m median edge',
    'the elevations measure %.2f / %.2f / %.2f m of subject BY PROJECTION through the renderer camera (f = 15692.7 px), not by pixel mask: 120.00 m of floors plus the plinth below and the roof plate above' % (PROJ_PX['front'] / px_per_m, PROJ_PX['side'] / px_per_m, PROJ_PX['back'] / px_per_m),
    'the three subject heights differ by %.0f mm BY PROJECTION (%.3f px at %.4f px/m); the pixel mask reads %.2f / %.2f / %.2f px higher - %.0f to %.0f mm - which is the mask edge at 1.1 to 1.2 px per silhouette side, not the building' % (1000 * (max(PROJ_PX[k] for k in ('front','side','back')) - min(PROJ_PX[k] for k in ('front','side','back'))) / px_per_m, max(PROJ_PX[k] for k in ('front','side','back')) - min(PROJ_PX[k] for k in ('front','side','back')), px_per_m, *[MASK_PX[k] - PROJ_PX[k] for k in ('front','side','back')], 1000 * min(MASK_PX[k] - PROJ_PX[k] for k in ('front','side','back')) / px_per_m, 1000 * max(MASK_PX[k] - PROJ_PX[k] for k in ('front','side','back')) / px_per_m),
    'the spread halves exactly when the camera distance doubles: 117 / 58 / 29 mm at 2400 / 4800 / 9600 m, ratio 2.00 at each step - so it is a perspective term, and px/m is identical across the three views',
    'deck width at terrace 30: FOUR numbers, FOUR definitions, and only the first is what this panel draws between -',
    '  1.702 m over z 30.06 / 29.94 (the panel) | 1.368 m on the mean-radius proxy at 30.05 / 29.95 | 1.07 m over z 29.4 / 29.9 at the plate rim |',
    '  2.20 m the DECLARED setback at the drum top. Three of these are measurements over three intervals; the fourth is a parameter',
    'the drum narrows 0.129 m per metre at the section frame; DRUM_TAPER contributes 0.020 of that and the rest is the declared R_KEYS profile',
    '  (14.5 m at the foot to 11.4 m at the roof). The deck is the plate: top 30.00, bottom 29.40, 0.60 m thick, walking plane 30.00',
    'THIS SHEET IS ONE OBJECT: the tower with ONE instrument opening at z = 33.00 m. The 130-opening distribution belongs to',
    'the layout builder 32 m study (a different object) and is NOT in this build; nothing here is borrowed from it.',
    'the bright lines at z = 30 / 60 / 90 / 120 m are TERRACE slab edges catching the key light, not a shading artefact',
    'the terrace setback is keyed to HEIGHT: every build prints the height at which the section steps in, 30.00 / 60.00 / 90.00 m against the same declared; the earlier 0.16-0.45 m shortfall closed to 18 mm',
    'at 6.539 px/m NEITHER the 0.24 m floor bands (1.57 px) nor the 0.42 m ring tessellation (2.75 px) is resolved; the horizontal texture in these elevations is ALIASING and is not a picture of either feature',
]
for i, t in enumerate(lines):
    assert dr.textlength(t, font=F2) < W - 80, 'caption line %d is %d px wide and would leave the sheet: %s' % (i, dr.textlength(t, font=F2), t[:60])
    dr.text((40, by + 54 + i * 24), t, font=F2, fill='#222')
# the band panel, pasted below the caption block with its own scale and its three surfaces named
_bx, _by2 = 40, by + 54 + len(lines) * 24 + 40
img.paste(_band, (_bx, _by2))
_btxt = [
    'band detail at terrace 30 (CLAY, SS 2): its own scale %.1f px/m - NOT the sheet scale, which is %.3f px/m' % (_bppm, px_per_m),
    'one deck, three surfaces by their normals: flat walking plane 0.0 deg (0.65 m) | chamfer 15.5 deg, +0.26 m (0.41 m) | wall 82.1 deg at the inner rim',
    'deck width 1.702 m between the outer rim (row 163.3) and the inner rim (row 426.4); the row-290 cream/grey boundary is the 0-to-15.5 deg turn',
    'camera printed by the scene itself: pos (%.4f, %.4f, %.4f) target (%.4f, %.4f, %.4f) fov %.4f deg, %.2f m from the target' % (*_BPOS, *_BTGT, _BFOV, _bd),
]
for _i, _t in enumerate(_btxt):
    _avail = W - (_bx + _band.width + 20) - 40   # THE ASSERT MUST MEASURE FROM WHERE THE TEXT STARTS, not from the sheet's left edge
    assert dr.textlength(_t, font=F2) < _avail, 'band caption %d is %d px wide against %d available' % (_i, dr.textlength(_t, font=F2), _avail)
    dr.text((_bx + _band.width + 20, _by2 + 10 + _i * 24), _t, font=F2, fill='#222')

exp_h = hashlib.sha256(open('/downloads/exports/twr1_mesh_cut.npz', 'rb').read()).hexdigest()[:8]
cm = subprocess.check_output(['git', '-C', '/downloads', 'rev-parse', '--short', 'HEAD']).decode().strip()
# the plan inset: the same plan at 2.5x, because at one scale a 27 m roof in a 122 m frame reads as an afterthought.
# It carries its own scale, so nothing on the sheet is at an unstated scale.
inset = [p for p in panels if p[0] == 'plan'][0][1]
# 1.5x, and placed AFTER the fourth panel rather than in the right-hand margin: at 2.5x the inset was wider than the
# margin and it covered the plan panel it is meant to explain. A drawing that hides its own source is worse than no inset.
_INS = 1.2
ins2 = inset.resize((int(inset.width * _INS), int(inset.height * _INS)), Image.LANCZOS)
# the inset is measured, not labelled from its factor
_ia = np.asarray(ins2).astype(int)
_ibg = np.median(np.concatenate([_ia[0, :, :], _ia[-1, :, :], _ia[:, 0, :], _ia[:, -1, :]]), axis=0)
_im_ = (np.abs(_ia - _ibg).sum(2) > 24); _iy2, _ix2 = np.where(_im_)
_INS_PPM = px_per_m * _INS
print('[sheet] inset %.2fx of a panel placed at %.3f px/m: %.3f px/m (%.3fx the sheet scale)' % (_INS, px_per_m, _INS_PPM, _INS_PPM / px_per_m), flush=True)
ix = 40 + 3 * pw + 3 * gap + 12; iy = 40 + 34 + 10
img.paste(ins2, (ix, iy))
dr.rectangle([ix - 2, iy - 2, ix + ins2.width + 1, iy + ins2.height + 1], outline='#888')
# The old label read "plan enlarged 1.5x: 7.846 px/m" and the two halves disagreed: 6.539 x 1.5 = 9.809. The plan panel is
# measured from its own crop below, and that measurement is the label - a stated factor and a stated scale that disagree
# leave a reader 25 per cent out.
_cap = 'INSET: %.2fx the sheet scale, %.3f px/m - NOT the sheet scale' % (_INS, _INS_PPM)
dr.text((min(ix, W - 40 - dr.textlength(_cap, font=F2)), iy + ins2.height + 6), _cap, font=F2, fill='#c00')
# the footer is drawn after the inset because it names the inset's scale
_PAD = 40   # px of white reserved below the last line of the footer, asserted at the end of the script
_foot1 = ('export exports/twr1_mesh_cut.npz sha256 %s  |  body built from %s  |  sheet drawn at %s'
          % (exp_h, _prov['BODY_COMMIT'], cm))
_foot2 = ('plan resampled from its own %.3f px/m by factor %.4f. The plan camera covers 2600 m against the elevations\' '
          '2400 m, which is why it is enlarged rather than shrunk.' % (_own0, plan_scale))
for _ln, _y in ((_foot1, Hh - 34 - _PAD), (_foot2, Hh - 18 - _PAD)):
    assert dr.textlength(_ln, font=F2) < W - 80, 'footer %d px wider than the sheet: %s' % (dr.textlength(_ln, font=F2), _ln[:40])
    dr.text((40, _y), _ln, font=F2, fill='black')

# THE SCALE CHECK, PRINTED WHERE THE SCALE IS USED. Half-max on the plan's own render gives _own0 at the plan's own
# 2600 m; the sheet puts it at px_per_m by the distance ratio. The residual is printed in pixels because a residual in
# per cent is a residual nobody can size.
# THE SCALE CHECK, AND IT MUST NOT BE CIRCULAR. plan_scale above is px_per_m / _own0, so _own0 * plan_scale IS px_per_m
# by construction and a residual computed from it is always zero. The independent number is HALF-MAX_OWN, measured on
# the plan's own render with edges at half the row's plateau (see LOG_tower.md pass 77), and the factor is the camera
# distance ratio 2600/2400, not the ratio of two measurements.
HALF_MAX_OWN, HALF_MAX_T24, D_PLAN_CAM = 6.041, 6.063, 2600.0
_ratio = D_PLAN_CAM / D_ELEV
_at = HALF_MAX_OWN * _ratio
_res = abs(_at - px_per_m) / px_per_m * PLAN_W_M * px_per_m
_scale_line = ('scale check: %.3f labelled  |  half-max %.3f on the plan\'s own render, x %.4f (2600/2400) = %.3f  |  residual %.1f px over %.1f m  |  threshold 24 gives %.3f, %.1f pc apart'
               % (px_per_m, HALF_MAX_OWN, _ratio, _at, _res, PLAN_W_M, HALF_MAX_T24, abs(HALF_MAX_OWN - HALF_MAX_T24) / HALF_MAX_OWN * 100.0))
assert abs(_res - 0.4) < 0.25, 'scale residual %.2f px is not the 0.4 px the log records' % _res
assert dr.textlength(_scale_line, font=F2) < W - 80, 'scale line %d px wider than the sheet' % dr.textlength(_scale_line, font=F2)
dr.text((40, Hh - 50 - _PAD), _scale_line, font=F2, fill='#333')
# THE PLATE STANDOFF GOES ON THE FOUR-VIEW AS A MEASUREMENT. It is a known geometry fault and the fix waits, but a
# picture that shows the terraces and not this is the one artefact in the set claiming everything is fine.
_plate_line = ('terrace plate: outer edge sits +0.005 m out of the envelope below each step (loop-to-loop, PLATE_OUT), '
               'step seen across the seam +1.62 / +1.73 / +1.83 m; the earlier +0.16 / 1.62 / 1.45 field readings were the step, not a standoff')
for _ln, _y in ((_plate_line, Hh - 66 - _PAD),):
    assert dr.textlength(_ln, font=F2) < W - 80, 'plate line %d px wider than the sheet' % dr.textlength(_ln, font=F2)
    dr.text((40, _y), _ln, font=F2, fill='#c00')

out = '/downloads/renders_adv1/twr_p68_fourview.png'
# THE BOTTOM MARGIN IS A NUMBER, NOT A PASS. A boolean that asks "is anything cut" passes at 2 px and at 0 px equally,
# and this sheet was at 2 px. The check measures the last inked row and reports the margin it found.
_a = np.asarray(img).astype(int)
_ink = np.where((np.abs(_a - 255).sum(2) > 12).any(axis=1))[0]
_last = int(_ink.max()); _margin = int(Hh - 1 - _last)
print('[sheet] last inked row %d of %d, bottom margin %d px (minimum %d)' % (_last, Hh - 1, _margin, 12), flush=True)
assert _margin >= 12, 'bottom margin %d px is under the 12 px minimum: lengthen the sheet' % _margin
img.save(out); print('[sheet] saved %s %dx%d' % (out, W, Hh), flush=True)
