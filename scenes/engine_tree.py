# CONVERSION (my file, engine untouched): realise the engine's tree_v1 graph and hand it to scripts/mesh_scene.py,
# the renderer the scored tree scene (tree5, via scenes/leaf_order.py LEAVES=scatter) uses, with tree5's own camera,
# lights, CLAY settings and colours imported read-only. What the conversion does:
#   - engine.run_program + engine.realize(g, 'full', prog['realize'])  (same as `python3 -m engine.run ... --full`)
#   - 'tris' items -> one mesh per tag; 'inst' items -> baked to a mesh (each 4x4 matrix applied to the proto)
#   - the splat renderer draws vertices, so long thin triangles are bisected until every edge is <= DENS[tag]
#     (geometry unchanged, only sampled finer). No colour rule, tint or leaf change is added.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
import pickle, types
if not os.path.exists('/tmp/tree5_settings.pkl'):
    os.system('python3 %s' % os.path.join(HERE, '_tree5_settings.py'))      # read-only import of tree5, run in its own process
T = types.SimpleNamespace(**pickle.load(open('/tmp/tree5_settings.pkl', 'rb')))
from core import Scene
from engine import run_program, load_program, realize
PROG = os.environ.get('PROGRAM', os.path.join(ROOT, 'engine', 'programs', 'tree_v1.json'))
prog = load_program(PROG)
g = run_program(prog)
items = realize(g, 'full', prog.get('realize'))

def bisect(V, F, emax):
    V = np.asarray(V, float); F = np.asarray(F, int)
    for _ in range(12):
        e = np.stack([V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 1]], V[F[:, 0]] - V[F[:, 2]]], 1)
        L = np.linalg.norm(e, axis=2); k = L.argmax(1); Lm = L.max(1)
        big = Lm > emax
        if not big.any(): break
        a = F[big, 0]; b = F[big, 1]; c = F[big, 2]; kk = k[big]
        i0 = np.where(kk == 0, a, np.where(kk == 1, b, c)); i1 = np.where(kk == 0, b, np.where(kk == 1, c, a)); i2 = np.where(kk == 0, c, np.where(kk == 1, a, b))
        mid = 0.5 * (V[i0] + V[i1]); mi = len(V) + np.arange(len(mid))
        V = np.vstack([V, mid])
        F = np.vstack([F[~big], np.stack([i0, mi, i2], 1), np.stack([mi, i1, i2], 1)])
    return V, F

DENS = {'base': 0.06, 'trunk': 0.06, 'trunkpath': 0.06, 'limb': 0.06, 'twig': float(os.environ.get('TWIGD', 0.08)), 'clumps': 0.05}
parts = {}
for it in items:
    if it['kind'] == 'tris':
        parts.setdefault(it['tag'], []).append((np.asarray(it['V'], float), np.asarray(it['F'], int)))
    elif it['kind'] == 'inst':
        M = it['M']; V0 = np.asarray(it['V'], float); n0 = len(V0)
        V = (np.einsum('kij,nj->kni', M[:, :3, :3], V0) + M[:, None, :3, 3]).reshape(-1, 3)
        F = (np.asarray(it['F'], int)[None] + (np.arange(len(M)) * n0)[:, None, None]).reshape(-1, 3)
        parts.setdefault(it['tag'], []).append((V, F))
MESHES = {}
for tag, lst in parts.items():
    vs, fs, o = [], [], 0
    for V, F in lst:
        vs.append(V); fs.append(F + o); o += len(V)
    V = np.vstack(vs); F = np.vstack(fs)
    MESHES[tag] = bisect(V, F, DENS.get(tag, 0.02))
print('engine meshes', {k: (len(v[0]), len(v[1])) for k, v in MESHES.items()})

objs = []
lights = T.lights; BBOX = T.BBOX
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
BARK = T.COLORS['trunk']; TWIG = T.COLORS['twigs']; LEAF = T.COLORS['leaves']
COLORS = {k: (LEAF if k in ('clumps', 'leaves') else (TWIG if k in ('twig', 'limb') else BARK)) for k in MESHES}
DEFAULT_COLOR = T.DEFAULT_COLOR
MATERIALS = T.MATERIALS
MATERIALS_OF = {k: ('leaf' if k in ('clumps', 'leaves') else 'bark') for k in MESHES}
SPACING = {k: (T.SPACING['leaves'] if k in ('clumps', 'leaves') else (T.SPACING['twigs'] if k == 'twig' else T.SPACING['trunk'])) for k in MESHES}
VIEWS = T.VIEWS; CLAY_KW = T.CLAY_KW; LIGHT = T.LIGHT
