# A modern tower, from existing tools only. Numbers only, no reference image, no new tool.
# Mass is stacked boxes blended into one another, the facade rhythm is a loop of thin boxes, the crown
# is a cantilevered slab with a spire.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core import *
from core3 import Lights3

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

def slab(P, z, w, d, t=0.35):
    return box(P, np.array([0.0, 0.0, z]), np.array([w * 0.5, d * 0.5, t * 0.5]))

def mass(P):
    d = box(P, np.array([0.0, 0.0, 4.5]), np.array([22.0, 17.0, 4.5]))            # podium
    d = smooth_union(d, box(P, np.array([0.0, 0.0, 34.0]), np.array([13.5, 11.0, 25.0])), 0.9)
    d = smooth_union(d, box(P, np.array([1.5, 0.0, 78.0]), np.array([10.0, 9.0, 19.0])), 0.9)
    d = smooth_union(d, box(P, np.array([-1.0, 0.0, 112.0]), np.array([7.0, 6.5, 16.0])), 0.9)
    return d

def bands(P):
    # floor slabs stand proud of the glass: one thin box per floor, the facade rhythm
    d = None
    for z in np.arange(9.0, 128.0, 4.2):
        w, dp = (27.4, 22.4) if z < 60 else ((20.5, 18.5) if z < 97 else (14.4, 13.4))
        b = slab(P, z, w, dp)
        d = b if d is None else union(d, b)
    return d

def fins(P):
    # vertical mullions on the long faces, one loop per tower block
    d = None
    for sx in (1.0, -1.0):
        for y in np.arange(-11.0, 11.1, 2.4):
            b = box(P, np.array([sx * 13.55, y, 34.0]), np.array([0.10, 0.14, 25.0]))
            d = b if d is None else union(d, b)
        for y in np.arange(-9.0, 9.1, 2.2):
            b = box(P, np.array([1.5 + sx * 10.05, y, 78.0]), np.array([0.09, 0.13, 19.0]))
            d = union(d, b)
        for y in np.arange(-6.5, 6.6, 2.0):
            b = box(P, np.array([-1.0 + sx * 7.05, y, 112.0]), np.array([0.08, 0.12, 16.0]))
            d = union(d, b)
    return d

def crown(P):
    d = box(P, np.array([-1.0, 0.0, 129.0]), np.array([9.0, 8.0, 1.0]))          # cantilevered roof
    d = union(d, cylinder(P, 'z', np.array([-1.0, 0.0, 130.0]), 0.35, half=12.0))
    return d

objs = [Obj('mass', mass, None), Obj('bands', bands, None), Obj('fins', fins, None), Obj('crown', crown, None)]
BBOX = ((-60.0, -60.0, -1.0), (60.0, 60.0, 150.0))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.08, floor_gloss=0.05)
EXTRACT = {'crown': dict(lo=[-11.0, -9.0, 126.5], hi=[9.0, 9.0, 143.0], h=0.30),
           'mass': dict(lo=[-23.0, -18.0, -1.0], hi=[23.0, 18.0, 128.0], h=0.35),
           'bands': dict(lo=[-15.0, -13.0, 8.0], hi=[15.0, 13.0, 129.0], h=0.35),
           'fins': dict(lo=[5.0, -12.0, 8.0], hi=[15.0, 12.0, 128.0], h=0.35),
           'crown': dict(lo=[-11.0, -9.0, 127.0], hi=[9.0, 9.0, 143.0], h=0.35)}
COLORS = {'mass': (0.78, 0.78, 0.80), 'bands': (0.86, 0.85, 0.83), 'fins': (0.66, 0.67, 0.70), 'crown': (0.80, 0.80, 0.82)}
DEFAULT_COLOR = (0.75, 0.75, 0.78)
SPACING = {'mass': 0.30, 'bands': 0.30, 'fins': 0.30, 'crown': 0.30}
VIEWS = {'front': dict(pos=(-330.0, 0.0, 70.0), target=(0.0, 0.0, 66.0), fov=26),
         'three4': dict(pos=(-260.0, 210.0, 96.0), target=(0.0, 0.0, 64.0), fov=26),
         'side': dict(pos=(0.0, 330.0, 70.0), target=(0.0, 0.0, 66.0), fov=26)}
CLAY_KW = {'wrap': 0.60, 'ambient': 0.44, 'key': 0.60, 'fill': 0.16, 'fill_dir': (0.75, 0.35, 0.15),
           'sky': (0.76, 0.78, 0.86), 'ground': (0.74, 0.68, 0.60), 'ao': 0.55, 'ao_scale': 1.2,
           'ao_radius': 7.0, 'rim': 0.12, 'smooth': 1.5, 'ink': 0.0, 'bg': (0.94, 0.95, 0.97),
           'bg_bottom': (0.86, 0.88, 0.90)}
