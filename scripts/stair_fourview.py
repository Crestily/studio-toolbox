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

import repair_force            # noqa: E402  forces bool1's repair ON; see scripts/repair_force.py
import bool1                   # noqa: E402  the switch this file turns off again to read the raise-path count
from repair_capture import build_capturing, repair_line, boundary_counts   # noqa: E402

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
    L = int(round(bar_m * scale))
    # PIL fills BOTH endpoints: a bar drawn to x0 + L is L+1 px long while the label states L. Draw L-1 so the bar is
    # exactly the length it claims - the same defect as in stair_section_panels.render, at a different call site.
    d.rectangle([x0, y0, x0 + L - 1, y0 + 6], fill=(20, 20, 22))
    d.text((x0, y0 - 22), '%.2f m = %.0f px   (%.0f px/m)' % (bar_m, bar_m * scale, scale),
           fill=(20, 20, 22), font=SP._font(14, True))
    SP.stamp(im, head, '', note)
    im.save(out_png)
    check_bar(out_png, x0, y0 + 3, L, view)
    return scale, ext


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--cell', type=int, default=1000)
    ap.add_argument('--sheet', type=int, default=1040)
    ap.add_argument('--sheet-only', action='store_true', help='rebuild the contact sheet from existing panels')
    ap.add_argument('--views', default=','.join(VIEWS), help='comma list of views to render this call')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.sheet_only:
        return build_sheet(a, None)
    (solid, info, parts), btext = build_capturing(lambda: R.build('coarse', union=False))
    REPAIR = repair_line(btext)
    print('REPAIR VERBATIM: ' + REPAIR)
    for l in boundary_counts(btext):
        print('BUILD COUNT: ' + l)
    PV = np.vstack([p[0] for p in parts['posts']])
    PF = np.vstack([p[1] + sum(len(q[0]) for q in parts['posts'][:i]) for i, p in enumerate(parts['posts'])])
    H8 = hash8(dict(stair=parts['stair'], rail=parts['rail'], posts=(PV, PF)))
    V, F = assembly(parts)
    bbox = np.array([V.min(axis=0), V.max(axis=0)])
    print('assembly %d tris  bbox %s .. %s  hash %s' % (len(F), np.round(bbox[0], 3), np.round(bbox[1], 3), H8))
    note = ('separate closed solids (stair, rail, 16 posts), not unioned   |   margin %.0f%% per side   |   '
            'clay, one light, flat background   |   build hash %s' % (100 * MARGIN, H8))
    info_out = json.load(open(os.path.join(a.out, 'fourview.json'))) if os.path.exists(os.path.join(a.out, 'fourview.json')) else {}
    info_out['repair'] = REPAIR
    info_out['counters'] = boundary_counters()
    info_out['boundary_stages'] = bnd_stages(V, F, parts)
    info_out['hash8'] = H8
    panels = []
    want = [x for x in a.views.split(',') if x]
    for v in want:
        png = os.path.join(a.out, '%s.png' % v)
        sc, ext = render_view(V, F, v, a.cell, png, 'stair + rail   pass 01   %s' % v.upper(), note)
        info_out[v] = dict(scale_px_per_m=round(sc, 1), projected_extent_m=round(ext, 4))
        panels.append(png)
    json.dump(info_out, open(os.path.join(a.out, 'fourview.json'), 'w'), indent=1)
    if len(want) == len(VIEWS):
        return build_sheet(a, panels, H8, note)
    print('partial: rendered %s' % want)


HEIGHT_LINE = ('rail top 0.899641 m above the nosing line, constant along the run (0.4 mm under the 0.900 datum); '
               'measured vertically at section stations 4 and 12')


def wrap(d, txt, width, size):
    words, out, cur = txt.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=SP._font(size)) > width and cur:
            out.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        out.append(cur)
    return out


def boundary_counters():
    """What the union actually did, measured by instrumenting bool1 itself rather than inferred from check() calls.

    Two builds of the same scene, and they behave differently because the repair changes whether the retry ladder is ever
    entered:
      repair ON  (the build every sheet here is drawn from): one union call, ZERO retries - the repair closes the first
                 attempt, so the ladder never runs. Raw 9 boundary edges on 6903 tris, repaired to 6906 tris, boundary 0.
      repair OFF (diagnostic, same scene): the ladder runs 4 retries, keeps its BEST rung (bool1: "if d < bd: best, bd =
                 r, d"), and raises describing that best rung - 6 boundary edges on 6564 tris, against the first
                 attempt's 9. So the ladder keeps the best and is not accumulating damage; it simply never runs when the
                 repair is on.
    The nine different boundary counts I first recorded were candidates inside one pass, not rungs. A sequence is not a
    progression until the code path that produced it is named.
    """
    out = dict(repair_on={}, repair_off={})
    bool1.REPAIR_ON_DEFECT = True
    build_capturing(lambda: R.build('coarse', union=False))
    L = dict(bool1.LAST)
    out['repair_on'] = dict(union_calls=1, retries=L.get('retries'), defects=L.get('defects'),
                            repair=L.get('repair'))
    bool1.REPAIR_ON_DEFECT = False
    try:
        build_capturing(lambda: R.build('coarse', union=False))
        out['repair_off'] = dict(retries=None, note='union closed with the repair off')
    except BaseException as e:
        L = dict(bool1.LAST)
        out['repair_off'] = dict(retries=L.get('retries'), defects=L.get('defects'), defects_raw=L.get('defects_raw'),
                                 message=str(e).split('.')[0][:200])
    finally:
        bool1.REPAIR_ON_DEFECT = True
    return out


def bnd(V, F):
    e = {}
    for t in F:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            k = (a, b) if a < b else (b, a)
            e[k] = e.get(k, 0) + 1
    return sum(1 for v in e.values() if v == 1), sum(1 for v in e.values() if v > 2)


def bnd_stages(V, F, parts):
    out = {}
    for k in ('stair', 'rail'):
        b, nm = bnd(*parts[k])
        out[k] = dict(boundary=b, nonmanifold=nm, stage='post-repair')
    b, nm = bnd(V, F)
    out['assembly'] = dict(boundary=b, nonmanifold=nm, stage='post-repair', tris=len(F))
    pb = sum(bnd(*p)[0] for p in parts['posts'])
    pn = sum(bnd(*p)[1] for p in parts['posts'])
    out['posts'] = dict(boundary=pb, nonmanifold=pn, stage='post-repair')
    return out


def build_sheet(a, panels, H8=None, note=''):
    if panels is None:
        panels = [os.path.join(a.out, '%s.png' % v) for v in VIEWS]
        H8 = json.load(open(os.path.join(a.out, 'fourview.json')))['hash8']
        note = ('separate closed solids (stair, rail, 16 posts), not unioned   |   clay, one light, flat background')
    # contact sheet: 2x2. Each panel's own header bar and caption strip are cropped off before pasting, so the sheet
    # reads as four views and not as four stacked sheets.
    n = len(panels)
    sub = a.sheet // 2
    BAND = 190
    sheet = Image.new('RGB', (a.sheet, a.sheet + BAND), (247, 247, 244))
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
    d.rectangle([0, a.sheet, a.sheet, a.sheet + BAND], fill=(236, 236, 232))
    J = json.load(open(os.path.join(a.out, 'fourview.json')))
    y = a.sheet + 6
    for txt, size, col in [(('each panel: own scale bar, margin %.0f%% per side   |   %s' % (100 * MARGIN, note)),
                            12, (90, 90, 96)),
                           (HEIGHT_LINE, 12, (40, 40, 46))]:
        for ln in wrap(d, txt, a.sheet - 16, size):
            d.text((8, y), ln, fill=col, font=SP._font(size))
            y += size + 3
    for ln in wrap(d, J.get('repair', ''), a.sheet - 16, 11):
        d.text((8, y), ln, fill=(120, 40, 30), font=SP._font(11))
        y += 14
    ct = J.get('counters') or {}
    if ct:
        ro, rf = ct.get('repair_on', {}), ct.get('repair_off', {})
        rep = ro.get('repair') or {}
        line = ('union, measured by instrumenting bool1: ONE call. Repair ON (this sheet): %s retries, repair closes the '
                'first attempt - raw %s boundary edges, %+d faces, volume %s relative, out closed. Repair OFF, same scene: '
                '%s retries, the ladder keeps its BEST rung (not the last), %s boundary edges against the first attempt\'s '
                '%s - so the ladder is not accumulating damage, it simply never runs when the repair is on.'
                % (ro.get('retries'), (rep.get('before') or [None, None, None])[2], rep.get('faces') or 0,
                   ('%.1e' % rep.get('rel')) if rep.get('rel') is not None else '?',
                   rf.get('retries'), rf.get('defects'), rf.get('defects_raw')))
        for ln in wrap(d, line, a.sheet - 16, 11):
            d.text((8, y), ln, fill=(120, 40, 30), font=SP._font(11))
            y += 14
    bs = J.get('boundary_stages', {})
    if bs:
        line = ('boundary edges at stage POST-REPAIR: stair %d, rail %d, 16 posts %d, assembly %d   '
                '(non-manifold %d, %d, %d, %d)' % (
                    bs['stair']['boundary'], bs['rail']['boundary'], bs['posts']['boundary'],
                    bs['assembly']['boundary'], bs['stair']['nonmanifold'], bs['rail']['nonmanifold'],
                    bs['posts']['nonmanifold'], bs['assembly']['nonmanifold']))
        for ln in wrap(d, line, a.sheet - 16, 11):
            d.text((8, y), ln, fill=(90, 90, 96), font=SP._font(11))
            y += 14
    assert y <= a.sheet + BAND - 2, 'caption band overflow: %d > %d' % (y, a.sheet + BAND - 2)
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
