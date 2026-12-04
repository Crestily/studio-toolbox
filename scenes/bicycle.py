# A vintage bicycle, from existing tools only. Numbers only, no reference image, no new tool.
# Wheels are tori with a spoke fan of thin capsules, the frame is a diamond of tubes, the guards are a
# torus cut by a half space.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core import *
from core11 import taper_capsule
from core23 import scatter
from core3 import Lights3

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])
RW = 0.335
WR = 0.0155
FRONT = np.array([0.54, 0.0, RW]); REAR = np.array([-0.52, 0.0, RW])
SPOKES = 16

def wheel(P, c):
    d = torus(P, 'y', c, RW - WR, WR)
    d = union(d, torus(P, 'y', c, RW - 2 * WR - 0.004, 0.007))
    d = union(d, cylinder(P, 'y', c, 0.030, half=0.022))
    ang = 2 * np.pi * np.arange(SPOKES) / SPOKES
    pts = c + np.stack([np.cos(ang) * 0.02, np.zeros(SPOKES), np.sin(ang) * 0.02], 1)
    aims = np.stack([np.cos(ang), np.zeros(SPOKES), np.sin(ang)], 1)
    SPOKE = lambda Q: capsule(Q, np.array([0.0, 0.0, 0.0]), np.array([RW - 2 * WR - 0.006, 0.0, 0.0]), 0.0018)
    return union(d, scatter(SPOKE, pts, scale=1.0, aim=aims)(P))

def wheels(P):
    return union(wheel(P, FRONT), wheel(P, REAR))

BB = np.array([0.06, 0.0, 0.66])
SEAT = np.array([-0.17, 0.0, 0.90])
HEAD = np.array([0.38, 0.0, 0.86])
def frame(P):
    t = 0.016
    tubes = [(BB, SEAT), (SEAT, HEAD), (BB, HEAD),
             (HEAD, FRONT + np.array([0.0, 0.0, 0.02])),
             (BB, REAR), (SEAT, REAR),
             (HEAD, HEAD + np.array([0.06, 0.0, 0.02]))]
    d = None
    for a, b in tubes:
        c = capsule(P, a, b, t)
        d = c if d is None else union(d, c)
    d = union(d, capsule(P, HEAD + np.array([0.06, 0.0, 0.02]), HEAD + np.array([0.10, 0.0, 0.10]), 0.013))
    bar = HEAD + np.array([0.10, 0.0, 0.10])
    d = union(d, capsule(P, bar + np.array([0.0, -0.21, 0.0]), bar + np.array([0.0, 0.21, 0.0]), 0.012))
    for s in (-1, 1):
        d = union(d, capsule(P, bar + np.array([0.0, s * 0.21, 0.0]), bar + np.array([0.06, s * 0.22, -0.06]), 0.012))
    d = union(d, capsule(P, SEAT, SEAT + np.array([-0.03, 0.0, 0.10]), 0.012))     # seat post
    d = union(d, ellipsoid(P, SEAT + np.array([-0.04, 0.0, 0.125]), np.array([0.135, 0.058, 0.032])))
    d = union(d, torus(P, 'y', BB, 0.095, 0.007))
    for s in (-1, 1):
        d = union(d, capsule(P, BB + np.array([0.0, s * 0.02, 0.0]), BB + np.array([0.16 * s, s * 0.09, 0.0]), 0.010))
        d = union(d, box(P, BB + np.array([0.16 * s, s * 0.10, -0.02]), np.array([0.045, 0.030, 0.008])))
    d = union(d, torus(P, 'y', REAR, 0.045, 0.005))
    d = union(d, capsule(P, BB + np.array([0.0, 0.055, 0.095]), REAR + np.array([0.0, 0.045, 0.045]), 0.004))
    d = union(d, capsule(P, BB + np.array([0.0, 0.055, -0.095]), REAR + np.array([0.0, 0.045, -0.045]), 0.004))
    return d

def guards(P):
    d = None
    for c in (FRONT, REAR):
        g = torus(P, 'y', c, RW + 0.012, 0.008)
        g = intersect(g, halfspace(P, np.array([0.0, 0.0, -1.0]), -(c[2] - 0.02)))   # keep the upper arc
        d = g if d is None else union(d, g)
    return d

objs = [Obj('wheels', wheels, None), Obj('frame', frame, None), Obj('guards', guards, None)]
BBOX = ((-0.95, -0.30, -0.05), (0.95, 0.30, 1.05))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
EXTRACT = {'wheels': [dict(lo=[-0.90, -0.06, -0.02], hi=[-0.15, 0.06, 0.70], h=0.0022),
                      dict(lo=[0.15, -0.06, -0.02], hi=[0.90, 0.06, 0.70], h=0.0022)],
           'frame': dict(lo=[-0.75, -0.28, 0.40], hi=[0.55, 0.28, 1.02], h=0.0030),
           'guards': dict(lo=[-0.90, -0.06, 0.30], hi=[0.90, 0.06, 0.70], h=0.0030)}
COLORS = {'wheels': (0.20, 0.19, 0.19), 'frame': (0.34, 0.16, 0.13), 'guards': (0.62, 0.61, 0.58)}
DEFAULT_COLOR = (0.5, 0.5, 0.5)
SPACING = {'wheels': 0.0028, 'frame': 0.0028, 'guards': 0.0028}
VIEWS = {'side': dict(pos=(0.0, 8.6, 0.60), target=(0.0, 0.0, 0.52), fov=26),
         'three4': dict(pos=(-5.4, 6.4, 1.90), target=(0.0, 0.0, 0.50), fov=26),
         'front': dict(pos=(-4.2, 0.0, 0.62), target=(0.0, 0.0, 0.52), fov=26),
         'detail': dict(pos=(-0.75, 0.95, 0.55), target=(-0.30, 0.0, 0.42), fov=26)}
CLAY_KW = {'wrap': 0.60, 'ambient': 0.44, 'key': 0.60, 'fill': 0.16, 'fill_dir': (0.75, 0.35, 0.15),
           'sky': (0.76, 0.78, 0.86), 'ground': (0.74, 0.68, 0.60), 'ao': 0.60, 'ao_scale': 0.006,
           'ao_radius': 6.0, 'rim': 0.10, 'smooth': 1.2, 'ink': 0.0, 'bg': (0.95, 0.95, 0.94),
           'bg_bottom': (0.89, 0.89, 0.87)}
