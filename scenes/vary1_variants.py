# Variation proof sheet: same count and placement in every panel. python3 scenes/vary1.py out.png
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image, ImageDraw
import vary1 as V, constrain1 as C, layout1 as L
from surf_view import render
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/vary1_sheet.png'; t0 = time.time()

# ---- surface: a lumpy dome shell
nu, nv = 60, 24; R = 3.0; U, W = np.meshgrid(np.linspace(0, 2 * np.pi, nu, endpoint=False), np.linspace(0, np.pi * 0.46, nv), indexing='ij')
bump = 1 + 0.07 * np.sin(5 * U + 2 * W) * np.sin(3 * W)
Vd = np.stack([R * bump * np.sin(W) * np.cos(U), R * bump * np.sin(W) * np.sin(U), 0.85 * R * bump * np.cos(W)], -1).reshape(-1, 3)
Fd = np.array([[i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + j + 1, i * nv + j + 1] for i in range(nu) for j in range(nv - 1)])
# ---- one leaf: length 1 along x, base at origin, cupped and bent, z is the normal
us, vs = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-1, 1, 3), indexing='ij'); wd = 0.26 * np.sin(np.pi * us) ** 0.75 + 0.01
leafV = np.stack([us, vs * wd, 0.25 * us ** 2 + 0.12 * (vs * wd / 0.26) ** 2 * np.sin(np.pi * us)], -1).reshape(-1, 3)
leafF = np.array([[i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1] for i in range(6) for j in range(2)])
def mk_leaf(wmax, pw, bend, cup):
    wd = wmax * np.sin(np.pi * us) ** pw + 0.01
    return np.stack([us, vs * wd, bend * us ** 2 + cup * (vs * wd / wmax) ** 2 * np.sin(np.pi * us)], -1).reshape(-1, 3), leafF
leaves = [(leafV, leafF), mk_leaf(0.12, 0.6, 0.12, 0.05), mk_leaf(0.34, 1.1, 0.3, 0.2)]     # blade, narrow, broad cupped


sd = C.on_surface(Vd, Fd, 1500, 0.2, seed=4, direction=lambda P, N: np.stack([P[:, 0] * P[:, 2], P[:, 1] * P[:, 2], -(P[:, 0] ** 2 + P[:, 1] ** 2)], 1), normal_side=('away', (0, 0, 0)))
M0 = sd.mats.copy(); M0[:, :3, :3] *= 0.55; light = (-0.5, -0.6, 0.8); G = (0, 0, 1)
common = [V.scale((0.55, 1.6), rule=V.facing(light, 1.3) * 0.7 + V.noise_field(1.1, 2) * 0.3, noise=0.12), V.rotate('y', (-5, -45), rule=V.one_minus(V.facing(light, 1.2)), noise=0.15),
          V.rotate('x', (-10, 70), rule=V.remap(V.radial((0, 0, 0), 0.8, 3.0, axis=(0, 0, 1)), 0, 1, 1.6) * V.noise_field(1.4, 5), noise=0.2), V.rotate('z', (-28, 28), noise=0.8),
          V.colour((0.10, 0.30, 0.09), (0.62, 0.66, 0.17), rule=V.gradient(G, 0.4, 2.4) * 0.6 + V.noise_field(1.0, 3) * 0.4, noise=0.15)]
def leaf_panel(vch):
    o = V.vary(M0, 7, common + vch, tilt_limit=62); Vl, Fl, cl = o.bake(leaves)
    Vm, Fm = L.merge((Vd * 0.985, Fd), (Vl, Fl)); col = np.r_[np.tile((0.16, 0.12, 0.09), (len(Vd), 1)), cl]
    return render(Vm, Fm, az=-20, el=32, fov=26, tintfn=lambda X: col, size=(520, 520)), o
nx, nz = 16, 10; wins = [L.box(0.9, 0.16, 1.25), L.box(0.55, 0.16, 1.55), L.box(1.15, 0.22, 0.8)]
Mg = L.grid(wins[0], nx, 1, nz, spacing=(1.25, 1, 1.75), center=True).M; Vw0, Fw0 = L.box(nx * 1.25 + 0.6, 0.1, nz * 1.75 + 0.6)
def fac_panel(vch):
    o = V.vary(Mg, 11, [V.offset((0, -1, 0), (-0.12, 0.18), rule=V.noise_field(0.35, 4), noise=0.15, space='world'),
                        V.colour((0.22, 0.32, 0.46), (1.0, 0.86, 0.5), rule=V.remap(V.noise_field(0.45, 6) * 0.6 + V.white('lit') * 0.4, 0.42, 0.7, 1.2), noise=0.0)] + vch)
    Vl, Fl, cl = o.bake(wins); Vm, Fm = L.merge((Vw0 + (0, 0.1, 0), Fw0), (Vl, Fl)); col = np.r_[np.tile((0.78, 0.75, 0.7), (len(Vw0), 1)), cl]
    return render(Vm, Fm, az=30, el=9, fov=30, tintfn=lambda X: col, size=(520, 520)), o
jobs = [('leaf shape by crown height (gradient + 15% scatter)', leaf_panel, [V.variant(3, rule=V.gradient(G, 0.2, 2.6), noise=0.3)]),
        ('leaf shape random mix 60/30/10', leaf_panel, [V.variant(3, weights=(0.6, 0.3, 0.1))]),
        ('leaf variant rule collapsed (gradient 0..0.1)', leaf_panel, [V.variant(3, rule=V.gradient(G, 0.0, 0.1))]),
        ('window type by height', fac_panel, [V.variant(3, rule=V.gradient((0, 0, 1), -8, 8), noise=0.25)]),
        ('window type random mix 70/20/10', fac_panel, [V.variant(3, weights=(0.7, 0.2, 0.1))]),
        ('window type, noise-field patches', fac_panel, [V.variant(3, rule=V.noise_field(0.4, 3), noise=0.1)])]
Wd = 520; sheet = Image.new('RGB', (3 * Wd, 2 * (Wd + 40)), 'white'); d = ImageDraw.Draw(sheet)
for k, (name, fn, ch) in enumerate(jobs):
    im, o = fn(ch); x, y = (k % 3) * Wd, (k // 3) * (Wd + 40); sheet.paste(Image.fromarray(im), (x, y + 40)); d.text((x + 6, y + 4), name, fill=(0, 0, 0))
    r = [q for q in o.report() if q['name'] == 'variant'][0]; d.text((x + 6, y + 20), ('OK ' if r['ok'] else 'FAIL ') + r['message'].replace('variant: ', '')[:100], fill=(20, 110, 40) if r['ok'] else (170, 30, 30)); print(name, '|', o.message()[:200])
sheet.save(out); print('saved', out)
