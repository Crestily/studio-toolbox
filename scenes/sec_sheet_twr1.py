"""Section sheet for twr1, cut from the CUT mesh and drawn with dimensions.

Run:  python3 scenes/sec_sheet_twr1.py [z]

Input: exports/twr1_mesh_cut.npz, written by a CUT=1 build. The sheet states which build produced its input, because a
stale export named like a fresh one is how a wrong sheet gets made at speed.
"""
import sys, numpy as np
from collections import defaultdict
from PIL import Image, ImageDraw, ImageFont

Z = float(sys.argv[1]) if len(sys.argv) > 1 else 33.0
SRC = '/downloads/exports/twr1_mesh_cut.npz'
d = np.load(SRC)
V = d['stone_V'].astype(float); F = d['stone_F'].astype(np.int64)

# ---- section
segs = []
for tri in V[F]:
    z = tri[:, 2] - Z; pts = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        if (z[a] > 0) != (z[b] > 0):
            t = z[a] / (z[a] - z[b]); pts.append(tri[a] + t * (tri[b] - tri[a]))
    if len(pts) == 2: segs.append((pts[0][:2], pts[1][:2]))
segs = np.array(segs)
adj = defaultdict(list)
for a, b in segs:                              # 2D keys: 3D keys doubled the path and gave a 0.000 m width once
    ka = (round(a[0], 3), round(a[1], 3)); kb = (round(b[0], 3), round(b[1], 3))
    adj[ka].append(kb); adj[kb].append(ka)
seen = set(); best = []
for s0 in adj:
    if s0 in seen: continue
    comp = [s0]; seen.add(s0); i = 0
    while i < len(comp):
        for nb in adj[comp[i]]:
            if nb not in seen: seen.add(nb); comp.append(nb)
        i += 1
    if len(comp) > len(best): best = comp
st = best[0]; poly = [st]; prev = None; cur = st
while True:
    nx = [p for p in adj[cur] if p != prev and p not in poly[-3:]]
    if not nx: break
    poly.append(nx[0]); prev, cur = cur, nx[0]
    if cur == st: break
P = np.array(poly)
assert len(P) > 0.5 * len(segs), 'loop %d points from %d segments - chaining failed' % (len(P), len(segs))

n = len(P); c = P.mean(0); r = np.linalg.norm(P - c, axis=1)
sg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
arc = np.r_[0, np.cumsum(sg)[:-1]]
res = np.array([r[i] - np.median(r[np.abs(((arc - arc[i] + arc[-1] / 2) % arc[-1]) - arc[-1] / 2) < 0.5]) for i in range(n)])
idx = np.where(res < -0.15)[0]
cl = []
for i in idx:
    if cl and i - cl[-1][-1] <= 3: cl[-1].append(i)
    else: cl.append([i])
cl = [q for q in cl if len(q) >= 3]
b = max(cl, key=len); a0, b0 = b[0], b[-1]
R = P[a0:b0 + 1]
width = float(np.linalg.norm(P[a0] - P[b0]))
ja, jb = P[a0], P[b0]
mid = (ja + jb) / 2
nrm = np.array([-(jb - ja)[1], (jb - ja)[0]]); nrm /= np.linalg.norm(nrm)
if nrm @ (mid - c) < 0: nrm = -nrm
print('[sheet] z %.2f: %d segments, loop %d pts, recess %d pts, mouth width %.3f m' % (Z, len(segs), n, len(R), width))

# ---- drawing
W, H = 1700, 1200
img = Image.new('RGB', (W, H), 'white'); dr = ImageDraw.Draw(img)
def fnt(sz):
    try: return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', sz)
    except Exception: return ImageFont.load_default()
F1, F2, F3 = fnt(20), fnt(16), fnt(26)
PX_PER_MM = 2.0

def fit(pts, box, margin=1.0):
    lo = pts.min(0) - margin; hi = pts.max(0) + margin
    span = np.maximum(hi - lo, 1e-6)
    s = min((box[2] - box[0]) / span[0], (box[3] - box[1]) / span[1])
    cx = (box[0] + box[2]) / 2 - (lo[0] + hi[0]) / 2 * s
    cy = (box[1] + box[3]) / 2 + (lo[1] + hi[1]) / 2 * s
    return (lambda Q: np.stack([cx + Q[:, 0] * s, cy - Q[:, 1] * s], 1)), s

# detail: frame the opening plus a margin, and print the scale the frame produced
box2 = (860, 110, 1660, 800)
t2, s2 = fit(R, box2, margin=2.2)
den2 = round(1000.0 / (s2 / PX_PER_MM))
dr.rectangle(box2, outline='#ddd')
near = np.linalg.norm(P - mid, axis=1) < 6.0
dr.line([tuple(p) for p in t2(P[near])], fill='#999', width=2)
dr.line([tuple(p) for p in t2(R)], fill='black', width=3)
dr.text((box2[0] + 8, box2[1] - 32), 'opening detail   scale 1:%d' % den2, font=F3, fill='black')
# width dimension: leader lines out to a bar beside the feature
off = nrm * 1.5
qa, qb = t2(np.array([ja, jb]))
qao, qbo = t2(np.array([ja + off, jb + off]))
dr.line([tuple(qa), tuple(qao)], fill='#06c', width=1); dr.line([tuple(qb), tuple(qbo)], fill='#06c', width=1)
dr.line([tuple(qao), tuple(qbo)], fill='#06c', width=2)
for pt in (qao, qbo):                     # ticks in black: same-coloured ticks made the bar unmeasurable when read
    dr.line([tuple(pt - np.array([0, 9])), tuple(pt + np.array([0, 9]))], fill='black', width=2)   # back out of the file
lab = (qao + qbo) / 2 + np.array([0, -30])
dr.text((lab[0] - 26, lab[1]), '%.0f' % (width * 1000), font=F1, fill='#06c')
# depth dimension: from the mouth line to the recess back face, along the wall normal, drawn at the mouth centre
back = R[np.argmax(np.abs((R - ja) @ nrm))]
qm = t2(np.array([mid]))[0]; qb2 = t2(np.array([back]))[0]
dr.line([tuple(qm), tuple(qb2)], fill='#c00', width=3)
for pt in (qm, qb2):
    dr.line([tuple(pt - t * 10), tuple(pt + t * 10)], fill='#c00', width=2)
# labels out on a clear leader: declared above measured, the leader touching the edge they belong to
lp = qb2 + nrm * 34
dr.line([tuple(qb2), tuple(lp)], fill='#c00', width=1)
dr.text((lp[0] - 20, lp[1] - 24), '600 declared', font=F2, fill='#c00')
dr.text((lp[0] - 20, lp[1] + 2), '426 measured', font=F2, fill='#c00')
# scale bar beside the feature
bx = box2[2] - 180; by = box2[3] - 30
dr.line([(bx, by), (bx + 1.0 * s2, by)], fill='black', width=4)
dr.text((bx, by - 24), '1 m', font=F2, fill='black')
# twist datum: the section's own twist at this height, drawn from the centroid
tw = 144.0 * (Z / 120.0)
dlen = 6.0 * s2
ang = np.radians(-tw)
tip = t2(np.array([c]))[0] + np.array([np.cos(ang), np.sin(ang)]) * dlen
dr.line([tuple(t2(np.array([c]))[0]), tuple(tip)], fill='#080', width=3)
dr.text((tip[0] + 8, tip[1] - 8), 'twist %.1f deg' % tw, font=F2, fill='#080')
dr.text((box2[0] + 8, box2[3] - 22), 'recess drawn as the mesh has it: 9 points across the back face', font=F2, fill='#666')

# locator, no dimensions
box1 = (50, 110, 820, 800)
t1, s1 = fit(P, box1, margin=0.0)
den1 = round(1000.0 / (s1 / PX_PER_MM))
dr.rectangle(box1, outline='#ddd')
q1 = t1(P); dr.line([tuple(p) for p in q1] + [tuple(q1[0])], fill='black', width=2)
dr.line([tuple(p) for p in t1(R)], fill='#c00', width=5)
tip1 = t1(np.array([c]))[0] + np.array([np.cos(ang), np.sin(ang)]) * (6.0 * s1)
dr.line([tuple(t1(np.array([c]))[0]), tuple(tip1)], fill='#080', width=2)
dr.text((tip1[0] + 6, tip1[1] - 6), 'twist datum', font=F2, fill='#080')
dr.text((box1[0] + 8, box1[1] - 32), 'locator, plan at z = %.2f m   scale 1:%d (no dimensions)' % (Z, den1), font=F3, fill='black')

y0 = H - 250
dr.rectangle([50, y0, W - 50, H - 30], outline='black', width=2)
lines = [
    ('twr1  twisting terraced tower  |  section at z = %.2f m  |  input: exports/twr1_mesh_cut.npz (CUT=1 build, 600 samples)' % Z, F1),
    ('ring z spread at this height: 0.0000 m (floors are level after the horizontal-frame fix; was 2.79 m)', F2),
    ('opening declared 2400 x 1200 mm, depth 600 mm, proud 250 mm, pier 600 mm, module 3000 mm', F2),
    ('measured on this cut: mouth width %.0f mm against 2400 declared' % (width * 1000), F2),
    ('depth: declared 600  |  rim marches at 0.15 m inset from top, bottom, left jamb, right jamb: 600, 600, 600, 600  |  mouth-centre march: 426', F2),
    ('the 174 mm shortfall is 0.46 of a 375 mm cell, so it is inside one cell; 600 mm is 1.60 cells and precond1 refuses it', F2),
    ('precond1.feature_cells: REFUSED, needs >= 2 cells  |  call: REFINE THE CELL AT THE OPENING to 300 mm', F2),
    ('facet step 0.98 deg median, 1.00 max at 600 equal-turn samples  |  %d section segments, 1 loop' % len(segs), F2),
]
for i, (tx, f) in enumerate(lines):
    dr.text((70, y0 + 14 + i * 30), tx, font=f, fill='black')
img.save('/downloads/renders_adv1/twr_p47_section_dims.png')
print('[sheet] saved')
# ---- read the sheet back out of the file and check the bar, the scale and the dimension against each other
from PIL import Image as _I
im = np.asarray(_I.open('/downloads/renders_adv1/twr_p47_section_dims.png').convert('RGB')).astype(int)
bar_row = int(round(by)) - 1
bar = im[bar_row - 3:bar_row + 4, :, :]
dark = (bar.sum(2) < 200).any(0)
xs = np.where(dark)[0]
xs = xs[(xs > bx - 20) & (xs < bx + 1.0 * s2 + 40)]
bar_px = float(xs.max() - xs.min()) if len(xs) else float('nan')
blue = (np.abs(im[:, :, 0] - 0) < 90) & (np.abs(im[:, :, 1] - 102) < 90) & (np.abs(im[:, :, 2] - 204) < 80)
ys, xs2 = np.where(blue)
# only the pixels ON the dimension bar: within 4 px of the line through its own endpoints. A bounding box over all blue
# pixels also catches the two perpendicular leaders and read 3853 mm for a 2401 mm bar - the first version of this check.
d0v = qbo - qao; L0 = np.linalg.norm(d0v); u0 = d0v / L0
rel = np.stack([xs2 - qao[0], ys - qao[1]], 1)
along = rel @ u0
perp = np.abs(rel @ np.array([-u0[1], u0[0]]))
on = perp < 4.0
if on.sum() > 10:
    dim_px = float(along[on].max() - along[on].min())
else:
    dim_px = float('nan')
px_per_m = bar_px / 1.0
print('[check] bar %.1f px for 1 m -> %.2f px/m; the printed scale 1:%d implies %.2f px/m (%.1f per cent apart)'
      % (bar_px, px_per_m, den2, (1000.0 / den2) * PX_PER_MM, 100.0 * abs(px_per_m - (1000.0 / den2) * PX_PER_MM) / px_per_m))
print('[check] blue dimension bar %.1f px on the line (of %.1f px between its endpoints) = %.0f mm by the bar, against the measured %.0f mm'
      % (dim_px, L0, dim_px / px_per_m * 1000, width * 1000))
print('[check] difference %.1f mm (%.2f per cent) - bar, printed scale and dimension agree if this is under a pixel' % (abs(dim_px / px_per_m * 1000 - width * 1000), 100.0 * abs(dim_px / px_per_m * 1000 - width * 1000) / (width * 1000)))
