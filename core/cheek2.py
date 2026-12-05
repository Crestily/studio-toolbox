"""Confirm the lateral step at the cheek/angle: exact half-widths of the head and the jaw, by bisection.
cheek1 found the jaw's surface outside the head's by up to 46 mm on a 2 mm y grid at (x 0.96, z 1.53).
This settles the two largest stations to 0.05 mm and asks whether the jaw's root disc is the cause.
PREDICTION: the step survives at 0.05 mm resolution (it is 46 mm, 23 grid cells, not a grid artefact) and
the jaw's half-width at the jaw's root height equals its root radius, 82 mm, to a millimetre.
WHAT MUST NOT MOVE: nothing here is a knob; reach is held at 4.0 and the head and jaw are raw fields.
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
i, j = net.index['head'], net.index['jaw']
fh, fj = net.fields[i], net.fields[j]
for (a, b_, rho, q, reach, gate, bis, rm) in net.joints:
    if a == i and b_ == j:
        print('jaw<-head: rho %.1f mm, q (%.4f, %.4f, %.4f)' % (1000 * rho, *q))
print('jaw root section: the bone\'s own u=0 radius is the section at the root; measured below as a width')
print(' station (x, z) mm | head half-width | jaw half-width | jaw - head   (y bisected to 0.05 mm)')
for (x, z) in ((0.960, 1.530), (1.020, 1.500), (1.080, 1.440), (1.110, 1.470), (0.930, 1.560)):
    out = []
    for f in (fh, fj):
        lo, hi = 0.0, 0.16
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            v = np.asarray(f(np.array([[x, mid, z]]))).ravel()[0]
            lo, hi = (mid, hi) if v < 0 else (lo, mid)
        out.append(1000 * 0.5 * (lo + hi))
    print(' %8.3f %6.3f | %14.2f | %14.2f | %+8.2f' % (x, z, out[0], out[1], out[1] - out[0]))
print('\nthe jaw field along y at (0.96, y, 1.53), mm, to see the root disc\'s edge:')
for y in np.arange(0.060, 0.1001, 0.004):
    print('  y %6.1f mm  jaw %+8.2f  head %+8.2f' % (1000 * y,
          np.asarray(fj(np.array([[0.960, y, 1.530]]))).ravel()[0] * 1000,
          np.asarray(fh(np.array([[0.960, y, 1.530]]))).ravel()[0] * 1000))
