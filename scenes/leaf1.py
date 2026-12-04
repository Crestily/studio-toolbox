# pass 34: ONE leaf alone on a flat background - is the speck read a leaf problem or a foliage problem?
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
from core import Scene
from engine import run_program, load_program, realize
prog = load_program(os.path.join(ROOT, 'engine', 'programs', 'tree_v3.json'))
g = run_program(prog)
items = realize(g, 'full', prog.get('realize'))
it = [i for i in items if i['kind'] == 'inst' and i['tag'] == 'clumps'][0]
V0 = np.asarray(it['V'], float); F0 = np.asarray(it['F'], int)
print('leaf proto: %d verts, %d faces' % (len(V0), len(F0)))
sc = float(os.environ.get('LEAFSC', 1.15))           # median rendered scale
V0 = V0 * sc
ext = V0.max(0) - V0.min(0); print('leaf extent (m):', ext.round(4))
pad = 0.35 * ext.max()
lo = V0.min(0) - pad; hi = V0.max(0) + pad
if os.environ.get('SAMP'):
    import sample1
    _sp = float(os.environ.get('SPSP', 0.010))
    _sm = sample1.sample_mesh(V0, F0, 1.0 / (_sp * _sp), seed=3)
    _P, _N = _sm['P'], _sm['N']
    _r = _sp * 0.9
    _t1 = np.cross(_N, np.where(np.abs(_N[:, 2:3]) < 0.9, np.array([0., 0., 1.]), np.array([1., 0., 0.])))
    _t1 /= np.linalg.norm(_t1, axis=1, keepdims=True); _t2 = np.cross(_N, _t1)
    _V2 = np.repeat(_P, 3, 0); _V2[0::3] += _t1 * _r; _V2[1::3] -= (_t1 * 0.5 - _t2 * 0.866) * _r; _V2[2::3] -= (_t1 * 0.5 + _t2 * 0.866) * _r
    V0 = _V2; F0 = np.arange(len(_P) * 3).reshape(-1, 3)
    print('sample1 leaf: %d points at spacing %.4f' % (len(_P), _sp))
MESHES = {'leaf': (V0, F0)}
objs = []
lights = [dict(type='dir', dir=(0.55, -0.45, 0.80), intensity=1.0)] if False else None
import pickle, types
if not os.path.exists('/tmp/tree5_settings.pkl'):
    os.system('python3 %s' % os.path.join(HERE, '_tree5_settings.py'))
T = types.SimpleNamespace(**pickle.load(open('/tmp/tree5_settings.pkl', 'rb')))
lights = T.lights
scene = Scene(objs, lights, bbox=(tuple(lo), tuple(hi)), floor_pool=0.0, floor_gloss=0.0)
scene_form = scene
COLORS = {'leaf': (0.72, 0.72, 0.72) if os.environ.get('GREY') else (0.47, 0.59, 0.20)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
MATERIALS = T.MATERIALS; MATERIALS_OF = {'leaf': 'leaf'}
SPACING = {'leaf': float(os.environ.get('LSP', 0.004))}
_cen = V0.mean(0)
VIEWS = {'three4': dict(pos=tuple(_cen + np.array([0.30, 0.36, 0.12])), target=tuple(_cen), fov=30)}
CLAY_KW = T.CLAY_KW; LIGHT = T.LIGHT
