"""Figure for the reveal-plane measurement: the recess faces that were measured, drawn in elevation and plan.

Only faces whose THREE vertices fall inside the panel are drawn, so a big wall triangle that merely has its centroid in the
box cannot smear across the drawing. Panels carry their own scales and the group counts, and the numbers beside them are the
ones scenes/probe_reveal_twr1.py prints, not hand-typed.
"""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path[:0] = ['/downloads', '/downloads/core']
exec(open('/downloads/scenes/probe_reveal_twr1.py').read().split("print('[reveal] mouth foot")[0])
foot = mid - wn * float((mid - wc) @ wn)
W3 = np.array([wn[0], wn[1], 0.0]); T3 = np.array([ex[0], ex[1], 0.0]); Z3 = np.array([0., 0., 1.])
cen = tri.mean(1)
n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
dwall = (cen[:, :2] - foot) @ wn; dt = (cen[:, :2] - foot) @ ex; dz = cen[:, 2] - Z
box = (np.abs(dt) < 1.35) & (dwall < 0.05) & (dwall > -0.95) & (np.abs(dz) < 0.75)
nt = n @ T3; nz = n @ Z3
G = [('left jamb', box & (nt < -0.75), (210, 30, 30)), ('right jamb', box & (nt > 0.75), (210, 30, 30)),
     ('sill', box & (nz > 0.75), (20, 90, 200)), ('soffit', box & (nz < -0.75), (20, 150, 80))]
areas = {nm: float(0.5 * np.linalg.norm(np.cross(tri[m, 1] - tri[m, 0], tri[m, 2] - tri[m, 0]), axis=1).sum()) if m.sum() else 0.0
         for nm, m, _ in G}
tilt = {nm: (np.degrees(np.arcsin(np.clip(np.abs(nz[m]), 0, 1))) if m.sum() else np.array([np.nan])) for nm, m, _ in G}
try:
    F1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 15)
    F2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
except Exception:
    F1 = F2 = ImageFont.load_default()
S = 300
img = Image.new('RGB', (2 * S + 3 * 40 + 380, S + 150), 'white'); dr = ImageDraw.Draw(img)

def panel(ox, oy, title, fn, ext):
    dr.rectangle([ox, oy, ox + S, oy + S], outline='#bbb')
    dr.text((ox, oy - 20), title, font=F1, fill='black')
    for nm, m, col in G:
        for f in np.where(m)[0]:
            p = fn(tri[f], ox, oy)
            if np.all(p[:, 0] > ox + 1) and np.all(p[:, 0] < ox + S - 1) and np.all(p[:, 1] > oy + 1) and np.all(p[:, 1] < oy + S - 1):
                dr.polygon([tuple(q) for q in p], outline=col, fill=None)
    for k, t in enumerate(ext):
        dr.text((ox + 2, oy + S + 4 + k * 15), t, font=F2, fill='#555')

def el(p, ox, oy):
    return np.column_stack([ox + ((p[:, :2] - foot) @ ex + 1.4) / 2.8 * S, oy + (0.85 - (p[:, 2] - Z)) / 1.7 * S])
def pl(p, ox, oy):
    return np.column_stack([ox + ((p[:, :2] - foot) @ ex + 1.4) / 2.8 * S, oy + (0.30 - (p[:, :2] - foot) @ wn) / 1.4 * S])
panel(40, 50, 'elevation on the wall (2.8 x 1.7 m)', el,
      ['red jambs, blue sill, green soffit', 'drawn only if all three vertices are in frame'])
panel(40 + S + 40, 50, 'plan through the opening (2.8 x 1.4 m)', pl,
      ['0.30 m proud of the wall to 1.10 m inside', 'the soffit fan is how the cut triangulates it'])
tx = 40 + 2 * S + 80
dr.text((tx, 50), 'reveal planes, measured', font=F1, fill='black')
rows = [
    ('jamb lean out of vertical', '%.3f deg' % np.nanmax(np.r_[tilt['left jamb'], tilt['right jamb']])),
    ('  faces, left + right', '%d + %d' % (G[0][1].sum(), G[1][1].sum())),
    ('sill lean out of vertical', '%.3f deg' % np.nanmax(tilt['sill'])),
    ('soffit lean out of vertical', '%.3f deg' % np.nanmax(tilt['soffit'])),
    ('jamb face area each', '%.3f m2' % areas['left jamb']),
    ('  depth from the area', '%.3f m' % (areas['left jamb'] / 1.200)),
    ('sill / soffit area', '%.2f / %.2f m2' % (areas['sill'], areas['soffit'])),
    ('  expected for 2.400 x 0.600', '1.44 m2 each'),
]
for i, (a, b) in enumerate(rows):
    dr.text((tx, 80 + i * 22), a, font=F2, fill='#333')
    dr.text((tx + 205, 80 + i * 22), b, font=F1, fill='black')
dr.text((40, 12), 'twr1  window reveal planes  |  input exports/twr1_mesh_cut.npz (CUT=1, 600 samples)  |  groups by a 0.75 normal test', font=F1, fill='black')
img.save('/downloads/renders_adv1/twr_p49_reveal.png'); print('[fig] saved', img.size, {k: round(v, 3) for k, v in areas.items()})
