from PIL import Image, ImageDraw, ImageFont

W = 1280
F = '/usr/share/fonts/truetype/dejavu/'
fb = lambda s: ImageFont.truetype(F + 'DejaVuSans-Bold.ttf', s)
fr = lambda s: ImageFont.truetype(F + 'DejaVuSans.ttf', s)

BG = (16, 16, 18)
BAR = (34, 34, 38)
TXT = (232, 232, 236)
DIM = (150, 150, 158)

def fit(img, w, h):
    img = img.convert('RGB')
    s = max(w / img.width, h / img.height)
    im = img.resize((max(w, int(img.width * s + 0.5)), max(h, int(img.height * s + 0.5))), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))

def tag(img, text):
    d = ImageDraw.Draw(img)
    f = fr(11)
    d.text((8, 7), text, font=f, fill=(205, 205, 212))
    return img

def cell(path, w=640, h=360):
    return fit(Image.open(path), w, h)

rows = []  # (label, [(image, tag)], note)

def pair_from(p):
    im = Image.open(p).convert('RGB')
    return [im.crop((0, 0, im.width // 2, im.height)), im.crop((im.width // 2, 0, im.width, im.height))]

# --- build the rows
r1 = cell('/downloads/studio/snapshots/r3_tools_only/r3.png')
rows.append(('r3 checkpoint', '95 tools', 'restore point, untouched', [r1], None))

c3 = pair_from('/downloads/studio/core3/out/side.png') if False else None
c3s = cell('/downloads/studio/core3/out/side.png')
c3f = cell('/downloads/studio/core3/out/front34.png')
rows.append(('core3', '113 tools', 'added light + surface tools, eyes loop on the old car', [c3s, c3f], 'BEFORE  /  AFTER'))

r7 = pair_from('/downloads/studio/core4/rounds/r7/pair.png')
rows.append(('core4 r7', '113 tools', 'last round on the old car body', r7, None))

best = pair_from('/downloads/studio/v1/rounds/hh2/pair.png')
rows.append(('v1 best (hh2)', '118 tools', 'body rebuilt from the written part plan, factory sizes', best, None))

face = [tag(cell('/downloads/studio/v1/rounds/fff/front.png'), 'BEFORE  (v1 ff face)'),
        tag(cell('/downloads/studio/v1/rounds/hh2/front.png'), 'AFTER  (v1 hh2 face)')]
rows.append(('v1 front face', 'same camera', 'kidneys sized to the real M4, grille bars darkened, lamps dimmed', face, None))

v2 = pair_from('/downloads/studio/v2/rounds/c/pair.png')
rows.append(('v2 parked', '118 tools', 'two-loft body, did not beat v1', v2, None))

HEAD = 116
LBAR = 46
H = HEAD + sum(LBAR + 360 for _ in rows) + 34
sheet = Image.new('RGB', (W, H), BG)
d = ImageDraw.Draw(sheet)

d.text((24, 20), 'BMW M4 studio run  -  Dec 3 2026  -  tools only, no image model', font=fb(21), fill=TXT)
d.text((24, 52), 'every row: same studio, same camera (side view / front 3-4 view)', font=fr(13), fill=DIM)
d.text((24, 72), 'the car is a signed-distance model built and lit by tool calls only. no photos used, no model trained.', font=fr(13), fill=DIM)

y = HEAD
for label, tools, note, imgs, _ in rows:
    d.rectangle([0, y, W, y + LBAR], fill=BAR)
    d.text((24, y + 13), label, font=fb(15), fill=TXT)
    tw = d.textlength(label, font=fb(15))
    d.text((24 + tw + 14, y + 15), '|  ' + tools, font=fr(13), fill=(200, 170, 90))
    d.text((24 + tw + 14 + d.textlength('|  ' + tools, font=fr(13)) + 14, y + 15), '|  ' + note, font=fr(13), fill=DIM)
    y += LBAR
    for i, im in enumerate(imgs):
        sheet.paste(im, (i * 640, y))
    if len(imgs) == 1:
        sheet.paste(imgs[0], (640, y))
    d.line([0, y + 360, W, y + 360], fill=(60, 60, 66))
    y += 360

d.text((24, H - 26), 'same geometry, same lights, same 2-pass render for every row. nothing here is a photo or an image-model output.',
       font=fr(12), fill=(110, 110, 118))
sheet.save('/downloads/studio/final_sheet.png')
print('saved', sheet.size)
