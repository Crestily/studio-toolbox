# Where do the 2 duplicates of the windowed hollow sit, relative to the window that made them and the inner prism's ring z levels?
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
K = 1; PLAN_STEP = 0.5
Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 20, K); solid = B.merge((Vo, Fo))
kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis='plumb', min_gap=min(OPEN[0], OPEN[1]), u_range=(K*DRUM_H, K*DRUM_H+U_SPAN))
gf = S.face_array(Vo, Fo, side=side_dir(K), spacing=SPACING, **kw); gb = S.face_array(Vo, Fo, side=side_dir(K, 180.0), spacing=SPACING, **kw)
mats = np.concatenate([gf.mats, gb.mats]); pts = np.concatenate([gf.points, gb.points])
holed = B.subtract(solid, [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats])
for nvv in (18, 8):
    sh = B.subtract(holed, prism(drum_plan(K, WALL), K*DRUM_H + WALL, (K+1)*DRUM_H - WALL, nvv, K)); si = B.self_intersection_report(sh)
    print('inner rows', nvv, 'duplicates', si['n_duplicate_faces'], 'at', None if si['duplicate_at'] is None else np.round(si['duplicate_at'], 3))
    if si['duplicate_at'] is not None:
        d = np.array(si['duplicate_at']); j = int(np.argmin(np.linalg.norm(pts - d, axis=1))); M = mats[j]
        loc = M[:3, :3].T @ (d - M[:3, 3])          # dup centroid in the window's own frame: x width, y height, z depth
        print('  nearest window %d centre %s, dup in its frame (w %.3f, h %.3f, depth %.3f); half sizes (%.2f, %.2f, %.2f)' % (j, np.round(pts[j], 3), *loc, *(np.array(OPEN) / 2)))
    zs = K*DRUM_H + WALL + np.linspace(0, DRUM_H - 2*WALL, nvv)
    print('  inner ring z', np.round(zs, 3).tolist()); print('  window rows z', sorted({round(float(z), 3) for z in pts[:, 2]}), 'window z edges', sorted({round(float(z) + s * OPEN[1] / 2, 3) for z in pts[:, 2] for s in (-1, 1)}))
