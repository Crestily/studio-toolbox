# Layout/repeat proof sheet. Numbers only. python3 scenes/layout1_scene.py out.png
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image, ImageDraw
import layout1 as L, surf1 as S
from surf_view import render
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/layout1_sheet.png'
tiles = []; t0 = time.time()

# --- 1/2. spoked disc driven by 5 numbers; a child (spokes) follows hub and rim when numbers change
def wheel_graph():
    g = L.Graph(hub_r=0.06, hub_w=0.07, rim_r=0.36, tube=0.022, spokes=24, cross=3, flange=0.035)
    def rim(g):
        a = np.linspace(0, 2 * np.pi, 90, endpoint=False); path = np.stack([g['rim_r'] * np.cos(a), g['rim_r'] * np.sin(a), 0 * a], 1)
        return S.sweep(path, S.circle(16, g['tube']), stations=90, n=16, samples=1, caps='none', closed=True)
    def spokes(g):
        n = g['spokes']; mats = []
        for i in range(n):
            a = 2 * np.pi * i / n; side = 1 if i % 2 else -1
            ah = a + side * g['cross'] * 2 * np.pi / n * 0.5                    # hub end leads by `cross` spokes
            A = (g['hub_r'] * np.cos(ah), g['hub_r'] * np.sin(ah), side * g['hub_w'] / 2)
            B = ((g['rim_r'] - g['tube']) * np.cos(a), (g['rim_r'] - g['tube']) * np.sin(a), 0)
            mats.append(L.between(A, B, 0.004))
        return L.Instances(L.cylinder(unit=True, n=6, caps=False), np.array(mats))
    g.part('hub', lambda g: L.cylinder(g['hub_r'] * 1.1, g['hub_w'], 28), at=lambda g: L.T(0, 0, -g['hub_w'] / 2))
    g.part('rim', rim, parent='hub').part('spokes', spokes, parent='hub')
    return g
g = wheel_graph()
def wheel_tile(g, az=25, el=25):
    V, F = g.mesh(); tiles.append((None, render(V, F, az=az, el=el, color=(0.55, 0.6, 0.7), size=(520, 520)), len(V), len(F)))
Va = g.mesh(); tiles.append(('wheel: 24 spokes, 3-cross (5 numbers)', render(*Va, az=15, el=40, color=(0.55, 0.6, 0.7)), len(Va[0]), len(Va[1])))
g.set(rim_r=0.5, spokes=36, cross=2, hub_r=0.09, tube=0.03)                       # same graph, new numbers; spokes re-attach
Vb = g.mesh(); tiles.append(('same graph: rim_r .5, 36 spokes, 2-cross', render(*Vb, az=15, el=40, color=(0.7, 0.58, 0.5)), len(Vb[0]), len(Vb[1])))

# --- 3. fins along a facade: density function tightens spacing toward the corner; depth and scale follow a rule; skip bays
fin = L.box(0.12, 0.5, 3.4)
fins = L.along_line(fin, (-9, 0, 1.7), (9, 0, 1.7), n=46, density=lambda t: 1.0 + 2.2 * np.exp(-((t - 0.85) / 0.12) ** 2),
                    scale=lambda i, t, n: (1, 0.6 + 0.9 * np.sin(np.pi * t) ** 2, 1), offset=lambda i, t, n: (0, 0.25 * (0.6 + 0.9 * np.sin(np.pi * t) ** 2), 0),
                    skip=lambda i, t, n: i in (20, 21))
floors = L.grid(L.box(18.2, 1.6, 0.18), 1, 1, 3, spacing=(0, 0, 3.4), center=False, origin=(0, 0.1, 0))
stack = fins.nest([L.T(0, 0, 3.4 * k) for k in range(3)])
Vf, Ff = L.merge(stack.bake(), floors.bake())
tiles.append(('fins: density, rule, skip; x3 floors nested', render(Vf, Ff, az=-28, el=18, color=(0.8, 0.78, 0.72), fov=34), len(Vf), len(Ff)))

# --- 4. chain: links along a closed loop, alternating roll; 2 numbers drive it (count, pitch derived)
loop = L.catmull_path([(0, 0, 0), (1.6, -0.2, 0), (2.4, 0.9, 0), (1.2, 1.9, 0), (-0.6, 1.6, 0), (-1.0, 0.5, 0)], closed=True)
Pc, s = L.resample(loop, True); pitch = s[-1] / 44
a = np.linspace(0, 2 * np.pi, 40, endpoint=False); lp = np.stack([0.5 * pitch * 1.25 * np.cos(a), 0.5 * pitch * 0.62 * np.sin(a), 0 * a], 1)
link = S.sweep(lp, S.circle(10, pitch * 0.09), stations=40, n=10, samples=1, caps='none', closed=True)
chain = L.along_curve(link, loop, n=44, closed=True, roll=lambda i, t, n: 90.0 * (i % 2))
Vc, Fc = chain.bake(); print('chain instances', chain.count, 'matrix MB %.3f' % (chain.M.nbytes / 1e6), 'baked verts', len(Vc))
tiles.append(('chain: 44 links on a loop, alternate roll', render(Vc, Fc, az=20, el=55, color=(0.62, 0.64, 0.66)), len(Vc), len(Fc)))

# --- 5. symmetry + radial + jitter: half a petal, mirrored across a plane, then 7-fold, seeded jitter on a grid of posts
half = S.sweep(np.array([(0, 0, 0), (0.6, 0.15, 0.5), (1.0, 0.45, 1.2)]), S.superellipse(24, 0.12, 0.05, 2.5), scale=lambda s: 1 - 0.5 * s, stations=18, n=24, samples=2, caps='both')
V1, F1 = L.mirrored(*half, normal=(0, 1, 0)); V2, F2 = L.rotational(V1, F1, n=7, axis=(0, 0, 1))
posts = L.grid(L.cylinder(0.04, 0.5, 8), 7, 7, 1, spacing=0.4, origin=(0, 0, -0.5), scale=lambda i, t, n: (1, 1, 0.5 + 1.0 * ((i * 37) % 11) / 11), jit=dict(pos=(0.05, 0.05, 0), rot=(4, 4, 180), scale=0.1, seed=3))
Vp, Fp = L.merge((V2, F2), posts.bake())
tiles.append(('mirror + 7-fold + jittered 7x7 grid', render(Vp, Fp, az=30, el=35, color=(0.6, 0.72, 0.62)), len(Vp), len(Fp)))

# --- 6. memory: 20,000 instances of a 60-tri part, matrices only until baked in chunks
big = L.grid(L.cylinder(0.03, 0.2, 8), 100, 100, 2, spacing=(0.1, 0.1, 0.4), jit=dict(pos=(0.03, 0.03, 0), seed=1))
tot = sum(len(v) for v, f in big.chunks(1500)); print('big instances', big.count, 'stored MB %.2f' % big.memory_mb(), 'verts if baked', tot)
sub = big.select(np.array([((i % 100) < 50 and (i // 100 % 100) < 1) or (i % 100 == 0) for i in range(big.count)]))
sel = L.grid(L.cylinder(0.03, 0.2, 8), 20, 20, 1, spacing=0.1, scale=lambda i, t, n: (1, 1, 1 + 4 * np.hypot(t[0] - 9.5, t[1] - 9.5) / 13), jit=dict(pos=0.01, seed=1))
Vs, Fs = sel.bake(); tiles.append(('20k instances = %.2f MB; view shows a 20x20 patch' % big.memory_mb(), render(Vs, Fs, az=25, el=40, color=(0.7, 0.66, 0.5)), len(Vs), len(Fs)))

W, H = 520, 520; sheet = Image.new('RGB', (3 * W, 2 * (H + 26)), 'white'); d = ImageDraw.Draw(sheet)
for k, (name, im, nv, nf) in enumerate(tiles):
    x, y = (k % 3) * W, (k // 3) * (H + 26); sheet.paste(Image.fromarray(im), (x, y + 26)); d.text((x + 6, y + 6), '%s | %d v %d t' % (name, nv, nf), fill=(0, 0, 0))
sheet.save(out); print('saved', out, 'time %.1fs' % (time.time() - t0))
