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
Vo, _ = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 9, K); Vi, _ = prism(drum_plan(K, WALL), K*DRUM_H + WALL, (K+1)*DRUM_H - WALL, 9, K)
no, ni = len(drum_plan(K)), len(drum_plan(K, WALL))
Zs = np.linspace(K*DRUM_H + WALL, (K+1)*DRUM_H - WALL, 5)
for z in Zs:
    o, _ = prism(drum_plan(K), z, z + 1e-6, 2, K); i, _ = prism(drum_plan(K, WALL), z, z + 1e-6, 2, K)
    o = o[:no, :2]; i = i[:ni, :2]
    d = seg_dist(i, o, np.roll(o, -1, 0))
    c = o.mean(0); ri = np.linalg.norm(i - c, axis=1)
    print('  z %.2f: wall min %.4f max %.4f mean %.4f (declared %.3f); inner point radius from centroid %.2f to %.2f m' % (z, d.min(), d.max(), d.mean(), WALL, ri.min(), ri.max()))
