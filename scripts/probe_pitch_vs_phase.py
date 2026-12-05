# Does the welded body's non-manifold count move with the COLUMN PITCH at fixed everything else? The parent's discriminating test, half of it:
# the phase cannot be held fixed as an input because surfpat1.face_array has no column-phase parameter, so this varies the pitch with the same
# grid origin and the same cutter width, and reports the per-drum column counts so a change in the COUNT can be told from a change in POSITION.
# python3 -u scripts/probe_pitch_vs_phase.py
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, formcheck1 as FC
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
PLAN_STEP = 0.50
def one(module):
    meshes = []; cols = []
    for K in range(ND):
        Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 20, K); solid = B.merge((Vo, Fo))
        kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis='plumb', min_gap=min(OPEN[0], OPEN[1]), u_range=(K*DRUM_H, K*DRUM_H+U_SPAN))
        sp = (SPACING[0], module)
        gf = S.face_array(Vo, Fo, side=side_dir(K), spacing=sp, **kw); gb = S.face_array(Vo, Fo, side=side_dir(K, 180.0), spacing=sp, **kw)
        cols.append((len(gf.points) // 2, len(gb.points) // 2))
        mats = np.concatenate([gf.mats, gb.mats]); holed = B.subtract(solid, [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats])
        meshes.append(B.subtract(holed, inner_prism(K, WALL, max(20 - 2, 4))))
    body = meshes[0]
    for m in meshes[1:]: body = B.merge(body, m)
    mm = FC.Mesh(np.asarray(body[0], float), np.asarray(body[1]))
    si = B.self_intersection_report(body)
    return dict(cols=cols, nm=int(mm.n_nonmanifold_edges), dup=si['n_duplicate_faces'], cross=si['n_crossing_pairs'])
for module in (1.95, 2.00, 2.0174, 2.05, 2.10):
    t0 = time.time(); r = one(module)
    print('module %.4f: columns per face %s, total %d | welded non-manifold edges %d | duplicate faces %d | crossing %d  (%.0f s)'
          % (module, r['cols'], sum(a + b for a, b in r['cols']), r['nm'], r['dup'], r['cross'], time.time() - t0), flush=True)
