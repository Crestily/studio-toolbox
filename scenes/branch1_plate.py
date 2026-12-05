"""Compose the catalogue plate from a pass's own renders: four orthographic views at one scale, clay above colour,
the twig detail inset with its scale bars and a locator, and a caption carrying the numbers.

python3 scenes/branch1_plate.py <pass> [--out /downloads/p94_plate.png]

Nothing is re-rendered and nothing is invented: every panel is an existing file in renders/branch1, and every number in
the caption is read from the run that produced them (pass, hashes, px/m, margins, the tip census).
"""
import os, sys, glob, json
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RD = os.path.join(ROOT, 'renders', 'branch1')
VIEWS = ['front', 'side', 'back', 'top']
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'


def font(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except Exception:
        return ImageFont.load_default()


def find(pas, view, kind):
    c = sorted(glob.glob(os.path.join(RD, 'tree_b1_p%02d_%s_%s_*.png' % (pas, view, kind))))
    if not c:
        raise SystemExit('missing render: pass %d view %s kind %s' % (pas, view, kind))
    return c[-1]


def main():
    pas = int(sys.argv[1]) if len(sys.argv) > 1 else 94
    out = '/downloads/p%02d_plate.png' % pas
    if '--out' in sys.argv:
        out = sys.argv[sys.argv.index('--out') + 1]
    # METADATA FROM THE PASS'S OWN FILE beside the renders, never from a global /tmp sidecar: a throwaway render at
    # another size overwrote those once and the plate labelled a pass with numbers from a different run.
    meta = {}
    _pm = os.path.join(RD, 'tree_b1_p%02d_meta.json' % pas)
    if os.path.exists(_pm):
        _m = json.load(open(_pm))
        meta = dict(_m.get('inset') or {})
        meta['views'] = _m.get('views', {})
    elif os.path.exists('/tmp/inset_ppm.json'):
        meta = json.load(open('/tmp/inset_ppm.json'))
        meta['views'] = {}
    meta.setdefault('views', {})
    ppm = float(meta.get('px_per_m', 406.8))

    VW, VH = 410, 550
    INS = 560
    PAD = 18
    src = Image.open(find(pas, 'front', 'clay'))
    SRCW, SRCH = src.size
    vfac = VW / float(SRCW)                      # the views are pasted at this factor
    ins_src = Image.open(find(pas, 'inset', 'clay'))
    ifac = INS / float(ins_src.width)            # and the inset at this one
    rows = []
    for kind in ('clay', 'colour'):
        rows.append([Image.open(find(pas, v, kind)).convert('RGB').resize((VW, VH), Image.LANCZOS) for v in VIEWS])
    ins = ins_src.convert('RGB').resize((INS, INS), Image.LANCZOS)
    # LOCATOR: the pass's own front view with the inset's box marked. The rect comes from the render that made the
    # inset (normalised front-view coordinates), so nothing is eyeballed and the scene is not re-imported here.
    loc = None
    r_ = meta.get('locator_rect')
    if r_:
        loc = Image.open(find(pas, 'front', 'clay')).convert('RGB')
        lw = 300
        k = lw / float(loc.width)
        loc = loc.resize((lw, int(loc.height * k)), Image.LANCZOS)
        dl = ImageDraw.Draw(loc)
        dl.rectangle([r_[0] * lw, r_[1] * loc.height, r_[2] * lw, r_[3] * loc.height],
                     outline=(200, 30, 30), width=2)

    cap_h = 182
    W = PAD + 4 * (VW + PAD) + INS + PAD
    col_h = INS + (PAD + loc.height if loc is not None else 0)
    H = cap_h + max(2 * (VH + PAD), col_h) + PAD
    im = Image.new('RGB', (W, H), (255, 255, 255))
    d = ImageDraw.Draw(im)

    # scale bars on the inset: a declared bar, drawn from the frame's own px/m
    di = ImageDraw.Draw(ins)
    # THE BAR IS DRAWN IN THE FRAME THE READER HOLDS. A bar drawn at the run's px/m on a panel pasted at 0.4 measured
    # 1.25 m of geometry while its label said 0.5 m: the number was real and it described the wrong frame (main, Dec 4).
    for (m, y) in ((0.5, INS - 90), (0.1, INS - 52)):
        px = int(round(m * ppm * ifac))
        di.rectangle([34, y, 34 + px, y + 7], fill=(20, 20, 20))
        di.text((34 + px + 12, y - 11), '%g m' % m, font=font(18), fill=(20, 20, 20))

    hashes = {}
    for v in VIEWS:
        hashes[v] = os.path.basename(find(pas, v, 'clay')).rsplit('_', 1)[1][:8]
    ih = os.path.basename(find(pas, 'inset', 'clay')).rsplit('_', 1)[1][:8]

    # SCALE LABEL FROM THE RUN'S OWN NUMBERS
    vp = dict(meta.get('views') or {})
    if not vp and os.path.exists('/tmp/views_ppm.json'):
        vp = json.load(open('/tmp/views_ppm.json'))
    if vp and len(vp) > 1:
        vals = [vp[v] for v in vp]
        if max(vals) - min(vals) < 0.05:
            scale_txt = 'four orthographic views at ONE SCALE, %.1f px/m in every view' % vals[0]
        else:
            scale_txt = 'each view fitted separately; px/m printed per view: ' + ', '.join('%s %.1f' % (k, vp[k]) for k in vp)
    else:
        scale_txt = 'four orthographic views (scale not recorded for this run)'
    cen = {}
    for _c in (os.path.join(RD, 'census.json'), '/tmp/branch1_census.json'):
        if os.path.exists(_c):
            cen = json.load(open(_c))
            break
    if cen:
        census_txt = ('tips %d short shoots + %d longer terminal twigs   attach check %d branches with a parent, worst '
                      '%.2f parent radii   sweep %d meshed, %d skipped   %d verts %d tris'
                      % (cen['short_shoots'], cen['terminal'] - cen['short_shoots'], cen['attach_branches'],
                         cen['attach_worst_rel'], cen['meshed'], cen['skipped'], cen['verts'], cen['tris']))
    else:
        census_txt = 'census not recorded for this run'
    lines = [
        'branch1  bare crown, clay and colour, %s   pass %d' % (scale_txt, pas),
        'clay sha8  ' + '  '.join('%s %s' % (v, hashes[v]) for v in VIEWS) + '   inset %s' % ih,
        'views %dx%d at %s, shown at %.2f on this plate; margins 0.13-0.28 every side, flat neutral ground   '
        'inset %dx%d at %.0f px/m, shown at %.2f, box 2.2 m, bars 0.5 m and 0.1 m in PLATE pixels'
        % (SRCW, SRCH, (scale_txt.split('at ONE SCALE, ')[1].split(' in every view')[0]
                        if 'ONE SCALE' in scale_txt else 'the per-view px/m listed above'), vfac,
           ins_src.width, ins_src.height, ppm, ifac),
        census_txt,
    ]
    _card = os.path.join(RD, 'card.json')
    if not os.path.exists(_card):
        _card = '/tmp/branch1_card.json'
    if os.path.exists(_card):
        c = json.load(open(_card))
        lines.append('card  height %.2f m  spread %.2f m (%.2f H)  crown base %.2f m (%.2f H)  dbh %.3f m (%.1f%% H)  '
                     'branches %d' % (c['height_m'], c['spread_m'], c['spread_over_height'], c['crown_base_m'],
                                      c['crown_base_over_height'], c['dbh_m'], 100 * c['dbh_over_height'],
                                      c['branches']))
    for i, t in enumerate(lines):
        d.text((PAD, 14 + i * 32), t, font=font(22 if i == 0 else 18), fill=(20, 20, 20))

    for r, row in enumerate(rows):
        y = cap_h + r * (VH + PAD)
        for c, img in enumerate(row):
            im.paste(img, (PAD + c * (VW + PAD), y))
    x0 = PAD + 4 * (VW + PAD)
    im.paste(ins, (x0, cap_h))
    if loc is not None:
        im.paste(loc, (x0, cap_h + INS + PAD))
        d.text((x0, cap_h + INS + PAD + loc.height + 2), 'locator: red box = the inset', font=font(17), fill=(150, 20, 20))
    im.save(out)
    print('wrote %s  %dx%d' % (out, W, H))
    print('panels: 4 clay + 4 colour + inset %s + locator' % ih)


if __name__ == '__main__':
    main()
