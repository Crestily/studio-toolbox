"""shade1 adapter for the bike agent's scenes/race_bike.py: same meshes, colours and side view,
rendered through core/shade1.py (render2.py contract). Owns no bike geometry - edits to the bike
belong in race_bike.py and flow through.

Material mapping: the scene's MATERIALS_OF (carbon/rubber/metal) becomes rough/metal channels;
carbon stays dark but now reads glossy-black instead of flat clay, metals get real highlights.
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
import race_bike as rb
from core12 import mesh_normals

_MAT = {'carbon': dict(rough=0.38, metal=0.05), 'rubber': dict(rough=0.85, metal=0.0),
        'metal': dict(rough=0.28, metal=0.85)}

PARTS = []
for name, (v, f) in rb.MESHES.items():
    if len(v) == 0:
        continue
    m = _MAT[rb.MATERIALS_OF.get(name, 'carbon')]
    PARTS.append(dict(verts=np.asarray(v, float), normals=mesh_normals(v, f), faces=np.asarray(f),
                      colors=rb.COLORS.get(name, rb.DEFAULT_COLOR),
                      rough=m['rough'], metal=m['metal'],
                      spacing=rb.SPACING.get(name, 0.0016)))

CAM = rb.VIEWS['side']
LIGHTS = [dict(dir=rb.LIGHT, color=(1.0, 0.97, 0.92), intensity=1.1, shadow=True),
          dict(dir=(0.75, 0.35, 0.15), color=(0.55, 0.65, 0.85), intensity=0.30, shadow=False)]
ENV = dict(sky=(0.45, 0.48, 0.56), ground=(0.30, 0.29, 0.27))
EXPOSURE = 0.9
