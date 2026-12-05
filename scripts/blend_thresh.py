import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '..'); sys.path.insert(0, '.')
import numpy as np, blend1 as BL, blend_stair as S
from engine.thresholds import REC
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
A, B = S.cyl, S.treads
rows = [(0.021, h), (0.030, h), (0.016, h), (0.020, 0.01), (0.020, 0.02)]
for r, hh in rows:
    try:
        V, F, info = BL.blend(A, B, r, hh); print('r %.4g h %.4g -> BLENDED cap %.5f %s' % (r, hh, info['cap'], info['mesh']), flush=True)
    except BL.BlendRefused as e:
        print('r %.4g h %.4g -> REFUSED: %s' % (r, hh, str(e)[:150]), flush=True)
print(REC.report())
