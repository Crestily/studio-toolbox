# Does a window cutter lying in a wall plane make the duplicate faces? Build ONE drum with the cutters shifted along their own depth axis by DS (m)
# and run the validators after the openings are cut and after the hollowing.   python3 -u scripts/probe_drum_cutter_offset.py K STEP DS [DS ...]
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read(); head = src[:src.index('def build(')]
exec(compile(head, 'tower_head', 'exec'), globals())
K = int(sys.argv[1]); STEP = float(sys.argv[2]); PLAN_STEP = STEP
def go(ds):
    Vo, Fo = prism(drum_plan(K), K * DRUM_H, (K + 1) * DRUM_H, 20, K)
    solid = B.merge((Vo, Fo))
    kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis='plumb', min_gap=min(OPEN[0], OPEN[1]), u_range=(K * DRUM_H, K * DRUM_H + U_SPAN))
    gf = S.face_array(Vo, Fo, side=side_dir(K), spacing=SPACING, **kw); gb = S.face_array(Vo, Fo, side=side_dir(K, 180.0), spacing=SPACING, **kw)
    mats = np.concatenate([gf.mats, gb.mats]); cut = []
    for M in mats:
        Vc = Vb @ M[:3, :3].T + M[:3, 3] + ds * M[:3, 2]              # shift along the cutter's own z (depth axis, the wall normal)
        cut.append((Vc, Fb))
    holed = B.subtract(solid, cut)
    sh = B.subtract(holed, prism(drum_plan(K, WALL), K * DRUM_H + WALL, (K + 1) * DRUM_H - WALL, 18, K))
    for nm, m in (('after openings', holed), ('after hollow', sh)):
        si = B.self_intersection_report(m); ck = B.check(m)
        print('  ds %+.3f %-15s faces %6d nonmanifold edges %d boundary %d duplicate faces %d crossing %d volume %.3f' % (
            ds, nm, len(m[1]), ck['nonmanifold_edges'], ck['boundary_edges'], si['n_duplicate_faces'], si['n_crossing_pairs'], ck['volume']), flush=True)
print('cutter box size', OPEN, 'drum', K, 'plan step', STEP)
for ds in sys.argv[3:]:
    t = time.time(); go(float(ds)); print('   %.0f s' % (time.time() - t), flush=True)
