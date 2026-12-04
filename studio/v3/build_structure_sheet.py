from PIL import Image, ImageDraw, ImageFont
import os

W = 1280
F = '/usr/share/fonts/truetype/dejavu/'
fb = lambda s: ImageFont.truetype(F + 'DejaVuSans-Bold.ttf', s)
fr = lambda s: ImageFont.truetype(F + 'DejaVuSans.ttf', s)
BG = (16, 16, 18); BAR = (34, 34, 38); TXT = (232, 232, 236); DIM = (150, 150, 158); GOLD = (200, 170, 90)

VIEWS = [('front', 'front'), ('front34', 'front 3/4'), ('side', 'side'), ('rear34', 'rear 3/4'),
         ('rear', 'rear'), ('top', 'top'), ('low34', 'low front 3/4')]

rows = []
for k, label in VIEWS:
    a = f'/downloads/studio/v3/rounds/before/{k}.png'
    b = f'/downloads/studio/v3/rounds/after/{k}.png'
    if os.path.exists(a) and os.path.exists(b):
        rows.append((label, Image.open(a).convert('RGB'), Image.open(b).convert('RGB')))

HEAD = 108; LBAR = 40
H = HEAD + len(rows) * (LBAR + 360) + 40
sheet = Image.new('RGB', (W, H), BG)
d = ImageDraw.Draw(sheet)
d.text((24, 18), 'BMW M4 structure  -  clay view  -  before / after', font=fb(22), fill=TXT)
d.text((24, 52), 'same cameras, same clay material, near-orthographic. left = v1 hh2 structure, right = structure pass with the new general tools',
       font=fr(13), fill=DIM)
d.text((24, 72), 'no paint, no lamp glow, no shadows doing the work. tools only, no image model, no photo tracing.', font=fr(13), fill=DIM)

y = HEAD
for label, a, b in rows:
    d.rectangle([0, y, W, y + LBAR], fill=BAR)
    d.text((24, y + 11), label, font=fb(15), fill=TXT)
    d.text((200, y + 13), 'BEFORE', font=fr(12), fill=DIM)
    d.text((840, y + 13), 'AFTER', font=fr(12), fill=GOLD)
    y += LBAR
    sheet.paste(a.resize((640, 360), Image.LANCZOS), (0, y))
    sheet.paste(b.resize((640, 360), Image.LANCZOS), (640, y))
    d.line([0, y + 360, W, y + 360], fill=(60, 60, 66))
    y += 360

d.text((24, H - 28), 'clay only: one matte material on every part, so what you see is shape.', font=fr(12), fill=(110, 110, 118))
sheet.save('/downloads/studio/v3/structure_sheet.png')
print('saved', sheet.size, 'rows', len(rows))
