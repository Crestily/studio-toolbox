# Does a brush amount mean a distance? Ask the surface, not the silhouette: probe how far out the
# surface is at one station before and after a single op, and compare with the number asked for.
# A silhouette scan cannot see a local move, because it reports the widest point anywhere along the ray.
# python3 scripts/calib_offset.py [SCENE.py] [STAGE]
import os, sys
import numpy as np
sys.path.insert(0, '/downloads'); sys.path.insert(0, '/downloads/core')
os.chdir('/downloads')
SCENE = sys.argv[1] if len(sys.argv) > 1 else '/downloads/scenes/skull.py'
os.environ.setdefault('STAGE', sys.argv[2] if len(sys.argv) > 2 else 'skull')
import importlib.util
spec = importlib.util.spec_from_file_location('probe_scene', SCENE)
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
C21 = M.C21
from core11 import surface_point

LO = np.asarray(M.LO, float); HI = np.asarray(M.HI, float)
BASE = M._PASS0                       # the scene exposes the mass under its brush ops


def surface(field, axis, u, v, lo=-0.001, hi=0.150):
    return surface_point(field, axis, u, v, lo=lo, hi=hi) * 1000.0


def one(op):
    return lambda P: C21.clay_pass(BASE, P, {'brush': [op]}, LO, HI)


def trial(label, op, axis, u, v):
    f = one(op)
    before, after = surface(BASE, axis, u, v), surface(f, axis, u, v)
    d = after - before
    amt = float(op['amount']) * 1000.0
    print('%-34s asked %+6.1f mm  moved %+6.1f mm  ratio %+5.2f'
          % (label, amt, d, d / amt if amt else 0.0))


print('surface at the eye station, pushing sideways (axis y)')
for amt in (0.003, 0.006, 0.012):
    trial('offset sink %+.0f mm' % (amt * 1000),
          {"kind": "offset", "at": [-0.085, 0.088, 0.138], "size": [0.030, 0.034], "axis": "y",
           "amount": amt}, 'y', -0.085, 0.138)
for amt in (-0.003, -0.006, -0.012):
    trial('offset raise %+.0f mm' % (amt * 1000),
          {"kind": "offset", "at": [-0.060, 0.052, 0.030], "size": [0.020, 0.030], "axis": "y",
           "amount": amt}, 'y', -0.060, 0.030)
print('the old ops on the same station, for comparison')
for amt in (0.003, 0.006, 0.012):
    trial('dome cut %+.0f mm' % (amt * 1000),
          {"kind": "cut", "at": [-0.085, 0.088, 0.138], "size": [0.030, 0.034], "axis": "y",
           "amount": amt}, 'y', -0.085, 0.138)
for amt in (0.004, 0.008, 0.012):
    trial('dome add %+.0f mm' % (amt * 1000),
          {"kind": "add", "at": [-0.060, 0.052, 0.030], "size": [0.020, 0.030], "axis": "y",
           "amount": amt}, 'y', -0.060, 0.030)
