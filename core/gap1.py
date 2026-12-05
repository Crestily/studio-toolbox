"""The gap measure: the closest approach of the two RAW surfaces along the jaw corner.

Every number about this corner so far has been a proxy. rho (54.0 mm) is a fillet radius, the proud step
(46.29 mm) is a difference of half-widths at one station, and the crease count is a mesh property. None of
them is the thing the fillet is asked to do, which is to fill the SLOT between the head's raw surface and the
jaw's raw surface where the jaw's root emerges. This script measures that slot directly on the raw fields:
no mesh, no cell size, no blend.

METHOD. For each station (x, z) in a band over the corner, march y from outside in and bisect for the
outermost y where a raw field is inside. That point is ON that raw surface. Then the distance from that point
to the OTHER raw surface is |phi| / |grad phi| - a first-order distance, so it is read at the point and is not
a mesh length. Both directions are measured, because a closest approach measured from one sheet alone is a
statement about the sampling of that sheet.

PREDICTION, written before the run:
 P1. A real slot, not a crossing: the minimum closest approach over the band is positive at both root settings,
     and it occurs inside the root band (x <= 1.02). If it reads 0.000 mm somewhere, the two raw surfaces
     intersect there and the slot framing is wrong for that station - which would be a finding about the
     corner, not a bug in this file.
 P2. The slot WIDENS as the root shrinks: the minimum at HJAW_ROOTR 0.45 is larger than at 1.0. The root knob
     pulls the jaw's root in, so the two raw surfaces separate, while rho falls 54.0 -> 25.5 mm. If the slot
     does not move with the root, the slot is not set by the root and the pinning story changes.
 P3. rho / gap is between 1 and 10 at both settings. rho is a radius and the gap is a distance between two
     surfaces, so a ratio near 1 would mean the fillet is the size of the slot it fills; a ratio near 100 would
     mean the fillet is a landscape feature and the "fill" is not local at all.
 WHAT MUST NOT MOVE: the head's and the jaw's raw fields do not depend on rho, so the gap is reported per root
 setting and is never compared across settings as if the root were the only thing that moved (it also moves
 reach, 301.8 -> 288 mm).

USAGE  python3 core/gap1.py
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

XS = np.arange(0.900, 1.0501, 0.005)
ZS = np.arange(1.500, 1.6001, 0.005)
G2 = np.array([(x, z) for x in XS for z in ZS])
YTOP = 0.160


def build(jk):
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=jk, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def surf(f, G2):
    """outermost y where the raw field is inside, at each (x, z) station"""
    lo = np.zeros(len(G2)); hi = np.full(len(G2), YTOP)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        v = np.asarray(f(np.c_[G2[:, 0], mid, G2[:, 1]])).ravel()
        ins = v < 0
        lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
    y = 0.5 * (lo + hi)
    ok = np.asarray(f(np.c_[G2[:, 0], y, G2[:, 1]])).ravel() < 0
    return y, ok


def dist(f, P):
    """|phi| / |grad phi| in metres, first-order distance from P to the surface of f"""
    p = np.asarray(f(P)).ravel()
    e = 1e-4
    g = np.zeros((len(P), 3))
    for k in range(3):
        d = np.zeros(3); d[k] = e
        g[:, k] = (np.asarray(f(P + d)).ravel() - np.asarray(f(P - d)).ravel()) / (2 * e)
    gn = np.linalg.norm(g, axis=1)
    return np.abs(p) / np.maximum(gn, 1e-9)


print('closest approach of the two RAW surfaces over the jaw corner band x 0.900-1.050, z 1.500-1.600 (651 stations)')
print(' distances in mm, |phi|/|grad phi|, no mesh. rho and reach printed so the ratio has its noun.')
print(' setting | rho mm | reach mm | jaw->head min (at x, z) | head->jaw min (at x, z) | rho/gap')
# roots read from ROOTS so the same grid can be applied to any candidate (added 10:06 5 Dec for the four-point series)
for k in ([float(x) for x in os.environ['ROOTS'].split(',')] if 'ROOTS' in os.environ else (1.0, 0.45)):
    os.environ['HJAW_ROOTR'] = str(k)
    importlib.reload(HH)
    net = build(HH.JOINT_K)
    i, j = net.index['head'], net.index['jaw']
    fh, fj = net.fields[i], net.fields[j]
    rho = reach = float('nan')
    for (a, b_, r_, q_, rc_, gate, bis, rm) in net.joints:
        if a == i and b_ == j:
            rho, reach = r_, rc_
            break
    yj, okj = surf(fj, G2)
    Pj = np.c_[G2[:, 0], yj, G2[:, 1]]
    dj = dist(fh, Pj)
    yh, okh = surf(fh, G2)
    Ph = np.c_[G2[:, 0], yh, G2[:, 1]]
    dh = dist(fj, Ph)
    dj = np.where(okj, dj, np.inf)
    dh = np.where(okh, dh, np.inf)
    aj = int(np.argmin(dj)); ah = int(np.argmin(dh))
    gj, gh = 1000 * dj[aj], 1000 * dh[ah]
    print('  %5.2f   | %6.1f | %8.1f | %8.3f (%5.3f, %5.3f) | %8.3f (%5.3f, %5.3f) | %8.1f  [%d stations with material]'
          % (k, 1000 * rho, 1000 * reach, gj, G2[aj][0], G2[aj][1], gh, G2[ah][0], G2[ah][1],
             1000 * rho / gj, int(okj.sum())))
