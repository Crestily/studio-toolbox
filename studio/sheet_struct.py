"""Before/after sheet: r3 M4 scene (left) vs structure pass (right), 7 views."""
import sys, numpy as np
sys.path.insert(0, '/downloads/studio'); sys.path.insert(0, '/downloads/studio/scenes')
import m4, m4_structure
from core import develop
from PIL import Image, ImageDraw

W, H = 380, 214
T = (0.05, 0.0, 0.58)
views = [
    ('front',      (5.6, 0.0, 1.05)),
    ('front 3/4',  (5.1, -5.0, 1.45)),
    ('side',       (0.05, -6.6, 1.05)),
    ('rear 3/4',   (-5.1, -5.0, 1.45)),
    ('rear',       (-5.6, 0.0, 1.05)),
    ('top 3/4',    (2.6, -3.4, 4.3)),
    ('low front',  (4.6, -4.4, 0.35)),
]
rows = []
for name, pos in views:
    imgs = []
    for mod in (m4, m4_structure):
        cam = dict(pos=pos, target=T, fov=29)
        hdr = mod.scene.render(W, H, cam, np.array([0.0, 0.0]))
        p = '/tmp/%s_%s.png' % (name.replace(' ', '').replace('/', ''), 'b' if mod is m4 else 'a')
        develop(hdr, p); imgs.append(p)
    rows.append((name, imgs))

pad, lab = 6, 18
sheet = Image.new('RGB', (W * 2 + pad * 3, (H + lab + pad) * len(rows) + pad), (18, 18, 20))
dr = ImageDraw.Draw(sheet)
for i, (name, imgs) in enumerate(rows):
    y = pad + i * (H + lab + pad)
    for j, p in enumerate(imgs):
        sheet.paste(Image.open(p), (pad + j * (W + pad), y + lab))
    dr.text((pad + 4, y + 4), '%s   |   left: r3 M4 (95 tools)   right: structure pass (117 tools)' % name, fill=(210, 210, 210))
sheet.save('/downloads/struct_sheet2.png')
print('sheet', sheet.size)
