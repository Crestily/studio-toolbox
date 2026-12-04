"""The horse's head pass, in one command: two junctions, agreed units, one build.

Reports, in this order and before any crease number so the conditions are on the record:
  bone count, the point count handed to the field, Network.build time and mesh() time separately;
then, at the stated cell size, for the head-neck and for the ears separately:
  edges, count over 25 degrees, fraction over 25 degrees, and the peak (peak is a discriminator only).

Targets, stated before the pass: under 0.3 percent of region edges over 25 degrees for each junction.
The box runs back to x 0.70 so its cut face is OUTSIDE the head-neck region - a boundary cut inside the measured
region would count its own rim as crease.

Run: python3 -u core/measure_horse_head.py [h]
"""
import os, sys, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import skin1 as S
import skin_horse as HH

h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.010
b = HH.bones()
print('bones %d' % len(b), flush=True)
t = time.time()
net = S.Network(b, h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap='round', joint_k=HH.JOINT_K)
print('Network.build %.1f s' % (time.time() - t), flush=True)
pose, soles = HH.plant(net)
net.pose(pose)
lo, hi = np.array([0.70, -0.10, 1.30]), np.array([1.24, 0.10, 1.82])
npts = int(np.prod(np.ceil((hi - lo) / h)))
print('head box %s .. %s -> about %d field points at h %.4f' % (lo, hi, npts, h), flush=True)
net.bounds = lambda pad=0.02: (lo, hi)
t = time.time()
V, F = net.mesh()
print('mesh %.1f s, %d verts' % (time.time() - t, len(V)), flush=True)
ang, ca, mid = S.edge_dihedral(V, F)


def rep(name, m):
    c = ca[m]
    print('  %-10s edges %5d  count>25 %4d  frac %5.2f%%  peak %5.1f  (target <0.30%%)'
          % (name, int(m.sum()), int((c > 25).sum()), 100 * np.mean(c > 25), c.max()), flush=True)


rep('head-neck', (mid[:, 0] > 0.85) & (mid[:, 0] < 1.00) & (mid[:, 2] > 1.45) & (mid[:, 2] < 1.75))
rep('ears', (mid[:, 2] > 1.68) & (mid[:, 0] > 0.82))

# The second, independent measure: fold-backs. A topological count (the mesh either folds into itself or it does
# not) rather than an angle, so it does not scale with h the way the deviation metric does. Two numbers per
# junction, because a junction can pass one and fail the other.
def fold(name, m):
    c = ca[m]
    print('  %-10s fold-backs (>150 deg) %4d of %d edges' % (name, int((c > 150).sum()), int(m.sum())), flush=True)


print('fold-backs:', flush=True)
fold('ALL', np.ones(len(ca), bool))
fold('head-neck', (mid[:, 0] > 0.85) & (mid[:, 0] < 1.00) & (mid[:, 2] > 1.45) & (mid[:, 2] < 1.75))
fold('ears', (mid[:, 2] > 1.68) & (mid[:, 0] > 0.82))
fold('jaw', (mid[:, 0] > 0.93) & (mid[:, 0] < 1.10) & (mid[:, 2] < 1.52))
