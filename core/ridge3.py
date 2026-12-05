"""THE RIDGE ACROSS THE THREE ROOT CANDIDATES, one cell size, fraction as the comparator, no length column.

Blending is frozen at the jaw joint's 60 mm for all three, so the only variable is the jaw root: 1.00, 0.75, 0.45.
Same box as ridge2 (x 0.860-1.000, z 1.470-1.590), same cell size h=0.010 for every candidate, so the comparison is not
a resolution comparison. Columns: edges in box (the denominator), over 25 deg (the raw count, quoted only beside its
denominator), the FRACTION (the scale-free comparator), and the sharpest dihedral in the box.

PREDICTION, before the run: the fraction rises as the root shrinks, following the earlier count order (2 / 17 / 21 at
1.00 / 0.75 / 0.45 in a slightly different box). If the fraction does NOT move with the root, the ridge's cause is not
the root and that is the finding.

USAGE  python3 core/ridge3.py
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH
BOX = (0.860, 1.000, 1.470, 1.590)
print('BODY skin_horse h=0.010, jaw joint %.3f frozen | box x %.3f-%.3f z %.3f-%.3f'
      % (HH.JOINT_K['jaw'], *BOX))
print('\n  root | edges in box | over 25 | fraction | sharpest deg')
for root in (1.00, 0.75, 0.45):
    os.environ['HJAW_ROOTR'] = '%.2f' % root
    importlib.reload(HH)
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    V, F = net.mesh(); ang, ca, mid = S.edge_dihedral(V, F)
    ca = np.asarray(ca); P = np.asarray(mid)
    box = (P[:, 0] > BOX[0]) & (P[:, 0] < BOX[1]) & (P[:, 2] > BOX[2]) & (P[:, 2] < BOX[3])
    n = int(box.sum()); k = int((ca[box] > 25).sum())
    print('  %.2f | %12d | %7d | %7.2f%% | %11.1f' % (root, n, k, 100.0 * k / max(n, 1), float(ca[box].max())), flush=True)
