"""Two questions jawroot1 left open: does the jaw root knob move the MUZZLE'S RAW geometry (it must not), and
where is the fillet's constructed width after the root shrinks?

PREDICTION: the raw muzzle width and the raw underside at x 1.10 and 1.14 are IDENTICAL at every setting,
because the knob's factor is exactly 1 for u >= 0.5. The BLENDED numbers may move - that is rho moving, not
geometry. And the constructed width's location will be the jawline (x >= 1.05), not the root, at every setting.
"""
import sys, os, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

SET = (1.0, 0.75, 0.6, 0.45, 0.35)
YS = np.arange(-0.16, 0.1601, 0.002)
ZZ = np.arange(1.30, 1.75, 0.001)


def build():
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


print('jaw root knob: raw muzzle control and the location of the fillet\'s construction')
print(' HJAW_ROOTR | rho mm | raw half-width 1.10 / 1.14 | raw zmin 1.10 / 1.14 | blended zmin 1.10 / 1.14 | constructed max at')
YY, ZG = np.meshgrid(np.arange(-0.15, 0.15, 0.002), ZZ, indexing='ij')
for k in SET:
    os.environ['HJAW_ROOTR'] = str(k)
    importlib.reload(HH)
    net = build()
    i, j = net.index['head'], net.index['jaw']
    fh, fj = net.fields[i], net.fields[j]
    for (a, b_, rho, q, reach, gate, bis, rm) in net.joints:
        if a == i and b_ == j:
            break
    rw = []; rz = []; bz = []
    for x in (1.10, 1.14):
        G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, 1.43)]
        raw = np.minimum(np.asarray(fh(G)).ravel(), np.asarray(fj(G)).ravel())
        rw.append(1000 * np.abs(YS[raw < 0]).max())
        G2 = np.c_[np.full(YY.size, x), YY.ravel(), ZG.ravel()]
        raw2 = np.minimum(np.asarray(fh(G2)).ravel(), np.asarray(fj(G2)).ravel())
        rz.append(1000 * G2[raw2 < 0, 2].min())
        bz.append(1000 * G2[np.asarray(net.field(G2)).ravel() < 0, 2].min())
    best = (-1e9, 0, 0)
    for z in np.arange(1.44, 1.621, 0.03):
        for x in np.arange(0.90, 1.141, 0.03):
            G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, z)]
            mh = np.asarray(fh(G)).ravel() < 0; mj = np.asarray(fj(G)).ravel() < 0
            mb = np.asarray(net.field(G)).ravel() < 0
            if not (mh.any() and mj.any() and mb.any()):
                continue
            c = 1000 * (np.abs(YS[mb]).max() - max(np.abs(YS[mh]).max(), np.abs(YS[mj]).max()))
            if c > best[0]:
                best = (c, x, z)
    print(' %10.2f | %6.1f | %12.2f / %6.2f | %9.1f / %6.1f | %11.1f / %6.1f | %6.1f mm at (%.2f, %.2f)'
          % (k, 1000 * rho, rw[0], rw[1], rz[0], rz[1], bz[0], bz[1], best[0], best[1], best[2]))
