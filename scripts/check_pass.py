# python3 scripts/check_pass.py scenes/naruto_data.py out_prefix views  -> planes, sil, squint images + stats (uses cached meshes)
import os, sys, numpy as np, importlib.util
sys.path[:0] = ['core', 'subjects', 'scenes']
from core12 import *
from PIL import Image
sp, prefix, views = sys.argv[1], sys.argv[2], sys.argv[3].split(',')
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
V = []; Nn = []
for o in m.scene.objs:
    cp = '/tmp/mc_%s%s.npz' % (o.name, '_fine' if os.environ.get('FINE') else '')
    if not os.path.exists(cp): continue
    d = np.load(cp); v, f = d['v'], d['f']; V.append(v); Nn.append(mesh_normals(v, f))
V = np.concatenate(V); Nn = np.concatenate(Nn)
for view in views:
    for mode in ('planes', 'sil', 'squint'):
        img, st = mesh_pass(V, Nn, m.VIEWS[view], 280, 520, mode)
        Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save('%s_%s_%s.png' % (prefix, view, mode))
        if mode == 'planes': print(view, st)
