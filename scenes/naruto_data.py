# Naruto from data: rigs/naruto_scene.json is the figure (a node list of general tool calls).
# This file only loads it, adds the three parts not yet converted (hands, headband, plate), and sets camera and light.
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'core'), os.path.join(HERE, '..', 'subjects'), HERE]
from scene_data import DataScene
import naruto4 as N
from core11 import *

# cell sizes, drape targets and the ground object are scene numbers, not renderer knowledge
CELL = {'jacket': 0.0035, 'pants': 0.0035, 'jacket_t': 0.0035, 'sleeveL': 0.0035, 'sleeveR': 0.0035, 'collar_p': 0.0035, 'pants_t': 0.0035, 'plegL': 0.0035, 'plegR': 0.0035}
DRAPE_OBJECTS = ('jacket', 'pants')
GROUND_NAME = 'sandals'
DS = DataScene(os.path.join(HERE, '..', 'rigs', 'naruto_scene.json'))
CLAY = N.CLAY
objs = DS.objects(CLAY)
B = N.B
LEGACY = []
objs = objs + LEGACY
scene = Scene(objs, N.lights, bbox=N.BBOX, floor_pool=0.26, floor_gloss=0.20)
scene_form = Scene(objs, N.lights_form, bbox=N.BBOX, floor_pool=0.10, floor_gloss=0.06)
VIEWS = dict(N.VIEWS)
VIEWS['fullbackform'] = dict(pos=(-4.0, -0.10, 1.00), target=(0.02, 0.0, 0.86), fov=28)
# Layers that are meant to bury each other (inner part, then what covers it). The intersection check skips these.
UNDER = {'body': ['jacket', 'pants', 'head', 'hair'], 'head': ['hair', 'body', 'jacket', 'plate'], 'hair': ['head', 'band', 'plate', 'body', 'jacket'],
         'jacket': ['body', 'pants', 'head', 'hair'], 'pants': ['body', 'jacket'], 'band': ['hair', 'head'], 'plate': ['band', 'head', 'hair']}

# Displacement recipes for the mesh path: wrinkles are ridges across a direction, strongest where the mask is 1.
def _near(points, r):
    pts = [np.array(p, float) for p in points]
    def mask(V):
        d = np.min(np.stack([np.linalg.norm(V - p, axis=1) for p in pts], 0), 0)
        u = np.clip(1 - d / r, 0, 1); return u * u * (3 - 2 * u)
    return mask
_el = [N._arm_chain(sy)[1] for sy in (1, -1)]
_kn = [N._leg_chain(sy)[1] for sy in (1, -1)]
_an = [(N._leg_chain(sy)[2][0], N._leg_chain(sy)[2][1], N.L['ankle_joint'][2] + 0.075) for sy in (1, -1)]
def _back_bumps(V):
    """Jacket back: a spine groove, shoulder-blade ridges, a drape sag each side. Placed on the real back surface."""
    def xb(y, z):
        m = (np.abs(V[:, 1] - y) < 0.012) & (np.abs(V[:, 2] - z) < 0.02) & (V[:, 0] < 0)
        return float(V[m, 0].min()) if m.any() else -0.12
    out = []
    for z in (1.04, 1.12, 1.20, 1.28):
        out.append(((xb(0, z), 0, z), (0.035, 0.012, 0.05), -0.009))
    for sy in (1, -1):
        out.append(((xb(sy * 0.065, 1.24), sy * 0.065, 1.24), (0.04, 0.05, 0.06), 0.011))
        out.append(((xb(sy * 0.10, 1.02), sy * 0.10, 1.02), (0.04, 0.035, 0.07), 0.013))
        out.append(((xb(sy * 0.045, 1.05), sy * 0.045, 1.05), (0.035, 0.015, 0.05), -0.009))
    return out


def _back_region(V):
    u = np.clip((-V[:, 0] - 0.05) / 0.04, 0, 1) * np.clip(1 - np.abs(V[:, 2] - 1.12) / 0.20, 0, 1)
    return u * (np.abs(V[:, 1]) < 0.17)


K = float(os.environ.get('AMPK', 1))
DISPLACE = {
    'jacket': [dict(kind='bumps', fn=_back_bumps),
               dict(kind='folds', region=_near(_el, 0.13), n=14, length=(0.05, 0.11), width=(0.005, 0.010), amp=(0.006 * K, 0.011 * K), bias=(0, 0, 1), spread=0.9, seed=1),
               dict(kind='folds', region=_near([(0.02, 0.0, N.L['hip'][2] + 0.12)], 0.17), n=9, length=(0.10, 0.20), width=(0.006, 0.010), amp=(0.005 * K, 0.009 * K), bias=(0.2, 0.0, -1.0), spread=0.6, pair=0.7, seed=2),
               dict(kind='folds', region=_back_region, n=9, length=(0.10, 0.20), width=(0.006, 0.011), amp=(0.005 * K, 0.010 * K), bias=(0, 0, -1), spread=0.6, pair=0.7, seed=6)],
    'pants': [dict(kind='folds', region=_near(_kn, 0.14), n=16, length=(0.05, 0.12), width=(0.006, 0.011), amp=(0.006 * K, 0.012 * K), bias=(0, 0, 1), spread=0.9, seed=3),
              dict(kind='folds', region=_near(_an, 0.09), n=12, length=(0.04, 0.09), width=(0.005, 0.009), amp=(0.005 * K, 0.010 * K), bias=(0, 0, 1), spread=0.9, seed=4),
              dict(kind='folds', region=_near([(0.02, 0.0, N.L['hip'][2])], 0.2), n=9, length=(0.10, 0.20), width=(0.007, 0.012), amp=(0.005 * K, 0.010 * K), bias=(0.0, 0.0, -1.0), spread=0.6, pair=0.7, seed=5)],
}

DISPLACE.update({'jacket_t': [DISPLACE['jacket'][0]] + DISPLACE['jacket'][2:], 'sleeveL': [DISPLACE['jacket'][1]], 'sleeveR': [DISPLACE['jacket'][1]],
                 'pants_t': [DISPLACE['pants'][2]], 'plegL': DISPLACE['pants'][:2], 'plegR': DISPLACE['pants'][:2]})

# Sculpt (core18) on the head mesh, numbers only. front = +x, eyes z 1.5486, nose tip z 1.52, mouth 1.49, chin 1.46.
_SC = float(os.environ.get('SCK', 1.0))
def _mir2(pl): return [[p[0], -p[1], p[2]] for p in pl]
_brow_r = [[0.104, 0.016, 1.5800], [0.108, 0.040, 1.5835], [0.106, 0.066, 1.5760]]
_jaw = [[0.080, 0.092, 1.5010], [0.098, 0.072, 1.4780], [0.108, 0.040, 1.4620], [0.112, 0.000, 1.4560]]
_nose = [[0.112, 0.000, 1.5580], [0.118, 0.000, 1.5380], [0.120, 0.000, 1.5220]]
SCULPT = {'head': [
    dict(kind='ridge', path=_brow_r, radius=0.016, depth=0.0055 * _SC, width=0.7),
    dict(kind='ridge', path=_mir2(_brow_r), radius=0.016, depth=0.0055 * _SC, width=0.7),
    dict(kind='ridge', path=_nose, radius=0.011, depth=0.0060 * _SC, width=0.9),
    dict(kind='crease', path=_jaw, radius=0.013, depth=0.0070 * _SC, width=0.6, lip=0.30),
    dict(kind='crease', path=_mir2(_jaw), radius=0.013, depth=0.0070 * _SC, width=0.6, lip=0.30),
    dict(kind='brush', centre=(0.108, 0.0427, 1.5486), radius=0.020, depth=-0.0016 * _SC),
    dict(kind='brush', centre=(0.108, -0.0427, 1.5486), radius=0.020, depth=-0.0016 * _SC),
    dict(kind='press', pt=(0.104, 0.062, 1.5140), n=(1.0, -0.35, 0.10), radius=0.024, depth=0.55, hard=0.0),
    dict(kind='press', pt=(0.104, -0.062, 1.5140), n=(1.0, 0.35, 0.10), radius=0.024, depth=0.55, hard=0.0),
    dict(kind='pinch', centre=(0.112, 0.000, 1.4560), radius=0.030, amount=0.35, axis=(1, 0, 0)),
]}

# Hair from the strand core: numbers only. The mass under it is the hair_mass node (a shell on the skull).
_C = (0.0, 0.0, 1.56)
_FACE = ((0.03, -0.2, 1.3), (0.3, 0.2, 1.625))
STRANDS = {'hair_mass': dict(surface='head', keep_out=['head', 'body'], style=[
    dict(roots=dict(n=70, include=[((0, 0, 1), 1.52), ((-1, 0, 0), -0.02)], exclude=[_FACE]),                       # layer 1: the long mass, falls round the head
         grow=dict(length=0.11, lead=0.5, out=0.45, gravity=0.9, curl=0.0, centre=_C, noise=0.03),
         clump=dict(children=5, radius=0.013, tighten=0.8), shape=dict(width=0.0075, taper=0.85, flat=0.45)),
    dict(roots=dict(n=12, include=[((0, 0, 1), 1.60)]),                                          # layer 2: big spikes off the crown
         grow=dict(length=0.17, lead=0.45, up=0.55, out=0.4, centre=_C, length_var=0.3),
         clump=dict(children=4, radius=0.016, tighten=0.92), shape=dict(width=0.0165, taper=0.96, flat=0.6)),
    dict(roots=dict(n=14, include=[((0, 0, 1), 1.63), ((1, 0, 0), 0.0)]),                     # layer 3: fringe over the band
         grow=dict(length=0.06, lead=0.6, up=0.15, out=0.25, gravity=0.3, centre=_C),
         clump=dict(children=4, radius=0.010, tighten=0.85), shape=dict(width=0.0075, taper=0.9, flat=0.5))])}

if os.environ.get('OLDHAIR'):          # the earlier hair: blade strands blended onto the cap, for before/after
    objs = [Obj('hair', DS.field('hair'), CLAY) if o.name == 'hair_mass' else o for o in objs]
    STRANDS = {}
    scene = Scene(objs, N.lights, bbox=N.BBOX, floor_pool=0.26, floor_gloss=0.20)
    scene_form = Scene(objs, N.lights_form, bbox=N.BBOX, floor_pool=0.10, floor_gloss=0.06)


# ---- fine mode (FINE=1): hair, fingers and eyelids from the fine/thin capability only ----
EXTRACT = {}
if os.environ.get('FINE'):
    u = N.L['hu']
    objs = [o for o in objs if o.name not in ('hands', 'eyes', 'hair_mass')]
    objs += [Obj('hands', DS.field('hands_base'), CLAY), Obj('eyes', DS.field('eyes'), CLAY), Obj('lids', DS.field('lids'), CLAY),
             Obj('hair_mass', DS.field('hair_mass'), CLAY)]
    scene = Scene(objs, N.lights, bbox=N.BBOX, floor_pool=0.26, floor_gloss=0.20)
    scene_form = Scene(objs, N.lights_form, bbox=N.BBOX, floor_pool=0.10, floor_gloss=0.06)
    EXTRACT = {'hands': dict(lo=(-0.1, 0.0, 0.5), hi=(0.35, 0.40, 0.95), h=0.0015)} if False else {}
    EXTRACT = {'eyes': dict(lo=(0.06, -0.07, 1.54), hi=(0.13, 0.07, 1.60), h=0.0007),
               'lids': dict(lo=(0.06, -0.07, 1.54), hi=(0.13, 0.07, 1.60), h=0.0006)}
    # fingers: guide curves through the knuckle points, tapered round tubes with a round tip, placed with the posed hand
    _fing = []
    for sy in (1, -1):
        w = N.L['wrist'] * np.array([1.0, sy, 1.0]); px, py, pz = w[0], w[1] + sy * N.ARM_OUT, w[2]
        w0 = w + np.array([0.0, sy * N.ARM_OUT, 0.0]); w1 = N._arm_chain(sy)[2] + np.array([0.0, sy * N.ARM_OUT, 0.0])
        lens = (0.95, 1.0, 1.04, 0.80)             # index, middle, ring, little: not equal
        for fi, fy in enumerate((-0.090, -0.030, 0.030, 0.090)):
            y0 = py + sy * fy * u; k = lens[fi if sy == 1 else 3 - fi]
            pts = [(px + 0.008 * u, y0, pz - 0.22 * u), (px + 0.030 * u, y0, pz - (0.36 * k) * u), (px + 0.044 * u, y0, pz - (0.45 * k) * u),
                   (px + 0.048 * u, y0, pz - (0.52 * k) * u)]
            _fing.append(dict(curves=[pts], steps=14, place=dict(axis='y', deg=N.ELBOW_DEG, src=w0.tolist(), dst=w1.tolist()),
                              shape=dict(width=0.036 * u, taper=0.38, flat=1.0, sides=14, step=0.0012, tip=0.18)))
    HAIR_FINE = [dict(roots=dict(n=900, include=[((0, 0, 1), 1.52), ((-1, 0, 0), -0.02)], exclude=[_FACE]),
                      grow=dict(length=0.11, lead=0.5, out=0.45, gravity=0.9, centre=_C, noise=0.03),
                      clump=dict(children=4, radius=0.012, tighten=0.8), shape=dict(width=0.0014, taper=0.8, flat=0.7, sides=6, step=0.0015, tip=0.15)),
                 dict(roots=dict(n=60, include=[((0, 0, 1), 1.60)]),
                      grow=dict(length=0.17, lead=0.45, up=0.55, out=0.4, centre=_C, length_var=0.3),
                      clump=dict(children=8, radius=0.015, tighten=0.92), shape=dict(width=0.0030, taper=0.95, flat=0.7, sides=6, step=0.0015, tip=0.1)),
                 dict(roots=dict(n=90, include=[((0, 0, 1), 1.63), ((1, 0, 0), 0.0)]),
                      grow=dict(length=0.06, lead=0.6, up=0.15, out=0.25, gravity=0.3, centre=_C),
                      clump=dict(children=4, radius=0.009, tighten=0.85), shape=dict(width=0.0014, taper=0.9, flat=0.7, sides=6, step=0.0015, tip=0.12))]
    STRANDS = {'hair_mass': dict(surface='head', keep_out=['head', 'body'], style=HAIR_FINE),
               'hands': dict(surface='head', keep_out=[], style=_fing)}

if os.environ.get('LIMBS'):          # fingers from the tube controls instead of strand tubes
    objs = [Obj('hands', DS.field('hands_limb'), CLAY) if o.name == 'hands' else o for o in objs]
    STRANDS = {k: v for k, v in STRANDS.items() if k != 'hands'}
    EXTRACT = dict(EXTRACT, hands=dict(lo=(-0.05, -0.40, 0.55), hi=(0.30, 0.40, 0.92), h=0.0018))
    scene = Scene(objs, N.lights, bbox=N.BBOX, floor_pool=0.26, floor_gloss=0.20)
    scene_form = Scene(objs, N.lights_form, bbox=N.BBOX, floor_pool=0.10, floor_gloss=0.06)

SPACING = {'eyes': 0.0009, 'lids': 0.0009} if os.environ.get('FINE') else {}
VIEWS['handclose'] = dict(pos=(0.80, 0.60, 0.80), target=(0.11, 0.21, 0.74), fov=14)
VIEWS['handcloseform'] = VIEWS['handclose']

# colours per object (render data, linear-ish 0..1); anything not listed uses DEFAULT_COLOR
COLORS = {'body': (0.96, 0.78, 0.62), 'head': (0.98, 0.80, 0.64), 'hands': (0.96, 0.78, 0.62), 'hair_mass': (1.0, 0.85, 0.18),
          'band': (0.12, 0.22, 0.55), 'plate': (0.72, 0.75, 0.82), 'eyes': (0.12, 0.35, 0.85), 'lids': (0.96, 0.76, 0.6),
          'jacket': (0.98, 0.52, 0.10), 'pants': (0.98, 0.52, 0.10), 'sandals': (0.12, 0.18, 0.45)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
_OR = (0.98, 0.52, 0.10)
COLORS.update({'jacket_t': _OR, 'sleeveL': _OR, 'sleeveR': _OR, 'pants_t': _OR, 'plegL': _OR, 'plegR': _OR, 'collar_p': (0.12, 0.22, 0.55)})
# separate layers: each part is its own surface; gap (m) lifts it off what is under it along its normals. Draw order = overlap order.
LAYER_GAP = {'jacket_t': 0.004, 'sleeveL': 0.007, 'sleeveR': 0.007, 'collar_p': 0.006, 'pants_t': 0.003, 'plegL': 0.005, 'plegR': 0.005, 'band': 0.003, 'hair_mass': 0.004}

# paint rules (kind: rings | curves | box | gradient). Face coordinates: front = +x, eyes at y +-0.0427, z 1.5486, nose tip z 1.52.
INK = (0.07, 0.04, 0.07)
def _mir(pl): return [[p[0], -p[1], p[2]] for p in pl]
_brow = [[0.1, 0.022, 1.580], [0.1, 0.045, 1.585], [0.1, 0.066, 1.577]]
_lid = [[0.1, 0.022, 1.5655], [0.1, 0.043, 1.5700], [0.1, 0.064, 1.5600]]
_wh = [[[0.1, 0.050, 1.524], [0.1, 0.0745, 1.530]], [[0.1, 0.050, 1.514], [0.1, 0.0755, 1.514]], [[0.1, 0.050, 1.504], [0.1, 0.0745, 1.498]]]
COLOR_RULES = [
    dict(object='eyes', kind='rings', axis=(1, 0, 0), split=1,
         rings=[(0.20, (0.03, 0.03, 0.08)), (0.55, (0.15, 0.45, 0.95)), (0.72, (0.05, 0.12, 0.4)), (9, (1.0, 1.0, 1.0))], spot=(0.2, 0.09, (1, 1, 1))),
    dict(object='head', kind='curves', polylines=[_brow, _mir(_brow), _lid, _mir(_lid)], width=0.0022, color=INK),
    dict(object='head', kind='curves', polylines=[[[0.1, -0.02, 1.490], [0.1, 0.0, 1.486], [0.1, 0.02, 1.490]]], width=0.0017, color=(0.45, 0.15, 0.15)),
    dict(object='head', kind='curves', polylines=[[[0.1, -0.006, 1.514], [0.1, 0.0, 1.511], [0.1, 0.006, 1.514]]], width=0.0013, color=(0.6, 0.3, 0.25)),
    dict(object='head', kind='curves', polylines=_wh + [_mir(w) for w in _wh], width=0.0012, color=(0.45, 0.2, 0.15)),
    dict(object='hair_mass', kind='gradient', axis=(0, 0, 1), v0=1.38, v1=1.72, c0=(0.88, 0.62, 0.08), c1=(1.0, 0.93, 0.38)),
    dict(object='jacket_t', kind='box', lo=(None, None, 1.385), hi=(None, None, None), color=(0.12, 0.22, 0.55)),
]

SUBDIV = {'jacket_t': 1, 'sleeveL': 1, 'sleeveR': 1, 'collar_p': 1, 'pants_t': 1, 'plegL': 1, 'plegR': 1, 'head': 2, 'jacket': 1, 'pants': 1, 'body': 1, 'sandals': 1, 'hands': 1}
TOON_SMOOTH = {'jacket_t': 6, 'sleeveL': 6, 'sleeveR': 6, 'plegL': 6, 'plegR': 6, 'pants_t': 6, 'jacket': 6, 'pants': 6, 'body': 3}
SPACING = dict(globals().get('SPACING', {}), head=0.0025)

VIEWS['full34form'] = dict(pos=(3.4, 2.4, 1.1), target=(0.02, 0.0, 0.85), fov=28)
