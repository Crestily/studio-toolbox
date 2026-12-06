#!/usr/bin/env python3
"""scripts/face_landmarks.py: the lower face located as FEATURES on both heads, not read off z stations.

A z station means different anatomy on two heads of different height: at z -70 ours is at the chin and the scan is at
the mouth, which is how a 10 mm "gap" appeared where there is no gap. So the landmarks are found by shape:
  MOUTH LINE  the stomion: the horizontal groove between the two lips. On the midline profile it is the local BACKWARD
              step (largest y) between the upper lip's forward bulge and the lower lip's.
  UPPER LIP   the forward bulge above the mouth line (smallest y).
  LOWER LIP   the forward bulge below it.
  CHIN        the forward-most point below the lower lip, and the z where the profile turns back under it.
  NOSE TIP    the forward-most point above the mouth (already the common anchor).
All numbers MESH, millimetres, and every one is printed beside the feature it belongs to.
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), os.path.join(ROOT, 'scripts')]
import head_masses as HM
import face_vs_scan as FVS
from face_measure import section

def profile(V, F):
    """Front boundary only, on a DENSE z grid. The raw section has holes where a bin's only crossing is the back of the
    skull; taking those as the profile is what made the first run report a 66 mm 'groove'. So: keep front crossings only
    (y < -0.05), put them on a 0.4 mm grid, and interpolate across the holes."""
    P = section(V, F)
    z = np.array(sorted(P)); y = np.array([P[k] for k in z])
    m = y < -0.05
    z, y = z[m], y[m]
    g = np.arange(z.min(), z.max(), 0.0004)
    y = np.interp(g, z, y)
    k = np.ones(9) / 9.0
    ys = np.convolve(y, k, mode='same')
    return g, y, ys

def landmarks(z, y, ys):
    tip_i = int(np.argmin(y[(z > -0.045) & (z < -0.005)])); band = np.where((z > -0.045) & (z < -0.005))[0]
    tip_i = band[tip_i]; tip_z = z[tip_i]; tip_y = y[tip_i]
    # mouth line: the backward step between the lips, searched 8..26 mm below the nose tip
    lo = np.searchsorted(z, tip_z - 0.026); hi = np.searchsorted(z, tip_z - 0.008)
    seam_i = lo + int(np.argmax(ys[lo:hi])); seam_z = z[seam_i]
    up_band = (z < tip_z - 0.004) & (z > seam_z + 0.001)
    up_i = np.where(up_band)[0][np.argmin(y[up_band])]
    lo_band = (z < seam_z - 0.001) & (z > seam_z - 0.020)
    lo_i = np.where(lo_band)[0][np.argmin(y[lo_band])]
    chin_band = (z < seam_z - 0.012) & (z > seam_z - 0.070)
    chin_i = np.where(chin_band)[0][np.argmin(y[chin_band])]
    return dict(tip=(tip_z, tip_y), seam=(seam_z, y[seam_i]), upper=(z[up_i], y[up_i]), lower=(z[lo_i], y[lo_i]),
                chin=(z[chin_i], y[chin_i]))

OV, OF = HM.head(); SV, SF, SN = FVS.scan()
A = landmarks(*profile(OV, OF)); B = landmarks(*profile(SV, SF))
print('%-22s %18s %18s %10s' % ('landmark (z, y) mm', 'ours', 'scan', 'delta'))
for k in ('tip', 'seam', 'upper', 'lower', 'chin'):
    a, b = A[k], B[k]
    print('%-22s (%7.1f, %7.1f) (%7.1f, %7.1f) (%5.1f, %5.1f)' % (k, a[0] * 1e3, a[1] * 1e3, b[0] * 1e3, b[1] * 1e3,
                                                                  (a[0] - b[0]) * 1e3, (a[1] - b[1]) * 1e3))
print('%-22s %8.1f %18.1f %10.1f' % ('nose tip to mouth line', (A['tip'][0] - A['seam'][0]) * 1e3, (B['tip'][0] - B['seam'][0]) * 1e3,
                                     ((A['tip'][0] - A['seam'][0]) - (B['tip'][0] - B['seam'][0])) * 1e3))
print('%-22s %8.1f %18.1f %10.1f' % ('mouth line to chin', (A['seam'][0] - A['chin'][0]) * 1e3, (B['seam'][0] - B['chin'][0]) * 1e3,
                                     ((A['seam'][0] - A['chin'][0]) - (B['seam'][0] - B['chin'][0])) * 1e3))
print('%-22s %8.1f %18.1f %10.1f' % ('lip seam groove depth', (A['seam'][1] - 0.5 * (A['upper'][1] + A['lower'][1])) * 1e3,
                                     (B['seam'][1] - 0.5 * (B['upper'][1] + B['lower'][1])) * 1e3,
                                     ((A['seam'][1] - 0.5 * (A['upper'][1] + A['lower'][1])) - (B['seam'][1] - 0.5 * (B['upper'][1] + B['lower'][1]))) * 1e3))
