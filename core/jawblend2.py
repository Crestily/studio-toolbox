"""The jaw-to-cheek crease: which jaw-joint radius removes it, at what cost in constructed material.

Shape is FROZEN at HJAW_ROOTR 0.75 (the user's working value). Nothing here touches a section: the only knob is the
fillet radius at the jaw-head joint, which the engine already supports per joint (JOINT_K), so no other agent's blend
changes. The operator is skin1.fillet_union, unchanged.

CREASE BOX (where the mesh actually creases, from edges1): x 0.860-1.000, z 1.470-1.590. Two counts, both on the
h = 0.010 mesh: interior edges over 25 deg (a visible line) and over 40 deg (a hard corner), with the sharpest angle.

COST: the material the blend constructs outside the plain union of head and jaw, max over a grid through the corner.

CONTROLS, and what they are for:
  r = 0.000  plain min at the jaw joint: what the corner is BEFORE any fillet. If this row has fewer creases than the
             filleted rows, the fillet is manufacturing the crease and the answer is not a radius at all.
  r = derived (0.75 x min radii) = 42.4 mm: what is shipping now, and what the user is looking at.

PREDICTION, before the run:
 P1. r = 0 has MORE creases and a sharper one than the filleted rows: the crease is a residue of a fillet whose mask
     fades out, not a crease the fillet introduced.
 P2. The crease count falls as the radius grows, and the cost rises with it. If the count does not fall with radius,
     the crease is not a fillet-radius problem and no radius fixes it.
 P3. The knee of the curve (first radius that reaches 2 creases or fewer) is between 60 and 90 mm, and its cost is
     under 35 mm of added material. If the crease-free radius costs more than that, report the trade rather than take it.

USAGE  HJAW_ROOTR=0.75 python3 core/jawblend2.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

BOX = (0.860, 1.000, 1.470, 1.590)
XS = np.arange(0.880, 1.0101, 0.010); ZS = np.arange(1.490, 1.5801, 0.010)
YS = np.arange(-0.020, 0.1201, 0.010)
GRID = np.array([(x, y, z) for x in XS for y in YS for z in ZS])
print('BODY skin_horse h=0.010 FILLET %.2f MUSCLE %.2f HJAW_ROOTR %.2f | crease box x %.3f-%.3f z %.3f-%.3f'
      % (HH.FILLET, HH.MUSCLE, float(os.environ.get('HJAW_ROOTR', '1.0')), BOX[0], BOX[1], BOX[2], BOX[3]))


def build(r):
    jk = dict(HH.JOINT_K)
    if r is not None:
        jk['jaw'] = r
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=jk, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def creases(net):
    V, F = net.mesh()
    ang, ca, mid = S.edge_dihedral(V, F)
    ca = np.asarray(ca); P = np.asarray(mid)
    box = (P[:, 0] > BOX[0]) & (P[:, 0] < BOX[1]) & (P[:, 2] > BOX[2]) & (P[:, 2] < BOX[3])
    return int((ca[box] > 25).sum()), int((ca[box] > 40).sum()), float(ca[box].max()), P[box], ca[box]


def cost(net):
    f = {b.name: g for b, g in zip(net.bones, net.fields)}
    U = np.minimum(np.asarray(f['head'](GRID)).ravel(), np.asarray(f['jaw'](GRID)).ravel())
    others = np.full(len(GRID), 1e9)
    for b, g in zip(net.bones, net.fields):
        if b.name not in ('head', 'jaw'):
            others = np.minimum(others, np.asarray(g(GRID)).ravel())
    B = np.asarray(net.field(GRID)).ravel()
    near = (np.abs(U) < 0.002) & (others > U + 0.010)
    return (1000 * float(np.max((U - B)[near]))) if near.any() else float('nan'), int(near.sum())


print('\n  jaw joint r | rho mm | creases>25 | creases>40 | sharpest | added material mm')
best = None
for r in (0.0, None, 0.060, 0.080, 0.100, 0.120):
    net = build(r)
    rho = [j[2] for j in net.joints if net.bones[j[1]].name == 'jaw'][0]
    c25, c40, amax, _, _ = creases(net)
    add, npts = cost(net)
    print('  %-11s | %6.1f | %10d | %10d | %6.1f | %6.2f  (%d pts)'
          % ('0.000 ctrl' if r == 0.0 else ('derived' if r is None else '%.3f m' % r), 1000 * rho, c25, c40, amax, add, npts))
    if best is None or (c25, add) < best[0]:
        best = ((c25, add), r, net)
print('\n  the run above is one reading per radius on one mesh size (h=0.010); the counts are integers on that mesh,')
print('  and a crease count on a coarser mesh is not comparable to these.')
if best[2] is not None:
    c25, c40, amax, P, ca = creases(best[2])
    print('  best row: r=%s, %d creases>25, sharpest %.1f deg' % ('derived' if best[1] is None else best[1], c25, amax))
    for p, a in sorted(zip(P[ca > 25], ca[ca > 25]), key=lambda t: -t[1])[:8]:
        print('    (%6.3f, %6.3f, %6.3f)  %5.1f deg' % (p[0], p[1], p[2], a))
