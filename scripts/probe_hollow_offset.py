# Same sweep as probe_drum_cutter_offset.py but on the HOLLOW: the inner prism's inset (wall) and its z extents are shifted, counts after the hollow.
# python3 -u scripts/probe_hollow_offset.py K STEP  (sweeps inset delta d_in and z shift d_z)
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
K = int(sys.argv[1]); PLAN_STEP = float(sys.argv[2])
Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 20, K); solid = B.merge((Vo, Fo))
kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis='plumb', min_gap=min(OPEN[0], OPEN[1]), u_range=(K*DRUM_H, K*DRUM_H+U_SPAN))
gf = S.face_array(Vo, Fo, side=side_dir(K), spacing=SPACING, **kw); gb = S.face_array(Vo, Fo, side=side_dir(K, 180.0), spacing=SPACING, **kw)
mats = np.concatenate([gf.mats, gb.mats]); holed = B.subtract(solid, [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats])
print('after openings: duplicates', B.self_intersection_report(holed)['n_duplicate_faces'], flush=True)
for d_in, d_z, nvv in [(0, 0, 18), (0.05, 0, 18), (-0.05, 0, 18), (0.2, 0, 18), (0, 0.05, 18), (0, -0.05, 18), (0, 0.2, 18), (0, 0, 8), (0, 0, 30)]:
    inner = prism(drum_plan(K, WALL + d_in), K*DRUM_H + WALL + d_z, (K+1)*DRUM_H - WALL - d_z, nvv, K)
    sh = B.subtract(holed, inner); si = B.self_intersection_report(sh); ck = B.check(sh)
    print('  inset %+.2f z-shift %+.2f inner rows %2d: duplicates %d nonmanifold %d boundary %d volume %.3f' % (d_in, d_z, nvv, si['n_duplicate_faces'], ck['nonmanifold_edges'], ck['boundary_edges'], ck['volume']), flush=True)
