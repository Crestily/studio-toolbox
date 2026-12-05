"""Entry 1, the three-step test: where does the hoof's volume go?

The log says the scene's hoof_section promises about 130 x 150 mm at the height where the field finds 18 x 115 mm,
a factor of seven, and that the hoof is "lost between its section and its surface". This is the test written there:
the SAME POSE, three fields, one thing changing between them.

  1. the hoof bone's own RAW field - the capped bone alone, no parent, no blend;
  2. min(pastern, hoof) - the parent present, blend off (a union can only add material);
  3. the full field - every bone, the fillet, the muscle masses, the caps.

MAIN'S QUESTION, which this run exists to answer: is hoof_section a TOOLBOX PRIMITIVE that fails to bind to the
surface (then every body built with this tool is affected and the builder hears tonight), or a SCENE VALUE the field
never reads (then it is documentation that drifted and only this horse is affected)? The discriminator: if step 1
already reads 18 x 115, the section never had a route into the volume; if step 1 reads near 130 x 150 and step 3
collapses it, the stage that collapses it is named and it is a toolbox stage.

PREDICTION, written before the run:
 P1. Step 1 reads roughly the section's promise at z = 10 mm: at least 100 mm fore-aft and at least 120 mm across.
     The section is 96 x 107 mm at the coronet growing to 134 x 150 at the sole, so at 10 mm above the ground the
     bone should be near its widest.
 P2. Step 2 is no smaller than step 1 in either direction: a union of two solids cannot remove material.
 P3. Step 3 reads the 18 x 115 mm already in the log, so the collapse happens after the raw fields - in the blend,
     the muscle masses, or a cap that eats the volume rather than adding it.
 WHAT MUST NOT MOVE: the hoof's raw field is raw and cannot move with any blend knob; steps 1 and 2 must agree with
 each other and with the section, and only step 3 may differ.

USAGE  python3 core/hoof1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

Z = 0.010            # the height the log measured at
XC = 0.436           # the posed front-right contact cluster, from the log: never a ctrl point
YC = 0.140
XS = np.arange(0.150, 0.7001, 0.001)   # extended: the first run's 147 mm was CLIPPED at 300 mm
YS = np.arange(0.000, 0.3001, 0.001)

net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
i = net.index['foreHoofR']; p = net.index['forePasternR']
fh, fp = net.fields[i], net.fields[p]


def ext(f, axis):
    if axis == 'x':
        G = np.c_[XS, np.full(XS.size, YC), np.full(XS.size, Z)]
        m = np.asarray(f(G)).ravel() < 0
        return (1000 * np.ptp(XS[m]), 1000 * XS[m].min(), 1000 * XS[m].max(), int(m.sum())) if m.any() else (np.nan,) * 3 + (0,)
    G = np.c_[np.full(YS.size, XC), YS, np.full(YS.size, Z)]
    m = np.asarray(f(G)).ravel() < 0
    return (1000 * np.ptp(YS[m]), 1000 * YS[m].min(), 1000 * YS[m].max(), int(m.sum())) if m.any() else (np.nan,) * 3 + (0,)


def union(Q):
    return np.minimum(np.asarray(fh(Q)).ravel(), np.asarray(fp(Q)).ravel())

print('THE HOOF AT z = %.0f mm: fore-aft (x) at y %.0f mm, across (y) at x %.0f mm; three fields, one pose' % (1000 * Z, 1000 * YC, 1000 * XC))
print('  %-34s | fore-aft mm | across mm' % 'field')
for tag, f in (('1 hoof bone alone (RAW)', fh), ('2 min(pastern, hoof) (blend off)', union), ('3 the full field', net.field)):
    ex = ext(f, 'x'); ey = ext(f, 'y')
    print('  %-34s | %11.1f | %9.1f' % (tag, ex[0], ey[0]))
print('\n  fore-aft at several y (the log found 18 mm at z 10; this finds where that could be):')
for y in (0.100, 0.120, 0.140, 0.160, 0.180, 0.200):
    G = np.c_[XS, np.full(XS.size, y), np.full(XS.size, Z)]
    m = np.asarray(fh(G)).ravel() < 0
    print('   y %.0f mm: %s' % (1000 * y, ('%.1f mm (x %.1f..%.1f)' % (1000 * np.ptp(XS[m]), 1000 * XS[m].min(), 1000 * XS[m].max())) if m.any() else 'no material'))

print('\n  spans: step 1 x %.1f..%.1f (%d samples), y %.1f..%.1f ; step 3 x %.1f..%.1f, y %.1f..%.1f'
      % (ext(fh, 'x')[1], ext(fh, 'x')[2], ext(fh, 'x')[3], ext(fh, 'y')[1], ext(fh, 'y')[2],
         ext(net.field, 'x')[1], ext(net.field, 'x')[2], ext(net.field, 'y')[1], ext(net.field, 'y')[2]))
print('  the scene section at u = 0 / 1: %s' % [(round(1000 * r[0], 1), round(1000 * r[1], 1)) for r in (HH.hoof_section(0.0), HH.hoof_section(1.0))])
