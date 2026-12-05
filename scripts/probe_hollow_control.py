# Control: hollow the drum with NO windows, over several inner-ring counts. python3 -u scripts/probe_hollow_control.py K STEP
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
K = int(sys.argv[1]); PLAN_STEP = float(sys.argv[2])
for nvo in (20,):
    Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, nvo, K); solid = B.merge((Vo, Fo))
    for nvv in (8, 18, 30):
        inner = prism(drum_plan(K, WALL), K*DRUM_H + WALL, (K+1)*DRUM_H - WALL, nvv, K)
        sh = B.subtract(solid, inner); si = B.self_intersection_report(sh); ck = B.check(sh)
        print('NO WINDOWS outer rows %d inner rows %2d: duplicates %d nonmanifold %d boundary %d volume %.3f' % (nvo, nvv, si['n_duplicate_faces'], ck['nonmanifold_edges'], ck['boundary_edges'], ck['volume']), flush=True)
