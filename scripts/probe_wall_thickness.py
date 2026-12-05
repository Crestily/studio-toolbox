# Horizontal wall thickness of a drum: distance from every inner-shell vertex to the outer outline at the same z. python3 scripts/probe_wall_thickness.py K STEP
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
K = int(sys.argv[1]); PLAN_STEP = float(sys.argv[2])
def seg_dist(P, A, B_):
    d = B_ - A; L2 = (d**2).sum(1); t = np.clip(((P[:, None, :] - A) * d).sum(2) / L2, 0, 1)
    return np.linalg.norm(P[:, None, :] - (A + t[..., :, None] * d), axis=2).min(1)
print('drum %d plan step %.2f declared wall %.3f' % (K, PLAN_STEP, WALL))
Vo, _ = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 9, K); no = len(drum_plan(K))
Zs = np.linspace(K*DRUM_H + WALL, (K+1)*DRUM_H - WALL, 9)[::2]   # the rows of a 9-ring inner_prism
for z in Zs:
    o, _ = prism(drum_plan(K), z, z + 1e-6, 2, K); o = o[:no, :2]
    Vi2, _ = inner_prism(K, WALL, 9); zi = np.unique(np.round(Vi2[:, 2], 9)); jj = int(np.argmin(abs(zi - z))); nn = (len(Vi2) - 2) // 9
    i = Vi2[jj * nn:(jj + 1) * nn, :2]; assert abs(Vi2[jj * nn, 2] - z) < 1e-6, 'sampled z %.4f not %.4f' % (Vi2[jj * nn, 2], z)
    d = seg_dist(i, o, np.roll(o, -1, 0))
    c = o.mean(0); ri = np.linalg.norm(i - c, axis=1)
    print('  z %.2f: wall min %.4f max %.4f mean %.4f (declared %.3f); inner point radius from centroid %.2f to %.2f m' % (z, d.min(), d.max(), d.mean(), WALL, ri.min(), ri.max()))
