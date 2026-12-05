"""The jaw's root radius, one knob (HJAW_ROOTR), against the three numbers the cheek produced.

THE THREE NUMBERS TO BEAT: 46.29 mm of proud jaw root at (x 0.960, z 1.530); up to 24 mm of lateral width
the fillet CONSTRUCTS on the cheek at reach 4.0; up to 24 mm of width it constructs on the muzzle.
The knob multiplies the jaw's root radius only: the factor is 1 for u >= 0.5, so the front half of the jaw
is bit-identical at any setting, which is what makes "the muzzle does not move" a real test rather than a
restatement of the code.

PREDICTION, written before the run:
 P1. The proud step at (0.960, 1.530) falls with the root radius, roughly in proportion: about 46 -> 20 mm
     at HJAW_ROOTR 0.75 and about 46 -> 8 mm at 0.45. It does not fall to zero at 0.45 because the head is
     only 26.75 mm half-wide there and the jaw is still 33 mm at that height.
 P2. The fillet's CONSTRUCTED width on the cheek falls with it, because the crossing ring it was filling
     gets shallower. If the constructed width stays at 24 mm while the step falls, the fillet is not filling
     that ring and I have the mechanism wrong.
 P3. THE MUZZLE DOES NOT MOVE: added width at x 1.10 and 1.14 and the underside there are IDENTICAL at every
     setting, to the last digit, because u >= 0.5 is untouched by construction.
 WHAT MUST NOT MOVE, as main set it: the muzzle (P3) and the pastern. The pastern is the control on the
 instrument: a jaw root knob that moves the pastern is not a jaw root knob. forePasternR<-foreHoofR's
 r_min and corner are measured at every setting and must be identical.

USAGE  python3 core/jawroot1.py
"""
import sys, os, math, importlib
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

SET = (1.0, 0.75, 0.6, 0.45)
XS = np.arange(0.90, 1.141, 0.03); ZS = np.arange(1.44, 1.621, 0.03)
YS = np.arange(-0.16, 0.1601, 0.002)
CHEEK = ((0.960, 1.530), (1.020, 1.500), (1.080, 1.440), (0.930, 1.560))


def build():
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    return net


def half(f, x, z):
    lo, hi = 0.0, 0.16
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        v = np.asarray(f(np.array([[x, mid, z]]))).ravel()[0]
        lo, hi = (mid, hi) if v < 0 else (lo, mid)
    return 1000 * 0.5 * (lo + hi)


def rmin(net, pn, cn):
    idx = net.index
    for (a, b_, rho, q, reach, gate, bis, rm) in net.joints:
        if a == idx[pn] and b_ == idx[cn]:
            break
    tc = S._tangent(net.bones[idx[cn]].ctrl, 0.0)
    u1 = tc / max(np.linalg.norm(tc), 1e-12)
    u2 = np.cross(u1, np.array([0.0, 0.0, 1.0])); u2 = u2 / np.linalg.norm(u2)
    ph = np.radians(np.arange(0.0, 360.0, 1.0))
    D = np.cos(ph)[:, None] * u1 + np.sin(ph)[:, None] * u2
    lo = np.full(len(ph), 1e-3); hi = np.full(len(ph), 0.40)
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        ins = np.asarray(net.field(q + mid[:, None] * D)).ravel() < 0
        lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
    r = 0.5 * (lo + hi)
    P = q + r[:, None] * D
    seg = np.roll(P, -1, axis=0) - P; nxt = np.roll(seg, -1, axis=0)
    cs = (seg * nxt).sum(1) / np.maximum(np.linalg.norm(seg, axis=1) * np.linalg.norm(nxt, axis=1), 1e-18)
    turn = np.degrees(np.arccos(np.clip(cs, -1, 1)))
    loc = r <= 2.5 * rho
    turn = np.where(loc, turn, np.nan)
    return 1000 * np.nanmin(r), float(np.nanmax(turn))


print('jaw root radius, one knob. FILLET %.3f, reach default, h 0.010 (field is h-independent)' % HH.FILLET)
print('\nPROUD STEP, jaw_w - head_w in mm, bisected to 0.05 mm:')
print('  HJAW_ROOTR | ' + ' | '.join('(%.3f, %.3f)' % c for c in CHEEK))
for k in SET:
    os.environ['HJAW_ROOTR'] = str(k)
    importlib.reload(HH)
    net = build()
    i, j = net.index['head'], net.index['jaw']
    row = [half(net.fields[j], x, z) - half(net.fields[i], x, z) for (x, z) in CHEEK]
    print('  %10.2f | ' % k + ' | '.join('%14.2f' % v for v in row))

print('\nBAND MAX over the cheek grid (x 0.90-1.14, z 1.44-1.62, 3 mm), and the fillet\'s CONSTRUCTED width:')
print('  HJAW_ROOTR | band max mm | constructed cheek mm (reach 4.0) | added muzzle width at x 1.10 / 1.14 | underside x 1.10 / 1.14 | pastern r_min  corner')
for k in SET:
    os.environ['HJAW_ROOTR'] = str(k)
    importlib.reload(HH)
    net = build()
    i, j = net.index['head'], net.index['jaw']
    fh, fj = net.fields[i], net.fields[j]
    band = -1e9; cons = -1e9
    for z in ZS:
        for x in XS:
            G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, z)]
            mh = np.asarray(fh(G)).ravel() < 0; mj = np.asarray(fj(G)).ravel() < 0
            mb = np.asarray(net.field(G)).ravel() < 0
            if not (mh.any() and mj.any() and mb.any()):
                continue
            wh = 1000 * np.abs(YS[mh]).max(); wj = 1000 * np.abs(YS[mj]).max()
            wb = 1000 * np.abs(YS[mb]).max()
            band = max(band, wj - wh); cons = max(cons, wb - max(wh, wj))
    mz = []; uz = []
    for x in (1.10, 1.14):
        G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, 1.43)]
        raw = np.minimum(np.asarray(fh(G)).ravel(), np.asarray(fj(G)).ravel())
        mb = np.asarray(net.field(G)).ravel() < 0; mr = raw < 0
        mz.append(1000 * (np.abs(YS[mb]).max() - np.abs(YS[mr]).max()))
    zz = np.arange(1.30, 1.75, 0.001); YY, ZZ = np.meshgrid(np.arange(-0.15, 0.15, 0.002), zz, indexing='ij')
    for x in (1.10, 1.14):
        G = np.c_[np.full(YY.size, x), YY.ravel(), ZZ.ravel()]
        raw = np.minimum(np.asarray(fh(G)).ravel(), np.asarray(fj(G)).ravel())
        uz.append(1000 * (G[np.asarray(net.field(G)).ravel() < 0, 2].min() - G[raw < 0, 2].min()))
    rm, cr = rmin(net, 'forePasternR', 'foreHoofR')
    print('  %10.2f | %11.1f | %31.1f | %18.1f / %4.1f | %12.1f / %5.1f | %8.2f %8.1f'
          % (k, band, cons, mz[0], mz[1], uz[0], uz[1], rm, cr))
print('\n"constructed" = blended half-width minus the larger of the two raw half-widths: material outside BOTH inputs.')
print('the muzzle columns are the control: u >= 0.5 of the jaw is untouched by the knob, so they must not move.')
