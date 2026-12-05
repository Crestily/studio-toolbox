# Controlled test: the same punched wall on one block at three constructions.
# Left: shell wall 1.1. Middle: shell wall 2.4. Right: solid block cut 2.6 with glass at 1.7 (the pass 20 way).
# Numbers only. Not a scene: a bench for one question - do the openings read as holes or as dots?
import os, sys
import numpy as np
ROOT = '/downloads'
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
from core import *
from core3 import Lights3
from adv1 import box_mesh, merge
import adv1

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])
G = {k: [] for k in ('glass', 'lobby', 'stone', 'frame', 'band', 'fin', 'diag', 'slab', 'truss', 'col', 'crown', 'mast', 'accent')}
STEP = 0.38
OPAQUE_BACK = os.environ.get('OPAQUE_BACK') == '1'


def add(key, mesh):
    G[key].append(mesh)


def block(cx, wall, depth, glass_inset):
    v = (cx, 0.0, 11.0, 9.0, 0.0, 34.0)
    if wall is None:              # depth alone: no hollowing box, so no surface for the cutter to end on
        add('stone', adv1.windows(v, mod=3.2, floor=4.2, w=1.8, h=2.75, depth=depth, group=3, pier=1, stagger=0))
    else:                         # the wall thickness owns the depth; the tool adds adv1.CUT_MARGIN
        add('stone', adv1.windows(v, mod=3.2, floor=4.2, w=1.8, h=2.75, wall=wall, group=3, pier=1, stagger=0))
    if glass_inset:
        gx, gy = 11.0 - glass_inset, 9.0 - glass_inset
        key = 'frame' if OPAQUE_BACK else 'glass'
        add(key, box_mesh((cx, 0.0, 17.0), (gx, gy, 16.7), STEP, faces='x-,x+,y-,y+'))


block(-34.0, 1.1, 1.1, 1.3)      # shell, thin wall
block(0.0, 2.4, 2.4, 2.6)        # shell, thick wall
block(34.0, None, 2.6, 1.7)      # solid block cut deep

BBOX = ((-56.0, -22.0, -1.0), (56.0, 22.0, 35.0))
scene = Scene([], lights, bbox=BBOX, floor_pool=0.0, floor_gloss=0.0)
scene_form = Scene([], lights, bbox=BBOX, floor_pool=0.0, floor_gloss=0.0)
COLORS = {'glass': (0.09, 0.14, 0.21), 'stone': (0.94, 0.92, 0.87), 'frame': (0.15, 0.17, 0.20),
          'band': (0.95, 0.94, 0.91), 'slab': (0.88, 0.87, 0.83)}
MATERIALS = {'glass': dict(alpha=1.0, spec=0.85, rough=0.06, refl=0.70, fres=3.0),
             'matte': dict(alpha=1.0, spec=0.10, rough=0.62),
             'metal': dict(alpha=0.45, spec=0.45, rough=0.30, refl=0.12)}
MATERIALS_OF = {'glass': 'glass', 'stone': 'matte', 'frame': 'metal', 'band': 'matte', 'slab': 'matte'}
DEFAULT_COLOR = (0.72, 0.72, 0.74)
SPACING = {k: 0.45 for k in G}
VIEWS = {'front': dict(pos=(0.0, -210.0, 20.0), target=(0.0, 0.0, 17.0), fov=34)}
LIGHT = (-0.45, 0.55, 0.72)
CLAY_KW = {'wrap': 0.58, 'ambient': 0.46, 'key': 0.92, 'fill': 0.16, 'fill_dir': (0.70, -0.40, 0.20),
           'sky': (0.80, 0.82, 0.88), 'ground': (0.52, 0.52, 0.55), 'ao': 0.50, 'ao_scale': 2.6,
           'ao_radius': 6.0, 'rim': 0.14, 'smooth': 1.6, 'ink': 0.0,
           'bg': (0.93, 0.94, 0.96), 'bg_bottom': (0.88, 0.89, 0.91)}

MESHES = {}
for k, parts in G.items():
    if parts:
        MESHES[k] = merge(parts)
        pass
