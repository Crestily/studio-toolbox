"""The prediction-constant sweep: every constant a prediction in this log has NAMED, printed from the code that owns it.

The fifth wrong-number route (logged at 20:43) is a prediction that names a number the code does not produce. This
file is the cure applied once, over the predictions written tonight: it prints, from the code itself, each constant
those predictions named, so the numbers can be compared against the sentences that quoted them.

NOTHING IS COMPARED AUTOMATICALLY. The output is the code's own values; the comparison with the prediction text is
mine and is done in the log entry, because a script that decided whether a prediction "matched" would be a third
place for the number to be wrong.

USAGE  python3 core/constcheck1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
names = {i: n for n, i in net.index.items()}

print('scene globals: FILLET %.3f  MUSCLE %.3f  CAP %r  HORSE_CAP %r' % (HH.FILLET, HH.MUSCLE, HH.HORSE_CAP, HH.HORSE_CAP))
print('JOINT_K: %s' % ', '.join('%s %.4f' % (k, v) for k, v in sorted(HH.JOINT_K.items())))
print('\njoints (rho and reach in mm, k and centre printed because a prediction may name any of them):')
BL = HH.bones()
print('  %-22s | %6s | %7s | %8s | %s' % ('pair', 'rho mm', 'reach mm', 'k (bone)', 'centre (mm)'))
for (i, j, rho, q, reach, gate, bis, rm) in net.joints:
    print('  %-22s | %6.1f | %7.1f | %8.4f | (%.1f, %.1f, %.1f)'
          % ('%s<-%s' % (names[j], names[i]), 1000 * rho, 1000 * reach, (float(BL[j].k) if BL[j].k is not None else float('nan')), 1000 * q[0], 1000 * q[1], 1000 * q[2]))

print('\nthe sections a prediction has quoted, at u = 0 and u = 1 (radius mm, aspect):')
for nm, fn in (('trunk', HH.trunk_section), ('neck', HH.neck_section), ('head', HH.head_section),
               ('jaw', HH.jaw_section), ('tail', HH.tail_section), ('ear', HH.ear_section)):
    for u in (0.0, 1.0):
        r = fn(u)
        print('  %-6s u %.1f: r %.1f mm, aspect %.2f' % (nm, u, 1000 * r[0], r[2]))

co = np.array(HH.LEGS['R']['fore']['coronet'], float); so = np.array(HH.LEGS['R']['fore']['sole'], float)
print('\nhoof: coronet %s -> sole %s = %.1f mm' % (np.round(co, 3), np.round(so, 3), 1000 * np.linalg.norm(co - so)))
print('tail bone: %s' % np.round(BL[[b.name for b in BL].index('tail')].ctrl, 3).tolist())
print('JAW_ROOTX %.4f' % HH.JAW_ROOTX)
