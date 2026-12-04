# Per-object mesh path with displacement. python3 scripts/mesh_scene.py scenes/naruto_data.py out_prefix
# Each object is extracted at its own cell size (cloth finer), cached, displaced by its recipe, then all are drawn together.
import os, sys, time, json, importlib.util
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
from core12 import *
from core import develop
sp, prefix = sys.argv[1], sys.argv[2]
DEF = 0.005          # per-object cell sizes, drape objects and the ground object all come from the scene:
                     #   CELL = {name: metres}, DRAPE_OBJECTS = (names,), GROUND_NAME = name
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sc = m.scene
CELL = dict(getattr(m, 'CELL', {}))              # per-object cell size in metres, by name
DRAPE_OBJECTS = tuple(getattr(m, 'DRAPE_OBJECTS', ()))
GROUND_NAME = getattr(m, 'GROUND_NAME', None)
if os.environ.get('ONLY'):                      # render a subset of objects, for checking one part alone
    keep = set(os.environ['ONLY'].split(','))
    sc.objs = [o for o in sc.objs if o.name in keep]
meshes = {}; O = {o.name: o for o in sc.objs}
for o in sc.objs:
    cp = '/tmp/mc_%s%s.npz' % (o.name, ('_fine' if os.environ.get('FINE') else '') + ('_limbs' if os.environ.get('LIMBS') else ''))
    if os.path.exists(cp) and not os.environ.get('FRESH'):
        d = np.load(cp); v, f = d['v'], d['f']
        if 'c' in d and os.environ.get('STRAINW'):
            n_ = mesh_normals(v, f); v, _g = strain_wrinkles(v, n_, d['c'], d['d'], c_min=float(os.environ.get('CMIN',0.01)), c_max=float(os.environ.get('CMAX',0.06)), wavelength=float(os.environ.get('WAVE',0.035)), amp=float(os.environ.get('SAMP',0.006))); v = mesh_smooth(v, f, iters=1, lam=0.25); print(o.name, 'strain gate share %.3f' % (_g > 0.1).mean())
    else:
        t = time.time(); ex = getattr(m, 'EXTRACT', {}).get(o.name)
        v, f, n = mesh_extract(o.sdf, ex['lo'] if ex else sc.bmin, ex['hi'] if ex else sc.bmax, h=ex['h'] if ex else CELL.get(o.name, DEF), slack=float(os.environ.get('SLACK', 1.25))); np.savez(cp, v=v, f=f)
        print(o.name, len(v), 'extract %.1f s' % (time.time() - t), flush=True)
    if os.environ.get('RELAX'):
        rp = cp.replace('.npz', '_rx.npy')
        if os.path.exists(rp): v = np.load(rp)
        else:
            t = time.time(); v = mesh_relax(v, f, o.sdf, iters=int(os.environ.get('RELAX')), e=0.5 * (getattr(m, 'EXTRACT', {}).get(o.name, {}).get('h') or CELL.get(o.name, DEF))); np.save(rp, v)
            print(o.name, 'relax %.1f s' % (time.time() - t), flush=True)
    if os.environ.get('DRAPE') and o.name in DRAPE_OBJECTS:
        d = np.load('/tmp/dr_%s.npz' % o.name); v, f = d['v'], d['f']
        if 'c' in d.files and os.environ.get('STRAINW'):
            n_ = mesh_normals(v, f); v, _g = strain_wrinkles(v, n_, d['c'], d['d'], c_min=float(os.environ.get('CMIN',0.01)), c_max=float(os.environ.get('CMAX',0.06)), wavelength=float(os.environ.get('WAVE',0.035)), amp=float(os.environ.get('SAMP',0.006))); v = mesh_smooth(v, f, iters=1, lam=0.25); print(o.name, 'strain gate share %.3f' % (_g > 0.1).mean())
    meshes[o.name] = (v, f)
RECIPE = getattr(m, 'DISPLACE', {})
from core17 import pose_points, pose_normals
POSE_SPEC = None if os.environ.get('NOPOSE') else (m.DS.spec.get('mesh_pose') if hasattr(m, 'DS') else None)
RV = []; RN = []; V = []; Nn = []; SPC = []; COL = []; GRP = []; t = time.time()
_C = getattr(m, 'COLORS', {}); _DC = getattr(m, 'DEFAULT_COLOR', (0.7, 0.7, 0.7))
from core13 import build_strands
for host, sp_ in getattr(m, 'STRANDS', {}).items():
    if sp_['surface'] not in meshes: continue
    sv, sf = meshes[sp_['surface']]
    fs = [O[k].sdf for k in sp_['keep_out']]
    ko = (lambda P, fs=fs: np.min(np.stack([f(P) for f in fs], 0), 0)) if fs else None
    sv2, sn2 = build_strands(sv, sf, sp_['style'], keep_out=ko, seed=3)
    COL.append(np.tile(_C.get(host, _DC), (len(sv2), 1))); GRP.append(np.full(len(sv2), len(GRP) + 100))
    RV.append(sv2); RN.append(sn2)
    if POSE_SPEC: sn2 = pose_normals(sv2, sn2, POSE_SPEC, name=host); sv2 = pose_points(sv2, POSE_SPEC, host)
    V.append(sv2); Nn.append(sn2); SPC.append(np.full(len(sv2), float(sp_.get('spacing', 0.0016)))); print('strands', len(sv2), 'points', flush=True)
for name, (v, f) in meshes.items():
    for _ in range(getattr(m, 'SUBDIV', {}).get(name, 0)):
        v, f = mesh_subdivide(v, f); v = mesh_smooth(v, f, iters=1, lam=0.3)
    n = field_normals(v, O[name].sdf) if getattr(m, 'FIELD_NORMALS', False) else mesh_normals(v, f)
    for r in ([] if os.environ.get('DRAPE') and name in DRAPE_OBJECTS else RECIPE.get(name, [])):
        k = r.get('kind', 'wrinkle')
        if k == 'bumps': v = mesh_bumps(v, n, r['fn'](v))
        elif k == 'folds': v = mesh_folds(v, n, r['region'], r['n'], r['length'], r['width'], r['amp'], r['bias'], r['spread'], seed=r.get('seed', 0))
        else: v = mesh_wrinkle(v, f, n, r['dir'], r['freq'], r['amp'], mask=r['mask'], seed=r.get('seed', 0))
        v = mesh_smooth(v, f, iters=1, lam=0.25); n = mesh_normals(v, f)
    _sc = getattr(m, 'SCULPT', {}).get(name)          # sculpt: carve/add on the finished mesh, numbers only
    if _sc and not os.environ.get('NOSCULPT'):
        from core18 import apply_sculpt
        v, n = apply_sculpt(v, f, n, _sc)
        # A stroke moves the surface, so the normal field has to be rebuilt where the surface now is.
        # Left as mesh normals the ink pass sees a noisy field and speckles the whole part.
        if getattr(m, 'FIELD_NORMALS', False):
            n = field_normals(v, O[name].sdf)
        else:
            n = mesh_normals(v, f)
    _gap = getattr(m, 'LAYER_GAP', {}).get(name, 0.0)      # separate layers: lift each part off what is under it along its own normals
    if _gap and not os.environ.get('NOGAP'): v = v + n * _gap; n = mesh_normals(v, f)
    RV.append(v); RN.append(n)
    if POSE_SPEC: v = pose_points(v, POSE_SPEC, name); n = mesh_normals(v, f)
    if len(v) == 0:
        print(name, 'EMPTY MESH'); continue
    if name in DRAPE_OBJECTS:
        v0, f0 = meshes[name]; n0 = mesh_normals(v0, f0)
        print(name, 'flat share before %.3f after %.3f' % (check_flat(v0, n0, cell=0.03, max_spread=0.004, min_verts=40)['flat_area_frac'], check_flat(v, n, cell=0.03, max_spread=0.004, min_verts=40)['flat_area_frac']))
    COL.append(np.tile(_C.get(name, _DC), (len(v), 1))); GRP.append(np.full(len(v), len(GRP)))
    _ts = getattr(m, 'TOON_SMOOTH', {}).get(name, 0)
    if os.environ.get('TOON') and _ts: n = mesh_normals(mesh_smooth(v, f, iters=_ts, lam=0.5), f)
    V.append(v); Nn.append(n); SPC.append(np.full(len(v), getattr(m, 'SPACING', {}).get(name, 0.0045)))
COL = np.concatenate(COL); GRP = np.concatenate(GRP); V = np.concatenate(V); Nn = np.concatenate(Nn)
_names = list(meshes.keys())
from core16 import apply_paint
_gi = {nm: len(getattr(m, 'STRANDS', {})) + i for i, nm in enumerate(_names)}
_gi.update({h: 100 + i for i, h in enumerate(getattr(m, 'STRANDS', {}))})
COL0 = COL.copy()   # before the paint rules, so a clay render can show the paint at partial strength
COL = apply_paint(np.concatenate(RV), np.concatenate(RN), COL, lambda o: GRP == _gi[o], getattr(m, 'COLOR_RULES', []))
if POSE_SPEC and GROUND_NAME in meshes and not os.environ.get('NOGROUND'):
    _gm = GRP == _gi[GROUND_NAME]; _dz = np.concatenate(RV)[_gm, 2].min() - V[_gm, 2].min(); V[:, 2] += _dz; print('ground shift %.3f' % _dz)
SPC = np.concatenate(SPC); print('displace %.1f s' % (time.time() - t))
for view in sys.argv[3].split(','):
    t = time.time(); l = m.scene_form.lights if view.endswith('form') else m.scene.lights
    SS = int(os.environ.get('SS', 2)); SP = float(os.environ.get('SP', 0.0045))
    if os.environ.get('CLAY'):
        # soft shaded clay: smooth gradient, no bands, ink off unless asked for
        from core16 import soft_render
        from PIL import Image
        kw = dict(getattr(m, 'CLAY_KW', {}))
        for k in ('wrap', 'ambient', 'key', 'fill', 'ao', 'ao_scale', 'ao_radius', 'rim', 'rim_power',
                  'smooth', 'ink', 'ink_width'):
            if os.environ.get(k.upper()):
                kw[k] = float(os.environ[k.upper()])
        LD = tuple(float(v) for v in os.environ.get('LIGHT', '0.55,-0.45,0.80').split(','))
        pm = float(kw.pop('paint_mix', 1.0))
        CL = COL if pm >= 1.0 else (COL0 * (1.0 - pm) + COL * pm)
        img = soft_render(V, Nn, CL, GRP, m.VIEWS[view], 280 * int(os.environ.get('UP', 2)), 520 * int(os.environ.get('UP', 2)), LD,
                          spacing=SPC * float(os.environ.get('SPS', 1.0)), ss=int(os.environ.get('SS', 3)), **kw)
        Image.fromarray((img * 255).astype('uint8')).save('%s_%s.png' % (prefix, view)); print(view, 'clay', flush=True); continue
    if os.environ.get('TOON'):
        from core16 import toon_render
        from PIL import Image
        kw = {k: eval(os.environ[k.upper()]) for k in ('band_edges', 'outline', 'depth_jump', 'normal_jump', 'smooth') if os.environ.get(k.upper())}
        kw.update(getattr(m, 'TOON_KW', {}))   # any toon parameter, by numbers, from the scene
        LD = tuple(float(v) for v in os.environ.get('LIGHT', '0.5,-0.45,0.8').split(','))
        img = toon_render(V, Nn, COL, GRP, m.VIEWS[view], 280 * int(os.environ.get('UP', 2)), 520 * int(os.environ.get('UP', 2)), LD, spacing=SPC * float(os.environ.get('SPS', 1.0)), ss=int(os.environ.get('SS', 3)), **kw)
        Image.fromarray((img * 255).astype('uint8')).save('%s_%s.png' % (prefix, view)); print(view, 'toon', flush=True); continue
    develop(mesh_render(V, Nn, m.VIEWS[view], 280, 520, l, spacing=SPC, ss=SS), '%s_%s.png' % (prefix, view))
    print(view, 'draw %.1f s' % (time.time() - t), flush=True)
