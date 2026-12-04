# Variation proof sheet: same count and placement in every panel. python3 scenes/vary1_scene.py out.png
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
leaf = L.Instances((leafV, leafF), np.eye(4)[None])

# ---- placement, identical for all three panels: the constraint layer puts leaves ON the surface, 3D spacing, along the meridian
sd = C.on_surface(Vd, Fd, 1500, 0.2, seed=4, direction=lambda P, N: np.stack([-P[:, 0] * P[:, 2], -P[:, 1] * P[:, 2], P[:, 0] ** 2 + P[:, 1] ** 2], 1) * -1, normal_side=('away', (0, 0, 0)))
M0 = sd.mats.copy(); print(sd.report[0]['message'][:90])
for k in range(len(M0)): M0[k, :3, :3] *= 0.55                                     # base leaf size
light = (-0.5, -0.6, 0.8); G = (0, 0, 1)
panels = {
 'A  zero variation (identical copies)': [],
 'B  scale + rotation only (random in range)': [V.scale((0.6, 1.5)), V.rotate('z', (-40, 40)), V.rotate('x', (-25, 25))],
 'C  full set, rules driven': [
    V.scale((0.55, 1.6), rule=V.facing(light, 1.3) * 0.7 + V.noise_field(1.1, 2) * 0.3, noise=0.12),          # bigger toward the light
    V.scale((0.85, 1.0), axes=(0, 0, 1), rule=V.facing(light)),                                                 # (thickness stays a unit; shape shows in pitch)
    V.rotate('y', (-5, -55), rule=V.one_minus(V.facing(light, 1.2)), noise=0.15),                              # flatter in light, pitched up in shade
    V.rotate('x', (-10, 85), rule=V.remap(V.radial((0, 0, 0), 0.8, 3.0, axis=(0, 0, 1)), 0, 1, 1.6) * V.noise_field(1.4, 5) , noise=0.2),   # twist grows toward the rim
    V.rotate('z', (-28, 28), noise=0.8),
    V.offset((0, 0, 1), (-0.05, 0.12), rule=V.noise_field(1.5, 9), noise=0.2),
    V.colour((0.10, 0.30, 0.09), (0.62, 0.66, 0.17), rule=V.gradient(G, 0.4, 2.4) * 0.6 + V.noise_field(1.0, 3) * 0.4, noise=0.15),
    V.colour((0.8, 0.8, 0.8), (1.05, 1.05, 1.05), noise=1.0)]}

def leaf_panel(chs, seed=7):
    o = V.vary(M0, seed, chs); inst = L.Instances((leafV, leafF), o.mats); Vl, Fl = inst.bake()
    col_l = V.Varied.vertex_colours(o, inst) if any(c.kind == 'colour' for c in chs) else np.tile((0.22, 0.45, 0.14), (len(Vl), 1))
    Vm, Fm = L.merge((Vd * 0.985, Fd), (Vl, Fl)); col = np.r_[np.tile((0.16, 0.12, 0.09), (len(Vd), 1)), col_l]
    return render(Vm, Fm, az=-20, el=32, fov=26, tintfn=lambda X: col, size=(520, 520)), len(Fl)

# ---- facade: grid of windows, identical placement, a wall behind
nx, nz = 16, 10; win = L.box(0.9, 0.16, 1.25)
g0 = L.grid(win, nx, 1, nz, spacing=(1.25, 1, 1.75), center=True); Mg = g0.M
Vw0 = L.box(nx * 1.25 + 0.6, 0.1, nz * 1.75 + 0.6)
pan_f = {'D  zero variation': [],
 'E  scale + offset only': [V.scale((0.8, 1.15), axes=(1, 0, 1)), V.offset((0, -1, 0), (-0.1, 0.12), space='world')],
 'F  full set, rules driven': [
    V.scale((1.12, 0.78), axes=(1, 0, 1), rule=V.gradient((0, 0, 1), -8, 8), noise=0.12),
    V.offset((0, -1, 0), (-0.14, 0.2), rule=V.noise_field(0.35, 4) * 0.7 + V.gradient((0, 0, 1), -8, 8) * 0.3, noise=0.15, space='world'),
    V.offset((1, 0, 0), (-0.06, 0.06), noise=1.0, space='world'),
    V.rotate('x', (-6, 6), rule=V.noise_field(0.6, 8), noise=0.3),
    V.colour((0.22, 0.32, 0.46), (1.0, 0.86, 0.5), rule=V.remap(V.noise_field(0.45, 6) * 0.6 + V.white('lit') * 0.4, 0.42, 0.7, 1.2), noise=0.0),
    V.colour((0.92, 0.92, 0.92), (1.0, 1.0, 1.0), noise=1.0)]}
def fac_panel(chs, seed=11):
    o = V.vary(Mg, seed, chs); inst = L.Instances(win, o.mats); Vl, Fl = inst.bake()
    col_l = V.Varied.vertex_colours(o, inst) if any(c.kind == 'colour' for c in chs) else np.tile((0.30, 0.40, 0.55), (len(Vl), 1))
    Vm, Fm = L.merge(Vw0 + (0, 0.1, 0), (Vl, Fl)) if False else L.merge((Vw0[0] + (0, 0.1, 0), Vw0[1]), (Vl, Fl)); col = np.r_[np.tile((0.78, 0.75, 0.7), (len(Vw0[0]), 1)), col_l]
    return render(Vm, Fm, az=30, el=9, fov=30, tintfn=lambda X: col, size=(520, 520)), len(Fl)

Wd = 520; sheet = Image.new('RGB', (3 * Wd, 2 * (Wd + 22)), 'white'); d = ImageDraw.Draw(sheet)
k = 0
for name, chs in panels.items():
    im, nf = leaf_panel(chs); x, y = (k % 3) * Wd, 0; sheet.paste(Image.fromarray(im), (x, 22)); d.text((x + 6, 6), name, fill=(0, 0, 0)); k += 1
for name, chs in pan_f.items():
    im, nf = fac_panel(chs); x, y = (k % 3) * Wd, Wd + 22; sheet.paste(Image.fromarray(im), (x, y + 22)); d.text((x + 6, y + 6), name, fill=(0, 0, 0)); k += 1
sheet.save(out); print('saved', out, '%.1fs' % (time.time() - t0))
