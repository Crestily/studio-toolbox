"""Publish sheet for the lamp body change: four views, a close-up of the joint that was red, and the numbers panel.
Usage: python3 scenes/lamp_complex1_sheet.py OUT.png
Every number on the panel was measured by a script in this repo on the body tag printed beside it. The sheet says which of
them is a certificate (none) and which are measured gaps at named poses (all of them)."""
import os, sys, pickle
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import kinem1 as K
import lamp_complex1_g4b as G
import lamp_complex1_photo as PH
from lamp_complex1_g4b import body_tag

S = 620
TH = S - 66                       # tile height after the renderer's boilerplate strip is dropped
QD = (60.0, 135.0, 60.0)          # the pose the gate was red at (head 59.74 is inside this view's joint region)


def closest_pair(links, qd=QD):
    asm, _ = G.setup(links)
    q = {'j_base': np.radians(qd[0]), 'j_elbow': np.radians(qd[1]), 'j_head': np.radians(qd[2])}
    P, _c = asm.pose(q)
    Va = K.apply(P['base'], np.asarray(links['base'][0], float))
    Vb = K.apply(P['shade'], np.asarray(links['shade'][0], float))
    best = (1e18, None, None)
    for i in range(0, len(Va), 200):
        d = np.linalg.norm(Va[i:i + 200, None, :] - Vb[None, :, :], axis=2)
        j = np.unravel_index(np.argmin(d), d.shape)
        if d[j] < best[0]:
            best = (float(d[j]), Va[i + j[0]], Vb[j[1]])
    return best


def main(out):
    links = pickle.load(open('/tmp/lamp_links.pkl', 'rb'))
    tag = body_tag(links)
    dist, pa, pb = closest_pair(links)
    ctr = (pa + pb) / 2.0
    tiles = []
    for az in (35, 125, 215, 305):
        f = '/tmp/sheet_%d.png' % az
        PH.render(f, QD, 'az %d' % az, az=az, el=18, S=S)
        tiles.append(f)
    f = '/tmp/sheet_close.png'
    PH.render(f, QD, 'close-up az 125 el 5', az=125, el=5, S=S, centre=ctr, span=90.0)
    tiles.append(f)
    panel = '/tmp/sheet_panel.png'
    im = Image.new('RGB', (S, TH), (250, 250, 248))
    d = ImageDraw.Draw(im)
    fp = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    f1 = ImageFont.truetype(fp, 21); f2 = ImageFont.truetype(fp, 17); f3 = ImageFont.truetype(fp, 15)
    d.text((16, 12), 'What changed', font=f1, fill=(20, 20, 20))
    lines = [
        ('Shade rim raised 4.2 mm off z = 0. Height 70 -> 65.8 mm,', f2, (40, 40, 40)),
        ('rim radius 55 -> 52.9 mm: the cone line is fixed, its', f2, (40, 40, 40)),
        ('bottom 4.2 mm trimmed, the rim annulus closes at z = 4.2.', f2, (40, 40, 40)),
        ('Body %s -> %s' % ('102123a2dfd0', tag), f2, (40, 40, 40)),
        ('shade 11,573 v / 23,146 f -> %d v / %d f, closed, 0 open' % (len(links['shade'][0]), len(links['shade'][1])), f2, (40, 40, 40)),
        ('edges, 0 non-manifold. All four links closed.', f2, (40, 40, 40)),
        ('', f3, (40, 40, 40)),
        ('The pose the gate was red at, base 60 / elbow 135 / head 59.74:', f2, (20, 20, 20)),
        ('  before  gap 0.0000000 mm - the crossing clamp, a real crossing', f2, (150, 30, 30)),
        ('  after   gap 4.885757 mm', f2, (20, 110, 40)),
        ('The 13:32 interference pose 114.55 / 134.87 / 60.23: 5.526253 mm', f3, (40, 40, 40)),
        ('The old window minimum pose 61 / 135 / 60.00:        5.045189 mm', f3, (40, 40, 40)),
        ('Window base 57-63 x head 59.40-60.00 at elbow 135, 20 of 35', f3, (40, 40, 40)),
        ('poses measured: minimum 4.681609 mm at base 58 / head 59.40.', f3, (40, 40, 40)),
        ('', f3, (40, 40, 40)),
        ('Not certified. G4b has not been re-run on this body: the', f3, (110, 60, 10)),
        ('numbers above are measured gaps at named poses and one', f3, (110, 60, 10)),
        ('window, not a bound sweep over the joint box. The R71 body', f3, (110, 60, 10)),
        ('certified at 0.000089 mm, which is why it moved.', f3, (110, 60, 10)),
        ('', f3, (40, 40, 40)),
        ('Box: 1 core, load 0.73-0.76, nothing else running.', f3, (90, 90, 90)),
    ]
    y = 40
    for t, fnt, col in lines:
        d.text((16, y), t, font=fnt, fill=col)
        y += int(fnt.size * 1.42)
    im.save(panel)
    tiles.append(panel)
    caps = ['az 35', 'az 125', 'az 215', 'az 305',
            'close-up, az 125 el 5: rim above disc, pair %.3f mm' % dist,
            'the numbers, and what they do not certify']
    sheet = Image.new('RGB', (3 * S, 44 + 2 * (26 + TH)), (255, 255, 255))
    sd = ImageDraw.Draw(sheet)
    sd.text((14, 10), 'Complex desk lamp, body change: the shade rim raised 4.2 mm. Pose base %g / elbow %g / head %g deg.'
            % QD, font=ImageFont.truetype(fp, 22), fill=(15, 15, 15))
    fc = ImageFont.truetype(fp, 17)
    for i, t in enumerate(tiles):
        cx = (i % 3) * S; cy = 44 + (i // 3) * (26 + TH)
        sd.text((cx + 10, cy + 3), caps[i], font=fc, fill=(30, 30, 30))
        img = Image.open(t)
        sheet.paste(img if i == 5 else img.crop((0, 66, S, S)), (cx, cy + 26))
    sheet.save(out)
    print('wrote %s  %dx%d  body %s  closest pair %.3f mm' % (out, sheet.size[0], sheet.size[1], tag, dist))


if __name__ == '__main__':
    main(sys.argv[1])
