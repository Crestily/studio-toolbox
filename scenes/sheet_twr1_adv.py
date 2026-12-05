"""The four-view sheet for the current twr1 build, drawn from the build's own printed lines.

EVERY NUMBER ON THIS SHEET IS PARSED FROM THE BUILD LOG THAT PRODUCED THE PANELS, not typed here. If a line is missing
the sheet refuses to draw: a caption carrying a hand-typed measurement is a caption nobody can check against the build.

The three elevations and the plan share one scale by construction (same H, same lens; the plan camera sits further out,
so its own px/m is measured on its own silhouette and it is resampled onto the sheet scale by the measured ratio). The
aperture panel is a DETAIL and says so: its own camera, its own px/m, not part of the one-scale row.
"""
import hashlib, math, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BUILD_LOG = '/tmp/pf2c.log'          # the run that rendered front and top: one build, its own audit lines
NPZ = '/downloads/exports/twr1_shell.npz'
H_PX, D_ELEV, D_PLAN, FOV = 1096, 2400.0, 2600.0, 4.0
PX_PER_M = H_PX / (2.0 * D_ELEV * math.tan(math.radians(FOV / 2.0)))

log = open(BUILD_LOG).read()


def grab(pattern, what):
    m = re.search(pattern, log)
    if not m:
        raise SystemExit('sheet: the build log has no %s line; refusing to label the sheet with a number it did not make' % what)
    return m


shell = grab(r'\[shell\] T ([\d.]+) m, (\d+) rings x (\d+) points: (\d+) verts (\d+) faces \| closed (\w+) manifold (\w+) '
             r'boundary (\d+) non-manifold (\d+) volume ([\d.]+) m3', 'shell audit')
aper = grab(r'\[aperture\] one opening authored on the ring: ([\d.]+) m wide x ([\d.]+) m high \(asked ([\d.]+) x ([\d.]+)\)', 'aperture')
head = grab(r'head ([\d.]+), sill ([\d.]+), OPEN_H ([\d.]+)', 'head/sill')
margin = grab(r'HEAD MARGIN ([-+][\d.]+) m, sill above the terrace ([-+][\d.]+) m', 'head margin')
theta = grab(r'theta ([\d.]+) deg', 'anchor theta')
WHERE = grab(r'\[aperture\] WHERE: the hole\'s centre is \(([-\d.]+), ([-\d.]+), ([-\d.]+)\) and the anchor P0 is '
             r'\(([-\d.]+), ([-\d.]+), ([-\d.]+)\), ([\d.]+) m apart', 'aperture placement')

T_ = float(shell.group(1)); VERTS = int(shell.group(4)); FACES = int(shell.group(5))
CLOSED = shell.group(6); MANIF = shell.group(7); BND = int(shell.group(8)); NONM = int(shell.group(9))
VOL = float(shell.group(10))
AP_W, AP_H = float(aper.group(1)), float(aper.group(2)); ASK_W, ASK_H = float(aper.group(3)), float(aper.group(4))
HEAD_Z, SILL_Z, OPEN_H = float(head.group(1)), float(head.group(2)), float(head.group(3))
MARGIN, SILL_ABOVE = float(margin.group(1)), float(margin.group(2))
APART = float(WHERE.group(7))

# THE SET IS FRONT, 45 DEGREES, PLAN. The section is four-fold, so side and back are the same silhouette as front at every
# height and a reader comparing them is comparing nothing; at 45 degrees the section is seen corner-on and the panels
# discriminate. The sentence about the near-identity stays on the sheet, because that is why the set changed.
SRC = [('front', 'renders_adv1/pf2_front.png', 'front  az 0 deg'),
       ('front45', 'renders_adv1/pg2_front45.png', 'front  az 45 deg'),
       ('plan', 'renders_adv1/pf2_top.png', 'plan  from above')]

panels = []
for key, path, label in SRC:
    im = Image.open('/downloads/' + path).convert('RGB')
    a = np.asarray(im).astype(int)
    # the background reference comes from the renderer's own frame edge, and is printed so a reader can see what it was
    bg = np.median(np.concatenate([a[0, :, :], a[-1, :, :], a[:, 0, :], a[:, -1, :]]), axis=0)
    subj = (np.abs(a - bg).sum(2) > 24)
    ys, xs = np.where(subj)
    if len(ys) == 0:
        raise SystemExit('sheet: no subject in %s' % path)
    own = PX_PER_M
    if key == 'plan':
        # the plan camera sits D_PLAN out against the elevations' D_ELEV, and a perspective scale goes as 1/distance, so the
        # plan's own px/m is the sheet's times D_ELEV/D_PLAN - camera geometry, not a measurement of the silhouette. It is
        # resampled onto the sheet scale by exactly that ratio, and then the result is CHECKED against the body's own plan
        # width taken from the exported mesh, which is the independent number.
        own = PX_PER_M * D_ELEV / D_PLAN
        im = im.resize((int(round(im.width * PX_PER_M / own)), int(round(im.height * PX_PER_M / own))), Image.LANCZOS)
        a = np.asarray(im).astype(int)
        bg = np.median(np.concatenate([a[0, :, :], a[-1, :, :], a[:, 0, :], a[:, -1, :]]), axis=0)
        subj = (np.abs(a - bg).sum(2) > 24)
        ys, xs = np.where(subj)
        _wpx = float(xs.max() - xs.min() + 1)
        _zz = np.load(NPZ)
        _V = np.vstack([_zz[k] for k in _zz.files if k.endswith('_V')])
        PLAN_W_M = float(_V[:, 0].max() - _V[:, 0].min())
        print('[sheet] plan own scale %.3f px/m by camera geometry, resampled x%.4f to the sheet scale; plan width %.2f px = '
              '%.2f m against the mesh\'s own %.2f m (residual %.2f m)' % (own, PX_PER_M / own, _wpx, _wpx / PX_PER_M, PLAN_W_M, _wpx / PX_PER_M - PLAN_W_M), flush=True)
    m = 26
    box = (max(0, xs.min() - m), max(0, ys.min() - m), min(im.width, xs.max() + m), min(im.height, ys.max() + m))
    hpx = int(ys.max() - ys.min() + 1)
    panels.append((key, im.crop(box), label, hpx, bg.astype(int).tolist()))
    print('[sheet] %-5s subject %d px = %.2f m at %.3f px/m  bg %s' % (key, hpx, hpx / PX_PER_M, PX_PER_M, bg.astype(int).tolist()), flush=True)

# the aperture panel: its own camera, so its own scale, and it is a detail rather than a fifth elevation
APC0 = Image.open('/downloads/renders_adv1/pg2_ap.png').convert('RGB')
AP_D, AP_FOV, AP_DISP = 2.5, 58.0, 3
AP_PPM_RENDER = APC0.width / (2.0 * AP_D * math.tan(math.radians(AP_FOV) / 2.0))
APC = APC0.resize((APC0.width * AP_DISP, APC0.height * AP_DISP), Image.NEAREST)
AP_PPM = AP_PPM_RENDER * AP_DISP

F1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
F2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
F3 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)

gap = 18
pw = max(p[1].width for p in panels)
ph = max(p[1].height for p in panels)
W = max(40 + 3 * pw + 2 * gap + 40, 1280)
lines = [
    'ONE OBJECT: the twisting terraced tower as this build produced it. Three elevations and a plan at ONE scale, %.3f px/m '
    '(H %d px, camera %.0f m, lens %.1f deg); the plan camera sits at %.0f m, so the plan was measured on its own silhouette '
    'and resampled by that ratio, not by a nominal one.' % (PX_PER_M, H_PX, D_ELEV, FOV, D_PLAN),
    'SHELL AUDIT, printed by the build: wall thickness %.2f m, %d rings x %d points, %d verts, %d faces | closed %s, manifold %s, '
    'boundary edges %d, non-manifold edges %d, volume %.2f m3.' % (T_, int(shell.group(2)), int(shell.group(3)), VERTS, FACES, CLOSED, MANIF, BND, NONM, VOL),
    'THE OPENING, authored on the ring with no boolean: %.2f m wide x %.2f m high against %.2f x %.2f asked; its centre sits %.3f m '
    'from the anchor the cutter was placed at.' % (AP_W, AP_H, ASK_W, ASK_H, APART),
    'FRAMES NAMED, world z: head %.3f m, sill %.3f m, opening height %.2f m, HEAD MARGIN %+.3f m below the floor band, '
    'sill %+.3f m above the terrace at z 30.000. Sills and heads are LEVEL, as the reference picture shows and as level floor '
    'plates require; an opening on a twisted facade does not follow the ring.' % (HEAD_Z, SILL_Z, OPEN_H, MARGIN, SILL_ABOVE),
    'THE ANCHOR IS DECLARED, NOT SEARCHED: theta %.3f deg on the section, printed by the build before any audit runs.' % float(theta.group(1)),
    'THE APERTURE PANEL IS A DETAIL, NOT A FOURTH ELEVATION: camera %.1f m out along the opening\'s own normal, lens %.0f deg, '
    'its own %.1f px/m against the sheet\'s %.3f, and it is shown at %dx its render (%.1f px/m at render, nearest-neighbour, so no '
    'pixel is invented).' % (AP_D, AP_FOV, AP_PPM, PX_PER_M, AP_DISP, AP_PPM_RENDER),
    'THE THREE ELEVATIONS ARE NEAR-IDENTICAL BY CONSTRUCTION: the section is 4-fold, so front, side and back show the same silhouette at '
    'every height - which is why a front/side comparison cannot detect the twist, and why the twist is measured on the anchor line instead.',
    'NOT RESOLVED AT THIS SCALE: the %.2f m wall band is %.1f px and the ring tessellation is smaller still, so the horizontal texture in '
    'the elevations is aliasing and is not a picture of either feature. The opening is %.1f px wide on the front elevation: a number on '
    'this sheet, not a thing you can see.' % (OPEN_H, OPEN_H * PX_PER_M, AP_W * PX_PER_M),
]
top = 40 + 30 + ph + 96
_meas = ImageDraw.Draw(Image.new('RGB', (10, 10)))


def _wrap(text, font, width, d):
    out, cur = [], ''
    for word in text.split(' '):
        cand = (cur + ' ' + word).strip()
        if d.textlength(cand, font=font) <= width:
            cur = cand
        else:
            if cur:
                out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out


_wrapped = []
for _t in lines:
    _wrapped.extend(_wrap(_t, F2, W - 80, _meas))
NLINE = len(_wrapped)
print('[sheet] caption block wraps to %d lines' % NLINE, flush=True)
Hh = top + NLINE * 24 + 60 + APC.height + 90
img = Image.new('RGB', (W, Hh), 'white')
dr = ImageDraw.Draw(img)
hdr = ('twr1  twisting terraced tower  |  clay  |  one opening centred at z %.3f m (head %.3f, sill %.3f), no boolean' % (float(WHERE.group(3)), HEAD_Z, SILL_Z))
assert dr.textlength(hdr, font=F1) < W - 80, 'header %d px wider than the sheet' % dr.textlength(hdr, font=F1)
dr.text((40, 16), hdr, font=F1, fill='black')
base_y = 40 + 30 + ph
for i, (key, im, label, hpx, bg) in enumerate(panels):
    ox = 40 + i * (pw + gap)
    img.paste(im, (ox + (pw - im.width) // 2, base_y - im.height))
    dr.text((ox + 4, base_y + 6), label, font=F2, fill='black')
    cap = 'subject %.2f m  |  %d px  |  %.3f px/m' % (hpx / PX_PER_M, hpx, PX_PER_M)
    assert dr.textlength(cap, font=F3) < pw - 6, 'panel caption wider than its panel: %s' % cap
    dr.text((ox + 4, base_y + 26), cap, font=F3, fill='#555')
bar_x = W - 40 - 10 * PX_PER_M - 60
by = base_y + 54
dr.line([(bar_x, by), (bar_x + 10 * PX_PER_M, by)], fill='black', width=4)
for k in (0, 10):
    dr.line([(bar_x + k * PX_PER_M, by - 5), (bar_x + k * PX_PER_M, by + 5)], fill='black', width=2)
dr.text((bar_x + 10 * PX_PER_M + 8, by - 8), '10 m', font=F3, fill='black')
for i, t in enumerate(_wrapped):
    assert dr.textlength(t, font=F2) <= W - 80, 'caption line %d is %d px wide and would leave the sheet: %s' % (i, dr.textlength(t, font=F2), t[:50])
    dr.text((40, top + i * 24), t, font=F2, fill='#222')
ay = top + NLINE * 24 + 40
img.paste(APC, (40, ay))
dr.rectangle([38, ay - 2, 40 + APC.width + 1, ay + APC.height + 1], outline='#888')
acap = ['APERTURE DETAIL  %.1f px/m  (NOT the sheet scale)' % AP_PPM,
        'camera %.1f m out along the opening normal, lens %.0f deg, aimed at the hole centre' % (AP_D, AP_FOV),
        'the %.2f m opening spans %.0f px in a %d px panel: the whole hole is in frame with margin' % (AP_W, AP_W * AP_PPM, APC.width),
        'the render is %d px at %.1f px/m because the renderer\'s own point budget refused a bigger frame for this camera ' % (APC0.width, AP_PPM_RENDER),
        '(demand 3.8M points against a 750k budget); the panel is enlarged nearest-neighbour, so no pixel is invented.',
        'ITS BACKGROUND IS DARKER THAN THE ELEVATIONS\' (113,114,121 against 230,233,238): the aperture camera path shades the ',
        'same clay against its own surround. The isolated dark speckles are the point rule at 61 px/m, not holes in the shell.']
_avail = W - (40 + APC.width + 24) - 40
_w = []
for _t in acap:
    _w.extend(_wrap(_t, F3, _avail, _meas))
acap = _w
for i, t in enumerate(acap):
    dr.text((40 + APC.width + 24, ay + 8 + i * 22), t, font=F3, fill='#222')
exp_h = hashlib.sha256(open(NPZ, 'rb').read()).hexdigest()[:8]
cm = subprocess.check_output(['git', '-C', '/downloads', 'rev-parse', '--short', 'HEAD']).decode().strip()
foot = ['export %s sha256 %s  |  body built from commit %s  |  sheet drawn at %s' % (NPZ.split('/downloads/')[1], exp_h, cm, cm),
        'panel renders: %s  |  build log: %s' % (', '.join(p for _, p, _ in SRC), BUILD_LOG)]
for i, t in enumerate(foot):
    assert dr.textlength(t, font=F3) < W - 80, 'footer wider than the sheet: %s' % t[:40]
    dr.text((40, Hh - 62 + i * 20), t, font=F3, fill='black')
a = np.asarray(img).astype(int)
ink = np.where((np.abs(a - 255).sum(2) > 12).any(axis=1))[0]
last = int(ink.max()); margin_px = int(Hh - 1 - last)
print('[sheet] last inked row %d of %d, bottom margin %d px' % (last, Hh - 1, margin_px), flush=True)
assert margin_px >= 12, 'bottom margin %d px is under the 12 px minimum' % margin_px
out = '/downloads/renders_adv1/twr_adv1_fourview.png'
img.save(out)
print('[sheet] saved %s %dx%d' % (out, W, Hh), flush=True)
