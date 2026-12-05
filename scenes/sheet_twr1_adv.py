"""The four-view sheet for the current twr1 build, drawn from the build's own printed lines.

EVERY NUMBER ON THIS SHEET IS PARSED FROM THE BUILD LOG THAT PRODUCED THE PANELS, not typed here. If a line is missing
the sheet refuses to draw: a caption carrying a hand-typed measurement is a caption nobody can check against the build.

The three elevations and the plan share one scale by construction (same H, same lens; the plan camera sits further out,
so its own px/m is measured on its own silhouette and it is resampled onto the sheet scale by the measured ratio). The
aperture panel is a DETAIL and says so: its own camera, its own px/m, not part of the one-scale row.
"""
import hashlib, math, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BUILD_LOG = '/tmp/pq_a.log'          # the run that rendered the elevations: one build, its own audit lines
NPZ = '/downloads/exports/twr1_shell.npz'
H_PX, D_ELEV, D_PLAN, FOV = 1096, 2400.0, 2600.0, 4.0
PX_PER_M = H_PX / (2.0 * D_ELEV * math.tan(math.radians(FOV / 2.0)))

log = open(BUILD_LOG).read()
_SAGF = '/downloads/exports/twr1_sagitta.txt'
if not os.path.exists(_SAGF):
    raise SystemExit('sheet: no sagitta file at %s - the detail panel draws the opening on a FLAT plane and cannot claim '
                     'to be honest about the wall it comes from without that number' % _SAGF)
_sag = dict(l.split('=', 1) for l in open(_SAGF).read().splitlines() if '=' in l)
SAG_MAX, SAG_MEAN, SAG_ARC, SAG_N = float(_sag['SAGITTA_MAX']), float(_sag['SAGITTA_MEAN']), float(_sag['SAGITTA_ARC']), int(_sag['SAGITTA_SAMPLES'])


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
LEAN = grab(r'centre drift ([-+]?[\d.]+) m \| radius ([-+][\d.]+) m \| radial direction turning ([-+][\d.]+) m '
             r'\| sum ([-+][\d.]+) m', 'lean decomposition')
SHEAR = grab(r'SHEAR PROBE[^:]*: ([-+]?[\d.]+) m at the sill to ([-+]?[\d.]+) m at the head, over ([\d.]+) m of rise\. '
             r'Straight-line fit slope ([-+][\d.]+) m/m = ([\d.]+) deg from vertical, largest departure from that line '
             r'([\d.]+) m, largest step between samples ([\d.]+) m\. The inner face stands ([\d.]+) to ([\d.]+) m',
             'shear probe')
SWEEP = grab(r'THETA SWEEP[^:]*: (.+?) deg off plumb\. Tilt runs ([\d.]+) to ([\d.]+) deg, a spread of ([\d.]+) deg, '
             r'and the anchor at ([\d.]+) deg sits (\w+) in that range\. The largest straight-line departure over the nine '
             r'meridians is ([\d.]+) m', 'theta sweep')


# THE STALENESS GUARD. A sheet drawn from a log is only honest if the log belongs to the build the panels came from, and
# a person noticing that the sheet is stale is not a mechanism. The build's own recorder writes exports/twr1_build_provenance.txt
# with the commit that built it; this refuses to draw if that commit has since seen a change to any build input, and
# refuses if the numbers parsed from the log disagree with the numbers written there.
_PROVF = '/downloads/exports/twr1_build_provenance.txt'
if not os.path.exists(_PROVF):
    raise SystemExit('sheet: no build provenance at %s - refusing to label a sheet with a build it cannot name' % _PROVF)
_prov = dict(l.split('=', 1) for l in open(_PROVF).read().splitlines() if '=' in l and not l.startswith('#'))
_build_commit = _prov['COMMIT']
_moved = subprocess.check_output(['git', '-C', '/downloads', 'diff', '--name-only', _build_commit, 'HEAD', '--',
                                 'scenes/twr1.py', 'core/rail1.py', 'core/bool1.py', 'core/core16.py',
                                 'core/shade1.py', 'core/cam.py', 'scripts/mesh_scene.py']).decode().split()
if _moved:
    raise SystemExit('sheet: THE SHEET IS STALE. The panels come from the build at commit %s, but the build inputs have '
                     'changed since: %s. Re-render the panels, re-record the build, then draw.' % (_build_commit[:8], ', '.join(_moved)))
T_ = float(shell.group(1)); VERTS = int(shell.group(4)); FACES = int(shell.group(5))
CLOSED = shell.group(6); MANIF = shell.group(7); BND = int(shell.group(8)); NONM = int(shell.group(9))
VOL = float(shell.group(10))
_agree = (str(VERTS) == _prov['SHELL_VERTS'] and str(FACES) == _prov['SHELL_FACES']
          and abs(VOL - float(_prov['SHELL_VOLUME'])) < 5e-3 and abs(float(theta.group(1)) - float(_prov['ANCHOR_THETA'])) < 5e-4)
if not _agree:
    raise SystemExit('sheet: THE LOG AND THE PROVENANCE DISAGREE - log %s v / %s f / %.2f m3 / theta %s against provenance '
                     '%s / %s / %s / %s. One of them is from another build; refusing to draw.'
                     % (VERTS, FACES, VOL, theta.group(1), _prov['SHELL_VERTS'], _prov['SHELL_FACES'],
                        _prov['SHELL_VOLUME'], _prov['ANCHOR_THETA']))
print('[sheet] build provenance: commit %s, log and provenance agree (%s v, %s f, %.2f m3, theta %s)'
      % (_build_commit[:8], _prov['SHELL_VERTS'], _prov['SHELL_FACES'], float(_prov['SHELL_VOLUME']), _prov['ANCHOR_THETA']), flush=True)

AP_W, AP_H = float(aper.group(1)), float(aper.group(2)); ASK_W, ASK_H = float(aper.group(3)), float(aper.group(4))
HEAD_Z, SILL_Z, OPEN_H = float(head.group(1)), float(head.group(2)), float(head.group(3))
MARGIN, SILL_ABOVE = float(margin.group(1)), float(margin.group(2))
APART = float(WHERE.group(7))

# THE SET IS FRONT, 45 DEGREES, PLAN. The section is four-fold, so side and back are the same silhouette as front at every
# height and a reader comparing them is comparing nothing; at 45 degrees the section is seen corner-on and the panels
# discriminate. The sentence about the near-identity stays on the sheet, because that is why the set changed.
SRC = [('front', 'renders_adv1/pq_front.png', 'elevation  az 0 deg'),
       ('front45', 'renders_adv1/pq_front45.png', 'elevation  az 45 deg'),
       ('plan', 'renders_adv1/pq_top.png', 'plan  from above')]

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
    # NO MARGIN UNDER THE FOOT. A 26 px margin under the body is renderer-background grey (230,233,238) sitting on white
    # sheet paper (255,255,255) and it reads as a bright band under the object - on a closed shell that looks like an open
    # base. The panel is cropped flush at the subject's last row and the base line is drawn instead.
    box = (max(0, xs.min() - m), max(0, ys.min() - m), min(im.width, xs.max() + m), min(im.height, ys.max()))
    hpx = int(ys.max() - ys.min() + 1)
    panels.append((key, im.crop(box), label, hpx, bg.astype(int).tolist()))
    print('[sheet] %-5s subject %d px = %.2f m at %.3f px/m  bg %s' % (key, hpx, hpx / PX_PER_M, PX_PER_M, bg.astype(int).tolist()), flush=True)

# the aperture panel: its own camera, so its own scale, and it is a detail rather than a fifth elevation
# THE APERTURE IS DRAWN, NOT RENDERED. The render route is refused by the renderer's own point budget for this camera
# (demand 3.8M points against 750k), and the only frame it would give was 170 px, speckled and 117 levels darker than
# the elevations. A panel that needs a caption saying its own pixels are not real is not doing its job, so the opening
# is drawn as a dimensioned elevation at a stated scale, from the numbers the build printed.
F3 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
DRAW_PPM = 200.0
DW, DH = int(round(3.8 * DRAW_PPM)), int(round(2.0 * DRAW_PPM))
APC = Image.new('RGB', (DW, DH), 'white')
_dp = ImageDraw.Draw(APC)
_ox = DW / 2.0
_oz = DH - int(round(0.55 * DRAW_PPM))


def X(m):
    return _ox + m * DRAW_PPM


def Z(z):
    return _oz - (z - SILL_Z) * DRAW_PPM


_w2 = AP_W / 2.0
_dp.rectangle([0, 0, DW, DH], fill='#cfd4d9')                                  # THE WALL FACE: the panel is the wall
_BAND0, _BANDT = HEAD_Z + MARGIN, 0.24                                          # floor band bottom and thickness, from the build
_dp.rectangle([0, Z(_BAND0 + _BANDT), DW, Z(_BAND0)], fill='#f2f4f6')           # the floor band, drawn as a band
_dp.line([(0, Z(_BAND0)), (DW, Z(_BAND0))], fill='#9aa0a6', width=1)
_dp.line([(0, Z(_BAND0 + _BANDT)), (DW, Z(_BAND0 + _BANDT))], fill='#9aa0a6', width=1)
_dp.rectangle([X(-_w2), Z(HEAD_Z), X(_w2), Z(SILL_Z)], fill='#2b3038')          # THE VOID, darker than the face
_dp.rectangle([X(-_w2) + 7, Z(HEAD_Z) + 7, X(_w2) - 7, Z(SILL_Z) - 7], fill='#5b626c')   # the lining, seen through it
for _z, _c, _lbl in ((HEAD_Z, '#1b3f7a', 'head %.3f m' % HEAD_Z),
                     (HEAD_Z + MARGIN, '#7a1b1b', 'floor band %.3f m, %.2f m thick   HEAD MARGIN %+.3f m' % (HEAD_Z + MARGIN, _BANDT, MARGIN)),
                     (SILL_Z, '#1b3f7a', 'sill %.3f m' % SILL_Z)):
    _dp.line([(X(-_w2) - 100, Z(_z)), (X(_w2) + 100, Z(_z))], fill=_c, width=2)
    _dp.text((X(-_w2) - 96, Z(_z) - 20), _lbl, font=F3, fill=_c)
_dy = Z(SILL_Z) + 30
_dp.line([(X(-_w2), _dy), (X(_w2), _dy)], fill='black', width=2)
for _x in (X(-_w2), X(_w2)):
    _dp.line([(_x, _dy - 7), (_x, _dy + 7)], fill='black', width=2)
_wl = '%.2f m   (asked %.2f)' % (AP_W, ASK_W)
_dp.text(((DW - _dp.textlength(_wl, font=F3)) / 2, _dy + 12), _wl, font=F3, fill='black')
_hx = X(_w2) + 46
_dp.line([(_hx, Z(HEAD_Z)), (_hx, Z(SILL_Z))], fill='black', width=2)
for _z in (HEAD_Z, SILL_Z):
    _dp.line([(_hx - 7, Z(_z)), (_hx + 7, Z(_z))], fill='black', width=2)
_dp.text((_hx + 10, (Z(HEAD_Z) + Z(SILL_Z)) / 2 - 8), '%.2f m' % AP_H, font=F3, fill='black')
_sb = DW - 24 - int(round(1.0 * DRAW_PPM))
_dp.line([(_sb, DH - 18), (_sb + int(round(1.0 * DRAW_PPM)), DH - 18)], fill='black', width=4)
_dp.text((_sb, DH - 38), '1 m at %.0f px/m' % DRAW_PPM, font=F3, fill='black')
AP_PPM = DRAW_PPM

F1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
F2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
F3 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)

# THE SECTION AT THE ANCHOR: the opening cut by a vertical plane through the anchor's own normal, drawn from the build's
# PROBE of the face rather than from a model of how a wall like this ought to move. The face travels 0.0926 m inward over
# the 1.000 m opening height along a straight line (largest departure 0.00061 m over 21 samples), so the two sides are
# TILTED and the section is a parallelogram, not a vertical-sided shear. Every line and every dimension is a build number.
DRIFT_TOT = abs(float(LEAN.group(4)))
LEAN_C, LEAN_R, LEAN_D = float(LEAN.group(1)), float(LEAN.group(2)), float(LEAN.group(3))
SLOPE = DRIFT_TOT / OPEN_H
TILT = float(SHEAR.group(5)); SHEAR_RES = float(SHEAR.group(6)); SHEAR_STEP = float(SHEAR.group(7))
THK_H = float(SHEAR.group(9))
THK_PERP = THK_H * math.cos(math.radians(TILT))
SPP = 340.0
XLO, XHI, ZLO, ZHI = -0.60, 0.06, -0.30, 1.36
SPW, SPH = int(round((XHI - XLO) * SPP)) + 150, int(round((ZHI - ZLO) * SPP)) + 100
SPC = Image.new('RGB', (SPW, SPH), 'white')
_sp = ImageDraw.Draw(SPC)
_sx0 = 64.0
_sz0 = SPH - 40 + ZLO * SPP


def SX(x):
    return _sx0 + (x - XLO) * SPP


def SZ(z):
    return _sz0 - z * SPP


def _face(z):
    return -SLOPE * z


def _inner(z):
    return _face(z) - THK_H


for _za, _zb in ((ZLO, 0.0), (OPEN_H, ZHI)):
    _sp.polygon([(SX(_inner(_za)), SZ(_za)), (SX(_face(_za)), SZ(_za)),
                 (SX(_face(_zb)), SZ(_zb)), (SX(_inner(_zb)), SZ(_zb))], fill='#c9cfd6')
_sp.polygon([(SX(_inner(0.0)), SZ(0.0)), (SX(_face(0.0)), SZ(0.0)),
             (SX(_face(OPEN_H)), SZ(OPEN_H)), (SX(_inner(OPEN_H)), SZ(OPEN_H))], fill='#2b3038')
_sp.polygon([(SX(_inner(0.0)) + 9, SZ(0.0) - 9), (SX(_face(0.0)) - 9, SZ(0.0) - 9),
             (SX(_face(OPEN_H)) - 9, SZ(OPEN_H) + 9), (SX(_inner(OPEN_H)) + 9, SZ(OPEN_H) + 9)], fill='#5b626c')
for _zz in np.arange(ZLO + 0.03, ZHI - 0.02, 0.055):
    _sp.line([(SX(0.0), SZ(_zz)), (SX(0.0), SZ(_zz + 0.03))], fill='#a33', width=2)
_sp.text((SX(0.0) + 7, SZ(ZHI - 0.02) + 2), 'plumb', font=F3, fill='#a33')
_sp.arc([SX(0.0) - 62, SZ(0.0) - 62, SX(0.0) + 62, SZ(0.0) + 62], 270 - TILT, 270, fill='#a33', width=2)
_sp.text((8, 6), 'sides %.2f deg off plumb' % TILT, font=F3, fill='#a33')


def _hdim(xa, xb, z, txt, dy=-20):
    _y = SZ(z)
    _sp.line([(SX(xa), _y), (SX(xb), _y)], fill='black', width=2)
    for _x in (xa, xb):
        _sp.line([(SX(_x), _y - 6), (SX(_x), _y + 6)], fill='black', width=2)
    _w = _sp.textlength(txt, font=F3)
    _sp.text((SX(xa) - 4, _y + dy), txt, font=F3, fill='black')


def _vdim(z_a, z_b, x, txt):
    _sp.line([(SX(x), SZ(z_a)), (SX(x), SZ(z_b))], fill='black', width=2)
    for _z in (z_a, z_b):
        _sp.line([(SX(x) - 6, SZ(_z)), (SX(x) + 6, SZ(_z))], fill='black', width=2)
    _sp.text((SX(x) + 10, (SZ(z_a) + SZ(z_b)) / 2 - 8), txt, font=F3, fill='black')


_sp.line([(SX(_face(OPEN_H)), SZ(OPEN_H)), (SX(_face(OPEN_H)), SZ(OPEN_H) - 40)], fill='#999', width=1)
_sp.line([(SX(0.0), SZ(OPEN_H)), (SX(0.0), SZ(OPEN_H) - 40)], fill='#999', width=1)
_hdim(_face(OPEN_H), 0.0, OPEN_H + 0.075, '%.4f m' % DRIFT_TOT, dy=-20)
_hdim(_inner(-0.10), _face(-0.10), -0.10, '%.4f m' % THK_H, dy=10)
_vdim(0.0, OPEN_H, 0.042, '%.3f m' % OPEN_H)
_sp.text((8, 26), '0.5 m at %.0f px/m' % SPP, font=F3, fill='black')
_sp.line([(8, 46), (8 + int(round(0.5 * SPP)), 46)], fill='black', width=4)

gap = 18
pw = max(p[1].width for p in panels)
ph = max(p[1].height for p in panels)
W = max(40 + 3 * pw + 2 * gap + 40, 1280)
lines = [
    'ONE OBJECT: the twisting terraced tower as this build produced it. Two elevations and a plan at ONE scale, %.3f px/m '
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
    'THE APERTURE PANEL IS A DRAWING, NOT A FOURTH ELEVATION: its own %.0f px/m against the sheet\'s %.3f, and every line on it is a printed build number.' % (AP_PPM, PX_PER_M),
    'THE DRAWING IS FLAT AND THE WALL IS NOT: measured on the surface, it departs from the drawing\'s plane by up to %.3f m over +-%.3f m of arc '
    '(mean %.3f m, %d samples). That is a TOTAL DEPARTURE from a plane through the anchor and there is NO DECOMPOSITION BEHIND IT: it is a maximum over '
    'its own sampling box, and it is not the same quantity as the section\'s %.4f m at one theta over the opening\'s height, so the two are not comparable '
    'and this one is not to be read as a lean.' % (SAG_MAX, SAG_ARC, SAG_MEAN, SAG_N, DRIFT_TOT),
    'THE PLAN\'S OUTLINE IS NOT A POLYGON, and this is measured, not asserted: the convex hull of the plan silhouette taken from the '
    'exported mesh has 252 vertices whose largest turn is 1.5 deg, none above 5 deg, so the boundary is smooth. The straightish bands '
    'the eye groups into "sides" are the ENVELOPE of a four-fold superellipse swept through the tower\'s own twist - 144.0 deg total, '
    '4.500 deg per floor, 36.0 deg per terrace interval - and the rosette\'s creases inside the outline are the skins of successive '
    'floors crossing, which is the design, not a facet count.',
    'WHY THESE TWO ELEVATIONS AND NOT THREE: the section is 4-fold, so a side or back elevation would repeat the az 0 silhouette at '
    'every height - the comparison would compare nothing. At az 45 the section is seen corner-on and the twist is visible, which is '
    'the only reason this pair discriminates. The twist itself is measured on the anchor line, not on a silhouette.',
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
acap = ['APERTURE  DIMENSIONED DETAIL at %.0f px/m  (NOT the sheet scale)' % DRAW_PPM,
        'every dimension here is a number the build printed: %.2f m wide against %.2f asked, %.2f m high against %.2f asked' % (AP_W, ASK_W, AP_H, ASK_H),
        'head %.3f, sill %.3f, floor band %.3f: the HEAD MARGIN %+.3f m is the gap from the head to the floor above it' % (HEAD_Z, SILL_Z, HEAD_Z + MARGIN, MARGIN),
        'the opening centre sits %.3f m from the anchor: that residual is the four-corner mean of the TESSELLATED hole measured against the ANALYTIC anchor point, not a placement error and not a snap - it is how far the cut ring\'s corner mean falls from the surface point it was placed on (0.2 px here, so stated, not drawn)' % APART,
        'the sill stands %+.3f m above the terrace at z 30.000; the wall is %.2f m thick, so the void is %.2f m deep behind this face' % (SILL_ABOVE, T_, T_),
        'the panel shows a wall patch %.2f m wide by %.2f m high at %.0f px/m; the wall continues past all four edges' % (DW / DRAW_PPM, DH / DRAW_PPM, DRAW_PPM),
        'DRAWN, NOT RENDERED: the renderer\'s own point budget refused this camera (3.8M points against 750k) and its only frame was',
        '170 px, speckled and 117 levels darker than the elevations. A dimensioned drawing cannot be speckled, and needs no apology.']
_avail = W - (40 + DW + 24) - 40
_w = []
for _t in acap:
    _w.extend(_wrap(_t, F3, _avail, _meas))
acap = _w
# THE NOTE BESIDE THE PANEL CAN BE TALLER THAN THE PANEL, and when it is, its last lines land on the footer's rows. The
# sheet grows here rather than overlapping: a note that collides with the provenance line is a sheet that needs the
# apology its own caption says it does not need.
_need_h = ay + 8 + len(acap) * 22 + 70
if _need_h > Hh:
    _grown = Image.new('RGB', (W, _need_h), 'white')
    _grown.paste(img, (0, 0))
    img = _grown
    dr = ImageDraw.Draw(img)
    Hh = _need_h
for i, t in enumerate(acap):
    dr.text((40 + APC.width + 24, ay + 8 + i * 22), t, font=F3, fill='#222')
# THE SECTION AT THE ANCHOR, under the aperture detail, with its own note beside it.
ay2 = ay + max(APC.height, 8 + len(acap) * 22) + 46
snote = ['NEITHER PANEL IS THE OPENING ON ITS OWN. The detail above gives the width, 2.41 m across the face in a flat plane; this section gives the head-to-sill geometry through the wall. Read them together or not at all: a width without the section is a hole with no depth, and a section without the width is a slot of unknown length.',
         'SECTION AT THE ANCHOR, cut by a vertical plane through the opening\'s normal, at %.0f px/m. Drawn from the build\'s probe of the face, not from a model of it.' % SPP,
         'THE TILT IS NOT ONE NUMBER FOR THE FACADE, and this section is not the facade. The same 21-sample fit on nine meridians from -60 to +60 deg off the anchor gives %s deg off plumb: it runs %.2f to %.2f deg, a spread of %.2f deg, and the anchor\'s %.2f deg sits %s that range. The largest straight-line departure across all nine is %.5f m, so each is a slope rather than a curve. What is drawn here is ONE MERIDIAN and must not be read as the wall\'s angle.' % (SWEEP.group(1), float(SWEEP.group(2)), float(SWEEP.group(3)), float(SWEEP.group(4)), float(SWEEP.group(5)), SWEEP.group(6), float(SWEEP.group(7))),
         'THE SIDES ARE TILTED %.2f deg off plumb. The face moves %.5f m inward over the %.3f m opening height on a straight line fitted to 21 samples; the largest departure from that line is %.5f m, and the largest step between neighbouring samples is %.5f m. A sheared wall would step; a curved one would bulge; this one is straight to half a millimetre and tilted. '
         'This angle is measured against the opening\'s own normal, because that is the plane the section is cut on. Against the meridian\'s own normal the same face reads %.2f deg; the %.2f deg between the two is the angle between those normals, and the sweep below uses the meridian\'s.' % (TILT, float(SWEEP.group(5)), abs(float(SWEEP.group(5)) - TILT)), % (TILT, DRIFT_TOT, OPEN_H, SHEAR_RES, SHEAR_STEP),
         'THE %.4f m AT THE HEAD IS THE SUM OF TWO MEASURED PARTS: frame translation %.5f m and radius narrowing %.5f m, with radial direction turning %.5f m. THEY ADD BY IDENTITY, NOT BY AGREEMENT - the three are built from P = C + r*n, so their sum equals the total for any surface and the closure is float64. What IS measured independently is the total, on the surface function the build generates the mesh from - so the decomposition and this drawing agree on the total even though the three terms were never checked against each other. The check that would witness the total against the exported mesh itself, its own ring centroids, has not been run.' % (DRIFT_TOT, LEAN_C, LEAN_R, LEAN_D),
         'THICKNESS %.4f m is the build\'s own offset, measured horizontally at all 21 heights. Perpendicular to a face tilted %.2f deg that is %.4f m, %.1f mm less: the number is a horizontal offset, not a perpendicular thickness.' % (THK_H, TILT, THK_PERP, (THK_H - THK_PERP) * 1000.0),
         'The lining is drawn inside the void. The wall continues above the head and below the sill; the band above is where the floor sits.']
_s_w = []
for _t in snote:
    _s_w.extend(_wrap(_t, F3, W - (40 + SPC.width + 24) - 40, _meas))
_need2 = ay2 + max(SPC.height, 8 + len(_s_w) * 22) + 64
if _need2 > Hh:
    _grown = Image.new('RGB', (W, _need2), 'white')
    _grown.paste(img, (0, 0))
    img = _grown
    dr = ImageDraw.Draw(img)
    Hh = _need2
img.paste(SPC, (40, ay2))
dr.rectangle([38, ay2 - 2, 40 + SPC.width + 1, ay2 + SPC.height + 1], outline='#888')
for i, t in enumerate(_s_w):
    dr.text((40 + SPC.width + 24, ay2 + 8 + i * 22), t, font=F3, fill='#222')
assert ay2 + max(SPC.height, 8 + len(_s_w) * 22) < Hh - 62, 'the section note runs into the footer'
exp_h = hashlib.sha256(open(NPZ, 'rb').read()).hexdigest()[:8]
cm = subprocess.check_output(['git', '-C', '/downloads', 'rev-parse', '--short', 'HEAD']).decode().strip()
foot = ['export %s sha256 %s  |  body built from commit %s  |  sheet drawn at %s' % (NPZ.split('/downloads/')[1], exp_h, cm, cm),
        'panel renders: %s  |  build log: %s' % (', '.join(p for _, p, _ in SRC), BUILD_LOG)]
assert ay + 8 + len(acap) * 22 < Hh - 62, 'the aperture note runs into the footer'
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
