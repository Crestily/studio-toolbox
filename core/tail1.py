"""Defect entry 5: THE TAIL IS A STUB. How short is it, how straight, and how much of it shows?

The defect as written: "About one hoof-length, straight, pointing back."

Instrument: the tail's own RAW field, sampled on its surface - 5 mm stations along the bone polyline, 16 angles
around the axis, radius bisected to the field's zero - then each surface point is asked whether it is OUTSIDE the
trunk's raw field. The part of the tail's surface that is outside the trunk is the part a render can show, and that
is the noun the defect is about: a tail buried in the barrel is not a short tail, it is a tail whose root is inside.

PREDICTION, written before the run:
 P1. The VISIBLE tail - the axial span of tail surface that is outside the trunk - is under 250 mm. If it is, "about
     one hoof-length" is right to within a quarter and the defect is a length, not a shape.
 P2. The tip extends beyond the last bone point by no more than the tip radius, i.e. it is capped, not spiked. If it
     runs further than its own radius past the bone, the cap is a cone and that is a different defect.
 P3. The polyline bends by less than 30 degrees over its whole length, so the tail reads as straight, and its
     thickness at the tip is at least 15 mm, so it ends in a blunt end rather than a taper to a point.
 WHAT MUST NOT MOVE: the section's root radius, 55.0 mm (the scene's tail_section at u = 0), and the aspect 2.10.
 They are recomputed from the scene and printed, so a disagreement is a transcription fault in the scene or here.

USAGE  python3 core/tail1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

PTS = np.array([(-0.665, 0, 1.310), (-0.762, 0, 1.185), (-0.820, 0, 1.000)], float)
SEG = np.diff(PTS, axis=0)
LEN = np.linalg.norm(SEG, axis=1)
TOT = LEN.sum()
ANG = np.linspace(0, 2 * np.pi, 16, endpoint=False)


def axis_at(s):
    """point and unit tangent at arc length s along the polyline"""
    if s <= LEN[0]:
        t = SEG[0] / LEN[0]
        return PTS[0] + t * s, t
    t = SEG[1] / LEN[1]
    if s >= TOT:                       # EXTRAPOLATE past the last bone point, so a cap dome can be seen at all
        return PTS[2] + t * (s - TOT), t
    s2 = min(s - LEN[0], LEN[1])
    return PTS[1] + t * s2, t


def build():
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


net = build()
i, j = net.index['tail'], net.index['trunk']
ftail, ftrunk = net.fields[i], net.fields[j]

SS = np.unique(np.append(np.arange(0.0, TOT + 0.050, 0.005), TOT))   # the tip station is included EXACTLY: without it the
                                                             # mask 'Sarr > TOT - 1e-9' is empty and the tip prints nan
# basis perpendicular to the first segment's tangent (the tail lies in the x-z plane, so y is one axis)
_, t0 = axis_at(0.0)
u1 = np.array([0.0, 1.0, 0.0])
u2 = np.cross(t0, u1); u2 /= np.linalg.norm(u2)

rays = []
for s in SS:
    p, t = axis_at(s)
    for a in ANG:
        d = np.cos(a) * u1 + np.sin(a) * u2
        rays.append((s, p, d))
rays = [(s, p, d) for (s, p, d) in rays]

lo = np.zeros(len(rays)); hi = np.full(len(rays), 0.090)
P0 = np.array([p for (_, p, _) in rays]); D = np.array([d for (_, _, d) in rays])
Sarr = np.array([s for (s, _, _) in rays])
for _ in range(40):
    mid = 0.5 * (lo + hi)
    Q = P0 + D * mid[:, None]
    v = np.asarray(ftail(Q)).ravel()
    ins = v < 0
    lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
r = 0.5 * (lo + hi)
Ps = P0 + D * r[:, None]
inside_tail = np.asarray(ftail(Ps)).ravel() < 0
vis = np.asarray(ftrunk(Ps)).ravel() > 0          # outside the trunk = visible

print('THE TAIL: bone polyline %.1f mm over %d segments; root radius %.1f mm, aspect %.2f (from the scene)'
      % (1000 * TOT, len(LEN), 1000 * HH.tail_section(0.0)[0], HH.tail_section(0.0)[2]))
print('  segment lengths %.1f / %.1f mm' % (1000 * LEN[0], 1000 * LEN[1]))
a1 = SEG[0] / LEN[0]; a2 = SEG[1] / LEN[1]
print('  bend between the two segments: %.1f deg' % (np.degrees(np.arccos(np.clip(a1 @ a2, -1, 1)))))
print('  tip direction: %.1f deg below horizontal, %.1f mm per m of x backward'
      % (np.degrees(np.arctan2(-a2[2], -a2[0])), 1000 * (-a2[2] / -a2[0])))

print('\n  s mm | radius mm (mean of the ring) | fraction of the ring visible')
for k, s in enumerate(SS):
    if k % 6:
        continue
    m = Sarr == s
    if not m.any():
        continue
    print('  %5.0f | %27.1f | %26.2f'
          % (1000 * s, 1000 * np.nanmean(r[m]), vis[m].mean()))

sv = Sarr[vis & inside_tail]
print('\n  visible tail surface: s from %.1f to %.1f mm  -> VISIBLE LENGTH %.1f mm'
      % (1000 * sv.min(), 1000 * sv.max(), 1000 * (sv.max() - sv.min())) if sv.size else '\n  no visible tail surface')
tip = np.isclose(Sarr, TOT)   # EXACTLY the bone end, not everything past it
print('  at the bone end (s = %.1f mm) the mean ring radius is %.1f mm and %.2f of the ring is visible'
      % (1000 * TOT, 1000 * np.nanmean(r[tip]), vis[tip].mean() if tip.any() else float('nan')))
# how far the surface runs past the last bone point, along the axis
s_end = sv.max() if sv.size else float('nan')
print('  surface runs %.1f mm past the last bone point (P2 asks: no more than the tip radius, %.1f mm)'
      % (1000 * (s_end - TOT), 1000 * np.nanmean(r[tip]) if tip.any() else float('nan')))
hoof = np.linalg.norm(np.array(HH.LEGS['R']['fore']['coronet']) - np.array(HH.LEGS['R']['fore']['sole']))
print('  a front hoof is %.1f mm from coronet to sole, so the visible tail is %.2f hoof-lengths'
      % (1000 * hoof, (sv.max() - sv.min()) / hoof if sv.size else float('nan')))
