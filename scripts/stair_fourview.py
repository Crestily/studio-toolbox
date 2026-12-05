"""Four orthographic views of the stair + rail + posts, one sheet, one scale bar per panel.

Every panel is framed to the subject with a stated margin, carries its own scale bar, and the bar is measured back out
of the saved file before the script will finish - the same rule the plan section now enforces.

The assemblies are SEPARATE closed solids (outcome 2 from the log): the stair, the rail and the sixteen posts. This
sheet shows them together; it does not claim they are one manifold.
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import formcheck1 as FC          # noqa: E402
import stair_pass as SP          # noqa: E402
import stair_rail as R           # noqa: E402

UP = (0.0, 0.0, 1.0)
FRONT = (0.0, 1.0, 0.0)
VIEWS = ('front', 'right', 'back', 'left')
MARGIN = 0.06                     # 6 per cent of the panel on each side


def hash8(parts):
    h = hashlib.sha1()
    for k in sorted(parts):
        V, F = parts[k]
        h.update(np.ascontiguousarray(V, dtype=np.float64).tobytes())
        h.update(np.ascontiguousarray(F, dtype=np.int64).tobytes())
    return h.hexdigest()[:8]


def assembly(parts):
    meshes = [parts['stair'], parts['rail']] + list(parts['posts'])
    V = np.vstack([M[0] for M in meshes])
    Fs, off = [], 0
    for M in meshes:
        Fs.append(M[1] + off)
        off += len(M[0])
    return V, np.vstack(Fs)


def check_bar(png, x0, y, expect, label=''):
    a = np.asarray(Image.open(png).convert('L'))
    row = a[y]
    dark = np.nonzero(row < 90)[0]
    dark = dark[(dark >= x0 - 2) & (dark <= x0 + expect + 6)]
    if len(dark) == 0:
        raise SystemExit('scale bar not found in %s at row %d' % (png, y))
    got = float(dark.max() - dark.min() + 1)
    print('  bar %s measured back: %.0f px drawn, %.0f px expected in a %dx%d file'
          % (label, got, expect, a.shape[1], a.shape[0]))
    if abs(got - expect) > 2.0:
        raise SystemExit('SCALE BAR WRONG in %s: %.0f px in the file, %.0f px printed' % (png, got, expect))


def render_view(V, F, view, cell, out_png, head, note, bar_m=0.5):
    Rm = FC.camera(UP, FRONT, view)
    P = V @ Rm.T
    lo, hi = P.min(axis=0), P.max(axis=0)
    ctr_cam = (lo + hi) / 2
    ext = float(max(hi[0] - lo[0], hi[1] - lo[1]))
    scale = (1.0 - 2 * MARGIN) * cell / ext          # pixels per metre at the panel size
    centre = np.array(ctr_cam) @ Rm                  # back to world, for the rasteriser's centre
    r = FC.rasterise(V, F, Rm, centre, scale, cell, 2)
    im = Image.fromarray((FC.shade(r) * 255).astype(np.uint8)).convert('RGB')
    d = ImageDraw.Draw(im)
    x0, y0 = 26, im.height - 44
    d.rectangle([x0, y0, x0 + bar_m * scale, y0 + 6], fill=(20, 20, 22))
    d.text((x0, y0 - 22), '%.2f m = %.0f px   (%.0f px/m)' % (bar_m, bar_m * scale, scale),
           fill=(20, 20, 22), font=SP._font(14, True))
    SP.stamp(im, head, '', note)
    im.save(out_png)
    check_bar(out_png, x0, y0 + 3, bar_m * scale, view)
    return scale, ext


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--cell', type=int, default=1000)
    ap.add_argument('--sheet', type=int, default=1040)
    ap.add_argument('--sheet-only', action='store_true', help='rebuild the contact sheet from existing panels')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.sheet_only:
        return build_sheet(a, None)
    solid, info, parts = R.build('coarse', union=False)
    PV = np.vstack([p[0] for p in parts['posts']])
    PF = np.vstack([p[1] + sum(len(q[0]) for q in parts['posts'][:i]) for i, p in enumerate(parts['posts'])])
    H8 = hash8(dict(stair=parts['stair'], rail=parts['rail'], posts=(PV, PF)))
    V, F = assembly(parts)
    bbox = np.array([V.min(axis=0), V.max(axis=0)])
    print('assembly %d tris  bbox %s .. %s  hash %s' % (len(F), np.round(bbox[0], 3), np.round(bbox[1], 3), H8))
    note = ('separate closed solids (stair, rail, 16 posts), not unioned   |   margin %.0f%% per side   |   '
            'clay, one light, flat background' % (100 * MARGIN))
    info_out = {}
    panels = []
    for v in VIEWS:
        png = os.path.join(a.out, '%s.png' % v)
        sc, ext = render_view(V, F, v, a.cell, png, 'stair + rail   pass 01   %s' % v.upper(), note)
        info_out[v] = dict(scale_px_per_m=round(sc, 1), projected_extent_m=round(ext, 4))
        panels.append(png)
    return build_sheet(a, panels, H8, note)


def build_sheet(a, panels, H8=None, note=''):
    if panels is None:
        panels = [os.path.join(a.out, '%s.png' % v) for v in VIEWS]
        H8 = json.load(open(os.path.join(a.out, 'fourview.json')))['hash8']
        note = ('separate closed solids (stair, rail, 16 posts), not unioned   |   clay, one light, flat background')
    # contact sheet: 2x2. Each panel's own header bar and caption strip are cropped off before pasting, so the sheet
    # reads as four views and not as four stacked sheets.
    n = len(panels)
    sub = a.sheet // 2
    sheet = Image.new('RGB', (a.sheet, a.sheet + 30), (247, 247, 244))
    for k, png in enumerate(panels):
        im = Image.open(png)
        im = im.crop((0, 26, im.width, im.height))       # header bar off; the bottom strip is covered, not cropped,
        im = im.resize((sub, sub), Image.LANCZOS)        # so no geometry is lost at the bottom of the panel
        sheet.paste(im, ((k % 2) * sub, (k // 2) * sub))
        d0 = ImageDraw.Draw(sheet)
        d0.rectangle([(k % 2) * sub, (k // 2) * sub + sub - 16, (k % 2) * sub + sub, (k // 2) * sub + sub],
                     fill=(247, 247, 244))
    d0 = ImageDraw.Draw(sheet)
    for k, v in enumerate(VIEWS):
        d0.text(((k % 2) * sub + 12, (k // 2) * sub + 34), v.upper(), fill=(60, 60, 66), font=SP._font(16, True))
    d = ImageDraw.Draw(sheet)
    for k in range(1, 2):
        d.line([(k * sub, 0), (k * sub, a.sheet)], fill=(200, 200, 196), width=2)
        d.line([(0, k * sub), (a.sheet, k * sub)], fill=(200, 200, 196), width=2)
    d.rectangle([0, 0, a.sheet, 26], fill=(20, 20, 22))
    d.text((8, 5), 'stair + rail   pass 01   FOUR ORTHOGRAPHIC VIEWS   front / right / back / left',
           fill=(240, 240, 242), font=SP._font(17, True))
    d.text((a.sheet - 12 - d.textlength('hash ' + H8, font=SP._font(13)), 7), 'hash ' + H8,
           fill=(165, 165, 172), font=SP._font(13))
    d.rectangle([0, a.sheet, a.sheet, a.sheet + 30], fill=(236, 236, 232))
    d.text((8, a.sheet + 7), 'each panel: own scale bar, margin %.0f%% per side   |   %s' % (100 * MARGIN, note),
           fill=(90, 90, 96), font=SP._font(12))
    sheet_png = os.path.join(a.out, 'four_view.png')
    sheet.save(sheet_png)
    jf = os.path.join(a.out, 'fourview.json')
    info_out = json.load(open(jf)) if os.path.exists(jf) else {}
    info_out['sheet'] = dict(path=sheet_png, size=sheet.size, cell=a.cell)
    info_out['hash8'] = H8
    json.dump(info_out, open(jf, 'w'), indent=1)
    print('sheet %s %s' % (sheet_png, sheet.size))


if __name__ == '__main__':
    main()
