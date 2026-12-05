# Duplicate faces after the hollow, per drum, horizontal vs normal wall.  python3 -u scripts/probe_mode_duplicates.py STEP
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals()); PLAN_STEP = float(sys.argv[1])
for K in range(ND):
    Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 20, K); solid = B.merge((Vo, Fo))
    kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis='plumb', min_gap=min(OPEN[0], OPEN[1]), u_range=(K*DRUM_H, K*DRUM_H+U_SPAN))
    gf = S.face_array(Vo, Fo, side=side_dir(K), spacing=SPACING, **kw); gb = S.face_array(Vo, Fo, side=side_dir(K, 180.0), spacing=SPACING, **kw)
    mats = np.concatenate([gf.mats, gb.mats]); holed = B.subtract(solid, [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats])
    for mode in ('horizontal', 'normal'):
        for nvv in (8, 18, 30):
            sh = B.subtract(holed, inner_prism(K, WALL, nvv, mode)); si = B.self_intersection_report(sh)
            print('drum %d %-10s inner rows %2d: duplicate faces %2d crossing %d' % (K, mode, nvv, si['n_duplicate_faces'], si['n_crossing_pairs']), flush=True)
