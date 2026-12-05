# Build ONE drum in the given wall mode and print the two jamb readings of every opening separately. python3 -u scripts/probe_jamb_split.py K STEP MODE
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, depth1 as D
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
K = int(sys.argv[1]); PLAN_STEP = float(sys.argv[2]); MODE = sys.argv[3]
Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 20, K); solid = B.merge((Vo, Fo))
kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis='plumb', min_gap=min(OPEN[0], OPEN[1]), u_range=(K*DRUM_H, K*DRUM_H+U_SPAN))
gf = S.face_array(Vo, Fo, side=side_dir(K), spacing=SPACING, **kw); gb = S.face_array(Vo, Fo, side=side_dir(K, 180.0), spacing=SPACING, **kw)
mats = np.concatenate([gf.mats, gb.mats]); holed = B.subtract(solid, [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats])
sh = B.subtract(holed, inner_prism(K, WALL, 18, MODE))
res = D.opening_depths(sh[0], sh[1], mats, (OPEN[0], OPEN[1]))
Lj = np.array([r['jambs'][0] if len(r['jambs']) == 2 else np.nan for r in res]); Rj = np.array([r['jambs'][1] if len(r['jambs']) == 2 else np.nan for r in res])
print('drum %d mode %s: %d openings' % (K, MODE, len(res)))
print('  left jamb  %.3f to %.3f   right jamb %.3f to %.3f   |L-R| max %.3f median %.3f   merged wall %.3f to %.3f' % (np.nanmin(Lj), np.nanmax(Lj), np.nanmin(Rj), np.nanmax(Rj), np.nanmax(abs(Lj-Rj)), np.nanmedian(abs(Lj-Rj)), min(r['wall'] for r in res), max(r['wall'] for r in res)))
for i in np.argsort(-np.nan_to_num(abs(Lj - Rj)))[:4]:
    print('   opening %2d (%s row %d): L %.3f R %.3f lean %.1f deg  (point %s)' % (i, 'near' if i < len(gf.points) else 'far', 0, Lj[i], Rj[i], res[i]['lean_deg'], np.round(mats[i][:3, 3], 2)))
print('  wall measured:', wall_range(K, 5, MODE))
