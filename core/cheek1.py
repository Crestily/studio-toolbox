"""The lateral outline at z levels: is the jaw's surface outside the head's at the cheek/angle?
(defect entry 2, the head; main's order after the crease test)

WHY. Every head measurement so far is a CENTRE-LINE section (the underside along y = 0) or a width at
y extents on a vertical grid. A seam on the SIDE of the head - where the jaw's root meets the head's
cheek - would not show in either: it is a lateral outline, per z level, and the question is whether the
jaw's surface pokes OUT of the head's anywhere along it. Where it does, the union has a crossing ring and
that ring is a crease by construction; where it does not, there is nothing there to see.

INSTRUMENT. At each (x, z), the y extent of material for the head field alone, the jaw field alone, and
net.field (blended). Half-width = the larger |y| with material, on a 2 mm y grid, so 2 mm is the
resolution and no difference below that is evidence. The head and jaw columns are RAW fields and cannot
change with reach: they are the instrument's own control.

PREDICTION, written before the run:
 P1. The jaw's lateral half-width is INSIDE the head's at every z above the jaw's root (x >= 0.98), so
     there is no lateral seam on the cheek at any z. The only place the jaw is outside the head is at its
     own root, x 0.94-0.98, and headslice1 already found the jaw narrower at 6 of 7 centre-line stations.
 P2. Where the jaw IS outside, the blend adds width at BOTH reaches: the root is about 50 mm from the
     joint point and the mask there is 1 at 1.5 as well as 4.0. So reach does not change the cheek - the
     cheek and the muzzle are different problems. If the cheek's added width moves with reach, my mask
     model is wrong and the reach finding is not local to the muzzle.
 P3. The added width at the cheek is bounded by about rho/2 = 27 mm: the fillet radius is 54 mm and the
     two surfaces cross at a shallow angle there, so the fillet has little to fill.
 WHAT MUST NOT MOVE: head_w and jaw_w, the two raw columns, at every (x, z) - bit for bit. They are not
 part of the blend. If they move, the instrument is broken and nothing else here is readable.

USAGE  python3 core/cheek1.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

H = float(os.environ.get('HH', '0.010'))
REACHES = (1.5, 4.0)
XS = np.arange(0.90, 1.141, 0.03)
ZS = np.arange(1.38, 1.721, 0.03)
YS = np.arange(-0.16, 0.1601, 0.002)
FULL = (1.44, 1.53, 1.62)


def build(reach):
    net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True, reach=reach)
    pose, soles = HH.plant(net)
    net.pose(pose)
    return net


def widths(net):
    """half-width of material in y at every (x, z), for head, jaw and the blend."""
    i, j = net.index['head'], net.index['jaw']
    out = {}
    for tag, f in (('head', net.fields[i]), ('jaw', net.fields[j]), ('blend', net.field)):
        w = np.full((len(ZS), len(XS)), np.nan)
        for a, z in enumerate(ZS):
            for b, x in enumerate(XS):
                G = np.c_[np.full(YS.size, x), YS, np.full(YS.size, z)]
                m = np.asarray(f(G)).ravel() < 0
                if m.any():
                    w[a, b] = 1000 * np.abs(YS[m]).max()
        out[tag] = w
    return out


res = {}
for R in REACHES:
    net = build(R)
    res[R] = widths(net)

hd, jw, b15, b40 = res[4.0]['head'], res[4.0]['jaw'], res[1.5]['blend'], res[4.0]['blend']
print('lateral half-width of material, mm, y grid 2 mm, h=%.4f (field is h-independent), FILLET=%.3f'
      % (H, HH.FILLET))
print('control: head and jaw are raw fields, so the two reaches must give identical numbers.')
dh = np.nanmax(np.abs(res[4.0]['head'] - res[1.5]['head'])); dj = np.nanmax(np.abs(res[4.0]['jaw'] - res[1.5]['jaw']))
print('  max |head(1.5) - head(4.0)| = %.6f mm ; max |jaw(1.5) - jaw(4.0)| = %.6f mm  (must be 0)' % (dh, dj))

print('\nWHERE IS THE JAW OUTSIDE THE HEAD?  (jaw_w - head_w, mm; positive = the jaw pokes out)')
hdr = '   z\\x ' + ''.join('%8.2f' % x for x in XS)
print(hdr); print('-' * len(hdr))
for a, z in enumerate(ZS):
    print(' %.2f ' % z + ''.join('%8.1f' % v for v in (jw[a] - hd[a])))
print('\nADDED half-width at reach 4.0: blended - max(head, jaw), mm')
print(hdr); print('-' * len(hdr))
for a, z in enumerate(ZS):
    base = np.fmax(hd[a], jw[a])
    print(' %.2f ' % z + ''.join('%8.1f' % v for v in (b40[a] - base)))
print('\nSAME at reach 1.5')
print(hdr); print('-' * len(hdr))
for a, z in enumerate(ZS):
    base = np.fmax(hd[a], jw[a])
    print(' %.2f ' % z + ''.join('%8.1f' % v for v in (b15[a] - base)))

d = b40 - b15
print('\nreach dependence at the cheek: blended(4.0) - blended(1.5), mm')
print(hdr); print('-' * len(hdr))
for a, z in enumerate(ZS):
    print(' %.2f ' % z + ''.join('%8.1f' % v for v in d[a]))
print('\nlargest |blend(4.0) - blend(1.5)| on this grid: %.1f mm at (z %.2f, x %.2f)'
      % (np.nanmax(np.abs(d)), ZS[np.unravel_index(np.nanargmax(np.abs(d)), d.shape)[0]],
         XS[np.unravel_index(np.nanargmax(np.abs(d)), d.shape)[1]]))
print('largest jaw-outside-head: %.1f mm at (z %.2f, x %.2f)'
      % (np.nanmax(jw - hd), ZS[np.unravel_index(np.nanargmax(jw - hd), d.shape)[0]],
         XS[np.unravel_index(np.nanargmax(jw - hd), d.shape)[1]]))
print('largest added width at 4.0: %.1f mm; at 1.5: %.1f mm'
      % (np.nanmax(b40 - np.fmax(hd, jw)), np.nanmax(b15 - np.fmax(hd, jw))))
