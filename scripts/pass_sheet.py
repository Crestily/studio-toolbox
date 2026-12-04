# One sheet per pass: our head next to the real head with its measured landmarks marked.
# Top row: our front, three-quarter and profile at the same head height.
# Bottom: the photo with the measured lines drawn on it (eye line, brow, nose base, mouth line, chin,
# nostril wings, mouth corners), so the two rows can be compared line for line.
# python3 scripts/pass_sheet.py OUT.png PHOTO RENDER_PREFIX [front three4 side]
import sys, json, os
from PIL import Image, ImageDraw, ImageFont

out, photo, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
views = sys.argv[4:] or ['front', 'three4', 'side']
P = json.load(open('/downloads/targets/anime_head.json'))['proportions']['photo']
px = P['pixels']

try:
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
except Exception:
    F = ImageFont.load_default()

# the photo with its measured landmarks
im = Image.open(photo).convert('RGB')
W, H = im.size
d = ImageDraw.Draw(im)
rows = [('brow', px['brow'], (255, 60, 60)), ('eye line', px['eye_line'], (255, 140, 40)),
        ('nose base', px['nose_base'], (60, 200, 90)), ('mouth line', px['mouth_line'], (60, 120, 255)),
        ('chin', px['chin'], (200, 60, 220))]
for name, y, col in rows:
    d.line([(0, y), (W, y)], fill=col, width=2)
    d.text((6, y - 20), name, fill=col, font=F)
for name, x0, x1, col in [('nostrils', px['nostril_x'][0], px['nostril_x'][1], (60, 200, 90)),
                          ('mouth', px['lip_x'][0], px['lip_x'][1], (60, 120, 255))]:
    d.line([(x0, 0), (x0, H)], fill=col, width=2)
    d.line([(x1, 0), (x1, H)], fill=col, width=2)

def trim(img, margin=0.04):
    # crop to what was drawn: the background is one flat colour at the corners
    import numpy as np
    a = np.asarray(img, float)
    bgc = np.median(np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)]), 0)
    m = (np.abs(a - bgc).max(2) > 10)
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return img
    pad = int(max(ys.max() - ys.min(), xs.max() - xs.min()) * margin)
    box = (max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad + 1, img.width), min(ys.max() + pad + 1, img.height))
    return img.crop(box)


shots = [trim(Image.open('%s_%s.png' % (prefix, v)).convert('RGB')) for v in views]
head = 720
scale = head / float(im.height)
im = im.resize((int(im.width * scale), head), Image.LANCZOS)
shots = [s.resize((int(s.width * head / float(s.height)), head), Image.LANCZOS) for s in shots]

gap = 16
top_w = sum(s.width for s in shots) + gap * (len(shots) - 1)
Wtot = max(top_w, im.width)
sheet = Image.new('RGB', (Wtot, head * 2 + gap * 3), (255, 255, 255))
x = 0
for s in shots:
    sheet.paste(s, (x, gap)); x += s.width + gap
sheet.paste(im, ((Wtot - im.width) // 2, head + gap * 2))
sheet.save(out)
print(out, sheet.size)
