# Measure what a brush op actually does to the silhouette, without meshing or rendering.
# NOTE: an op whose (y, z) station is outside the shape has no surface to snap to, so it does
# nothing at all. Place ops inside the silhouette.
# The field is scanned on a slab: for each z, the widest y that still has solid material anywhere along x.
# That is the width the render would show at that height.
# python3 scripts/calib_ops.py [SCENE.py] [z0:z1:label ...]  -> baseline and one op per line
import os, sys, json
import numpy as np
sys.path.insert(0, '/downloads'); sys.path.insert(0, '/downloads/core')
os.chdir('/downloads')
SCENE = sys.argv[1] if len(sys.argv) > 1 else '/downloads/scenes/skull.py'
os.environ.setdefault('STAGE', 'skull')
os.environ.setdefault('BIGPASS', '0')
import importlib.util
spec = importlib.util.spec_from_file_location('probe_scene', SCENE)
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
C21 = M.C21

LO = np.asarray(M.LO, float); HI = np.asarray(M.HI, float)
ZS = np.arange(0.010, 0.175, 0.005)
YS = np.arange(-0.140, 0.1401, 0.0008)
XS = np.arange(-0.130, 0.030, 0.0015)

def width(field, z):
    Y, X = np.meshgrid(YS, XS, indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), np.full(X.size, z)], axis=1)
    d = field(P).reshape(Y.shape)
    solid = (d < 0).any(axis=1)
    if not solid.any(): return 0.0
    # full width, both sides. Doubling the widest half width was wrong: the head is not centred in y,
    # so it reported 213 mm on a 194 mm head.
    y = YS[solid]
    return float((y.max() - y.min()) * 1000)

def band(field, z0, z1):
    return max(width(field, z) for z in ZS if z0 <= z <= z1)

base = M._PASS0
# stations come from the command line as z0:z1:label, so nothing here belongs to one subject
STATIONS = [tuple(a.split(':')) for a in sys.argv[2:]] or [('0.130', '0.150', 'eye'), ('0.100', '0.120', 'cheek'), ('0.020', '0.035', 'jaw')]
def row(field):
    return '  '.join('%s %.1f' % (lab, band(field, float(z0), float(z1))) for z0, z1, lab in STATIONS)
print('baseline  ' + row(base))

def try_op(op, label):
    d = C21.clay_pass(base, np.zeros((1, 3)), {'brush': [op]}, LO, HI)
    f = lambda P: C21.clay_pass(base, P, {'brush': [op]}, LO, HI)
    print('%-28s %s' % (label, row(f)))

for amt in (0.005, 0.010, 0.020):
    try_op({"kind": "cut", "at": [-0.085, 0.088, 0.138], "size": [0.030, 0.034], "axis": "y", "amount": amt, "mirror": True, "snap": {"off": 0.0}},
           'cut y amt %.3f' % amt)
for amt in (0.004, 0.008, 0.012):
    try_op({"kind": "add", "at": [-0.080, 0.055, 0.030], "size": [0.022, 0.028], "axis": "y", "amount": amt, "mirror": True, "snap": {"off": 0.0}},
           'add y amt %.3f (jaw)' % amt)
try_op({"kind": "plane", "normal": [0.0, 1.0, 0.0], "offset": 0.092, "side": 1.0, "bevel": 0.010,
        "gate": {"at": [-0.085, 0.0, 0.118], "size": [0.055, 0.10, 0.062]}, "mirror": True}, 'plane y 0.092 gated')

# a displacement: the surface should move by the number asked for, so 3, 6 and 12 mm give three
# different widths in the ratio of their amounts. The dome add and the cavity do not.
for amt in (-0.003, -0.006, -0.012):
    try_op({"kind": "offset", "at": [-0.060, 0.052, 0.030], "size": [0.020, 0.030], "axis": "y",
            "amount": amt, "mirror": True}, 'offset raise y amt %+.3f (jaw)' % amt)
for amt in (0.003, 0.006, 0.012):
    try_op({"kind": "offset", "at": [-0.085, 0.088, 0.138], "size": [0.030, 0.034], "axis": "y",
            "amount": amt, "mirror": True}, 'offset sink y amt %+.3f (eye)' % amt)
