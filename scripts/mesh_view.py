# The mesh path for any scene file: build the union field of a scene's objects, extract a mesh once,
# then draw as many views as wanted from the mesh. Usage:
#   python3 scripts/mesh_view.py scenes/naruto4.py fullform,fullfrontform,fullsideform 280 520 out_prefix [h] [form]
import os, sys, time, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))
sys.path.insert(0, os.path.join(HERE, '..', 'subjects'))
from core12 import *
from core import develop

scene_path, views, W, H, prefix = sys.argv[1], sys.argv[2].split(','), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
h = float(sys.argv[6]) if len(sys.argv) > 6 else 0.005
sys.path.insert(0, os.path.dirname(os.path.abspath(scene_path)))
spec = importlib.util.spec_from_file_location('scene_mod', scene_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

sc = mod.scene
field = lambda P: np.min(np.stack([o.sdf(P) for o in sc.objs], 1), 1)
t0 = time.time()
verts, faces, nrm = mesh_extract(field, sc.bmin, sc.bmax, h=h)
t1 = time.time()
print('mesh: %d verts, %d faces, extract %.1f s' % (len(verts), len(faces), t1 - t0))
np.savez_compressed(prefix + '_mesh.npz', verts=verts, faces=faces)
for v in views:
    light = mod.scene_form.lights if v.endswith('form') and hasattr(mod, 'scene_form') else sc.lights
    t = time.time()
    hdr = mesh_render(verts, nrm, mod.VIEWS[v], W, H, light, spacing=h)
    develop(hdr, '%s_%s.png' % (prefix, v))
    print(v, 'draw %.1f s' % (time.time() - t))
