"""Confirm the jaw-joint radius candidate against the shipped radius, at two mesh sizes, and price it inside the corner.

jawblend2 read: plain min 27 edges>25 deg / 7 >40 / sharpest 63.6; shipped 42.4 mm 31 / 3 / 52.0; 60 mm 17 / 0 / 37.8;
80 mm 7 / 1 / 176.9 deg - a FOLD, so 80 is past the operator's useful range at this shape and is out.

So the candidate is 60 mm. This run answers the two things jawblend2 could not:
 (1) is 17/0/37.8 an artefact of one mesh? repeat at h=0.014 for the candidate, and quote the shipped radius at h=0.010.
 (2) what does the extra radius COST at the corner? jawblend2's cost number was 29.28 mm at r = 0, 42.4 and 60 alike,
     which means it was reading material from outside this joint and says nothing about the jaw. Price the constructed
     material INSIDE the crease box only, and print both rows on the same box so the difference is the radius's.

PREDICTION: the candidate's count at h=0.014 is within +-6 of its count at h=0.010 and stays at 0 edges over 40 deg.
If the two mesh sizes disagree by more than that, the count is a mesh property and neither number is evidence.

USAGE  HJAW_ROOTR=0.75 python3 core/jawblend3.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH
BOX = (0.860, 1.000, 1.470, 1.590)
G2 = np.array([(x, y, z) for x in np.arange(0.880, 1.0101, 0.010) for y in np.arange(-0.020, 0.1201, 0.010)
               for z in np.arange(1.490, 1.5801, 0.010)])
print('BODY skin_horse FILLET %.2f MUSCLE %.2f HJAW_ROOTR %.2f' % (HH.FILLET, HH.MUSCLE, float(os.environ.get('HJAW_ROOTR', '1.0'))))


def run(r, h):
    jk = dict(HH.JOINT_K)
    if r is not None:
        jk['jaw'] = r
    net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=jk, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    V, F = net.mesh()
    ang, ca, mid = S.edge_dihedral(V, F)
    ca = np.asarray(ca); P = np.asarray(mid)
    box = (P[:, 0] > BOX[0]) & (P[:, 0] < BOX[1]) & (P[:, 2] > BOX[2]) & (P[:, 2] < BOX[3])
    f = {b.name: g for b, g in zip(net.bones, net.fields)}
    inb = (G2[:, 0] > BOX[0]) & (G2[:, 0] < BOX[1]) & (G2[:, 2] > BOX[2]) & (G2[:, 2] < BOX[3])
    Pg = G2[inb]
    U = np.minimum(np.asarray(f['head'](Pg)).ravel(), np.asarray(f['jaw'](Pg)).ravel())
    others = np.full(len(Pg), 1e9)
    for b, g in zip(net.bones, net.fields):
        if b.name not in ('head', 'jaw'):
            others = np.minimum(others, np.asarray(g(Pg)).ravel())
    B = np.asarray(net.field(Pg)).ravel()
    near = (np.abs(U) < 0.002) & (others > U + 0.010)
    add = 1000 * float(np.max((U - B)[near])) if near.any() else float('nan')
    rho = [j[2] for j in net.joints if net.bones[j[1]].name == 'jaw'][0]
    print('  r %-8s h=%.3f | rho %5.1f mm | >25: %3d | >40: %3d | sharpest %6.1f deg | added in box %6.2f mm (%d pts)'
          % ('derived' if r is None else '%.3f m' % r, h, 1000 * rho, int((ca[box] > 25).sum()), int((ca[box] > 40).sum()),
             float(ca[box].max()), add, int(near.sum())))
    sys.stdout.flush()


run(None, 0.010)
run(0.060, 0.010)
run(0.060, 0.014)
