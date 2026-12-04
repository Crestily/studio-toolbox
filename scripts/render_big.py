import sys, os, numpy as np
sys.path.insert(0, '/downloads/studio'); sys.path.insert(0, '/downloads/studio/scenes')
import gls
from core import develop
from PIL import Image, ImageDraw

T = (0.0, 0.0, 0.90)
def shot(pos, W, H, path, target=T, fov=29):
    hdr = gls.scene.render(W, H, dict(pos=pos, target=target, fov=fov), np.array([0.0, 0.0]))
    develop(hdr, path)
    print('done', path, flush=True)

# hero first, full quality
shot((5.6, -5.6, 1.85), 1600, 900, '/downloads/gls_hero.png')

W, H = 1140, 642
views = [('front', (7.2, 0.0, 1.30)), ('front 3/4', (5.6, -5.6, 1.85)), ('side', (0.0, -8.0, 1.30)),
         ('rear 3/4', (-5.6, -5.6, 1.85)), ('rear', (-7.2, 0.0, 1.30)), ('top 3/4', (3.0, -4.0, 5.4)),
         ('low front 3/4', (5.2, -5.0, 0.55))]
ims = []
for i, (n, pos) in enumerate(views):
    p = '/tmp/big%d.png' % i
    shot(pos, W, H, p)
    ims.append(Image.open(p))
pad, lab = 10, 34
cols, rows = 2, (len(ims) + 1) // 2
sheet = Image.new('RGB', (W * cols + pad * 3, (H + lab + pad) * rows + pad), (18, 18, 20))
dr = ImageDraw.Draw(sheet)
for i, im in enumerate(ims):
    c, r = i % cols, i // cols
    x = pad + c * (W + pad); y = pad + r * (H + lab + pad)
    sheet.paste(im, (x, y + lab))
    dr.text((x + 6, y + 8), views[i][0], fill=(225, 225, 225))
sheet.save('/downloads/gls_sheet_big.png')
print('sheet', sheet.size, flush=True)
