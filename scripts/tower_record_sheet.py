"""tower_record_sheet.py: the tower's picture of record - overview + band inset, one sheet.

Worked case for the toolbox's sheet1 inset feature. Overview at whole-tower scale (bands bead there:
expected, it is WHY the inset exists), inset of one band region at 42 px/m nominal (derived: band
height 0.24 m x 42 = 10.1 px), locator rectangle on the overview, both scale bars, both calibration
ratios, pass number and export counts in the title block, and a do-not-measure-across-panels line.
Locator and inset are generated from ONE coordinate set (the inset camera), so they cannot drift.
Every measurement prints its calibration against a dimension known by construction (band z positions
and the bbox come from the mesh file itself) and the frame is derived, never chosen by eye.
"""
import sys, os, subprocess
import numpy as np
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scripts']
from surf_view import render
from mesh_npz import load_mesh_npz
import formcheck1 as FC

FOV, AZ, EL = 30, 18, 10
BAND = 'frame22'
TARGET_PPM = 42.0          # derived: 0.24 m band -> 10.1 px
OV_SHEET = '/tmp/w/tower_sheet_p20.png'

a, e = np.radians(AZ), np.radians(EL)
dirv = np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])
n_ = lambda x: x / np.linalg.norm(x)

V, F, _ = load_mesh_npz(ROOT + '/exports/twr1_mesh.npz')
NV, NF = len(V), len(F)
z = np.load(ROOT + '/exports/twr1_mesh.npz')

# overview camera: subject bbox + margin 1.08 (surf_view's derivation)
lo, hi = V.min(0), V.max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2
cam_o = c + r / np.tan(np.radians(FOV / 2)) * 1.08 * dirv
fw_o = n_(c - cam_o); rt_o = n_(np.cross(fw_o, [0, 0, 1])); up_o = np.cross(rt_o, fw_o)
def proj_ov(P):
    fpx = 0.5 * 780 / np.tan(np.radians(FOV / 2)); X = P - cam_o
    return 390 + fpx * (X @ rt_o) / (X @ fw_o), 390 - fpx * (X @ up_o) / (X @ fw_o), X @ fw_o

# inset camera: near face of the band, dist set for TARGET_PPM delivered px/m at ss=2
P = z[BAND + '_V'].astype(float); ctr = P.mean(0); horiz = np.array([np.sin(a), -np.cos(a)])
i_near = int(np.argmax((P[:, :2] - ctr[:2]) @ horiz))
N = np.array([P[i_near, 0], P[i_near, 1], ctr[2]])
fpx_i = 0.5 * 1560 / np.tan(np.radians(FOV / 2)); dist = fpx_i / (2 * TARGET_PPM)
cam_i = N + dist * dirv; fw_i = -dirv
rt_i = n_(np.cross(fw_i, [0, 0, 1])); up_i = np.cross(rt_i, fw_i)
def proj_i_row(Pt):  # delivered rows
    X = Pt - cam_i
    return 390 - 0.5 * fpx_i * (X @ up_i) / (X @ fw_i), X @ fw_i

ov = render(V, F, size=(1560, 1560), az=AZ, el=EL, fov=FOV, flat=False, ss=1)
ins = render(V, F, size=(1560, 1560), az=AZ, el=EL, fov=FOV, flat=False, ss=1, target=N, dist=dist)
deliv = lambda d: np.clip(d.reshape(780, 2, 780, 2, 3).mean((1, 3)) + 0.5, 0, 255).astype(np.uint8)
ov_d, ins_d = deliv(ov), deliv(ins)

# calibration 1 (overview): measured rows vs projected bbox, same frame, same method
g = np.asarray(Image.fromarray(ov_d).convert('L'), float)
ys, _ = np.nonzero(g < 235)
_, sy, _ = proj_ov(V)
cal_o = (ys.max() - ys.min() + 1) / (sy.max() - sy.min())
ppm_o = (ys.max() - ys.min() + 1) / (hi - lo)[2]

# calibration 2 (inset): detected band lines vs rows predicted from the mesh's own band positions
gi = np.asarray(Image.fromarray(ins_d).convert('L'), float)
col = gi[:, 330:450].mean(1); d2 = np.abs(col[:-2] - 2 * col[1:-1] + col[2:])
det_rows = [i + 1 for i in range(3, len(d2) - 3) if d2[i] == d2[i - 3:i + 4].max() and d2[i] > 2]
pred, det = {}, {}
for k in range(31):
    Pk = z['frame%d_V' % k].astype(float)
    j = int(np.argmax((Pk[:, :2] - Pk[:, :2].mean(0)) @ horiz))
    row, dep = proj_i_row(Pk[j][None, :])
    if 60 < row[0] < 720:
        near = min(det_rows, key=lambda rr: abs(rr - row[0]))
        if abs(near - row[0]) < 12:
            pred[k], det[k] = float(row[0]), near
ks = sorted(pred)
ratios = [abs(det[x] - det[y]) / abs(pred[x] - pred[y]) for x, y in zip(ks, ks[1:])]
cal_i = float(np.mean(ratios)) if ratios else float('nan')
print('bands matched:', {k: (round(pred[k], 1), det[k]) for k in ks})
print('pair ratios:', [round(x, 3) for x in ratios])
print('OVERVIEW cal %.3f (%.1f px/m); INSET cal %.3f (nominal %.0f px/m at %.1f m)' % (cal_o, ppm_o, cal_i, TARGET_PPM, dist))

# locator rectangle: inset frustum corners at the band plane, projected into the overview
pts = []
for px, py in ((0, 0), (780, 0), (780, 780), (0, 780)):
    aa = (px * 2 - 780) / fpx_i; bb = -(py * 2 - 780) / fpx_i
    pts.append(cam_i + dist * (fw_i + aa * rt_i + bb * up_i))
qx, qy, _ = proj_ov(np.array(pts))
rect = list(zip(qx, qy))

ov_img = Image.fromarray(ov_d).convert('RGB'); ins_img = Image.fromarray(ins_d).convert('RGB')
ImageDraw.Draw(ov_img).line(rect + [rect[0]], fill=(220, 40, 40), width=3)
# Each panel takes its subject's aspect: crop to the drawn content + a margin. Layout only -
# no resampling, so px/m, the calibrations and the scale bars are untouched.
def content_crop(img, margin=20):
    a = np.asarray(img.convert('L'), float)
    ys, xs = np.nonzero(a < 235)
    return img.crop((max(xs.min() - margin, 0), max(ys.min() - margin, 0),
                     min(xs.max() + margin + 1, img.width), min(ys.max() + margin + 1, img.height)))
ov_img = content_crop(ov_img); ins_img = content_crop(ins_img)
OW, OH = ov_img.size; IW, IH = ins_img.size
ft, fs, fb = FC._font(20), FC._font(16), FC._font(24)
LH = 21  # caption line height

def wrap_text(text, font, max_w):
    lines, cur = [], ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if cur and font.getlength(t) > max_w:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur: lines.append(cur)
    return lines

ov_cap = wrap_text('OVERVIEW: %.2f px/m measured; calibration %.3f (bbox projected %.1f px vs %d rows)'
                   % (ppm_o, cal_o, sy.max() - sy.min(), ys.max() - ys.min() + 1), fs, OW)
ins_cap = wrap_text('INSET: %g px/m nominal at %.1f m; calibration %.3f (band rows: measured vs predicted)'
                    % (TARGET_PPM, dist, cal_i), fs, IW)
body = 128 + max(OH + 14 + LH * len(ov_cap), IH + 14 + LH * len(ins_cap)) + 12
sheet = Image.new('RGB', (OW + IW + 30, body), (245, 245, 242)); d = ImageDraw.Draw(sheet)
commit = subprocess.run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
import re as _re
_subj = subprocess.run(['git', '-C', ROOT, 'log', '--grep=twr pass', '-1', '--format=%s'],
                       capture_output=True, text=True).stdout.strip()
_m = _re.search(r'twr pass (\d+)', _subj)
passno = 'pass ' + _m.group(1) if _m else 'pass ?'
_title = 'TOWER twr1 - PICTURE OF RECORD   %s   commit %s' % (passno or 'pass ?', commit)
_counts = 'export %s verts / %s faces' % (format(NV, ','), format(NF, ','))
_red = 'THE INSET IS AT A DIFFERENT SCALE - DO NOT MEASURE ACROSS PANELS.'
_frames = 'Frames: overview = bbox + margin 1.08; inset = band %s near face at %.1f m. One coordinate set.' % (BAND, dist)
d.text((10, 8), _title, fill=(20, 20, 20), font=fb)
d.text((10, 36), _counts, fill=(20, 20, 20), font=ft)
d.text((10, 62), _red, fill=(160, 30, 30), font=ft)
d.text((10, 90), _frames, fill=(60, 60, 60), font=fs)
sheet.paste(ov_img, (10, 118)); sheet.paste(ins_img, (OW + 20, 118))
d.rectangle([10, 118, 10 + OW, 118 + OH], outline=(20, 20, 20)); d.rectangle([OW + 20, 118, OW + 20 + IW, 118 + IH], outline=(20, 20, 20))

def scale_bar(x, y, ppm, bar_m, cap_lines):
    d.line([(x, y), (x + ppm * bar_m, y)], fill=(20, 20, 20), width=4)
    d.text((x + ppm * bar_m + 8, y - 8), '%g m' % bar_m, fill=(20, 20, 20), font=ft)
    for i, ln in enumerate(cap_lines):
        d.text((x, y + 14 + LH * i), ln, fill=(20, 20, 20), font=fs)

scale_bar(10, 128 + OH, ppm_o, 25.0, ov_cap)
scale_bar(OW + 20, 128 + IH, TARGET_PPM, 3.5, ins_cap)
sheet.save(OV_SHEET)
print('sheet %dx%d  overview %dx%d  inset %dx%d  cap lines %d/%d'
      % (sheet.width, sheet.height, OW, OH, IW, IH, len(ov_cap), len(ins_cap)))
print('text right edges: title %.0f counts %.0f red %.0f frames %.0f  (sheet width %d)'
      % (10 + fb.getlength(_title), 10 + ft.getlength(_counts), 10 + ft.getlength(_red),
         10 + fs.getlength(_frames), sheet.width))
for ln in ov_cap + ['--'] + ins_cap: print('   |' + ln + '|')
print('saved', OV_SHEET)
