"""What every named u in the scene actually lands on: the audit the arc-length law asks for.

The law, from tonight: A PARAMETER NAMED u WITH NO STATEMENT OF WHAT IT IS THE FRACTION OF IS NOT A PARAMETER. The
sweep's u is the fraction of the bone's own ARC LENGTH, and every section function in scenes/skin_horse.py places its
bumps and tapers by naming a u. If a bump was placed by eye on a render, or by node index, the station it lands on is
not the station its number suggests - and the difference is a ninth of a path, not a rounding.

This script changes nothing. It computes, per bone, the u at each path node (by arc length) and then, for every u
constant the section functions use, the x and z that constant lands on. Two questions it answers that a reader cannot:
where is the head's forehead bump (u 0.32) really, and where does the jaw's root taper (u 0.5) really end.

PREDICTION, written before the run:
 P1. No bone's nodes sit at equal u spacing, so any u constant written as a "node" fraction is off by at least 0.05 of
     the path on at least one bone.
 P2. The head's u 0.32 lands between x 1.00 and x 1.02, NOT at the third node (x 1.085) and not at u 1/3.
 P3. The jaw's u 0.5 lands between x 1.05 and x 1.07.
 WHAT MUST NOT MOVE: nothing - this script reads the scene and prints; it applies no change.

USAGE  python3 core/ucheck1.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH

bones = HH.bones()
print('%-10s %-8s | %s' % ('bone', 'segments mm', 'u at each node (arc length)'))
info = {}
for b in bones:
    P = np.asarray(b.ctrl, float)
    if P.ndim != 2 or P.shape[0] < 2:
        continue
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    u = cum / cum[-1]
    info[b.name] = (P, u, cum[-1])
    print('%-10s %-8s | %s' % (b.name, '/'.join('%.1f' % (1000 * s) for s in seg), np.round(u, 4)))


def at(name, uq):
    P, u, total = info[name]
    s = uq * total
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    i = int(np.clip(np.searchsorted(cum, s, side='right') - 1, 0, len(seg) - 1))
    t = (s - cum[i]) / seg[i]
    return P[i] + t * (P[i + 1] - P[i])


print('\nWHAT THE NAMED u CONSTANTS LAND ON (x, z in mm)')
CONST = {'head': [0.09, 0.32, 0.36, 0.50, 0.70], 'jaw': [0.18, 0.50], 'neck': [0.22, 0.28],
         'earR': [0.35], 'tail': [0.18], 'trunk': [0.13, 0.14, 0.52, 0.54, 0.93, 0.95]}
for name, us in CONST.items():
    if name not in info:
        continue
    for uq in us:
        p = at(name, uq)
        print('  %-6s u %.2f -> x %8.1f  z %8.1f mm' % (name, uq, 1000 * p[0], 1000 * p[2]))

print('\nP2/P3 CHECK')
h = at('head', 0.32); j = at('jaw', 0.50)
print('  head u 0.32 -> x %.3f m (asks 1.00-1.02): %s' % (h[0], 'HOLDS' if 1.000 <= h[0] <= 1.020 else 'REFUTED'))
print('  jaw  u 0.50 -> x %.3f m (asks 1.05-1.07): %s' % (j[0], 'HOLDS' if 1.050 <= j[0] <= 1.070 else 'REFUTED'))
eq = [n for n, (P, u, t) in info.items() if np.allclose(np.diff(u), np.diff(u)[0], atol=1e-9)]
print('  P1 bones whose nodes ARE at equal u spacing: %s (asks: none)' % (eq if eq else 'none'))
