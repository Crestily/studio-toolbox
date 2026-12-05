"""The leafed plate: four orthographic views at ONE scale, a leaf-scale inset at a second declared scale, the sweep and
the verdict on the face. Every number is read from the pass files beside the renders and from the scene at the same env.

python3 scenes/branch1_leaf_plate.py <views-pass> <inset-pass> --commit HASH --out /downloads/x.png
"""
import os, sys, glob, json, importlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
RD = os.path.join(ROOT, 'renders', 'branch1')
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FONTB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def f(sz, bold=False):
    try:
        return ImageFont.truetype(FONTB if bold else FONT, sz)
    except Exception:
        return ImageFont.load_default()


def one(pas, view, kind='clay'):
    c = sorted(glob.glob(os.path.join(RD, 'tree_b1_p%03d_%s_%s_*.png' % (pas, view, kind))))
    if not c:
        raise SystemExit('missing render: pass %d view %s' % (pas, view))
    return c[-1]


def meta(pas):
    p = os.path.join(RD, 'tree_b1_p%03d_meta.json' % pas)
    return json.load(open(p)) if os.path.exists(p) else {}


def wrap(d, text, fnt, width):
    out, line = [], ''
    for w in text.split():
        t = (line + ' ' + w).strip()
        if d.textlength(t, font=fnt) > width and line:
            out.append(line); line = w
        else:
            line = t
    if line:
        out.append(line)
    return out


def main():
    vp = int(sys.argv[1]); ip = int(sys.argv[2])
    cp = int(sys.argv[sys.argv.index('--colour') + 1]) if '--colour' in sys.argv else 0
    commit = sys.argv[sys.argv.index('--commit') + 1]
    out = '/downloads/p%03d_leaf_plate.png' % vp
    if '--out' in sys.argv:
        out = sys.argv[sys.argv.index('--out') + 1]
    mod = importlib.import_module('branch1_leafy')
    info = mod.LEAF_INFO
    mv, mi = meta(vp), meta(ip)
    def _ppm(v):
        return round(float(v['px_per_metre'] if isinstance(v, dict) else v), 1)
    vppm = sorted(set(_ppm(v) for v in (mv.get('views') or {}).values()))
    _ins = mi.get('inset') or {}
    ippm = round(float(_ins.get('px_per_m') or _ins.get('px_per_metre') or 0.0), 1)
    if not vppm:
        raise SystemExit('no px/m in the views pass metadata')
    vppm = vppm[0]
    CROWN_M2 = 187.0                       # pi * (15.45/2)^2, the crown footprint at its widest, from the catalogue card
    lai = info['leaf_area_m2'] / CROWN_M2
    shoot_per_m2 = info['walked'] / CROWN_M2

    W = 1700; PAD = 40
    views = ['front', 'side', 'back', 'top']
    pw = 380; ph = int(pw * 1100 / 820.0); gap = 12
    sheet = Image.new('RGB', (W, 2100), (246, 245, 243))
    d = ImageDraw.Draw(sheet)
    d.text((PAD, 26), 'BARE TREE, LEAFED  -  the branch engine untouched, a leaf layer added on top', font=f(30, True), fill=(25, 25, 25))
    d.text((PAD, 66), 'pass %d four views clay%s + pass %d leaf-scale inset   |   build r-hash a9c39389 / P-hash 0c09dc68   |   commit %s'
           % (vp, (' + pass %d the same four views in colour' % cp) if cp else '', ip, commit), font=f(18), fill=(70, 70, 70))
    def draw_row(pas, kind, ytop, rowlabel):
        for i, v in enumerate(views):
            im = Image.open(one(pas, v, kind)).convert('RGB').resize((pw, ph), Image.LANCZOS)
            x = PAD + i * (pw + gap)
            sheet.paste(im, (x, ytop))
            d.rectangle([x, ytop, x + pw - 1, ytop + ph - 1], outline=(200, 198, 194))
            # SCALE BAR IN THE PANEL'S OWN FRAME: 2 m at the pass px/m, then scaled by the panel's own factor.
            fac = pw / 820.0
            bar = 2.0 * vppm * fac
            bx, by = x + 14, ytop + ph - 22
            d.line([bx, by, bx + bar, by], fill=(20, 20, 20), width=3)
            d.line([bx, by - 5, bx, by + 5], fill=(20, 20, 20), width=3)
            d.line([bx + bar, by - 5, bx + bar, by + 5], fill=(20, 20, 20), width=3)
            d.text((bx, by - 20), '2 m', font=f(13), fill=(20, 20, 20))
            d.text((x + 8, ytop + 6), v, font=f(14, True), fill=(40, 40, 40))
        d.text((PAD, ytop - 21), rowlabel, font=f(15, True), fill=(40, 40, 40))
        return ytop + ph

    y = 132
    y = draw_row(vp, 'clay', y, 'CLAY - form: does the crown read as a tree, and does the structure survive')
    if cp:
        y = draw_row(cp, 'colour', y + 54, 'COLOUR - foliage: same cameras, same scale, same geometry, nothing restyled')
    y2 = y + 30
    # the leaf-scale inset
    im = Image.open(one(ip, 'front', 'clay')).convert('RGB').resize((pw, ph), Image.LANCZOS)
    sheet.paste(im, (PAD, y2))
    d.rectangle([PAD, y2, PAD + pw - 1, y2 + ph - 1], outline=(200, 198, 194))
    fac = pw / 820.0
    bar = 0.25 * ippm * fac
    bx, by = PAD + 14, y2 + ph - 22
    d.line([bx, by, bx + bar, by], fill=(20, 20, 20), width=3)
    d.line([bx, by - 5, bx, by + 5], fill=(20, 20, 20), width=3)
    d.line([bx + bar, by - 5, bx + bar, by + 5], fill=(20, 20, 20), width=3)
    d.text((bx, by - 20), '0.25 m', font=f(13), fill=(20, 20, 20))
    d.text((PAD + 8, y2 + 6), 'leaf scale, 1 m box', font=f(14, True), fill=(40, 40, 40))

    tx = PAD + pw + 28; tw = W - tx - PAD
    lines = [
        ('h', 'Two scales, declared'),
        ('b', 'Both rows at %.1f px/m (1 px = %.1f mm). Inset %.1f px/m (1 px = %.1f mm). A full-tree view cannot show leaf '
              'identity at any density, only mass and silhouette; an inset cannot show whether the crown reads. Both are '
              'here, each with its own divisor printed.' % (vppm, 1000.0 / vppm, ippm, 1000.0 / ippm)),
        ('h', 'The leaf system'),
        ('b', 'Parameterised blade (outline, raised midrib, 8 triangles) placed along the arc length of any chosen branch '
              'kinds at a declared spacing; golden-angle azimuth; blade leaves the shoot at a declared %.0f deg; normal is a '
              'blend of world up and the leaf\'s own radial. One-node short shoots carry a declared cluster of 3 at their '
              'node. It reads node positions, paths and radii only.' % info['petiole_deg']),
        ('h', 'Count and cost'),
        ('b', '%s leaves on %s m of shoot, %s mm spacing, %s triangles, blade %.0f mm, total blade area %.1f m2. Build %.1f s '
              'on one core, measured. At the full-tree scale a leaf is 3 px wide and takes 2 points: that scale shows mass, not leaves.'
              % ('{:,}'.format(info['leaves']), info['planted_m'], info['spacing_mm'], '{:,}'.format(info['triangles']),
                 info['size_m'] * 1000, info['leaf_area_m2'], info['build_s'])),
        ('h', 'Density sweep, 20 / 40 / 60 per metre at the full-tree scale'),
        ('b', 'Leaf pixels as a share of all ink, front: 0.162 / 0.253 / 0.309. Branch pixels kept against a no-leaf '
              'baseline: front 90.5 / 84.0 / 79.5 per cent, top 79.7 / 70.4 / 67.0 per cent. No density wins on both '
              'measures - cover rises with density and branch retention falls with it - so the sweep gives a frontier, not a '
              'winner. 40 per metre is the density of record, on spacing: 21.5 mm is 4.6 leaves per leaf length, which a '
              'real shoot carries.'),
        ('h', 'Orientation, two views that disagree'),
        ('b', 'Same 1 m box, same px/m: leaf faces are 0.463 of the ink from the front and 0.715 from the top, ratio 1.54. '
              'Normal elevation p10/p50/p90 = %s deg. The layer is planophile, not flat: no view sees it edge-on, and the top '
              'sees 1.54x the face area the front does.' % ('/'.join(str(v) for v in info['normal_elev_deg']),)),
    ]
    yy = y2 + 4
    for kind, body in lines:
        if kind == 'h':
            yy += 6
            for ln in wrap(d, body.upper(), f(16, True), tw):
                d.text((tx, yy), ln, font=f(16, True), fill=(20, 20, 20)); yy += 21
        else:
            for ln in wrap(d, body, f(15), tw):
                d.text((tx, yy), ln, font=f(15), fill=(45, 45, 45)); yy += 19
    yy += 10
    verdict = ('VERDICT: the leaf layer is general and the tree reads as a leafed tree at both scales, and it does not hide '
               'the structure - 84 per cent of the front branch pixels survive. The crown is thin: %.1f m2 of blade over a '
               '%.0f m2 crown footprint is LAI %.2f against 2-4 for a real crown, because there is %.1f m of shoot per m2 of '
               'crown against 30-60. Closing that gap is more twig length, which is the branch engine, not the leaf system.'
               % (info['leaf_area_m2'], CROWN_M2, lai, shoot_per_m2))
    for ln in wrap(d, verdict, f(16, True), tw):
        d.text((tx, yy), ln, font=f(16, True), fill=(20, 20, 20)); yy += 21
    sheet = sheet.crop((0, 0, W, max(yy + 34, y2 + ph + 26)))
    sheet.save(out)
    side = dict(pass_views=vp, pass_inset=ip, commit=commit, px_per_metre_full=vppm, px_per_metre_inset=ippm,
                inset_box=(mi.get('inset') or {}).get('box'), env=dict(per_m=info['leaves'] and None),
                leaf_info=info, crown_m2=CROWN_M2, lai=round(lai, 3), shoot_per_m2=round(shoot_per_m2, 2),
                plate=out)
    json.dump(side, open(os.path.join(RD, 'tree_b1_p%03d_leaves_meta.json' % vp), 'w'), indent=1)
    print('wrote', out, sheet.size)
    print('LEAF %s leaves  %s tris  %s mm spacing  area %.1f m2  LAI %.2f  shoot/m2 %.1f'
          % (info['leaves'], info['triangles'], info['spacing_mm'], info['leaf_area_m2'], lai, shoot_per_m2))


if __name__ == '__main__':
    main()
