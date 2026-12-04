"""Donkey through the hybrid path: one call. Parts read from scenes/donkey_agent.py (its numbers, unmodified), thick ones as
fused fields, ears/tail/mane as sweeps with roots buried in the body. render2-ready (PARTS). x forward, y up, z lateral."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]
import core41 as C, hybrid1 as HY
H = float(os.environ.get('DH', '0.008'))
src = open(os.path.join(HERE, 'donkey_agent.py')).read().split('_V, _F = mesh()')[0]
rec = []
class _FC:
    def __getattr__(self, k): return getattr(C, k)
    def sweep_field(self, ctrl, section, ds=0.003, up=(0, 1, 0), smooth_path=True):
        f = C.sweep_field(ctrl, section, ds=ds, up=up, smooth_path=smooth_path); rec.append(dict(ctrl=ctrl, section=section, up=up, ds=ds, f=f)); return f
g = {'__file__': os.path.join(HERE, 'donkey_agent.py'), '__name__': 'donk', '_FC': _FC()}
exec(compile(src.replace('import core41 as C', 'C = _FC'), 'donkey_agent', 'exec'), g)
F, K, NAMES, _ = g['build']()
THIN = {'ear': 'start', 'mane': 'start', 'tail': 'start'}
thick = [i for i, nm in enumerate(NAMES) if nm not in THIN]; thin = [i for i, nm in enumerate(NAMES) if nm in THIN]
hy = HY.hybrid(thick=[(F[i], K[i]) for i in thick], thin=[dict(rec[i], root=THIN[NAMES[i]], name='%s%d' % (NAMES[i], i)) for i in thin],
               h=H, thick_names=[NAMES[i] + str(i) for i in thick])
print('hybrid:', len(hy.V), 'verts', len(hy.F), 'tris; roots', [(nm, inf) for nm, inf in zip(hy.names[len(thick):], hy.info)], flush=True)
dark = (0.12, 0.10, 0.09); base = (0.50, 0.44, 0.38)
_P = hy.parts({'default': base, **{nm: dark for nm in hy.names if nm.startswith(('ear', 'mane', 'tail'))}})[0]
_rot = lambda A: np.stack([A[:, 0], -A[:, 2], A[:, 1]], 1)       # renderer world is z-up
_P['verts'] = _rot(_P['verts']); _P['normals'] = _rot(_P['normals'])
PARTS = [_P]
CAM = dict(pos=(2.5, -3.4, 1.45), target=(0.2, 0.0, 0.88), fov=34)
LIGHTS = None; ENV = {}; EXPOSURE = 1.0
