# Measure what a brush op actually does to the silhouette, without meshing or rendering.
# The field is scanned on a slab: for each z, the widest y that still has solid material anywhere along x.
# That is the width the render would show at that height.
# python3 scripts/calib_ops.py            -> baseline and one op per line
import os, sys, json
import numpy as np
sys.path.insert(0, '/downloads'); sys.path.insert(0, '/downloads/core')
os.chdir('/downloads')
os.environ['BIGPASS'] = '0'
import importlib.util
spec = importlib.util.spec_from_file_location('skullscene', '/downloads/scenes/skull.py')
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
print('baseline  eye %.1f  cheek %.1f  jaw %.1f' % (band(base, 0.130, 0.150), band(base, 0.100, 0.120), band(base, 0.020, 0.035)))

def try_op(op, label):
    d = C21.clay_pass(base, np.zeros((1, 3)), {'brush': [op]}, LO, HI)
    f = lambda P: C21.clay_pass(base, P, {'brush': [op]}, LO, HI)
    print('%-28s eye %.1f  cheek %.1f  jaw %.1f' % (label, band(f, 0.130, 0.150), band(f, 0.100, 0.120), band(f, 0.020, 0.035)))

for amt in (0.005, 0.010, 0.020):
    try_op({"kind": "cut", "at": [-0.085, 0.100, 0.138], "size": [0.030, 0.034], "axis": "y", "amount": amt, "mirror": True, "snap": {"off": 0.0}},
           'cut y amt %.3f' % amt)
for amt in (0.004, 0.008, 0.012):
    try_op({"kind": "add", "at": [-0.080, 0.055, 0.030], "size": [0.022, 0.028], "axis": "y", "amount": amt, "mirror": True, "snap": {"off": 0.0}},
           'add y amt %.3f (jaw)' % amt)
try_op({"kind": "plane", "normal": [0.0, 1.0, 0.0], "offset": 0.092, "side": 1.0, "bevel": 0.010,
        "gate": {"at": [-0.085, 0.0, 0.118], "size": [0.055, 0.10, 0.062]}, "mirror": True}, 'plane y 0.092 gated')
