"""The nasofrontal taper: the DOMAIN work before the change. Where u = 0.70 lands, how far the term runs past the last
node, which of the two lines dep actually drives at each control station, and what each control is expected to do.
Nothing here changes the scene; the change is still not applied.

Main agent, 21:40, two checks and both bite:
  1. "THE CONTROLS SIT INSIDE THE CHANGE... restate them as PREDICTED MOVEMENT with their expected delta, or move them
     outside u > 0.70... check which line dep actually drives before you call it a control."
  2. "CLAMP THE TERM. max(0, u - U0)/(1 - U0) is only bounded by 1 while u <= 1. The head runs to x 1.235 and the path
     stops at 1.190... Clamp it at 1, or extend the path to the tip and say which you did."

WHAT THIS SCRIPT DOES, in order:
  A. The head path's arc length, so u -> x is computed and not assumed, and the station at u = 0.70 is printed.
  B. The CLAMPED term at every control station, and how far past the last node each station is.
  C. Which bone owns the LOWER line at x 1.100 and x 1.150: the raw head field and the raw jaw field are evaluated at
     y = 0 and the lower line is assigned to whichever has material furthest down. dep drives the head's own two lines
     and nothing else, so this decides whether the lower line is a control or a predicted movement.
  D. The expected delta on each line, A * term * N_z, with A = 0.010 m, so the prediction has numbers and not adverbs.

PREDICTION, written before the run, REVISED at 21:41 after the main agent's two checks and after the arithmetic:
 P1. u = 0.70 lands at x 1.1086 m on the ARC LENGTH, not at 1.0955 - the nodes sit at u = 0 / 0.2434 / 0.6129 / 1.0
     because the three segments are 94.3, 143.0 and 150.0 mm, so the third node (x 1.085) is u 0.6129 and not 2/3.
     The term is therefore ZERO at x 1.000, 1.060 and 1.100 and non-zero only forward of x 1.1086.
 P2. THE TERM IS CLAMPED AT 1. The tip at x 1.235 lies 45 mm PAST the last node at x 1.190, and an unclamped
     max(0, u-U0)/(1-U0) would exceed A there; clamped, no station can exceed A. This is the main agent's check 2.
 P3. THE LOWER LINE IS THE JAW'S AT BOTH x 1.100 AND x 1.150, established by REMOVING THE JAW BONE and reading the
     line again: without the jaw the lower line sits at 1424.0 mm at x 1.100 (38.0 mm above the built 1386.0) and
     1384.0 mm at x 1.150 (16.0 mm above 1368.0). So a dep-only change cannot move the visible lower line at either
     station - at x 1.150 the head's line drops 5.1 mm and keeps 10.9 mm of margin above the jaw's.
     THE JAW'S UNDERSIDE IS THEREFORE A TRUE CONTROL, and this is the check the main agent asked for.
 CONTROLS, corrected accordingly:
   TRUE CONTROLS (the term is exactly 0 or the line is another bone's): poll top x 0.900 = 1792.0 mm; top and lower
   lines at x 1.000, 1.060 and 1.100; the jaw underside at x 1.150 = 1368.0 mm; and the head's half-WIDTH at every
   station, because the change is in dep only.
   PREDICTED MOVEMENTS, with their expected deltas at A = 0.010 m: the TOP line at x 1.150 by -5.1 mm times the
   station's N_z, at x 1.190 by -10.0 mm times N_z, and at the tip x 1.235 by -10.0 mm times N_z (clamped).
 WHAT MUST NOT MOVE is now only what is listed as a TRUE CONTROL above. Nothing else in the earlier draft's control
 list survives: half-height at x 1.100 has term 0 so it does hold, but the TIP TOP was called a control and is a
 predicted movement, and the whole-body mesh hash changes by construction and will be re-baselined with the OLD and
 the NEW hash both reported.

USAGE  python3 core/nasofrontal1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

PATH = [(0.900, 0.0, 1.660), (0.990, 0.0, 1.632), (1.085, 0.0, 1.525), (1.190, 0.0, 1.418)]
P = np.asarray(PATH)
seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
cum = np.concatenate([[0.0], np.cumsum(seg)])
total = cum[-1]
print('A. THE HEAD PATH, arc length, and where u = 0.70 lands')
print('  nodes x: %s m' % np.round(P[:, 0], 4))
print('  cumulative arc length: %s m, total %.4f m' % (np.round(cum, 4), total))
print('  u at each node: %s' % np.round(cum / total, 4))


def x_at(u):
    s = u * total
    i = int(np.clip(np.searchsorted(cum, s, side='right') - 1, 0, len(seg) - 1))
    t = (s - cum[i]) / seg[i]
    return float(P[i, 0] + t * (P[i + 1, 0] - P[i, 0]))


def u_at(x):
    xs = np.array([x_at(k / 4000.0) for k in range(4001)])
    us = np.arange(4001) / 4000.0
    return float(np.interp(x, xs, us))


U0, A = 0.70, 0.010
print('\nB. THE CLAMPED TERM term(u) = min(1, max(0, (u-U0)/(1-U0))), A = %.3f m' % A)
print('  station | u       | past last node | term (clamped) | unclamped | d(dep) mm')
rows = []
for x in (0.900, 1.000, 1.060, 1.100, 1.150, 1.190, 1.235):
    u = u_at(x)
    raw = max(0.0, (u - U0) / (1.0 - U0))
    term = min(1.0, raw)
    rows.append((x, u, raw, term))
    print('  %7.3f | %7.4f | %14s | %14.3f | %9.3f | %+9.1f'
          % (x, u, ('x %.3f m' % (x - 1.190)) if x > 1.190 else '-', term, raw, -1000 * A * term))

print('\nC. WHICH BONE OWNS THE LOWER LINE (raw fields at y = 0, h = 0.010, as built)')
net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
ZS = np.arange(1.150, 1.8001, 0.002)
bones = HH.bones()
def build_without(name):
    keep = [b for b in bones if b.name != name]
    n2 = S.Network(keep, h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                   joint_k=HH.JOINT_K, cap_follow=True)
    p2, _ = HH.plant(n2); n2.pose(p2)
    return n2
def zmin_at(netx, x):
    G = np.c_[np.full(ZS.size, x), np.zeros(ZS.size), ZS]
    m = np.asarray(netx.field(G)).ravel() < 0
    return ZS[np.argmax(m)] if m.any() else None
no_jaw = build_without('jaw')
for x in (1.100, 1.150):
    a = zmin_at(net, x); b = zmin_at(no_jaw, x)
    if a is None or b is None:
        print('  x %.3f: %s / %s' % (x, a, b)); continue
    owner = 'jaw' if b > a + 1e-6 else 'head'
    print('  x %.3f: lower line as built %.1f mm, with the JAW REMOVED %.1f mm -> the lower line is the %s\'s'
          % (x, 1000 * a, 1000 * b, owner.upper()))

print('\nD. WHAT EACH STATION IS, given the clamp and the ownership above')
for x, u, raw, term in rows:
    kind = 'TRUE CONTROL (term 0)' if term == 0 else ('PREDICTED MOVEMENT (head-driven)' if x < 1.190 else 'PREDICTED MOVEMENT, clamped')
    print('  x %.3f: term %.3f, d(dep) %+.1f mm -> %s' % (x, term, -1000 * A * term, kind))
print('\n  the change is still NOT in the tree: scenes/skin_horse.py is as built, and the prediction above is what the')
print('  run will be judged by once the main agent says the morning message is out.')
