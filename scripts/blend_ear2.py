import sys, os, time, types
sys.path.insert(0, '../core'); sys.path.append('../scenes'); sys.path.insert(0, '.')
import numpy as np
# load skin_horse WITHOUT its module-level build() (which meshes the whole horse)
src = open('../scenes/skin_horse.py').read()
cut = src.index('_NET, _V, _F, _POSE, _SOLES = build()')
HH = types.ModuleType('skin_horse_lite'); HH.__file__ = '../scenes/skin_horse.py'
sys.modules['skin_horse'] = HH
exec(compile(src[:cut], HH.__file__, 'exec'), HH.__dict__)
print('loaded skin_horse defs (no build)  JOINT_K earR', HH.JOINT_K['earR'], flush=True)
import blend1 as BL, skin1 as S
h = float(os.environ.get('HH', '0.004'))
t0 = time.time()
net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap='round',
                joint_k={**HH.JOINT_K, 'earR': 0.0, 'earL': 0.0})
pose, soles = HH.plant(net); net.pose(pose)
print('network built %.1fs  h %g' % (time.time() - t0, h), flush=True)
A, B = net.fields[net.index['head']], net.fields[net.index['earR']]
box_lo, box_hi = np.array([0.84, 0.0, 1.60]), np.array([1.02, 0.09, 1.84])
for f in (A, B):
    f.bmin = np.maximum(np.asarray(f.bmin, float), box_lo)
    f.bmax = np.minimum(np.asarray(f.bmax, float), box_hi)
print('tangency:', BL.tangency(A, B, h), flush=True)
fs = BL.feature_size(A, B, h)
print('feature size', {k: (round(v, 6) if isinstance(v, float) else v) for k, v in fs.items()}, flush=True)
for r in (0.030, 0.0105):
    for nm, fn in (('curve_check', BL.curve_check), ('blend', BL.blend)):
        try:
            out = fn(A, B, r, h)
            print(nm, 'r', r, 'OK', out[2]['mesh'] if nm == 'blend' else out, flush=True)
        except BL.BlendRefused as e:
            print(nm, 'r', r, 'REFUSED:', e, flush=True)
