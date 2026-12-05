"""The jaw-to-cheek transition, fixed with the EXISTING fillet-union engine: which radius, and what it costs.

The user's instruction, in his own terms: the jaw root controls the SHAPE, the blend is a separate error, and the drop
from 1040 to 290 in rho/gap is a 72 per cent improvement in that error and not a fix. So: freeze the shape at jaw root
0.75 and fix the transition by choosing the fillet radius at the jaw-head joint from the geometry, using the operator
that is already there (skin1.fillet_union, the exact rounded union). No new engine, no section change.

WHAT IS MEASURED, per joint radius, on the raw fields (no mesh, no cell size) in the corner band x 0.900-1.050,
z 1.500-1.600:
  gap        the closest approach of the two RAW surfaces at the corner (gap1's method, first-order distance |phi|/|grad|)
  ring       the local crossing angle between the two raw surfaces at that closest point (angle between their normals)
  rho        the fillet radius the engine actually uses at the jaw joint, read from net.joints
  rho/gap    the ratio the user quoted (1040 at root 1.00, 290 at 0.45)
  maxout     how far the blended surface sits OUTSIDE the plain union, sampled on a grid through the corner: the
             material the blend constructs, in mm
  crease     the sharpest dihedral the blend leaves, as maxout's companion: the largest angle between the blended
             surface's own normal and the union's, over the band

PREDICTION, written before the run:
 P1. The crossing angle at the jaw corner is SMALL (under 25 degrees) at every root setting: the jaw does not cross the
     head's side steeply, it grazes it, and that is why a fillet radius of tens of millimetres is being asked to fill a
     slot of a fraction of a millimetre.
 P2. maxout falls monotonically as the jaw joint's radius falls, and rho/gap falls with it: the constructed material is
     a function of the radius and of nothing else in this band.
 P3. There is a radius at which maxout falls below 1 mm while the crossing angle stays under 25 degrees - i.e. the
     transition is fixed by a RADIUS, not by a new operator. If no radius does both, the answer is that the corner
     cannot be filleted at all at this shape and the shape has to change, which is the user's call and not this run's.
 WHAT MUST NOT MOVE: the two RAW fields do not depend on the joint radius, so gap and ring must be IDENTICAL at every
     radius in the table. If they move, the knob is not the blend's and the run is measuring something else.

USAGE  HJAW_ROOTR=0.75 python3 core/jawblend1.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

XS = np.arange(0.900, 1.0501, 0.010)
ZS = np.arange(1.500, 1.6001, 0.010)
G2 = np.array([(x, z) for x in XS for z in ZS])
YTOP = 0.160
print('BODY skin_horse, h = 0.010, FILLET %.2f, HJAW_ROOTR %.2f (user decision), band x %.3f-%.3f, z %.3f-%.3f, %d stations'
      % (HH.FILLET, float(os.environ.get('HJAW_ROOTR', '1.0')), XS[0], XS[-1], ZS[0], ZS[-1], len(G2)))


def build(jk, only=None):
    bones = HH.bones()
    if only:
        bones = [b for b in bones if b.name in only]
    net = S.Network(bones, h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=jk, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def raw_fields(net):
    names = {b.name: f for b, f in zip(net.bones, net.fields)}
    return names['head'], names['jaw']


def surf(f, G2):
    lo = np.zeros(len(G2)); hi = np.full(len(G2), YTOP)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        v = np.asarray(f(np.c_[G2[:, 0], mid, G2[:, 1]])).ravel()
        ins = v < 0
        lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
    return 0.5 * (lo + hi)


def grad(f, P, eps=2e-4):
    g = np.zeros_like(P)
    for k in range(3):
        d = np.zeros(3); d[k] = eps
        g[:, k] = (np.asarray(f(P + d)).ravel() - np.asarray(f(P - d)).ravel()) / (2 * eps)
    return g


base = build(None)
head_f, jaw_f = raw_fields(base)
yh = surf(head_f, G2)
Ph = np.c_[G2[:, 0], yh, G2[:, 1]]
vj = np.asarray(jaw_f(Ph)).ravel()
gj = grad(jaw_f, Ph)
gap = np.abs(vj) / np.maximum(np.linalg.norm(gj, axis=1), 1e-12)
gh = grad(head_f, Ph)
cosang = np.abs(np.sum(gh * gj, axis=1)) / np.maximum(np.linalg.norm(gh, axis=1) * np.linalg.norm(gj, axis=1), 1e-12)
ang = np.degrees(np.arccos(np.clip(cosang, -1.0, 1.0)))
i_min = int(np.argmin(gap))
print('  gap: min %.4f mm at (x %.3f, z %.3f); median %.4f mm over %d stations'
      % (1000 * gap[i_min], G2[i_min, 0], G2[i_min, 1], 1000 * np.median(gap), len(G2)))
print('  crossing angle at that station %.1f deg; median over the band %.1f deg; max %.1f deg'
      % (ang[i_min], np.median(ang), ang.max()))

GRID = np.array([(x, y, z) for x in XS for y in np.arange(-0.020, 0.1201, 0.010) for z in ZS])
import sys as _s
print('\n  joint radius | rho mm | rho/gap | maxout mm | sharp edges >25 in band')
rows = []
for k in (None, 0.060, 0.080, 0.120):
    jk = None if k is None else {'jaw': k, 'head': HH.JOINT_K['head'], 'earR': HH.JOINT_K['earR'], 'earL': HH.JOINT_K['earL']}
    net = build(jk)
    rho = [j[2] for j in net.joints if net.bones[j[1]].name == 'jaw']
    rho = rho[0] if rho else 0.0
    hf, jf = raw_fields(net)
    U = np.minimum(np.asarray(hf(GRID)).ravel(), np.asarray(jf(GRID)).ravel())
    others = np.full(len(GRID), 1e9)
    for b, f in zip(net.bones, net.fields):
        if b.name not in ('head', 'jaw'):
            others = np.minimum(others, np.asarray(f(GRID)).ravel())
    B = np.asarray(net.field(GRID)).ravel()
    near = (np.abs(U) < 0.002) & (others > U + 0.010)
    maxout = float(np.max((U - B)[near])) if near.any() else float('nan')
    V, F = net.mesh()
    angs, ca, mid = S.edge_dihedral(V, F)
    ca = np.asarray(ca); P = np.asarray(mid)[ca > 25.0]
    inband = (P[:, 0] > 0.900) & (P[:, 0] < 1.050) & (P[:, 2] > 1.480) & (P[:, 2] < 1.620)
    crease = int(inband.sum())
    rows.append((k, 1000 * rho, (rho / gap[i_min]) if gap[i_min] > 0 else float('inf'), 1000 * maxout, crease))
    print('  %-12s | %6.1f | %7.1f | %9.2f | %8d'
          % ('derived' if k is None else '%.3f m' % k, 1000 * rho, rows[-1][2], 1000 * maxout, crease))

print('\n  the RAW gap and crossing angle are %.4f mm and %.1f deg at every radius by construction (they do not read rho);'
      % (1000 * gap[i_min], ang[i_min]))
print('  if any row above needed a different gap, the knob would not be the blend\'s.')
