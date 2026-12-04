# tree6 = CONVERSION (engine untouched) + vary1 leaf variation on the clump instances (my pass 28): realise the engine's tree_v1 graph and hand it to scripts/mesh_scene.py,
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
PROG = os.environ.get('PROGRAM', os.path.join(ROOT, 'engine', 'programs', 'tree_v3.json'))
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

DENS = {'base': 0.06, 'trunk': 0.06, 'trunkpath': 0.06, 'limb': 0.06, 'twig': float(os.environ.get('TWIGD', 0.08)), 'clumps': float(os.environ.get('CLUMPD', 0.05))}
parts = {}
for it in items:
    if os.environ.get('NOLEAVES') and it['tag'] in ('clumps', 'leaves'):
        continue
    if it['kind'] == 'tris':
        parts.setdefault(it['tag'], []).append((np.asarray(it['V'], float), np.asarray(it['F'], int)))
    elif it['kind'] == 'inst':
        M = it['M']; V0 = np.asarray(it['V'], float); n0 = len(V0)
        if it['tag'] in ('clumps', 'leaves') and not os.environ.get('NOVARY'):
            # pass 33: massed clusters - contract each clump's 9 leaves toward the clump centre so foliage
            # reads as clusters with air BETWEEN them, not evenly spread flecks with holes between every fleck.
            _k = float(os.environ.get('CLUSTER', 0.45))
            _n9 = len(M) // 9
            _c = M[:_n9*9, :3, 3].reshape(_n9, 9, 3).mean(1)
            M[:_n9*9, :3, 3] = _c.repeat(9, 0) + (M[:_n9*9, :3, 3] - _c.repeat(9, 0)) * _k
            import vary1 as VX
            light = (-0.5, -0.6, 0.8)
            chs = [VX.scale((0.6, 1.7), rule=VX.facing(light, 1.3) * 0.7 + VX.noise_field(1.1, 2) * 0.3, noise=0.15),   # bigger toward the light
                   VX.scale((1.0, 0.55), rule=VX.remap(VX.radial((0, 0, 5.5), 6.0, 9.5, axis=(0, 0, 1)), 0, 1), noise=0.0),   # rim taper, mild: graduate, do not expose twig
                   VX.offset((0, 0, 1), (0.0, 0.3), rule=VX.remap(VX.radial((0, 0, 5.5), 6.5, 9.5, axis=(0, 0, 1)), 0, 1), noise=0.15, space='local'),   # rim leaves ride out over the bare twig tips
                   VX.rotate('z', (-30, 30), noise=0.9),
                   VX.rotate('x', (-10, 70), rule=VX.remap(VX.radial((0, 0, 5.0), 2.0, 9.0, axis=(0, 0, 1)), 0, 1, 1.4), noise=0.25),   # twist grows toward the rim
                   VX.offset((0, 0, 1), (-0.05, 0.12), rule=VX.noise_field(1.5, 9), noise=0.2)]
            ov = VX.vary(M, seed=7, channels=chs, tilt_limit=80)
            print('vary1 clumps:', ov.message())
            M = ov.mats
        V = (np.einsum('kij,nj->kni', M[:, :3, :3], V0) + M[:, None, :3, 3]).reshape(-1, 3)
        F = (np.asarray(it['F'], int)[None] + (np.arange(len(M)) * n0)[:, None, None]).reshape(-1, 3)
        parts.setdefault(it['tag'], []).append((V, F))
MESHES = {}
for tag, lst in parts.items():
    vs, fs, o = [], [], 0
    for V, F in lst:
        vs.append(V); fs.append(F + o); o += len(V)
    V = np.vstack(vs); F = np.vstack(fs)
    if not os.environ.get('NOSAMP') and tag in ('clumps',):
        MESHES[tag] = (V, F)   # sampled below; bisect only wastes peak memory on a mesh sample1 replaces
    else:
        MESHES[tag] = bisect(V, F, DENS.get(tag, 0.02))
print('engine meshes', {k: (len(v[0]), len(v[1])) for k, v in MESHES.items()})

# pass 33: area-uniform sampling for thin members (sample1) - the dots test. SAMP=1 replaces twig/limb mesh
# vertices with sample1 points (each becomes a micro-triangle on its own normal), density from the tag's splat spacing.
if not os.environ.get('NOSAMP'):
    import sample1
    _SPC0 = {'twig': float(os.environ.get('SAMPSP', 0.03)), 'clumps': float(os.environ.get('LEAFSAMP', 0.030))}   # 0.016/0.020 OOM on the 1GB box; 0.030 closes the blade at 74px/m
    for _tag, _sp in _SPC0.items():
        if _tag not in MESHES: continue
        _V, _F = MESHES[_tag]
        _d = 1.0 / (_sp * _sp)
        _sm = sample1.sample_mesh(_V, _F, _d, curvature_gain=1.0, seed=3)
        _P, _N = _sm['P'], _sm['N']
        _r = _sp * 0.9
        _t1 = np.cross(_N, np.where(np.abs(_N[:, 2:3]) < 0.9, np.array([0., 0., 1.]), np.array([1., 0., 0.])))
        _t1 /= np.linalg.norm(_t1, axis=1, keepdims=True); _t2 = np.cross(_N, _t1)
        _V2 = np.repeat(_P, 3, 0); _V2[0::3] += _t1 * _r; _V2[1::3] -= (_t1 * 0.5 - _t2 * 0.866) * _r; _V2[2::3] -= (_t1 * 0.5 + _t2 * 0.866) * _r
        _F2 = (np.arange(len(_P) * 3)).reshape(-1, 3)
        MESHES[_tag] = (_V2, _F2)
        print('sample1 %s: %d points from %d verts' % (_tag, len(_P), len(_V)))


objs = []
lights = T.lights; BBOX = ((-8.4, -8.4, 0.0), (8.4, 8.4, 11.5))   # tree_v3 bounds: crown top 11.4, roots sink below 0
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
BARK = T.COLORS['trunk']; TWIG = T.COLORS['twigs']; LEAF = T.COLORS['leaves']
COLORS = {k: (LEAF if k in ('clumps', 'leaves') else (TWIG if k in ('twig', 'limb') else BARK)) for k in MESHES}
if os.environ.get('GREY'):
    COLORS = {k: (0.72, 0.72, 0.72) for k in MESHES}   # user rule: judge form in clay, all albedo one grey
DEFAULT_COLOR = T.DEFAULT_COLOR
MATERIALS = T.MATERIALS
MATERIALS_OF = {k: ('leaf' if k in ('clumps', 'leaves') else 'bark') for k in MESHES}
SPACING = {k: (T.SPACING['leaves'] if k in ('clumps', 'leaves') else (T.SPACING['twigs'] if k == 'twig' else T.SPACING['trunk'])) for k in MESHES}
VIEWS = T.VIEWS; CLAY_KW = T.CLAY_KW; LIGHT = T.LIGHT


# pass 28: leaf colour by height plus mottle, and the per-instance tint vary1 computed (colour channel defaults to ones
# unless a colour channel is added; here the rule carries colour so geometry and colour stay independent)
def _leaf_paint(verts, normals, colors, mask):
    idx = np.where(mask)[0]
    if len(idx) == 0: return colors
    z = verts[idx, 2]; t = np.clip((z - 2.0) / 8.0, 0, 1)[:, None]        # darker low, brighter high
    g = 0.88 + 0.55 * t
    h = np.sin(verts[idx, 0] * 5.3 + verts[idx, 1] * 7.1) * np.sin(verts[idx, 1] * 4.7 + z * 3.9)
    g = g * (0.85 + 0.3 * h[:, None])                                      # mottle: sun/shadow spread of a real crown
    g = g * np.array([[[1.0, 1.0, 1.18]]])                                 # hue toward the photo's green (ours read too yellow)
    colors[idx] = colors[idx] * g
    return colors
COLOR_RULES = [] if os.environ.get('GREY') else [dict(object='clumps', kind='fn', fn=_leaf_paint)]
