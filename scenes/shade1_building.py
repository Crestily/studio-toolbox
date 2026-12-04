"""shade1 adapter for the buildings agent's scenes/bldg1.py: same meshes, colours, materials and
three-quarter view, rendered through core/shade1.py (render2.py contract). Owns no building
geometry - edits to the building belong in bldg1.py and flow through.

Material mapping: their glass is an opaque reflective curtain wall (alpha=1.0, high spec/refl in
core16 terms), so it maps to a low-roughness metal here; matte -> dielectric, metal -> metal.
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
import bldg1
from core12 import mesh_normals

_MAT = {'glass': dict(rough=0.08, metal=0.85),
        'matte': dict(rough=0.65, metal=0.0),
        'metal': dict(rough=0.35, metal=0.50)}

PARTS = []
for name, (v, f) in bldg1.MESHES.items():
    if len(v) == 0:
        continue
    m = _MAT[bldg1.MATERIALS_OF.get(name, 'matte')]
    PARTS.append(dict(verts=np.asarray(v, float), normals=mesh_normals(v, f), faces=np.asarray(f),
                      colors=bldg1.COLORS.get(name, bldg1.DEFAULT_COLOR),
                      rough=m['rough'], metal=m['metal'],
                      spacing=bldg1.SPACING.get(name, 0.45)))

CAM = bldg1.VIEWS['three4']
LIGHTS = [dict(dir=bldg1.LIGHT, color=(1.0, 0.97, 0.92), intensity=1.1, shadow=True),
          dict(dir=(0.70, -0.40, 0.20), color=(0.55, 0.65, 0.85), intensity=0.30, shadow=False)]
ENV = dict(sky=(0.80, 0.82, 0.88), ground=(0.52, 0.52, 0.55), bg=(0.93, 0.94, 0.96), ao_radius=6.0, skyline=0.6)
EXPOSURE = 0.9
