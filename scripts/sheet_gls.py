"""7-angle sheet for the GLS scene."""
import sys, numpy as np
sys.path.insert(0, '/downloads/studio'); sys.path.insert(0, '/downloads/studio/scenes')
import gls
from core import develop
from PIL import Image, ImageDraw

W, H = 380, 214
T = (0.0, 0.0, 0.90)
views = [('front', (7.2, 0.0, 1.30)), ('front 3/4', (5.6, -5.6, 1.85)), ('side', (0.0, -8.0, 1.30)),
         ('rear 3/4', (-5.6, -5.6, 1.85)), ('rear', (-7.2, 0.0, 1.30)), ('top 3/4', (3.0, -4.0, 5.4)),
         ('low front 3/4', (5.2, -5.0, 0.55))]
ims = []
for i, (n, pos) in enumerate(views):
    hdr = gls.scene.render(W, H, dict(pos=pos, target=T, fov=29), np.array([0.0, 0.0]))
    p = '/tmp/g%d.png' % i; develop(hdr, p); ims.append(Image.open(p)); print('view', n, flush=True)
pad, lab = 6, 18
cols = 2
rows = (len(ims) + 1) // 2
sheet = Image.new('RGB', (W * cols + pad * 3, (H + lab + pad) * rows + pad), (18, 18, 20))
dr = ImageDraw.Draw(sheet)
for i, im in enumerate(ims):
    c, r = i % cols, i // cols
    x = pad + c * (W + pad); y = pad + r * (H + lab + pad)
    sheet.paste(im, (x, y + lab))
    dr.text((x + 4, y + 4), views[i][0], fill=(210, 210, 210))
sheet.save('/downloads/gls_sheet.png'); print('sheet', sheet.size)
