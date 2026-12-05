"""THE PREDICTION FOR THE NASOFRONTAL STOP - written, pushed, and NOT APPLIED. The scene is unchanged at this commit.

Main agent, 21:36: "AUTHORISED: write the prediction. Do NOT change the scene tonight... Say plainly in the log that the
scene is unchanged at this commit so nothing downstream reads a prediction as a change."

WHY THIS CHANGE AND NOT ANOTHER. Entry 2 (b), as it now stands: on a horse the stop is a SKELETAL BOUNDARY - the
nasofrontal suture, located in life from a palpable landmark - and the literature measures the head by dividing it there
into a cranial and a nasal length (Evans & McGreevy 2006, Anat Histol Embryol 35(4):221-227). This head is ONE bone
with ONE swept section, so it has no suture, no landmark and no station at which a stop could live: its top line's
slope rises monotonically to a single maximum at x 1.115 and settles ABOVE the forehead's own slope forward of it
(0.49 forehead, 1.27 forward). No collar, fillet or reach can change that - it is a property of the section.

THE CHANGE, exactly as it would be made (a scene change, in scenes/skin_horse.py, head_section only):
  A new term in dep(u) forward of the stop station: dep -= A * max(0, u - U0) / (1 - U0), with U0 the stop's parameter
  and A a depth in metres. U0 comes from the bone's own arc length: the head path runs (0.900, 1.660) -> (0.990, 1.632)
  -> (1.085, 1.525) -> (1.190, 1.418), so x 1.085 is the third node and sits at u = 2/3; the station x 1.08-1.12 is
  therefore u about 0.66-0.74, and U0 = 0.70 is the first setting to try. A is a taper, not a notch: a NOTCH would add
  a local dip and leave the muzzle steeper than the forehead, which the instrument below would still call NO STOP, and
  that is a prediction worth stating because it is the change a render-driven eye would reach for first.

PREDICTION, written before the change is made:
 P1. The stop detector (core/head8.py, validated on synthetic profiles: fires at the knee of a profile whose muzzle is
     flatter than its forehead, silent on a wedge) FIRES on the changed body, with stop_x between x 1.080 and 1.130.
 P2. The forward plateau's mean slope falls from 1.27 to 0.19 or below (the forehead's 0.49 minus the 0.3 margin), i.e.
     the muzzle becomes FLATTER than the forehead rather than steeper.
 P3. A NOTCH-ONLY variant (a dip with no change of taper) does NOT fire the detector, and this is predicted in the same
     breath so that a notch cannot later be reported as a stop.
 WHAT MUST NOT MOVE, and these are the controls the change will be judged by:
     poll top at x 0.900 = 1792.0 mm; jaw underside at x 1.150 = 1368.0 mm; the muzzle's tip at x 1.235 (top 1442.0 mm);
     the head's half-width at x 1.100; and the whole-body mesh hash, which WILL change and must be re-baselined rather
     than quietly accepted.
 WHAT WOULD REFUTE THE WHOLE APPROACH: if the detector cannot be made to fire without moving the poll or the jaw's
     underside, then a stop and the present skull are not compatible in one section, and the honest answer is that this
     head cannot have a stop without a second bone - which is a structural finding, not a failure.

THIS FILE APPLIES NOTHING. It re-measures the baseline with the validated detector so the numbers above are printed
beside the prediction they will be judged against.

USAGE  python3 core/nasofrontal1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S
from head8 import detect

print('BASELINE, unchanged scene (HCOLLAR_D 0.040, HCOLLAR_UP 1.0, FILLET 0.75, h = 0.010)')
XS = np.arange(0.850, 1.2501, 0.005); ZS = np.arange(1.150, 1.8001, 0.002)
X, Z = np.meshgrid(XS, ZS, indexing='ij'); G = np.c_[X.ravel(), np.zeros(X.size), Z.ravel()]
net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
bot = np.where(m.any(1), ZS[np.argmax(m, 1)], np.nan)
r = detect(XS, top, fore=(1.000, 1.060))
at = lambda a: 1000 * a[int(np.argmin(np.abs(XS - 1.100)))]
print('  detector: STOP %s | forehead %.2f | steepest %.2f at x %.3f | forward plateau %.2f'
      % (('at x %.3f' % r['stop_x']) if r['fired'] else 'not detected', r['s_fore'], r['s_max'], r['x_max'], r['s_plateau']))
print('  controls: poll top x 0.900 %.1f | jaw underside x 1.150 %.1f | tip x %.3f top %.1f | half-height at x 1.100 %.1f mm'
      % (1000 * top[int(np.argmin(np.abs(XS - 0.900)))], 1000 * bot[int(np.argmin(np.abs(XS - 1.150)))],
         XS[int(np.nanmax(np.where(np.isfinite(top), np.arange(XS.size), -1)))],
         1000 * top[int(np.nanmax(np.where(np.isfinite(top), np.arange(XS.size), -1)))],
         1000 * 0.5 * (top[int(np.argmin(np.abs(XS - 1.100)))] - bot[int(np.argmin(np.abs(XS - 1.100)))])))
print('  the change this prediction is written for is NOT in this tree: scenes/skin_horse.py is as built.')
