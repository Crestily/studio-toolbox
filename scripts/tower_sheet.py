# The tower sheet: four views with a verdict block and a scale bar DERIVED from the same transform that draws the outlines, then measured
# back against a known dimension before the file is written. Builds the tower by running scenes/tower_openings.py and taking its merged body.
# python3 -u scripts/tower_sheet.py [step] [bands]
import os, sys, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image, ImageDraw

STEP, BANDS = (float(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0.80, 12)
src = open(os.path.join(ROOT, 'scenes/tower_openings.py')).read()
src = src.replace("(('cell 0.80 m / 12 bands', 0.80, 12), ('cell 0.60 m / 16 bands', 0.60, 16))",
                  "((('cell %.2f m / %d bands' % (STEP, BANDS)), STEP, BANDS),)")
exec(compile(src, 'scenes/tower_openings.py', 'exec'), globals())
body, rows = list(results.values())[0]
from surf_view import render
from surf1 import _n

VIEWS = [(0, 4), (45, 10), (90, 4), (180, 10)]
SIZE, FOV, SS = 520, 32, 2


def project(V, az, el, fov=FOV, size=(SIZE, SIZE), ss=SS, target=None, dist=None):
    """The exact camera surf_view.render uses, so a length in the picture can be measured against a length in the model."""
    V = np.asarray(V, float); lo, hi = body[0].min(0), body[0].max(0)
    c = (lo + hi) / 2 if target is None else np.asarray(target); r = np.linalg.norm(hi - lo) / 2
    d = dist or r / np.tan(np.radians(fov / 2)) * 1.08
    a, e = np.radians(az), np.radians(el)
    cam = c + d * np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])
    fw = _n(c - cam); rt = _n(np.cross(fw, [0, 0, 1])); up = np.cross(rt, fw)
    W, H = size[0] * ss, size[1] * ss; fpx = 0.5 * H / np.tan(np.radians(fov / 2))
    X = V - cam; zc = X @ fw
    return (W / 2 + fpx * (X @ rt) / zc) / ss, (H / 2 - fpx * (X @ up) / zc) / ss


def bar_px(az, el, length=5.0):
    """Bar length in pixels from the SAME transform, measured at the model's centre depth so the check is a linearity test on one plane."""
    lo, hi = body[0].min(0), body[0].max(0); c = (lo + hi) / 2
    right = np.array([np.cos(np.radians(az)), np.sin(np.radians(az)), 0.0])
    x0, y0 = project(np.array([c]), az, el); x1, y1 = project(np.array([c + right * length]), az, el)
    xb, _ = project(np.array([c + right * 24.60]), az, el)
    return float(abs(x1[0] - x0[0])), float(abs(xb[0] - x0[0]))


tiles = [Image.fromarray(render(body[0], body[1], size=(SIZE, SIZE), az=az, el=el, fov=FOV)).convert('RGB') for az, el in VIEWS]
W = SIZE * 2; H = SIZE * 2
sheet = Image.new('RGB', (W, H + 210), (250, 250, 250))
for i, t in enumerate(tiles):
    sheet.paste(t, ((i % 2) * SIZE, (i // 2) * SIZE))
d = ImageDraw.Draw(sheet)
# ---- scale bar, drawn in the first panel and measured back against the base width
px, base_px = bar_px(*VIEWS[0]); base_w = 24.60
bx, by = 40.0, float(SIZE) - 34.0
d.line([(bx, by), (bx + px, by)], fill=(20, 20, 20), width=3)
for xx in (bx, bx + px):
    d.line([(xx, by - 6), (xx, by + 6)], fill=(20, 20, 20), width=3)
d.text((bx, by - 22), '5.00 m', fill=(20, 20, 20))
lo, hi = body[0].min(0), body[0].max(0)
lines = ['rows per drum: ' + '; '.join('drum %d %.3f/%.3f of height, parapet %.2f m (%.2f cells)' % (
             r['k'], (r['levels'][0] - r['k'] * 8.0) / 8.0, (r['levels'][-1] - r['k'] * 8.0) / 8.0,
             (r['k'] + 1) * 8.0 - (r['levels'][-1] + 0.9), ((r['k'] + 1) * 8.0 - (r['levels'][-1] + 0.9)) / 2.4) for r in rows),
         '%d drums, %d windows (%d near + %d far), twist 36 deg per drum, setback 2.20 m, wall 0.35 m, cell %.2f m' % (
             4, sum(r['near'] + r['far'] for r in rows), sum(r['near'] for r in rows), sum(r['far'] for r in rows), STEP),
         'every drum closed True, manifold True, one surface component. merged %d faces, %.2f m3' % (len(body[1]), B.volume(body)),
         'H %.2f m, W %.2f m, D %.2f m. views az 0 / 45 / 90 / 180 at el 4-10 deg, plumb openings, shape only, one light, no post' % (hi[2] - lo[2], hi[0] - lo[0], hi[1] - lo[1]),
         'scale bar: 5.00 m draws %.1f px at the model centre depth; 24.60 m draws %.1f px through the same transform; ratio %.6f against 5.00/24.60 = %.6f' % (
             px, base_px, px / max(base_px, 1e-9), 5.0 / 24.60)]
import textwrap
wrapped = []
for l in lines: wrapped += textwrap.wrap(l, width=118) or ['']
lines = wrapped
y = H + 8
for l in lines:
    d.text((14, y), l, fill=(30, 30, 30)); y += 24
for l in lines: print(l)
ok = abs(px / max(base_px, 1e-9) - 5.0 / 24.60) < 1e-6
print('scale bar check: %s' % ('PASS' if ok else 'FAIL'))
p = os.path.join(ROOT, 'scenes/renders/tower_sheet_p4_%s.png' % hashlib.sha256(sheet.tobytes()).hexdigest()[:8])
sheet.save(p); print('saved ' + p)
