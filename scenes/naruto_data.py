# Naruto from data: rigs/naruto_scene.json is the figure (a node list of general tool calls).
# This file only loads it, adds the three parts not yet converted (hands, headband, plate), and sets camera and light.
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'core'), os.path.join(HERE, '..', 'subjects'), HERE]
from scene_data import DataScene
import naruto4 as N
from core11 import *
DS = DataScene(os.path.join(HERE, '..', 'rigs', 'naruto_scene.json'))
CLAY = N.CLAY
objs = DS.objects(CLAY)
B = N.B
LEGACY = [Obj('hands', B(N.hands, (0, 0, 0.78), 0.32), CLAY), Obj('band', B(N.band, (0, 0, 1.60), 0.18), CLAY),
          Obj('plate', B(N.plate, (0, 0, 1.60), 0.16), CLAY)]
objs = objs + LEGACY
scene = Scene(objs, N.lights, bbox=N.BBOX, floor_pool=0.26, floor_gloss=0.20)
scene_form = Scene(objs, N.lights_form, bbox=N.BBOX, floor_pool=0.10, floor_gloss=0.06)
VIEWS = N.VIEWS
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
DISPLACE = {
    'jacket': [dict(dir=(0, 0, 1), freq=1 / 0.030, amp=0.007*float(os.environ.get('AMPK',1)), mask=_near(_el, 0.13), seed=1),
               dict(dir=(0.3, 0.9, 0.3), freq=1 / 0.045, amp=0.009*float(os.environ.get('AMPK',1)), mask=_near([(0.02, 0.0, N.L['hip'][2] + 0.12)], 0.17), seed=2)],
    'pants': [dict(dir=(0, 0, 1), freq=1 / 0.032, amp=0.008*float(os.environ.get('AMPK',1)), mask=_near(_kn, 0.14), seed=3),
              dict(dir=(0, 0, 1), freq=1 / 0.026, amp=0.007*float(os.environ.get('AMPK',1)), mask=_near(_an, 0.09), seed=4),
              dict(dir=(0.5, 0.8, 0.2), freq=1 / 0.05, amp=0.008*float(os.environ.get('AMPK',1)), mask=_near([(0.02, 0.0, N.L['hip'][2] + 0.0)], 0.2), seed=5)],
}
