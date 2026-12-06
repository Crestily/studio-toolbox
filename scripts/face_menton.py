#!/usr/bin/env python3
"""scripts/face_menton.py: the lower-face landmarks, with the menton settled on a rule both heads can answer.

THE PROBLEM THIS SETTLES. scripts/face_landmarks.py takes the chin as "the forward-most point below the lower lip".
That is the POGONION, and on a head whose profile recedes from the lip downward it is not the chin at all: on the scan
it lands at z -61.8 mm, 12.4 mm below the seam, because the profile below the lower lip only ever goes backward. On
ours it lands at z -63.8 mm, on a real chin bulge. So the "8.8 mm too long" compared two different pieces of anatomy.
The parent's other candidate, "the steepest backward turn below the mouth line", picks the underside of the upper lip
(3.0 mm below the seam on ours) and needs an 8 mm lower bound before it looks anywhere useful, and a lower bound is a
number chosen to make the answer come out.

THE RULE USED HERE. The menton is where the jaw turns under: the station on the midline profile where the surface
faces most nearly straight down. It is a minimum of one continuous function of arc length, it is not a threshold, and
a smooth chin and a sharp chin both have exactly one, so it answers at any mesh resolution. The outward normal is read
off the profile's own tangent, so the rule uses no landmark as an input and cannot inherit one.

WHAT IS ALSO REPORTED, because a landmark is only settled if independent rules agree:
  R1 RIDGE     max |dphi/ds| below the mouth line: the sharpest turn from forward-facing to down-facing.
  R2 BORDERS   the anterior border of the chin and the inferior border of the mandible, each fitted as a line and
               intersected: reads no curvature at all.
  R3 PARENT    the steepest backward turn, with and without an 8 mm bound below the seam, for the record.
If R0, R1 and R2 disagree, the menton is not settled and no mass moves on it.

PITCH SENSITIVITY. phi is measured against the frame's vertical, so a head pitched in its frame moves the answer. Both
heads are in one frame (crown and scale from scenes/face_vs_scan.py), so the comparison is like for like, but the
scan's pitch is only as good as its 62 deg uprighting. The report therefore re-measures the scan at +/-2 and +/-5 deg
of pitch and prints how far the menton moves per degree, so the number carries its own frame uncertainty.

VALIDATION. Every rule is run on a prism whose section is known exactly, with a corner of known position and angle.
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), os.path.join(ROOT, 'scripts')]
import head_masses as HM
import face_vs_scan as FVS
import face_profile as FP

MM = 1e3


def smooth(y, k):
    k = max(3, int(k) | 1)
    return np.convolve(y, np.ones(k) / k, mode='same')


def walk_down(z, y):
    """The profile ordered as the surface is walked from the crown down: z decreasing."""
    o = np.argsort(-z)
    return z[o], y[o]


def arc(z, y):
    return np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(y), np.diff(z)))])


def normals(z, y, s, win=0.0015):
    """Outward normal of the front boundary at each station, walking DOWN the profile:
    t = (dy/ds, dz/ds) points down; n = (t_z, -t_y) is outward. phi = 0 faces straight ahead, -90 deg faces straight
    down, so the menton is the minimum of phi."""
    ty = np.gradient(y, s); tz = np.gradient(z, s)
    n = np.stack([tz, -ty], 1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    phi = np.degrees(np.arctan2(n[:, 1], -n[:, 0]))
    return n, smooth(phi, win)


def grooves(z, y, z_hi, z_lo, win=0.0008):
    """Backward grooves (local maxima of y) between two z, with their prominence in mm: how far the groove is set back
    from the higher of the two crests that bound it. A groove under 0.3 mm is not a landmark, it is the mesh."""
    ys = smooth(y, win)
    out = []
    for i in range(1, len(ys) - 1):
        if not (z_lo < z[i] < z_hi):
            continue
        if not (ys[i] >= ys[i - 1] and ys[i] >= ys[i + 1]):
            continue
        j = i
        while j > 0 and ys[j - 1] <= ys[j] + 1e-9:
            j -= 1
        k = i
        while k < len(ys) - 1 and ys[k + 1] <= ys[k] + 1e-9:
            k += 1
        out.append((float(ys[i] - max(ys[j], ys[k])), z[i], y[i]))
    out.sort(reverse=True)
    return out


def fit_line(P):
    c = P.mean(0)
    _, _, vt = np.linalg.svd(P - c)
    return c, vt[0] / np.linalg.norm(vt[0])


def intersect(c1, d1, c2, d2):
    A = np.array([[d1[0], -d2[0]], [d1[1], -d2[1]]])
    return c1 + np.linalg.solve(A, c2 - c1)[0] * d1


def borders_rule(z, y, s, z_c, span=0.012):
    """R2: anterior border above the corner against inferior border below it."""
    p = np.stack([y, z], 1)
    c = np.array([FP.at(z, y, z_c), z_c])
    ang = np.nan
    for _ in range(3):
        up = p[(p[:, 1] > c[1] + 0.002) & (p[:, 1] < c[1] + span)]
        k = int(np.argmin(np.abs(z - c[1])))
        dn = p[(s > s[k] + 0.003) & (s < s[k] + span)]
        if len(up) < 3 or len(dn) < 3:
            break
        c1, d1 = fit_line(up); c2, d2 = fit_line(dn)
        c = intersect(c1, d1, c2, d2)
        ang = float(np.degrees(np.arccos(np.clip(abs(d1 @ d2), -1, 1))))
    return c, ang


def measure(V, F, label, verbose=True):
    z, y = FP.midline_profile(V, F, x0=0.0005, dz=0.0002)
    z, y = walk_down(z, y)
    s = arc(z, y)
    n, phi = normals(z, y, s)
    band = (z < -0.005) & (z > -0.045)
    i_tip = np.where(band)[0][int(np.argmin(y[band]))]
    tip = (z[i_tip], y[i_tip])
    g = grooves(z, y, tip[0] - 0.004, tip[0] - 0.034)
    seam = g[0] if g and g[0][0] > 0.0003 else None
    z_seam = seam[1] if seam else None
    # R0: the menton, where the jaw turns under
    # the menton is looked for BELOW the lower lip: the lip's own underside faces down and would win the minimum
    if seam:
        lo_band = (z < z_seam - 0.003) & (z > z_seam - 0.020)
        z_lip = z[lo_band][int(np.argmin(y[lo_band]))]
        below = [(p_, zz) for p_, zz, yy in g if zz < z_lip - 0.001 and p_ > 0.0003]
        if below:                       # the mentolabial sulcus: the chin is below it by construction
            z_lip = max(below, key=lambda t: t[0])[1]
    else:
        z_lip = tip[0] - 0.020
    m = (z < z_lip - 0.001) & (z > z_lip - 0.070)
    i0 = np.where(m)[0][int(np.argmin(phi[m]))]
    # R1: the sharpest turn below the seam
    kap = np.gradient(phi, s)
    i1 = np.where(m)[0][int(np.argmax(np.abs(kap[m])))]
    # R2: the two borders, seeded at R0
    c2, ang = borders_rule(z, y, s, z[i0])
    # R3: the parent's rule
    dy = np.gradient(smooth(y, 5), s)
    m8 = (z < z_seam - 0.008) & (z > z_seam - 0.045) if seam else m
    i8 = np.where(m8)[0][int(np.argmax(dy[m8]))] if m8.any() else i0
    i8n = np.where(m)[0][int(np.argmax(dy[m]))]
    r = dict(tip=tip, seam=(z_seam, seam[2]) if seam else None, grooves=g,
             r0=(z[i0], y[i0], phi[i0]), r1=(z[i1], y[i1], kap[i1] / 1e3), r2=(c2[1], c2[0], ang),
             r3=(z[i8], y[i8]), r3n=(z[i8n], y[i8n]), z=z, y=y, phi=phi)
    if verbose:
        print('\n== %s' % label)
        print('   nose tip (frontmost of the profile): z %7.2f  y %7.2f mm' % (tip[0] * MM, tip[1] * MM))
        if g:
            print('   grooves in the lip band (prominence, z, y):' +
                  ''.join('  [%.2f mm at z %.2f]' % (a * MM, b * MM) for a, b, c in g[:3]))
        else:
            print('   grooves in the lip band: NONE')
        if seam:
            print('   MOUTH LINE  z %7.2f  y %7.2f  (groove %.2f mm behind the higher crest)' % (z_seam * MM, seam[2] * MM, seam[0] * MM))
        else:
            print('   MOUTH LINE  NOT RESOLVABLE: no groove above 0.3 mm on this mesh')
        print('   R0 MENTON (surface faces most nearly straight down): z %7.2f  y %7.2f  phi %6.1f deg'
              % (z[i0] * MM, y[i0] * MM, phi[i0]))
        print('   R1 ridge  (max |dphi/ds|):                          z %7.2f  y %7.2f  %.3f deg/mm'
              % (z[i1] * MM, y[i1] * MM, kap[i1] / 1e3))
        print('   R2 borders (anterior against inferior, intersected): z %7.2f  y %7.2f  corner %5.1f deg'
              % (c2[1] * MM, c2[0] * MM, ang))
        print('   R0 against R1: dz %+6.2f mm   R0 against R2: dz %+6.2f mm'
              % ((z[i0] - z[i1]) * MM, (z[i0] - c2[1]) * MM))
        if seam:
            print('   R3 steepest backward turn, 8 mm bound: z %7.2f (%.1f below seam)   no bound: z %7.2f (%.1f below seam)'
                  % (z[i8] * MM, (z_seam - z[i8]) * MM, z[i8n] * MM, (z_seam - z[i8n]) * MM))
    return r


def validate():
    ang = np.radians(60.0)
    corner = np.array([-0.026, -0.030])
    P = [(-0.020, 0.060), (-0.028, 0.020), (-0.030, -0.010), tuple(corner)]
    P += [tuple(corner + np.array([np.cos(ang), -np.sin(ang)]) * s) for s in (0.010, 0.020, 0.030)]
    P += [(0.030, -0.055), (0.050, -0.060), (0.050, 0.070)]
    Q = np.array(P); n = len(Q)
    Vp = np.vstack([np.hstack([np.full((n, 1), -0.03), Q]), np.hstack([np.full((n, 1), 0.03), Q])])
    Fp = np.array([[i, (i + 1) % n, n + (i + 1) % n] for i in range(n)] + [[i, n + (i + 1) % n, n + i] for i in range(n)])
    z, y = FP.midline_profile(Vp, Fp, x0=0.0, dz=0.0001, zmin=-0.055, zmax=0.055)
    z, y = walk_down(z, y); s = arc(z, y); nv, phi = normals(z, y, s)
    m = (z < corner[1] + 0.012) & (z > corner[1] - 0.025)
    i0 = np.where(m)[0][int(np.argmin(phi[m]))]
    kap = np.gradient(phi, s)
    i1 = np.where(m)[0][int(np.argmax(np.abs(kap[m])))]
    c2, ang2 = borders_rule(z, y, s, z[i0])
    print('== VALIDATION: a prism whose section is exact, corner of known position and angle')
    print('   known corner z %.2f y %.2f, 60.0 deg' % (corner[1] * MM, corner[0] * MM))
    print('   R0 menton    z %+.2f  y %+.2f   (dz %+.2f mm)' % (z[i0] * MM, y[i0] * MM, (z[i0] - corner[1]) * MM))
    print('   R1 ridge     z %+.2f  y %+.2f   (dz %+.2f mm)' % (z[i1] * MM, y[i1] * MM, (z[i1] - corner[1]) * MM))
    print('   R2 borders   z %+.2f  y %+.2f   corner %.1f deg  (dz %+.2f mm)' % (c2[1] * MM, c2[0] * MM, ang2, (c2[1] - corner[1]) * MM))


if __name__ == '__main__':
    validate()
    OV, OF = HM.head()
    SV, SF, SN = FVS.scan()
    A = measure(OV, OF, 'OURS  scenes/head_masses.py (as on face-shape1)')
    B = measure(SV, SF, 'SCAN  Lee Perry-Smith / Infinite-Realities, CC BY 3.0')
    print('\n== the lower face, both heads (mm, same frame: crown and scale from scenes/face_vs_scan.py)')
    for nm, ka, kb in (('R0 menton', 'r0', 'r0'), ('R1 ridge', 'r1', 'r1'), ('R2 borders', 'r2', 'r2')):
        va, vb = A[ka][0], B[kb][0]
        print('   nose tip to %-11s ours %7.2f  scan %7.2f  ours - scan %+6.2f' % (nm, (A['tip'][0] - va) * MM, (B['tip'][0] - vb) * MM, ((A['tip'][0] - va) - (B['tip'][0] - vb)) * MM))
        if A['seam'] and B['seam']:
            print('   mouth    to %-11s ours %7.2f  scan %7.2f  ours - scan %+6.2f' % (nm, (A['seam'][0] - va) * MM, (B['seam'][0] - vb) * MM, ((A['seam'][0] - va) - (B['seam'][0] - vb)) * MM))
    print('\n== PITCH SENSITIVITY of the scan: menton z and mouth z against a rigid pitch about x through (0,0,0)')
    for d in (-5, -2, 0, 2, 5):
        th = np.radians(d); c, sn = np.cos(th), np.sin(th)
        R = np.array([[1, 0, 0], [0, c, -sn], [0, sn, c]])
        Vr = SV @ R.T
        Vr[:, 2] += -0.026 - Vr[np.argmin(Vr[np.abs(Vr[:, 0]) < 0.02][:, 1]), 2] if False else 0.0
        r = measure(Vr, SF, 'pitch %+d deg' % d, verbose=False)
        print('   pitch %+3d deg: menton z %7.2f   tip z %7.2f   (menton - tip) %7.2f mm'
              % (d, r['r0'][0] * MM, r['tip'][0] * MM, (r['tip'][0] - r['r0'][0]) * MM))
