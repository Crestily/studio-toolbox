"""Where are the sharp edges that appear when the collar's depth is removed? census1 counts them; this locates them.

census1, h = 0.010: whole-mesh edges over 25 deg read 251 (symmetric), 280 (upper half off), 304 (no collar), while
the head<-neck junction's OWN-sheet numbers are identical at all three (39 edges, max 7 deg). So the collar's work is
not on the child's own sheet in its first quarter. This script builds the same three bodies and prints where the
over-25 edges are, by region, so the decision between "parameterise the upper half" and "delete it" rests on where
the count comes from and not on the total.

PREDICTION, written before the run:
 P1. The head region (x > 0.85, z > 1.40) holds the same count at all three settings, within 3 edges: the head's own
     sheet does not care, which is what census1's junction table already says.
 P2. The edges that appear are at the head-neck BAND (x 0.78-0.95, z 1.45-1.75), on the NECK's sheet, where the head
     root's section meets the neck's surface: the count there rises monotonically as the collar's depth is removed.
 WHAT MUST NOT MOVE: the whole-mesh total, which must reproduce census1's 251 / 280 / 304 at h = 0.010, or the mesh
     this script builds is not the mesh census1 counted and neither number may be quoted against the other.

USAGE  python3 core/head5.py
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

def build(collar, up):
    os.environ['HCOLLAR'] = str(collar); os.environ['HCOLLAR_UP'] = str(up)
    importlib.reload(HH)
    net = S.Network(HH.bones(), h=0.010, fillet=0.75, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    V, F = net.mesh()
    ang, ca, mid = S.edge_dihedral(V, F)
    return V, F, np.asarray(ca), np.asarray(mid)

def regions(V, ca):
    m = ca > 25.0
    P = V[mid_idx] if False else None
    return m

BANDS = [('head, x>0.85 z>1.40', lambda P: (P[:, 0] > 0.85) & (P[:, 2] > 1.40)),
         ('head-neck band x.78-.95 z1.45-1.75', lambda P: (P[:, 0] > 0.78) & (P[:, 0] < 0.95) & (P[:, 2] > 1.45) & (P[:, 2] < 1.75)),
         ('neck x<0.85 z>1.40', lambda P: (P[:, 0] <= 0.85) & (P[:, 2] > 1.40)),
         ('trunk z<1.40', lambda P: P[:, 2] < 1.40)]
sets = [('symmetric  UP=1.0', 1.0, 1.0), ('upper off  UP=0.0', 1.0, 0.0)]
out = {}
for tag, c, up in sets:
    V, F, ca, mid = build(c, up)
    m = ca > 25.0
    P = np.asarray(mid)[m] if np.shape(mid)[0] == np.shape(ca)[0] else None
    out[tag] = (ca, m, P)
    print('  built %s: %d verts, %d edges over 25 deg' % (tag, len(V), int(m.sum())), flush=True)
    if P is not None:
        for nm, fn in BANDS:
            sel = fn(P)
            print('     %-38s %4d' % (nm, int(sel.sum())), flush=True)
        idx = np.argsort(-ca[m])[:6]
        print('     sharpest: ' + ' | '.join('%s %.0f' % (np.round(P[i], 3), ca[i]) for i in idx), flush=True)

print('\n  region                          | %s' % ' | '.join('%s' % t for t, _, _ in sets))
BANDS = [('head, x>0.85 z>1.40', lambda P: (P[:, 0] > 0.85) & (P[:, 2] > 1.40)),
         ('head-neck band x.78-.95 z1.45-1.75', lambda P: (P[:, 0] > 0.78) & (P[:, 0] < 0.95) & (P[:, 2] > 1.45) & (P[:, 2] < 1.75)),
         ('neck x<0.85 z>1.40', lambda P: (P[:, 0] <= 0.85) & (P[:, 2] > 1.40)),
         ('trunk z<1.40', lambda P: P[:, 2] < 1.40)]
print('\n  the 8 sharpest edges, symmetric: x, y, z, dihedral')
ca, m, P = out['symmetric  UP=1.0']
if P is not None:
    idx = np.argsort(-ca)[:8]
    V = None
    for i in idx:
        print('    %s' % (np.round(np.asarray(P[i]) if np.shape(P)[0] > i else [0,0,0], 3),))
