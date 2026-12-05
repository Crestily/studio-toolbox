"""WHAT THE RESIDUAL RIDGE AT THE JAW'S REAR UNDERSIDE ACTUALLY IS.

Main's question, in two halves that are different faults: is the ridge a crease between two analytic surfaces that meet
at 50 degrees, or is it the fillet's MASK reaching zero mid-surface? Only the second is a gating question, and if the mask
is still large at the ridge then a gating change would be a guess. So measure both at the ridge itself.

METHOD. Take the sharpest interior edges of the h=0.010 mesh in the jaw-root box, and at each one report:
  mask      the jaw joint's own mask value at that point, recomputed exactly as skin1.Network.field does it (smoothstep
            of (reach - |P-q|) / (reach*0.35), times the joint's gate, times the crook-side term when the joint is chain)
  |P-q|     distance from the joint centre, against the joint's reach
  raw       the angle between the two RAW surfaces' normals at that point - the crease the surfaces themselves make
  fillet    whether the fillet arc is active there at all (mask above a tenth)
Then one profile ACROSS the ridge at the sharpest point: march y in 2 mm steps, find the blended surface, and print mask,
raw angle and the turn between successive surface normals - the local curvature the eye sees as a line.

PREDICTION, before the run: the raw angle at the ridge is SMALL (under 15 deg) and the mask there is SMALL (under 0.2).
Both together mean the ridge is neither an analytic crease nor a live fillet: it is the fade of the mask, i.e. the
fillet's material ending across a surface that the two raw fields made nearly tangent - which IS the gating question. If
instead the raw angle reads near 50 deg, the ridge is the surfaces' own crease and no amount of fillet reach removes it
without changing the shape, which is the user's call and not this run's.

USAGE  HJAW_ROOTR=0.75 python3 core/ridge1.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH
BOX = (0.860, 1.000, 1.470, 1.590)
h = float(os.environ.get('HH', '0.010'))
net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
print('BODY skin_horse h=%.3f root %.2f jaw joint %.3f' % (h, float(os.environ.get('HJAW_ROOTR', '1.0')), HH.JOINT_K['jaw']))
V, F = net.mesh(); ang, ca, mid = S.edge_dihedral(V, F)
ca = np.asarray(ca); P = np.asarray(mid)
box = (P[:, 0] > BOX[0]) & (P[:, 0] < BOX[1]) & (P[:, 2] > BOX[2]) & (P[:, 2] < BOX[3])
idx = np.argsort(-np.where(box, ca, -1))[:10]
jj = [j for j in net.joints if net.bones[j[1]].name == 'jaw'][0]
_i, _j, rho, q, reach, gate, bis, rm = jj
f = {b.name: g for b, g in zip(net.bones, net.fields)}
head_f, jaw_f = f['head'], f['jaw']


def mask(PP):
    m = S._smoothstep((reach - np.linalg.norm(PP - q, axis=1)) / max(reach * 0.35, 1e-9)) * gate
    if bis is not None:
        m = m * S._smoothstep(((PP - q) @ bis) / max(0.6 * rm, 1e-9) + 0.5)
    return m


def grad(g, PP, eps=2e-4):
    o = np.zeros_like(PP)
    for k in range(3):
        d = np.zeros(3); d[k] = eps
        o[:, k] = (np.asarray(g(PP + d)).ravel() - np.asarray(g(PP - d)).ravel()) / (2 * eps)
    return o


PR = P[idx]
gh = grad(head_f, PR); gj = grad(jaw_f, PR)
raw = np.degrees(np.arccos(np.clip(np.abs(np.sum(gh * gj, 1)) / np.maximum(np.linalg.norm(gh, axis=1) * np.linalg.norm(gj, axis=1), 1e-12), -1, 1)))
mm = mask(PR); dd = np.linalg.norm(PR - q, axis=1)
print('  jaw joint: rho %.1f mm, reach %.1f mm, gate %.1f, centre (%6.3f, %6.3f, %6.3f)'
      % (1000 * rho, 1000 * reach, gate, q[0], q[1], q[2]))
print('\n  sharpest edges in the box: position, mesh dihedral, mask, |P-q|/reach, raw angle between the two surfaces')
for n, (p, a, m, r, w) in enumerate(zip(PR, ca[idx], mm, dd, raw)):
    print('  %2d (%6.3f, %6.3f, %6.3f)  %5.1f deg  mask %.3f  %.2f of reach  raw %5.1f deg' % (n, p[0], p[1], p[2], a, m, r / reach, w))
print('\n  mask at the ridge: median %.3f, max %.3f; raw angle there: median %.1f, max %.1f deg'
      % (np.median(mm), mm.max(), np.median(raw), raw.max()))

# one profile across the ridge at the sharpest point: march y, find the blended surface, report mask and the turn
p0 = PR[0]
print('\n  profile across the ridge at (x %6.3f, z %6.3f), marching y:' % (p0[0], p0[2]))
ys = np.arange(p0[1] - 0.030, p0[1] + 0.0301, 0.004)
G = np.c_[np.full(len(ys), p0[0]), ys, np.full(len(ys), p0[2])]
lo = np.zeros(len(G)); hi = np.full(len(G), 0.200)
for _ in range(50):
    md = 0.5 * (lo + hi)
    v = np.asarray(net.field(np.c_[G[:, 0], md, G[:, 2]])).ravel()
    ins = v < 0
    lo = np.where(ins, md, lo); hi = np.where(ins, hi, md)
ysurf = 0.5 * (lo + hi)
Ps = np.c_[G[:, 0], ysurf, G[:, 2]]
gn = grad(net.field, Ps)
gn = gn / np.maximum(np.linalg.norm(gn, axis=1), 1e-12)[:, None]
turn = np.degrees(np.arccos(np.clip(np.sum(gn[1:] * gn[:-1], 1), -1, 1)))
ms = mask(Ps)
print('       y      surface y   mask    turn to next step')
for k in range(len(ys)):
    t = '%5.2f deg' % turn[k] if k < len(turn) else '   -'
    print('   %6.3f   %8.3f   %.3f   %s' % (ys[k], ysurf[k], ms[k], t))
print('\n  the profile\'s sharpest turn %.2f deg over a %.1f mm step, where the mask reads %.3f'
      % (turn.max(), 1000 * 0.004, ms[int(np.argmax(turn))]))
