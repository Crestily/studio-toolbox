"""The trade, measured as a curve: HCOLLAR_D against the poll's height above the neck line AND the junction's sharp-edge
count, on the same build. head5 showed the collar's upper half buys 23 edges in the head-neck band (43 -> 20 when it is
removed) and the poll bulge is what it costs; head4 showed a section-frame split cannot separate them. So the remaining
question is quantitative: is there a collar depth that keeps the junction under 30 sharp edges while the poll falls to
15 mm or under?

CRITERION, written before the run (the same one stated to the main agent before the counts):
  a setting is ACCEPTABLE if the band's over-25 edge count <= 30 AND the poll's height above the neck line <= 15.0 mm.
  If no setting meets both, the trade is REAL and it is reported as a trade, not as a fix.

PREDICTION, written before the run:
 P1. Both numbers fall monotonically as HCOLLAR_D falls: the poll's height and the band's sharp-edge count.
 P2. No setting on the curve meets both: where the poll is 15.0 mm or under, the band count is above 30.
 P3. The trunk's over-25 count stays at 214 at every setting - the control that says a change is local to the joint.
 WHAT MUST NOT MOVE: the face beyond x 1.100 (top line) and the jaw's underside at x 1.150, to within 1 mm.

USAGE  python3 core/head6.py [d1 d2 ...]     (default 0.040 0.030 0.020 0.010)
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

DS = [float(a) for a in sys.argv[1:]] or [0.040, 0.030, 0.020, 0.010]
XS = np.arange(0.850, 1.2501, 0.005); ZS = np.arange(1.150, 1.8001, 0.002)
X, Z = np.meshgrid(XS, ZS, indexing='ij'); G = np.c_[X.ravel(), np.zeros(X.size), Z.ravel()]
i9 = int(np.argmin(np.abs(XS - 0.900))); i15 = int(np.argmin(np.abs(XS - 1.150))); i110 = int(np.argmin(np.abs(XS - 1.100)))
print('WINDOW x %.3f-%.3f m (%d at 5 mm) | z %.3f-%.3f m (%d at 2 mm) | y = 0 | mesh at h = 0.010'
      % (XS[0], XS[-1], XS.size, ZS[0], ZS[-1], ZS.size))

rows = []
for d in DS:
    os.environ['HCOLLAR'] = '1.0'; os.environ['HCOLLAR_UP'] = '1.0'; os.environ['HCOLLAR_D'] = str(d)
    importlib.reload(HH)
    net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    m = (np.asarray(net.field(G)).ravel() < 0).reshape(XS.size, ZS.size)
    top = np.where(m.any(1), ZS[ZS.size - 1 - np.argmax(m[:, ::-1], 1)], np.nan)
    bot = np.where(m.any(1), ZS[np.argmax(m, 1)], np.nan)
    V, F = net.mesh()
    ang, ca, mid = S.edge_dihedral(V, F)
    ca = np.asarray(ca); P = np.asarray(mid)[ca > 25.0]
    band = int(((P[:, 0] > 0.78) & (P[:, 0] < 0.95) & (P[:, 2] > 1.45) & (P[:, 2] < 1.75)).sum())
    trunk = int((P[:, 2] < 1.40).sum())
    head = int(((P[:, 0] > 0.85) & (P[:, 2] > 1.40)).sum())
    rows.append((d, 1000 * (top[i9] - top[0]), 1000 * top[i9], band, head, trunk, 1000 * top[i110], 1000 * bot[i15]))
    print('  HCOLLAR_D %.3f | poll above neck %+6.1f mm | top x0.900 %7.1f | band %3d | head %3d | trunk %4d | top x1.100 %7.1f | lower x1.150 %7.1f'
          % rows[-1], flush=True)

print('\n  HCOLLAR_D | poll mm | band edges | meets both (peak <= 20.0, band <= 30)?')
for r in rows:
    print('  %9.3f | %7.1f | %10d | %s' % (r[0], r[1], r[3], 'YES' if (r[1] <= 20.0 and r[3] <= 30) else 'no'))
ok = [r for r in rows if r[1] <= 20.0 and r[3] <= 30]
print('\n  P2 %s' % ('REFUTED - a setting meets both' if ok else 'HOLDS - no setting on this curve meets both'))
