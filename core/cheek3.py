"""Main's test: at the point where the fillet CONSTRUCTS width on the cheek, are BOTH raw fields outside?

A width says material appeared. It does not say whether the material was entitled to appear. The test: find the
outermost y where the BLEND has material at a named (x, z), then read the head field and the jaw field THERE
and report the pair, not the difference. Both positive = both raw surfaces are outside = the fillet invented
material. One negative = a real corner is being filled.
Settings: HJAW_ROOTR 1.0, 0.75, 0.6, 0.45, 0.35 (the five jawroot1 used). Stations: the five where the
constructed width was largest in jawroot2 - (0.90,1.56), (0.93,1.56), (0.93,1.59), (0.96,1.53), (0.96,1.54).

PREDICTION: at every station and every setting, at least ONE raw field is NEGATIVE there. The cheek's corner is
a real corner - the jaw's root emerging from the head - so the fillet is filling, not inventing, and the
non-monotone 24/22/30/30/14 is a corner being filled differently as the root changes. If both come back
positive anywhere, that station is construction and the head has a second section error.
WHAT MUST NOT MOVE: the head's and the jaw's own fields are raw and cannot move with reach; they CAN move with
the root knob (that is the knob), so the pair is reported per setting and never compared across settings as if
it were one number.
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

ST = ((0.90, 1.56), (0.93, 1.56), (0.93, 1.59), (0.96, 1.53), (0.96, 1.54))
YS = np.arange(0.0, 0.2001, 0.001)


def build():
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


print('raw fields at the outermost y where the BLEND has material (mm; negative = inside that raw field)')
print(' setting | station (x, z) | y of the blend surface | head | jaw | verdict')
for k in (1.0, 0.75, 0.6, 0.45, 0.35):
    os.environ['HJAW_ROOTR'] = str(k)
    importlib.reload(HH)
    net = build()
    i, j = net.index['head'], net.index['jaw']
    fh, fj = net.fields[i], net.fields[j]
    for (x, z) in ST:
        G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, z)]
        mb = np.asarray(net.field(G)).ravel() < 0
        if not mb.any():
            print('  %5.2f  | (%.2f, %.2f) | no material' % (k, x, z)); continue
        y = YS[mb].max()
        h = np.asarray(fh(np.array([[x, y, z]]))).ravel()[0] * 1000
        q = np.asarray(fj(np.array([[x, y, z]]))).ravel()[0] * 1000
        v = 'BOTH OUTSIDE -> construction' if (h > 0 and q > 0) else ('corner filled (one inside)' if min(h, q) < 0 else 'on the surface')
        print('  %5.2f  | (%.2f, %.2f) | %20.1f | %+6.1f | %+6.1f | %s' % (k, x, z, 1000 * y, h, q, v))
