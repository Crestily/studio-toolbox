"""Defect entry 3: THE MID-LEG JOINTS ARE KNOBS. Is the bulb the fillet, or the sections?

Instrument: the limb's width ACROSS (y) at a fixed x on the limb's axis, every 10 mm in z, through the knee
(foreCannonR<-foreArmR, joint at z 0.855, rho 37.5 mm) and the hock (hindCannonR<-hindTibiaR, z 0.700,
rho 36.0 mm). One knob: FILLET 0.75 (the scene's) against 0.0, which switches the operator to exactly
min(a, b) - the sections' own union with no added material. Everything else is held.

WHAT THE SECTIONS SAY, before measuring: foreArm is 84 mm at the shoulder tapering to 50 at the knee;
foreCannon is 50 at the knee tapering to 37 at the fetlock. So the sections alone give 100 mm across at the
knee, 117 mm on the arm above it and 86 mm on the cannon below it. The sections alone therefore do NOT make a
bulb at the knee - the arm above is already wider than the knee.

PREDICTION, written before the run:
 P1. At FILLET 0.75 the knee's width is a LOCAL MAX in z, wider than both the arm 60 mm above and the cannon
     60 mm below, and the excess over the cannon is the fillet's.
 P2. At FILLET 0.0 the knee's width falls to the sections' 100 mm and the local max disappears: the profile
     becomes monotone-ish from the arm down to the cannon. If a local max survives at FILLET 0.0, the bulb is
     in the sections and the fillet is not the cause.
 P3. THE WIDTH 60 mm BELOW THE JOINT (on the cannon) and 60 mm ABOVE IT (on the arm) DOES NOT MOVE between the
     two settings: the fillet's footprint is local, and if a number 60 mm away moves, the operator is not local.
 WHAT MUST NOT MOVE: those two flanking widths, at both joints.

USAGE  python3 core/knob1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

YS = np.arange(0.02, 0.3001, 0.002)


def build(fillet):
    net = S.Network(HH.bones(), h=0.010, fillet=fillet, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def width(net, x, z):
    G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, z)]
    m = np.asarray(net.field(G)).ravel() < 0
    if not m.any():
        return np.nan
    return 1000 * np.ptp(YS[m])


print('limb width across (y) at a fixed x on the axis, mm; one knob: FILLET 0.75 vs 0.0')
for name, x, z0, z1, zj in (('foreleg / knee', 0.350, 0.70, 1.06, 0.855),
                            ('hindleg / hock', -0.550, 0.58, 0.92, 0.700)):
    print('\n%s   joint z %.3f' % (name, zj))
    print('   z mm | FILLET 0.75 | FILLET 0.0 | difference')
    n75, n00 = build(0.75), build(0.0)
    w75 = {}; w00 = {}
    for z in np.arange(z0, z1 + 1e-9, 0.02):
        w75[z] = width(n75, x, z); w00[z] = width(n00, x, z)
        print('  %5.0f | %11.1f | %10.1f | %+9.1f' % (1000 * z, w75[z], w00[z], w75[z] - w00[z]))
    zs = np.array(sorted(w75))
    a75 = np.array([w75[z] for z in zs]); a00 = np.array([w00[z] for z in zs])
    k = int(np.argmin(np.abs(zs - zj)))
    print('  at the joint (z %.0f): %.1f -> %.1f mm   (peak of the 0.75 profile is at z %.0f, %.1f mm)'
          % (1000 * zs[k], a75[k], a00[k], 1000 * zs[int(np.nanargmax(a75))], np.nanmax(a75)))
    up = int(np.argmin(np.abs(zs - (zj + 0.06)))); dn = int(np.argmin(np.abs(zs - (zj - 0.06))))
    print('  flanking widths 60 mm above / below: %.1f / %.1f at 0.75 and %.1f / %.1f at 0.0  (must not move)'
          % (a75[up], a75[dn], a00[up], a00[dn]))
    print('  local max at 0.75: %s ; at 0.0: %s'
          % ('yes' if (a75[k] > a75[up] and a75[k] > a75[dn]) else 'no',
             'yes' if (a00[k] > a00[up] and a00[k] > a00[dn]) else 'no'))
