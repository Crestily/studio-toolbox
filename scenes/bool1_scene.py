# Boolean proof sheet. Numbers only. python3 scenes/bool1_scene.py out.png
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image, ImageDraw
import bool1 as B
import surf1 as S
from surf_view import render
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/bool1_sheet.png'
tiles = []; rep = []

def tile(title, M, az=32, el=20, color=(0.74, 0.70, 0.64), info='', flat=True, **kw):
    n0 = len(M[1]); t0 = time.time(); M = B.simplify(M); info += '  simplify %d->%d tris %.2fs' % (n0, len(M[1]), time.time() - t0)
    V, F = M; c = B.check(M)
    img = render(V, F, size=(520, 400), az=az, el=el, color=color, flat=flat, **kw)
    tiles.append((title, img, c, info)); rep.append((title, c))

# 1. slab with window openings: 6x4 grid of through-openings, plus a row of round openings; exact volume check
slab = B.box((0, 0, 0), (12, 0.6, 7), div=(1, 1, 1))
wins = [B.box((x, 0, z), (1.2, 2.0, 1.4)) for x in np.linspace(-4.5, 4.5, 6) for z in (-1.8, 0.2)]
rnd = [B.cylinder((x, -2, 2.6), (x, 2, 2.6), 0.45, 28) for x in np.linspace(-4.5, 4.5, 6)]
t0 = time.time(); M1 = B.subtract(slab, wins + rnd); dt1 = time.time() - t0
exp = 12 * .6 * 7 - 12 * (1.2 * .6 * 1.4) - 6 * B.volume(B.cylinder((0, -0.3, 0), (0, 0.3, 0), 0.45, 28))
tile('openings in a slab', M1, az=28, el=14, wire=True, info='vol err %.1e  %.2fs' % (abs(B.volume(M1) - exp), dt1))

# 2. plate with a hole array: 8x6 grid of blind and through holes, drilled in two passes
plate = B.box((0, 0, 0), (10, 7, 0.8), div=(1, 1, 1))
pts = B.grid_points((-4.0, -2.5, 0.4), (8 / 7, 0, 0), (0, 5 / 5, 0), 8, 6)
t0 = time.time()
M2 = B.drill(plate, pts[::2], (0, 0, -1), 0.32, depth=None, n=24)
M2 = B.drill(M2, pts[1::2], (0, 0, -1), 0.20, depth=0.45, n=24)
dt2 = time.time() - t0
tile('plate with hole array', M2, az=20, el=48, info='%d holes  %.2fs' % (len(pts), dt2))

# 3. joined tubes: three swept tubes with different sections meeting in a junction, union, then a bore drilled through the knot
t1 = S.sweep([(-3, 0, 0), (0, 0, 0.2), (3, 0, 0)], [S.circle(40, 0.5)], stations=24, n=40, samples=2)
t2 = S.sweep([(0, -3, -0.3), (0, 0, 0.0), (0, 3, 0.4)], [S.superellipse(40, 0.5, 0.35, 3.0)], stations=24, n=40, samples=2)
t3 = S.sweep([(0.0, 0.0, -2.8), (0.2, 0.1, 0.0), (0.0, 0.0, 2.8)], [S.circle(40, 0.42)], stations=24, n=40, samples=2)
tubes = [B.orient(B.weld((np.asarray(v), np.asarray(f)), 1e-9)) for v, f in (t1, t2, t3)]
t0 = time.time(); U = B.union_many(tubes); dt3 = time.time() - t0
bore = B.cylinder((-3.5, 0.15, 0.1), (3.5, 0.15, 0.1), 0.2, 24)
M3 = B.subtract(U, bore)
# identity check: vol(A u B) + vol(A n B) = vol(A) + vol(B)
a, b = tubes[0], tubes[1]; idv = abs(B.volume(B.union(a, b)) + B.volume(B.intersect(a, b)) - B.volume(a) - B.volume(b))
tile('three tubes joined + bore', M3, az=38, el=28, color=(0.66, 0.72, 0.80), info='ident err %.1e  %.2fs' % (idv, dt3), flat=False)

# 4. plane cut with cap: a ring-with-holes solid cut by a tilted plane; section keeps its holes
ring = B.subtract(B.cylinder((0, 0, -1), (0, 0, 1), 2.2, 64), [B.cylinder((x, y, -2), (x, y, 2), 0.5, 32) for x, y in ((0, 0), (1.3, 0), (-1.3, 0), (0, 1.3), (0, -1.3))])
t0 = time.time(); M4 = B.cut_plane(ring, (0, 0, 0.15), (0.35, 0.25, 1.0), keep='below', cap=True); dt4 = time.time() - t0
tile('plane cut, capped section keeps holes', M4, az=30, el=40, wire=True, info='%.2fs' % dt4)

# 5. intersect: two crossed cylinders and a sphere (Steinmetz solid, exact 16/3 r^3)
c1 = B.cylinder((-2, 0, 0), (2, 0, 0), 1, 96); c2 = B.cylinder((0, -2, 0), (0, 2, 0), 1, 96)
M5 = B.intersect(c1, c2); tile('crossed cylinders intersect', M5, az=35, el=28, color=(0.78, 0.66, 0.60), info='vol %.4f vs 16/3=%.4f' % (B.volume(M5), 16 / 3), flat=False)

# 6. stress: dense plate (about 20k triangles) with a 12x12 hole array, plus a coplanar-flush pocket
dense = B.box((0, 0, 0), (12, 12, 1), div=(60, 60, 2))
n0 = len(dense[1]); hp = B.grid_points((-5.5, -5.5, 0.5), (1.0, 0, 0), (0, 1.0, 0), 12, 12)
t0 = time.time(); M6 = B.drill(dense, hp, (0, 0, -1), 0.3, depth=None, n=20); dt6 = time.time() - t0; st6 = dict(B.LAST)
tile('dense plate, 144 holes', M6, az=18, el=55, info='in %d tris -> %d, %.2fs' % (n0, len(M6[1]), dt6), flat=True, size=(520, 400)) if False else None
t0 = time.time(); M6s = B.simplify(M6); dts = time.time() - t0; st6['simp'] = dts
V, F = M6s
tiles.append(('dense plate: %d tris in, %d raw, %d simplified' % (n0, len(M6[1]), len(F)), render(V[:, :], F, size=(520, 400), az=18, el=55, flat=True, ss=1), B.check(M6s), '%.2fs boolean (split %.2f, classify %.2f) + %.2fs simplify' % (dt6, st6['t_split'], st6['t_classify'], dts)))
rep.append(('dense', B.check(M6s)))

W, H = 520, 400; pad = 26
sheet = Image.new('RGB', (W * 3, (H + pad + 34) * 2), (245, 245, 243)); dr = ImageDraw.Draw(sheet)
for k, (title, img, c, info) in enumerate(tiles):
    x = (k % 3) * W; y = (k // 3) * (H + pad + 34)
    sheet.paste(Image.fromarray(img), (x, y + pad))
    dr.text((x + 8, y + 6), title, fill=(20, 20, 20))
    dr.text((x + 8, y + pad + H + 4), '%d tris  closed=%s manifold=%s  vol=%.3f' % (c['tris'], c['closed'], c['manifold'], c['volume']), fill=(40, 40, 40))
    dr.text((x + 8, y + pad + H + 18), info, fill=(40, 40, 40))
sheet.save(out); print('saved', out)
for t, c in rep: print(t, c)
