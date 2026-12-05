"""branch1 with leaves: the same branch structure, plus a leaf layer placed by the general rule in engine/leaves.py.

The branch engine is untouched. Leaves are a separate kind in MESHES, so the existing renderer draws them with the same
camera, the same scale and the same clay; nothing here is specific to a tree - the placement takes node positions, paths
and radii, which any branching structure has.
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects'), os.path.join(ROOT, 'engine')]

import branch1_tree as T          # builds the bare tree; its MESHES are the banked p95 geometry
import leaves as L

PER_M = float(os.environ.get('LEAF_PER_M', '20'))
SIZE = float(os.environ.get('LEAF_SIZE', '0.09'))
UPW = float(os.environ.get('LEAF_UP', '0.55'))
OUTW = float(os.environ.get('LEAF_OUT', '0.45'))
DROOP = float(os.environ.get('LEAF_DROOP', '0.25'))
CLUSTER = int(os.environ.get('LEAF_CLUSTER', '3'))
PET = float(os.environ.get('LEAF_PETIOLE', '65'))
SEED = int(os.environ.get('LEAF_SEED', '7'))

_t0 = __import__('time').time()
_V, _F, INFO = L.place_leaves(T.NET, kinds=('twig', 'fine'), per_metre=PER_M, size=SIZE, up_weight=UPW,
                              out_weight=OUTW, droop=DROOP, cluster=CLUSTER, seed=SEED, petiole_deg=PET)
INFO['build_s'] = round(__import__('time').time() - _t0, 2)
NET = T.NET          # WITHOUT THIS THE PER-KIND STROKE FLOOR IS SILENTLY DISABLED: the renderer reads the graph
                      # radius from NET and falls back to 2V/A of the merged mesh (0.0294 m for twigs, 15x their real
                      # 0.0019 m) when it is absent, so the declared 1 px minimum stroke never fires.
MESHES = dict(T.MESHES)
MESHES['leaves'] = (_V, _F)
COLORS = dict(T.COLORS)
COLORS['leaves'] = (0.33, 0.40, 0.20)
DEFAULT_COLOR = T.DEFAULT_COLOR
CLAY_KW = dict(T.CLAY_KW)
LIGHT = T.LIGHT
LEAF_INFO = INFO
print('  LEAVES: %d leaves, %d triangles, %.1f m of shoot walked, size %.3f m, per-metre %.1f, cluster %d, petiole %.0f deg, spacing %.1f mm'
      % (INFO['leaves'], INFO['triangles'], INFO['walked'], SIZE, PER_M, CLUSTER, PET, INFO['spacing_mm']))
print('  LEAF NORMALS: |nz| mean %.3f; elevation percentiles p10/p50/p90 %s deg'
      % (INFO['mean_abs_nz'], INFO['normal_elev_deg']))
