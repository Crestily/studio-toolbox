# Render the rig build from the front and the side at one camera scale, side by side.
# usage: python3 rig_two_view.py W H out.png
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scenes'))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from core import develop
import naruto3 as RIG

W, H, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
pairs = [('FRONT', 'fullfront'), ('SIDE', 'fullside')]
imgs = []
for name, view in pairs:
    hdr = np.minimum(RIG.scene.render(W, H, RIG.VIEWS[view]), 60.0)
    p = '/downloads/_tv_%s.png' % view
    develop(hdr, p)
    imgs.append((name, Image.open(p).convert('RGB')))
    print(name, 'done', flush=True)
F = '/usr/share/fonts/truetype/dejavu/'
fb = lambda s: ImageFont.truetype(F + 'DejaVuSans-Bold.ttf', s)
BAR = 26
sheet = Image.new('RGB', (W * len(imgs), H + BAR), (16, 16, 18))
d = ImageDraw.Draw(sheet)
for i, (name, im) in enumerate(imgs):
    sheet.paste(im, (i * W, BAR))
    d.rectangle([i * W, 0, (i + 1) * W - 1, BAR - 1], fill=(34, 34, 38))
    d.text((i * W + 8, 7), name, font=fb(13), fill=(235, 235, 240))
sheet.save(out)
print('sheet', out, sheet.size)
