"""Defect entry 3, the other axis: the mid-leg joint's FORE-AFT width, not its across width.

knob1 measured the knee and the hock ACROSS (y) at a fixed x on the limb axis, and found a local max at the
knee only when the fillet is on (116 mm at the joint against 112 above and 110 below, and the local max
disappears at FILLET 0.0). That is one axis of one joint. A bulb that is a fillet's doing should be a bulb in
BOTH axes, and a bulb that is the sections' doing need not be. This script measures the FORE-AFT width (x) at
the same z stations, on the limb's own axis: the axis y is taken as the centre of the across span measured at
that z, so the two axes are read on the same body and not at a fixed guessed y.

One knob, the same one: FILLET 0.75 (the scene's) against 0.0, which switches the operator to exactly
min(a, b) - the sections' own union with no added material.

PREDICTION, written before the run:
 P1. The fore-aft width at the joint is a LOCAL MAX in z at FILLET 0.75, as the across width is, and the local
     max DISAPPEARS at FILLET 0.0. If it survives at 0.0, the fore-aft bulb is in the sections.
 P2. The fore-aft EXCESS at the joint (0.75 minus 0.0, in mm) is within 30 per cent of the across excess at the
     same z. A fillet is a ball around the corner, so it should add about the same to both axes; a ratio far
     from 1 would say the added material is directional and that the across-width number alone misstates the
     bulb.
 P3. THE FLANKING FORE-AFT WIDTHS 60 mm ABOVE AND BELOW THE JOINT DO NOT MOVE between the two settings, exactly
     as the across ones did not. If a fore-aft number 60 mm away moves, the operator is not local in x either.
 WHAT MUST NOT MOVE: the across widths knob1 already printed (116 at the joint, 112 and 110 on the flanks at
 0.75; the same 112 and 110 at 0.0). They are recomputed here and compared with knob1's, so a disagreement is a
 transcription fault in one of the two files and not a finding.

USAGE  python3 core/knee2.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

YS = np.arange(0.02, 0.3001, 0.002)
XS = np.arange(0.02, 0.7001, 0.002)


def build(fillet):
    net = S.Network(HH.bones(), h=0.010, fillet=fillet, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def span(f, fixed, axis, grid):
    """extent in mm along `axis` at the other two coordinates fixed"""
    if axis == 1:
        G = np.c_[np.full(grid.size, fixed[0]), grid, np.full(grid.size, fixed[2])]
    else:
        G = np.c_[grid, np.full(grid.size, fixed[1]), np.full(grid.size, fixed[2])]
    m = np.asarray(f(G)).ravel() < 0
    if not m.any():
        return np.nan, np.nan
    return 1000 * np.ptp(grid[m]), 0.5 * (grid[m].min() + grid[m].max())   # width mm, centre METRES


print('mid-leg joint, FORE-AFT width (x) against ACROSS width (y), same z stations, same limb; FILLET 0.75 vs 0.0')
for name, x0, z0, z1, zj in (('foreleg / knee', 0.350, 0.70, 1.06, 0.855),
                             ('hindleg / hock', -0.550, 0.58, 0.92, 0.700)):
    print('\n%s   joint z %.3f   (axis x %.3f)' % (name, zj, x0))
    print('   z mm | across 0.75 | across 0.0 | fore-aft 0.75 | fore-aft 0.0 | fa excess | ac excess')
    n75, n00 = build(0.75), build(0.0)
    zs = np.arange(z0, z1 + 1e-9, 0.02)
    A75 = np.zeros(zs.size); A00 = np.zeros(zs.size)
    F75 = np.zeros(zs.size); F00 = np.zeros(zs.size)
    for i, z in enumerate(zs):
        a75, yc75 = span(n75.field, (x0, 0.0, z), 1, YS)
        a00, yc00 = span(n00.field, (x0, 0.0, z), 1, YS)
        A75[i], A00[i] = a75, a00
        F75[i] = span(n75.field, (x0, yc75, z), 0, XS)[0] if np.isfinite(yc75) else np.nan
        F00[i] = span(n00.field, (x0, yc00, z), 0, XS)[0] if np.isfinite(yc00) else np.nan
        print('  %5.0f | %11.1f | %10.1f | %13.1f | %12.1f | %+8.1f | %+8.1f'
              % (1000 * z, a75, a00, F75[i], F00[i], F75[i] - F00[i], a75 - a00))
    k = int(np.argmin(np.abs(zs - zj)))
    up = int(np.argmin(np.abs(zs - (zj + 0.06)))); dn = int(np.argmin(np.abs(zs - (zj - 0.06))))
    print('  at the joint: across %.1f -> %.1f ; fore-aft %.1f -> %.1f'
          % (A75[k], A00[k], F75[k], F00[k]))
    print('  fore-aft local max at 0.75: %s ; at 0.0: %s   (across: %s / %s)'
          % ('yes' if (F75[k] > F75[up] and F75[k] > F75[dn]) else 'no',
             'yes' if (F00[k] > F00[up] and F00[k] > F00[dn]) else 'no',
             'yes' if (A75[k] > A75[up] and A75[k] > A75[dn]) else 'no',
             'yes' if (A00[k] > A00[up] and A00[k] > A00[dn]) else 'no'))
    print('  flanking fore-aft 60 mm above / below: %.1f / %.1f at 0.75 and %.1f / %.1f at 0.0  (must not move)'
          % (F75[up], F75[dn], F00[up], F00[dn]))
    fa = F75[k] - F00[k]; ac = A75[k] - A00[k]
    print('  excess at the joint: fore-aft %+.1f mm, across %+.1f mm, ratio %.2f' % (fa, ac, fa / ac if ac else float('nan')))
