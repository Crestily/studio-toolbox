# Render the same view of three builds at one camera and paste them side by side.
# usage: python3 rig_cmp.py view W H out.png
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scenes'))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from core import develop
import naruto_before as OLD
import naruto2 as P3
import naruto3 as RIG

view, W, H, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
cam = RIG.VIEWS[view]
builds = [('ORIGINAL (first build)', OLD), ('PASS 3 (before the rig)', P3), ('RIG (this build)', RIG)]
imgs = []
for k, (name, mod) in enumerate(builds):
    hdr = np.minimum(mod.scene.render(W, H, cam), 60.0)
    p = '/downloads/_rc_%d.png' % k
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
