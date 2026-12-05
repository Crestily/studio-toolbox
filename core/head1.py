"""Defect entry 2, claims (a) and (b), measured on the top line and at the tip.

The head's state note (LOG, 20:10) records three confirmed claims: (a) the poll is a convex bulge that rises above
the neck line and falls steeply to the face, (b) the muzzle ends in a blunt rounded block, (c) the lower jaw does not
read as a form. (c) has since been measured (jawroot1/2: the root's section is too big, HJAW_ROOTR is a rho knob).
(a) and (b) have been inspected in a render and never measured. This script measures both on the MIDLINE PROFILE at
y = 0: the top line zmax(x) and the bottom line zmin(x), every 5 mm in x from 0.850 to 1.400, at FILLET 0.75 and at
FILLET 0.0, grid 2 mm in z. Window printed beside every number; h = 0.010.

PREDICTION, written before the run:
 P1. The top line peaks between x 0.900 and 1.000 at least 15 mm ABOVE the neck's top line at x 0.850, and the fall
     from that peak to the face reaches the peak's own height minus 15 mm within 100 mm of x. If the peak sits within
     15 mm of the neck line, claim (a) is refuted: there is no bulge above the neck line to explain.
 P2. At FILLET 0.0 the peak DROPS by at least 10 mm. If it does not move, the bulge is the head bone's own section
     (dep at u = 0) and the fix is the section, not the blend - which changes which knob the entry points at.
 P3. The muzzle's tip is a flat cap, not a rounded nose: over the last 20 mm of x before the tip the top line falls
     by under 5 mm, and the tip's x agrees between the two settings to within 1 mm (the cap is not a joint).
 WHAT MUST NOT MOVE: the tip's x between the two settings (P3), and the muzzle's half-height at x = tip - 60 mm,
     which is outside the head<-neck fillet's reach and is the control.

USAGE  python3 core/head1.py
"""
import sys, time
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

X0, X1, DX = 0.850, 1.400, 0.005
Z0, Z1, DZ = 1.150, 1.800, 0.002
XS = np.arange(X0, X1 + 1e-9, DX); ZS = np.arange(Z0, Z1 + 1e-9, DZ)
X, Z = np.meshgrid(XS, ZS, indexing='ij')
G = np.c_[X.ravel(), np.zeros(X.size), Z.ravel()]
print('WINDOW x %.3f-%.3f m (%d stations, %.0f mm) | z %.3f-%.3f m (%d levels, %.0f mm) | y = 0 | h 0.010'
      % (X0, X1, XS.size, 1000 * DX, Z0, Z1, ZS.size, 1000 * DZ))


def profile(fillet):
    t = time.time()
    net = S.Network(HH.bones(), h=0.010, fillet=fillet, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
    bot = np.where(m.any(1), ZS[np.argmax(m, 1)], np.nan)
    top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
    print('  built + scanned FILLET %.2f in %.0f s' % (fillet, time.time() - t))
    return top, bot


top75, bot75 = profile(0.75)
top00, bot00 = profile(0.00)
print('\n  x mm | top 0.75 | top 0.00 | d top | bot 0.75 | bot 0.00')
for i in range(0, XS.size, 10):
    print('  %5.0f | %8.1f | %8.1f | %+5.1f | %8.1f | %8.1f'
          % (1000 * XS[i], 1000 * top75[i], 1000 * top00[i], 1000 * (top75[i] - top00[i]),
             1000 * bot75[i], 1000 * bot00[i]))


def report(top, bot, tag):
    neck = top[0]
    band = (XS >= 0.900) & (XS <= 1.000)
    i = int(np.nanargmax(np.where(band, top, np.nan)))
    pk = top[i]
    below = np.where(XS > XS[i] + 0.100, top, np.nan)
    print('  %s: neck line at x 0.850 = %.1f mm; peak %.1f at x %.3f (%.1f above the neck line)'
          % (tag, 1000 * neck, 1000 * pk, XS[i], 1000 * (pk - neck)))
    j = np.where(np.isfinite(below) & (below <= pk - 0.015))[0]
    print('     peak - 15 mm reached %s' % (('at x %.3f, %.0f mm past the peak' % (XS[j[0]], 1000 * (XS[j[0]] - XS[i]))) if j.size else 'NOWHERE before x 1.400'))
    tip_i = int(np.nanmax(np.where(np.isfinite(top), np.arange(XS.size), -1)))
    tip = XS[tip_i]
    k20 = int(round(0.020 / DX))
    print('     tip x %.3f (top %.1f mm) | top 20 mm behind tip %.1f mm -> fall %.1f mm over the last 20 mm'
          % (tip, 1000 * top[tip_i], 1000 * top[tip_i - k20], 1000 * (top[tip_i - k20] - top[tip_i])))
    hh = int(round(0.060 / DX))
    print('     half-height at tip-60 mm = %.1f mm (control)' % (1000 * 0.5 * (top[tip_i - hh] - bot[tip_i - hh])))
    return pk, neck, tip, top[tip_i - k20] - top[tip_i], 0.5 * (top[tip_i - hh] - bot[tip_i - hh])


print('\nRESULT')
p75 = report(top75, bot75, 'FILLET 0.75')
p00 = report(top00, bot00, 'FILLET 0.00')
print('  P1 peak %.1f mm above neck (asks >= 15): %s' % (1000 * (p75[0] - p75[1]), 'HOLDS' if (p75[0] - p75[1]) >= 0.015 else 'REFUTED'))
print('  P2 peak drops %.1f mm at FILLET 0.0 (asks >= 10): %s' % (1000 * (p75[0] - p00[0]), 'HOLDS' if (p75[0] - p00[0]) >= 0.010 else 'REFUTED'))
print('  P3 tip fall over the last 20 mm %.1f mm (asks < 5): %s ; tip x agrees to %.1f mm (asks <= 1.0): %s'
      % (1000 * p75[3], 'HOLDS' if p75[3] < 0.005 else 'REFUTED', 1000 * abs(p75[2] - p00[2]),
         'HOLDS' if abs(p75[2] - p00[2]) <= 0.001 else 'REFUTED'))
print('  CONTROL half-height at tip-60 mm: %.1f (0.75) vs %.1f (0.00) mm' % (1000 * p75[4], 1000 * p00[4]))
