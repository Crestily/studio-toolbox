# Constraint proof sheet (2D plan views). Numbers only. python3 scenes/constrain1_scene.py out.png
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]
import numpy as np
from PIL import Image, ImageDraw
import constrain1 as C, layout1 as L
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/constrain1_sheet.png'
W = 520; sheet = Image.new('RGB', (3 * W, 2 * W + 60), 'white'); d = ImageDraw.Draw(sheet)
def tile(k, title, msg, draw):
    x, y = (k % 3) * W, (k // 3) * (W + 30); d.rectangle([x, y + 30, x + W - 2, y + W + 28], outline=(200, 200, 200)); d.text((x + 6, y + 4), title, fill=(0, 0, 0)); d.text((x + 6, y + 16), msg[:95], fill=(150, 30, 30) if msg.startswith('FAIL') else (20, 110, 40))
    draw(lambda p: (x + W / 2 + p[0] * 40, y + 30 + W / 2 - p[1] * 40))
def pts(P, r, col, T): [d.ellipse([*(np.array(T(p)) - r), *(np.array(T(p)) + r)], fill=col, outline=(0, 0, 0)) for p in P]
rng = np.random.default_rng(2); loop = L.catmull_path([(-4, -2, 0), (-1, -3.5, 0), (3, -2, 0), (4, 1, 0), (0, 3.5, 0), (-3.5, 1.5, 0)], closed=True)
def poly(T, pl, col=(90, 90, 200)): d.line([T(p) for p in list(pl) + [pl[0]]], fill=col, width=2)
# 1 even spacing along a curve, then with a weight (denser toward the start)
a = C.even_along_path(loop, 18, closed=True, min_gap=0.6); b = C.even_along_path(loop, 18, closed=True, weights=lambda t: 0.25 + 1.5 * t, min_gap=0.2)
tile(0, 'even along a closed curve (18 units)', ('OK ' if a.ok else 'FAIL ') + a.report[0]['message'], lambda T: (poly(T, loop[::4]), pts(a.points, 6, (230, 140, 50), T)))
tile(1, 'same curve, spacing weights (gap grows with t)', ('OK ' if b.ok else 'FAIL ') + b.report[0]['message'], lambda T: (poly(T, loop[::4]), pts(b.points, 6, (60, 150, 220), T)))
f = C.even_along_path(loop, 60, closed=True, min_gap=0.6)
tile(2, 'FAIL: 60 units, min gap 0.6 on same curve', ('OK ' if f.ok else 'FAIL ') + f.report[0]['message'], lambda T: (poly(T, loop[::4]), pts(f.points[f.arclength >= 0], 4, (200, 60, 60), T)))
# 4 pushed off a boundary
shape = [(-4, -3), (4, -3), (4, 0), (1, 0), (1, 3), (-4, 3)]; sd = C.sdf_polygon(shape); Q = rng.uniform(-5, 5, (70, 3)) * (1, 1, 0)
r = C.inside(Q, sd, 0.35)
tile(3, 'units pushed inside an L region, margin 0.35', ('OK ' if r.ok else 'FAIL ') + r.report[0]['message'], lambda T: (poly(T, shape), [d.line([T(q), T(p)], fill=(170, 170, 170)) for q, p in zip(Q, r.points)], pts(Q, 3, (220, 220, 220), T), pts(r.points, 5, (60, 170, 90), T)))
# 5 min distance
S = rng.uniform(-3, 3, (120, 3)) * (1, 1, 0); m = C.min_distance(S, 0.55, plane=(0, 0, 1), iters=600)
tile(4, 'min distance 0.55 among 120 units (spatial hash)', ('OK ' if m.ok else 'FAIL ') + m.report[0]['message'], lambda T: (pts(S, 3, (220, 220, 220), T), pts(m.points, 10, (140, 110, 200), T)))
# 6 combined, impossible: region too small for the units
R = C.sdf_box((-1, -1, -1), (1, 1, 1)); s = C.solve(rng.uniform(-1, 1, (40, 3)) * (1, 1, 0), [dict(kind='min_distance', r=0.6, plane=(0, 0, 1)), dict(kind='inside', sdf=R, margin=0.1)], rounds=6)
tile(5, 'FAIL: 40 units r=0.6 in a 2x2 box with margin', ('OK ' if s.ok else 'FAIL ') + '; '.join(r['message'][:48] for r in s.failed()), lambda T: (poly(T, [(-1, -1), (1, -1), (1, 1), (-1, 1)]), pts(s.points, 12, (210, 70, 70), T)))
sheet.save(out); print(out, [r.message() for r in (a, b, f, r, m, s)])
