# python3 scripts/drape_scene.py scenes/naruto_data.py  -> /tmp/dr_<name>.npz (draped cloth, subdivided once)
import os, sys, time, importlib.util
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
from core12 import *
spec = importlib.util.spec_from_file_location('m', 'scenes/naruto_data.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sc = m.scene; O = {o.name: o for o in sc.objs}
t = time.time()
def uni(names):
    fs = [O[n].sdf for n in names]
    return lambda P: np.min(np.stack([f(P) for f in fs], 0), 0)
bmin, bmax = (-0.40, -0.42, 0.0), (0.40, 0.42, 1.80)
gj = field_grid(uni(['body', 'pants', 'head']), bmin, bmax, 0.008)
print('grid %.1f s' % (time.time() - t), flush=True)
gp = field_grid(uni(['body']), bmin, bmax, 0.008)
for name, g in (('jacket', gj), ('pants', gp)):
    t = time.time()
    v, f, n = mesh_extract(O[name].sdf, sc.bmin, sc.bmax, h=0.009)
    zt = {'jacket': 1.32, 'pants': m.N.L['hip'][2] + 0.085}[name]
    pinned = v[:, 2] > zt
    z0, z1 = v[:, 2].min(), v[:, 2].max(); u = np.clip((v[:, 2] - z0) / (z1 - z0), 0, 1)
    k = float(os.environ.get('HOLD', 1.0))
    st = (0.01 + 0.04 * u ** 2) * k           # shape memory: strong near the pins, weak below so the lower cloth can sag and gather
    EASE=float(os.environ.get('EASE',0.0)); rs=1+EASE*np.ones(len(v))
    for pt in [tuple(np.r_[p]) for p in (m._el if name=='jacket' else m._kn)]:
        rs += float(os.environ.get('JEASE',0.0))*np.exp(-(np.linalg.norm(v-np.array(pt),axis=1)/0.12)**2)
    X = drape(v, f, pinned, g, rest_scale=rs, compress_limit=(0.15 if EASE else None), thickness=0.016, frames=int(os.environ.get('FR', 100)), iters=int(os.environ.get('IT', 24)), pull=(np.ones(len(v), bool), v.copy(), st))
    # tie the lower edge in: hem verts are pulled toward the body
    c, dr = mesh_strain(v, X, f, rest_scale=rs); print('strain c max %.3f mean %.3f' % (c.max(), c.mean()))
    v2, f2 = mesh_subdivide(X, f); v2 = mesh_smooth(v2, f2, iters=1, lam=0.3)
    np.savez('/tmp/dr_%s.npz' % name, v=v2, f=f2, c=subdivide_attr(c, f), d=subdivide_attr(dr, f))
    print(name, len(v), '->', len(v2), 'drape %.1f s' % (time.time() - t), 'max move mm %.0f' % (np.abs(X - v).max() * 1000), flush=True)
