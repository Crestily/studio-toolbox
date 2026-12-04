# A measuring grid over an image: percent lines of the image height and width, labelled, plus an
# optional crop box. The image is not retouched; the grid only marks where things sit.
# python3 scripts/grid_overlay.py in.jpg out.png [x0 y0 x1 y1 in fractions]
import sys
from PIL import Image, ImageDraw, ImageFont
src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert('RGB')
W, H = im.size
if len(sys.argv) > 6:
    x0, y0, x1, y1 = [float(v) for v in sys.argv[3:7]]
    im = im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))
    W, H = im.size
scale = max(1, int(900 / max(W, H)))
im = im.resize((W * scale, H * scale), Image.LANCZOS); W, H = im.size
d = ImageDraw.Draw(im)
try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 16)
except Exception: f = ImageFont.load_default()
for i in range(1, 20):
    y = H * i / 20.0
    col = (255, 40, 40) if i % 2 == 0 else (255, 200, 40)
    d.line([(0, y), (W, y)], fill=col, width=2 if i % 2 == 0 else 1)
    d.text((4, y - 18), '%d' % (i * 5), fill=col, font=f)
for i in range(1, 20):
    x = W * i / 20.0
    d.line([(x, 0), (x, H)], fill=(40, 120, 255), width=1)
    d.text((x + 2, 2), '%d' % (i * 5), fill=(40, 120, 255), font=f)
im.save(dst)
print(dst, im.size)
