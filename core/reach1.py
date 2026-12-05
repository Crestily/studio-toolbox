"""REACH, the one knob: does the muzzle fillet act locally or globally? (defect entry 2, head)

WHY. core/blendwho1.py found the jaw<-head joint at rho 54.0 mm with reach = 4.0 x max(rp, rc, rho)
= 0.33 m, and the mask 0.87-1.00 over the WHOLE muzzle. The fillet then adds up to +24 mm of muzzle
width (headblend1). A fillet whose reach exceeds the feature it sits on is a global deformation
wearing a local name. Reach is the only knob here: fillet, h, pose, joint_k and the bone set are held.

PREDICTION, written before running (parent's, 7:31 PM):
  * at reach 1.5 the muzzle width is within a few mm of raw at x 1.10-1.14;
  * at reach 4.0 it reproduces the +20 at x 1.10 and the +24 at x 1.14 of headblend1;
  * the underside stays within 3 mm of raw at EVERY reach.
WHAT MUST NOT MOVE: the underside. If the underside moves with reach, the reading is wrong - the
fillet is not what sets the underside (headblend1: same within 3 mm at every FILLET).
2.5 is a third setting of the same knob, printed to show whether the response is a threshold or a ramp.

COMPARISON DISCIPLINE. Blended is net.field; raw is min(head, jaw) and NOTHING else. net.field also
contains the neck, so stations where the neck reaches (x < 1.02) are skipped: they were VOID in
headblend1 and are not numbers of the same thing.

FIELD is exact at a named point; the extents below are GRID EXTREMES at 2 mm (y) by 1 mm (z) and carry
that resolution, not more.

USAGE  python3 core/reach1.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

H = float(os.environ.get('HH', '0.010'))
REACHES = (1.5, 2.5, 4.0)
XS = np.arange(1.02, 1.181, 0.02)
ys = np.arange(-0.15, 0.15, 0.002); zs = np.arange(1.30, 1.75, 0.001)
Y, Z = np.meshgrid(ys, zs, indexing='ij')
PROBE = np.array([[1.14, 0.045, 1.43]])       # blendwho1: head +5.1, jaw +1.8, blended -14.7 mm


def build(reach):
    net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True, reach=reach)
    pose, soles = HH.plant(net)
    net.pose(pose)
    return net


def joint_line(net, i, j):
    for (a, b, rho, q, reach, gate, bis, rm) in net.joints:
        if {a, b} == {i, j}:
            return rho, q, reach, gate
    return None


print('reach knob on the head; h=%.4f (field is h-independent); FILLET=%.3f' % (H, HH.FILLET))
print('grid y 2 mm, z 1 mm; underside = lowest z with material; width = y extent at that station')
rows = {}
for R in REACHES:
    net = build(R)
    idx = net.index
    i, j = idx['head'], idx['jaw']
    fh, fj = net.fields[i], net.fields[j]
    raw = lambda G: np.minimum(np.asarray(fh(G)).ravel(), np.asarray(fj(G)).ravel())
    jl = joint_line(net, i, j)
    rho, q, reach_m, gate = jl
    # the mask, exactly as Network.field computes it for this one joint
    def mask(P):
        P = np.atleast_2d(P)
        m = np.clip((reach_m - np.linalg.norm(P - q, axis=1)) / max(reach_m * 0.35, 1e-9), 0, 1)
        return (m * m * (3 - 2 * m)) * gate
    d = np.linalg.norm(np.array([[1.14, 0.0, 1.43]]) - q, axis=1)[0]
    print('\n--- reach %.1f : jaw<-head rho %.1f mm, |q->x1.14| %.1f mm, reach %.1f mm (%.3f m), gate %.2f'
          % (R, 1000 * rho, 1000 * d, 1000 * reach_m, reach_m, gate))
    print('    mask at (1.14,0,1.43) = %.3f ; at (1.10,0,1.45) = %.3f'
          % (mask([[1.14, 0.0, 1.43]])[0], mask([[1.10, 0.0, 1.45]])[0]))
    pr = raw(PROBE)[0] * 1000; pb = np.asarray(net.field(PROBE)).ravel()[0] * 1000
    print('    probe (1.14,0.045,1.43): raw %+.1f mm  blended %+.1f mm  (fillet adds %+.1f mm)'
          % (pr, pb, pb - pr))
    tab = []
    for x in XS:
        G = np.c_[np.full(Y.size, x), Y.ravel(), Z.ravel()]
        mr = raw(G) < 0; mb = np.asarray(net.field(G)).ravel() < 0
        zr, zb = 1000 * G[mr, 2].min(), 1000 * G[mb, 2].min()
        wr, wb = 1000 * np.ptp(G[mr, 1]), 1000 * np.ptp(G[mb, 1])
        tab.append((x, zr, wr, zb, wb))
    rows[R] = tab

print('\n x m | RAW  zmin  wid | ' + ' | '.join('reach %.1f zmin  wid  dW' % R for R in REACHES) + ' | underside dZ')
for k, x in enumerate(XS):
    line = '%.2f | %7.1f %5.1f |' % (x, rows[REACHES[0]][k][1], rows[REACHES[0]][k][2])
    dz = []
    for R in REACHES:
        _, zr, wr, zb, wb = rows[R][k]
        line += ' %7.1f %5.1f %+5.1f |' % (zb, wb, wb - wr)
        dz.append(zb - zr)
    print(line + ' ' + ' '.join('%+5.1f' % v for v in dz))

print('\nspread of the underside shift across the two extreme settings (1.5 vs 4.0), per station:')
for k, x in enumerate(XS):
    zr = rows[REACHES[0]][k][1]
    print('  x %.2f  dZ(1.5) %+.1f  dZ(4.0) %+.1f  |difference| %.1f mm'
          % (x, rows[1.5][k][3] - zr, rows[4.0][k][3] - zr, abs(rows[4.0][k][3] - rows[1.5][k][3])))
