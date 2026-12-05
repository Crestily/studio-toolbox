"""THE RIDGE, COUNTED THE ONLY WAY A COUNT CAN BE COMPARED ACROSS CELL SIZES.

Main's test: the count, not the angle, at two cell sizes. The catch that makes a raw count useless for it: a fixed box
holds about 1/h^2 edges, so twice the resolution roughly quadruples the edges and the same physical ridge presents as
more of them. So this reports, per cell size, the RAW count beside the numbers that can be compared:
  edges in box     every interior edge whose midpoint is in the box - the denominator
  over 25 deg      the raw count, quoted only beside its denominator
  fraction         over 25 as a percentage of edges in box: the scale-free version of the count
  sharpest         the largest dihedral in the box
If the fraction and the ridge length hold while the cell shrinks, the ridge is a real feature of the surface and its
extent is fixed. If they fall with the cell, it is sampling.

PREDICTION: the FRACTION is the comparator, and it either holds across the three cell sizes (a fixed feature) or falls
(a feature that localises as it resolves). The sharpest angle is reported beside it and NOT extrapolated: three cell sizes
can show that the angle rises with refinement and cannot establish a limit. The count x h column that this file first
printed was withdrawn - it is the total length of the flagged edges, not the ridge's extent, and it read non-monotonic
(266, 170, 210 mm) in a table arguing for localisation. A column that contradicts its own label does not ship.

USAGE  HJAW_ROOTR=0.75 python3 core/ridge2.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH
BOX = (0.860, 1.000, 1.470, 1.590)
print('BODY skin_horse root %.2f jaw joint %.3f | box x %.3f-%.3f z %.3f-%.3f'
      % (float(os.environ.get('HJAW_ROOTR', '1.0')), HH.JOINT_K['jaw'], *BOX))
print('\n      h mm | edges in box | over 25 | fraction | sharpest deg')
for h in [float(x) for x in os.environ.get('HS', '0.014,0.010').split(',')]:
    net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    V, F = net.mesh(); ang, ca, mid = S.edge_dihedral(V, F)
    ca = np.asarray(ca); P = np.asarray(mid)
    box = (P[:, 0] > BOX[0]) & (P[:, 0] < BOX[1]) & (P[:, 2] > BOX[2]) & (P[:, 2] < BOX[3])
    n = int(box.sum()); k = int((ca[box] > 25).sum())
    print('  %7.1f | %12d | %7d | %7.2f%% | %11.1f'
          % (1000 * h, n, k, 100.0 * k / max(n, 1), float(ca[box].max()) if n else float('nan')), flush=True)
