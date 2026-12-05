"""joincheck1 on the horse jaw/head corner (root via HJAW_ROOTR): flips, folded psi and UNFOLDED nu (outward normals)."""
import sys, os
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH, joincheck1 as J
net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
f = {b.name: g for b, g in zip(net.bones, net.fields)}
for a, b in (('jaw', 'head'), ('head', 'jaw')):
    rows = J.join_report(f[a], f[b], (0.900, 1.050, 1.500, 1.600), [float(x) for x in os.environ.get('GRIDS', '0.005,0.0025').split(',')], 0.160)
    print('   VERDICT', J.classify(rows))
    for q in rows:
        print('%s->%s h %.2f mm valid %d flips %d psi %s nu %s' % (a, b, 1000 * q['h'], q['valid'], q['flips'], q['psi'] and round(q['psi'], 1), q['nu'] and round(q['nu'], 1)), flush=True)
        if q.get('nu_pctl'): print('      nu pctl 5/25/50/75/95 %s frac>120 %s' % (q['nu_pctl'], q['frac_nu_gt120']), flush=True)
