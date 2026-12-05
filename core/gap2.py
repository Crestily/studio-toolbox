"""SIGNED closest approach of the two raw surfaces along the jaw corner, at three station grids.

Main's question: the minimum fell eightfold for a twofold refinement (0.39 mm at 10 mm, 0.050 mm at 5 mm). A minimum that
falls with refinement is either converging to a distance or converging to zero, and zero means the two raw surfaces
INTERSECT along that corner. The absolute value cannot tell those apart, so this measures the SIGNED value: at each station
take the point on one raw surface and evaluate the OTHER raw field there. NEGATIVE MEANS THAT POINT IS INSIDE THE OTHER
BODY - the surfaces interpenetrate, and the magnitude is the depth.

METHOD, no mesh: at station (x, z), bisect y (45 steps, y in [0, 0.160] m) for the outermost y where field A is inside;
that point lies on A's raw surface. Evaluate field B there: signed = phi_B / |grad phi_B|, a first-order signed distance
read at the point. Run A = jaw toward head, and A = head toward jaw, because a one-sided answer is a statement about one
sheet's sampling.

PREDICTION, before the run: if the minimum FLATTENS as the grid refines, the signed minimum stays positive and settles; if
the surfaces CROSS, the signed minimum is already negative or goes negative as the grid finds the crossing, and the count of
negative stations grows with refinement. The 5 mm row is included as the anchor that must reproduce gap1's 0.050 mm.

USAGE  HJAW_ROOTR=0.75 python3 core/gap2.py   (GRIDS=0.005,0.0025,0.00125 to choose; default all three)

CAVEAT (10:08): the raw signed minimum is NOT a crossing test. phi_B/|grad phi_B| is a distance only near phi_B zero set; away from it the
gradient can vanish (-13093, -50 mm are those artefacts). Crossing evidence = SIGN FLIPS and min|d| versus grid. Penetration DEPTH is NOT measured here.
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH
GRIDS = [float(x) for x in os.environ.get('GRIDS', '0.005,0.0025,0.00125').split(',')]
X0, X1, Z0, Z1 = 0.900, 1.050, 1.500, 1.600
print('BODY skin_horse root %.2f jaw joint %.3f | band x %.3f-%.3f z %.3f-%.3f | signed, no mesh'
      % (float(os.environ.get('HJAW_ROOTR', '1.0')), HH.JOINT_K['jaw'], X0, X1, Z0, Z1))
net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
f = {b.name: g for b, g in zip(net.bones, net.fields)}


def grad(g, P, eps=2e-4):
    o = np.zeros_like(P)
    for k in range(3):
        d = np.zeros(3); d[k] = eps
        o[:, k] = (np.asarray(g(P + d)).ravel() - np.asarray(g(P - d)).ravel()) / (2 * eps)
    return o


def surf(ga, G2, ytop=0.160):
    lo = np.zeros(len(G2)); hi = np.full(len(G2), ytop)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        v = np.asarray(ga(np.c_[G2[:, 0], mid, G2[:, 1]])).ravel()
        ins = v < 0
        lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
    return 0.5 * (lo + hi)


print('\n     grid mm | stations | jaw->head min signed (at x, z) | head->jaw min signed (at x, z) | negative stations')
for g in GRIDS:
    XS = np.arange(X0, X1 + 1e-9, g); ZS = np.arange(Z0, Z1 + 1e-9, g)
    G2 = np.array([(x, z) for x in XS for z in ZS])
    out = []
    neg = 0; flips = 0; mabs = []
    for a, b in (('jaw', 'head'), ('head', 'jaw')):
        y = surf(f[a], G2)
        P = np.c_[G2[:, 0], y, G2[:, 1]]
        d = np.asarray(f[b](P)).ravel()
        gb = grad(f[b], P)
        sd = d / np.maximum(np.linalg.norm(gb, axis=1), 1e-12)
        i = int(np.argmin(sd))
        out.append((1000 * sd[i], G2[i, 0], G2[i, 1]))
        neg += int((sd < 0).sum())
        sg = (sd.reshape(len(XS), len(ZS)) < 0)
        flips += int((sg[1:] != sg[:-1]).sum() + (sg[:, 1:] != sg[:, :-1]).sum())
        mabs.append(1000 * float(np.abs(sd).min()))
    print('   min|d| mm jaw->head %.4f head->jaw %.4f | sign flips between neighbours %d' % (mabs[0], mabs[1], flips))
    print('  %9.3f | %8d | %9.4f at (%.3f, %.3f)      | %9.4f at (%.3f, %.3f)      | %d'
          % (1000 * g, len(G2), out[0][0], out[0][1], out[0][2], out[1][0], out[1][1], out[1][2], neg), flush=True)
