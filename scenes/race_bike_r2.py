# The race bicycle on render2 (core/shade1): same meshes as race_bike.py, black carbon material channels.
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
import race_bike as B
from core12 import mesh_normals
VIEW = os.environ.get('VIEW', 'side')
CAM = B.VIEWS[VIEW]
# material channels by part: (albedo, rough, metal)
CARBON = ((0.085, 0.085, 0.09), 0.34, 0.0)
RUBBER = ((0.05, 0.05, 0.053), 0.85, 0.0)
STEEL = ((0.62, 0.63, 0.66), 0.30, 1.0)
DARKM = ((0.12, 0.12, 0.13), 0.35, 0.8)
MAT = {'frame': CARBON, 'stem': CARBON, 'bar': CARBON, 'tape': RUBBER, 'hoods': RUBBER, 'levers': ((0.07, 0.07, 0.08), 0.4, 0.2),
       'saddle': ((0.04, 0.04, 0.045), 0.6, 0.0), 'seatclamp': DARKM, 'tires': RUBBER, 'rims': ((0.08, 0.08, 0.085), 0.30, 0.0),
       'hubs': ((0.15, 0.15, 0.16), 0.3, 0.8), 'spokes': ((0.22, 0.22, 0.24), 0.4, 1.0), 'rotors': STEEL, 'calipers': ((0.06, 0.06, 0.065), 0.4, 0.2),
       'chainrings': DARKM, 'cassette': STEEL, 'cranks': CARBON, 'pedals': DARKM, 'chain': ((0.5, 0.5, 0.53), 0.35, 1.0), 'rearder': ((0.07, 0.07, 0.075), 0.35, 0.3),
       'frontder': STEEL, 'hoses': RUBBER, 'axles': STEEL, 'fillets': CARBON}
PARTS = []
# Backdrop workaround: shade1.render paints every non-hit pixel with the albedo of vertex 0 (the bg= argument
# is then never used because col>0 everywhere), so vertex 0 is a single out-of-view point carrying the backdrop tone.
PARTS.append(dict(verts=np.array([[0.0, -60.0, 0.0]]), normals=np.array([[0.0, 1.0, 0.0]]), colors=float(os.environ.get('BGA', 1.05)), rough=0.9, metal=0.0, spacing=0.001))
for k, (v, f) in B.MESHES.items():
    v = np.asarray(v, float); f = np.asarray(f, int)
    if not len(v): continue
    a, r, m = MAT.get(k, CARBON)
    PARTS.append(dict(verts=v, normals=mesh_normals(v, f), colors=a, rough=r, metal=m, spacing=B.SPACING.get(k, 0.0016)))
LIGHTS = [dict(dir=(-0.35, -0.60, 0.72), color=(1.0, 0.98, 0.95), intensity=1.0, shadow=True),
          dict(dir=(0.7, -0.3, 0.35), color=(0.75, 0.8, 0.9), intensity=0.45, shadow=False)]
ENV = dict(sky=(1.1, 1.12, 1.16), ground=(0.9, 0.9, 0.92), ao=0.65, ao_radius=0.02)
EXPOSURE = float(os.environ.get('EXPO', 1.0))
