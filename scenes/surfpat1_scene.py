# Three surfaces, ONE engine (pattern()). Only numbers differ per surface. python3 scenes/surfpat1_scene.py out.png
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image, ImageDraw
import surfpat1 as S, layout1 as L
from surf_view import render
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/surfpat1_sheet.png'; t0 = time.time()

# ------------------------------------------------------------------ test surfaces (plain geometry makers, no pattern logic in them)
def merge(parts):
    Vs, Fs, o = [], [], 0
    for V, F in parts: Vs.append(V); Fs.append(np.asarray(F) + o); o += len(V)
    return np.concatenate(Vs), np.concatenate(Fs)
def tube(r, h, nu, nv, c=(0, 0)):
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False); z = np.linspace(0, h, nv)
    V = np.array([[c[0] + r * np.cos(t), c[1] + r * np.sin(t), zz] for t in th for zz in z]); F = np.array([[i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + j + 1, i * nv + j + 1] for i in range(nu) for j in range(nv - 1)])
    return V, F
def slab(lo, hi, div):
    lo, hi = np.array(lo, float), np.array(hi, float); parts = []; c = (lo + hi) / 2
    for ax in range(3):
        a1, a2 = [k for k in range(3) if k != ax]
        for side in (lo[ax], hi[ax]):
            u, v = np.meshgrid(np.linspace(lo[a1], hi[a1], div[a1] + 1), np.linspace(lo[a2], hi[a2], div[a2] + 1), indexing='ij'); P = np.zeros(u.shape + (3,)); P[..., ax] = side; P[..., a1] = u; P[..., a2] = v
            n1, n2 = P.shape[:2]; Vf = P.reshape(-1, 3); Ff = np.array([[i * n2 + j, (i + 1) * n2 + j, (i + 1) * n2 + j + 1, i * n2 + j + 1] for i in range(n1 - 1) for j in range(n2 - 1)])
            nrm = np.cross(Vf[Ff[0, 1]] - Vf[Ff[0, 0]], Vf[Ff[0, 3]] - Vf[Ff[0, 0]])
            if nrm @ (Vf[Ff[0, 0]] - c) < 0: Ff = Ff[:, ::-1]
            parts.append((Vf, Ff))
    V, F = merge(parts); key = np.round(V / 1e-9).astype(np.int64); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); return V[first], inv.ravel()[F]
def sheet(nx, ny, sx, sy, fn):
    x, y = np.meshgrid(np.linspace(-sx / 2, sx / 2, nx), np.linspace(-sy / 2, sy / 2, ny), indexing='ij'); V = np.stack([x, y, fn(x, y)], -1).reshape(-1, 3)
    F = np.array([[i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1] for i in range(nx - 1) for j in range(ny - 1)]); return V, F

# ------------------------------------------------------------------ the one engine: surface + numbers -> pattern, with every report
def pattern(V, F, sources='low', src_dir=(0, 0, 1), u_step=0.5, v_step=0.5, k_gain=0.0, k_cap=3.0, depth=0.06, depth_gain=0.0, fill=0.86, n_cols=None, tile_subdiv=0, u_range=None, max_stretch=1.4, curv_smooth=2):
    cv = S.curvature(V, F, smooth=curv_smooth); k = np.minimum(cv['kmax'], k_cap)
    src = S.low_sources(V, F, src_dir) if sources == 'low' else S.boundary_sources(V, F)
    u = S.geodesic_field(V, F, src)
    fnu = (lambda kk: u_step / (1 + k_gain * kk)) if k_gain else None; fnv = (lambda kk: v_step / (1 + k_gain * kk)) if k_gain else None
    g = S.grid_on_surface(V, F, u, u_step=u_step, v_step=v_step, curvature_field=k, u_step_fn=fnu, v_step_fn=fnv, n_cols=n_cols, u_range=u_range, max_stretch=max_stretch, sources=src)
    # element = a box filling `fill` of its own cell; depth grows with local curvature
    d = depth + depth_gain * g.k; M = g.mats.copy(); sx = g.step_v * fill; sy = g.step_u * fill
    M[:, :3, 0] *= sx[:, None]; M[:, :3, 1] *= sy[:, None]; M[:, :3, 2] *= d[:, None]; M[:, :3, 3] += g.normal * (d / 2)[:, None]
    el = L.Instances(L.box(1, 1, 1), M); Ve, Fe = el.bake()
    col = np.repeat(np.stack([0.35 + 0.6 * np.clip(g.k / max(k.max(), 1e-9), 0, 1), 0.5 - 0.2 * np.clip(g.k / max(k.max(), 1e-9), 0, 1), 0.7 - 0.5 * np.clip(g.k / max(k.max(), 1e-9), 0, 1)], 1), len(el.V), axis=0)
    T = S.tiles(g, subdiv=tile_subdiv, shrink=0.0) if tile_subdiv else None
    return dict(grid=g, V=Ve, F=Fe, col=col, tiles=T, k=cv['kmax'], u=u, report=S.Report(list(g.report) + (list(T['report']) if T else [])))

# ------------------------------------------------------------------ the three surfaces and their numbers
cols = [tube(0.5, 4.0, 40, 50, (x, 0)) for x in np.arange(-5.5, 5.6, 2.2)]; Vc, Fc = merge(cols + [slab((-7.2, -0.9, 4.0), (7.2, 0.9, 4.9), (60, 12, 10))])
Vk, Fk = sheet(70, 46, 9.0, 6.0, lambda x, y: 0.45 * np.sin(1.1 * x) * np.cos(0.8 * y))
Vs, Fs = sheet(72, 72, 11.0, 11.0, lambda x, y: 2.6 * np.exp(-(x ** 2 + y ** 2) / 7.0) + 0.25 * np.sin(1.6 * x) * 0.0)
jobs = [('colonnade: 6 columns + flat entablature', (Vc, Fc), dict(sources='low', u_step=0.45, v_step=0.5, k_gain=0.6, k_cap=2.0, depth=0.05, depth_gain=0.1), dict(az=-25, el=14, fov=24)),
        ('repeated skin: undulating sheet of touching tiles', (Vk, Fk), dict(sources='low', src_dir=(0, 1, 0), u_step=0.6, v_step=0.7, n_cols='auto', tile_subdiv=4, depth=0.0), dict(az=-20, el=38, fov=22)),
        ('ribbed shell: doubly curved bump, ribs follow curvature', (Vs, Fs), dict(sources='boundary', u_step=0.55, v_step=0.45, k_gain=3.0, depth=0.04, depth_gain=0.35), dict(az=-35, el=34, fov=21))]
Wd = 600; Hh = 600; sheetim = Image.new('RGB', (3 * Wd, Hh + 120), 'white'); d = ImageDraw.Draw(sheetim); results = []
for kx, (name, (V, F), prm, cam) in enumerate(jobs):
    r = pattern(V, F, **prm); results.append(r); g = r['grid']
    base = np.tile((0.78, 0.76, 0.72), (len(V), 1)); parts = [(V - 0, F)]
    if r['tiles'] is not None:
        Tm = r['tiles']; Vt = Tm['V'] + np.array([0, 0, 0.0]); nrm_off = 0.0
        Vm, Fm = S.tri(F), None
        Vall, Fall = merge([(V, S.tri(F)), (Tm['V'] + 0.015 * np.array([0, 0, 1.0]), Tm['F'] + 0)]); tilec = (0.30 + 0.5 * ((Tm['tile'][:, None] * 7919) % 100 / 100.0) * np.array([1, 0.6, 0.3]) )
        # colour tile vertices by tile id (a per-tile tint shows the seams)
        tid = np.zeros(len(Tm['V']), int); tid[Tm['F'].ravel()] = np.repeat(Tm['tile'], 3)
        tint = 0.45 + 0.5 * ((tid * 7919) % 100 / 100.0)[:, None] * np.array([[0.5, 0.9, 0.7]])
        colv = np.r_[np.tile((0.55, 0.55, 0.55), (len(V), 1)), tint]
        Vm, Fm = Vall, Fall
    else:
        Vm, Fm = merge([(V, S.tri(F)), (r['V'], r['F'])]); colv = np.r_[np.tile((0.66, 0.66, 0.64), (len(V), 1)), r['col']]
    im = render(Vm, Fm, size=(Wd, Hh), tintfn=lambda X, c=colv: c, **cam); sheetim.paste(Image.fromarray(im), (kx * Wd, 0))
    rep = {q['name']: q for q in r['report']}
    lines = [name, rep['parameterisation']['message'][:96], rep['columns']['message'][:96], rep['stretched']['message'][:96] + ('  | ' + rep['tiles']['message'][:60] if 'tiles' in rep else '')]
    for li, t in enumerate(lines): d.text((kx * Wd + 6, Hh + 4 + 18 * li), t, fill=(0, 0, 0) if li == 0 else (60, 60, 60))
    print('\n==', name, '\n', r['report'].message())
sheetim.save(out); print('saved', out, '%.1fs' % (time.time() - t0))
