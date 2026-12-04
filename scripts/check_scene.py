# python3 scripts/check_scene.py scenes/naruto_data.py [h]  -> floating parts, intersections, flat patches (mesh path, no references)
import os, sys, time, json, importlib.util
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
from core12 import *
sp = sys.argv[1]; h = float(sys.argv[2]) if len(sys.argv) > 2 else 0.010
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sc = m.scene; t = time.time(); parts = {}
for o in sc.objs:
    c = np.array(o.sdf.__closure__[0].cell_contents) if False else None
    try:
        v, f, n = mesh_extract(o.sdf, sc.bmin, sc.bmax, h=h)
    except Exception as e:
        print(o.name, 'extract failed', e); continue
    parts[o.name] = (v, f, n, o.sdf)
    fl = check_floating(v, f)
    print('%-8s verts %6d components %d floating %s' % (o.name, len(v), fl['components'], fl['floating'][:3]))
print('intersections (> 8 mm deep):')
UN = getattr(m, 'UNDER', {})
for r in check_intersections({k: (p[0], p[3]) for k, p in parts.items()}):
    if r['of'] in UN.get(r['inside'], []): continue
    print(' ', r)
field = lambda P: np.min(np.stack([o.sdf(P) for o in sc.objs], 1), 1)
v, f, n = mesh_extract(field, sc.bmin, sc.bmax, h=h)
print('whole:', check_floating(v, f)); fl = check_flat(v, n, max_spread=float(os.environ.get('FLAT', 0.0015))); print('flat:', fl)
print('%.0f s' % (time.time() - t))
