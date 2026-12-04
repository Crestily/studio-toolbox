# Per-object mesh path with displacement. python3 scripts/mesh_scene.py scenes/naruto_data.py out_prefix
# Each object is extracted at its own cell size (cloth finer), cached, displaced by its recipe, then all are drawn together.
import os, sys, time, json, importlib.util
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
from core12 import *
from core import develop
sp, prefix = sys.argv[1], sys.argv[2]
H = {'jacket': 0.0035, 'pants': 0.0035}; DEF = 0.005
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sc = m.scene; meshes = {}; O = {o.name: o for o in sc.objs}
for o in sc.objs:
    cp = '/tmp/mc_%s.npz' % o.name
    if os.path.exists(cp) and not os.environ.get('FRESH'):
        d = np.load(cp); v, f = d['v'], d['f']
    else:
        t = time.time(); v, f, n = mesh_extract(o.sdf, sc.bmin, sc.bmax, h=H.get(o.name, DEF)); np.savez(cp, v=v, f=f)
        print(o.name, len(v), 'extract %.1f s' % (time.time() - t), flush=True)
    if os.environ.get('DRAPE') and o.name in ('jacket', 'pants'):
        d = np.load('/tmp/dr_%s.npz' % o.name); v, f = d['v'], d['f']
    meshes[o.name] = (v, f)
RECIPE = getattr(m, 'DISPLACE', {})
V = []; Nn = []; t = time.time()
from core13 import build_strands
for host, sp_ in getattr(m, 'STRANDS', {}).items():
    sv, sf = meshes[sp_['surface']]
    fs = [O[k].sdf for k in sp_['keep_out']]
    ko = lambda P, fs=fs: np.min(np.stack([f(P) for f in fs], 0), 0)
    sv2, sn2 = build_strands(sv, sf, sp_['style'], keep_out=ko, seed=3)
    V.append(sv2); Nn.append(sn2); print('strands', len(sv2), 'points', flush=True)
for name, (v, f) in meshes.items():
    n = mesh_normals(v, f)
    for r in ([] if os.environ.get('DRAPE') and name in ('jacket', 'pants') else RECIPE.get(name, [])):
        k = r.get('kind', 'wrinkle')
        if k == 'bumps': v = mesh_bumps(v, n, r['fn'](v))
        elif k == 'folds': v = mesh_folds(v, n, r['region'], r['n'], r['length'], r['width'], r['amp'], r['bias'], r['spread'], seed=r.get('seed', 0))
        else: v = mesh_wrinkle(v, f, n, r['dir'], r['freq'], r['amp'], mask=r['mask'], seed=r.get('seed', 0))
        v = mesh_smooth(v, f, iters=1, lam=0.25); n = mesh_normals(v, f)
    if name in ('jacket', 'pants'):
        v0, f0 = meshes[name]; n0 = mesh_normals(v0, f0)
        print(name, 'flat share before %.3f after %.3f' % (check_flat(v0, n0, cell=0.03, max_spread=0.004, min_verts=40)['flat_area_frac'], check_flat(v, n, cell=0.03, max_spread=0.004, min_verts=40)['flat_area_frac']))
    V.append(v); Nn.append(n)
V = np.concatenate(V); Nn = np.concatenate(Nn); print('displace %.1f s' % (time.time() - t))
for view in sys.argv[3].split(','):
    t = time.time(); l = m.scene_form.lights if view.endswith('form') else m.scene.lights
    develop(mesh_render(V, Nn, m.VIEWS[view], 280, 520, l, spacing=0.0045), '%s_%s.png' % (prefix, view))
    print(view, 'draw %.1f s' % (time.time() - t), flush=True)
