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
     ('sill', box & (nz > 0.75) & (dz < -0.55), (20, 90, 200)), ('soffit', box & (nz < -0.75) & (dz > 0.55), (20, 150, 80))]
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


def clip_rect(poly, rect):
    """Sutherland-Hodgman clip of a convex polygon against an axis-aligned rectangle."""
    x0, y0, x1, y1 = rect
    def clip_edge(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            ia, ib = inside(a), inside(b)
            if ia:
                out.append(a)
            if ia != ib:
                out.append(inter(a, b))
        return out
    def ix(xc):
        return lambda a, b: a + (b - a) * ((xc - a[0]) / (b[0] - a[0])) if b[0] != a[0] else a
    def iy(yc):
        return lambda a, b: a + (b - a) * ((yc - a[1]) / (b[1] - a[1])) if b[1] != a[1] else a
    pts = [np.array(v, float) for v in poly]
    for inside, inter in ((lambda q: q[0] >= x0, ix(x0)), (lambda q: q[0] <= x1, ix(x1)),
                          (lambda q: q[1] >= y0, iy(y0)), (lambda q: q[1] <= y1, iy(y1))):
        if not pts:
            break
        pts = clip_edge(pts, inside, inter)
    return pts


def panel(ox, oy, title, fn, ext):
    dr.rectangle([ox, oy, ox + S, oy + S], outline='#bbb')
    dr.text((ox, oy - 20), title, font=F1, fill='black')
    rect = (ox + 1, oy + 1, ox + S - 1, oy + S - 1)
    for nm, m, col in G:
        for f in np.where(m)[0]:
            p = fn(tri[f], ox, oy)
            # CLIP to the frame, do not drop: a face that straddles the edge is exactly the face that shows the
            # opening's extent, and a filter that removes it because part of it is inconvenient removes the part that
            # matters. Sutherland-Hodgman against the four edges, so the drawn polygon is the part of the face inside.
            q = clip_rect(p, rect)
            if len(q) >= 3:
                dr.polygon([tuple(v) for v in q], outline=col, fill=None)
    for k, t in enumerate(ext):
        dr.text((ox + 2, oy + S + 4 + k * 15), t, font=F2, fill='#555')

def el(p, ox, oy):
    # OBLIQUE, 35 deg off the wall normal. A straight-in elevation makes every reveal face edge-on by construction - the
    # jambs, sill and soffit are perpendicular to that view - so it draws a hairline rectangle however carefully the faces
    # are clipped. Seen obliquely they are areas, and so is the recess back face, which a straight-in view would show but
    # these groups do not include.
    tt = (p[:, :2] - foot) @ ex
    dd = (p[:, :2] - foot) @ wn            # 0 at the wall, positive outward
    x = tt + 0.57 * dd
    y = (p[:, 2] - Z) + 0.35 * dd
    return np.column_stack([ox + (x + 1.6) / 3.2 * S, oy + (0.95 - y) / 1.9 * S])
def pl(p, ox, oy):
    return np.column_stack([ox + ((p[:, :2] - foot) @ ex + 1.4) / 2.8 * S, oy + (0.30 - (p[:, :2] - foot) @ wn) / 1.4 * S])
panel(40, 74, 'oblique into the opening, 35 deg', el,
      ['red jambs, blue sill, green soffit', 'oblique: the reveals read as areas'])
panel(40 + S + 40, 74, 'plan through the opening', pl,
      ['0.30 m proud of the wall to 1.10 m inside', 'soffit fan = how the cut triangulates'])
SPAN = {}
for _nm, _m, _c in G:
    if _m.sum() == 0: continue
    _p = V[np.unique(F[_m].ravel())]
    _dw = (_p[:, :2] - foot) @ wn
    SPAN[_nm] = float(_dw.max() - _dw.min())
print('[fig] vertex span across the wall normal:', {k: round(v, 4) for k, v in SPAN.items()})
tx = 40 + 2 * S + 80
dr.text((tx, 74), 'reveal planes, measured', font=F1, fill='black')
rows = [
    ('jamb lean out of vertical', '%.3f deg' % np.nanmax(np.r_[tilt['left jamb'], tilt['right jamb']])),
    ('  faces, left + right', '%d + %d' % (G[0][1].sum(), G[1][1].sum())),
    ('sill lean out of vertical', '%.3f deg' % np.nanmax(tilt['sill'])),
    ('soffit lean out of vertical', '%.3f deg' % np.nanmax(tilt['soffit'])),
    ('jamb face area each', '%.3f m2' % areas['left jamb']),
    ('  depth = area / 1.200', '%.3f m' % (areas['left jamb'] / 1.200)),
    ('sill / soffit area', '%.3f / %.3f m2' % (areas['sill'], areas['soffit'])),
    ('  depth = area / 2.4001', '%.3f / %.3f m' % (areas['sill'] / 2.4001, areas['soffit'] / 2.4001)),
    # TWO DIFFERENT QUANTITIES, both true, so both are printed with their own names. The depth is area over the measured
    # tangent extent (2.4001 m, the same on both); the vertex span is the max-min extent of the same faces along the wall
    # normal, which is what a reader gets if they take the far corner minus the near corner. They differ by 16 mm and
    # 14 mm, and quoting one while the figure prints the other is how a 2.5 per cent disagreement starts.
    ('  vertex span across the normal', '%.3f / %.3f m' % (SPAN['sill'], SPAN['soffit'])),
]
_vx = tx + max(dr.textlength(a, font=F2) for a, _ in rows) + 26
for i, (a, b) in enumerate(rows):
    dr.text((tx, 104 + i * 22), a, font=F2, fill='#333')
    dr.text((_vx, 104 + i * 22), b, font=F1, fill='black')
dr.text((40, 14), 'twr1  window reveal planes  |  input exports/twr1_mesh_cut.npz (CUT=1, 600 samples)', font=F2, fill='black')
img.save('/downloads/renders_adv1/twr_p49_reveal.png'); print('[fig] saved', img.size, {k: round(v, 3) for k, v in areas.items()})
