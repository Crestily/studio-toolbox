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
sc = m.scene; meshes = {}
for o in sc.objs:
    cp = '/tmp/mc_%s.npz' % o.name
    if os.path.exists(cp) and not os.environ.get('FRESH'):
        d = np.load(cp); v, f = d['v'], d['f']
    else:
        t = time.time(); v, f, n = mesh_extract(o.sdf, sc.bmin, sc.bmax, h=H.get(o.name, DEF)); np.savez(cp, v=v, f=f)
        print(o.name, len(v), 'extract %.1f s' % (time.time() - t), flush=True)
    meshes[o.name] = (v, f)
RECIPE = getattr(m, 'DISPLACE', {})
V = []; Nn = []; t = time.time()
for name, (v, f) in meshes.items():
    n = mesh_normals(v, f)
    for r in RECIPE.get(name, []):
        v = mesh_wrinkle(v, f, n, r['dir'], r['freq'], r['amp'], mask=r['mask'], seed=r.get('seed', 0))
        v = mesh_smooth(v, f, iters=1, lam=0.25); n = mesh_normals(v, f)
    V.append(v); Nn.append(n)
V = np.concatenate(V); Nn = np.concatenate(Nn); print('displace %.1f s' % (time.time() - t))
for view in sys.argv[3].split(','):
    t = time.time(); l = m.scene_form.lights if view.endswith('form') else m.scene.lights
    develop(mesh_render(V, Nn, m.VIEWS[view], 280, 520, l, spacing=0.0045), '%s_%s.png' % (prefix, view))
    print(view, 'draw %.1f s' % (time.time() - t), flush=True)
