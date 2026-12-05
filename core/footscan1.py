"""Per-foot ground contact and footprint. One window per foot, its own centre, its own numbers.

WHY: a scan over the whole model reports whatever section it meets at a z, and cannot say which
foot it met or whether the other three are above that z. "The horse stands on four feet" is a
claim about four separate places and it takes four numbers.

Prints, per hoof bone: the bone's posed end point, the lowest z at which that foot has material,
the gap to the ground, and the footprint (fore-aft x across) at two heights - each with the
window it was measured in.
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S


def build(h=None):
    net = S.Network(HH.bones(), h=h or 0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net)
    net.pose(pose)
    return net


def union_field(net):
    def f(P):
        P = np.asarray(P, float)
        return np.min(np.stack([np.asarray(g(P), float).ravel() for g in net.fields]), 0)
    return f


def lowest_z(f, cx, cy, half=0.09, ztop=0.30, step=0.0005):
    zs = np.arange(0.0, ztop, step)
    for z in zs:
        xs = np.arange(cx - half, cx + half, 0.001); ys = np.arange(cy - half, cy + half, 0.001)
        X, Y = np.meshgrid(xs, ys, indexing='ij')
        P = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
        if (np.asarray(f(P)).ravel() < 0).any():
            return float(z)
    return float('nan')


def footprint(f, cx, cy, z, half=0.09, step=0.0005):
    xs = np.arange(cx - half, cx + half, step); ys = np.arange(cy - half, cy + half, step)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    P = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
    ins = (np.asarray(f(P)).ravel() < 0).reshape(X.shape)
    if not ins.any():
        return None
    ii, jj = np.nonzero(ins)
    return (1000 * (xs[ii.max()] - xs[ii.min()]), 1000 * (ys[jj.max()] - ys[jj.min()]),
            xs[ii.min()], xs[ii.max()], ys[jj.min()], ys[jj.max()])


if __name__ == '__main__':
    net = build()
    f = union_field(net)
    M = net.transforms()
    print('per-foot ground contact, h=0.010, windows +/-90 mm about each foot')
    print('%-12s %-26s %-9s %-9s %s' % ('foot', 'posed end point (m)', 'end z mm', 'lowest z', 'gap to ground'))
    feet = [b.name for b in net.bones if 'Hoof' in b.name]
    for nm in feet:
        b = [x for x in net.bones if x.name == nm][0]
        p = (M[nm] @ np.r_[np.asarray(b.ctrl, float)[-1], 1.0])[:3]
        lz = lowest_z(f, p[0], p[1])
        print('%-12s (%+.3f, %+.3f, %+.3f)  %+7.1f  %+7.2f mm  %+6.2f mm' % (nm, p[0], p[1], p[2], 1000 * p[2], 1000 * lz, 1000 * lz))
    print('\nfootprint per foot (fore-aft x across mm) and the window it came from')
    for nm in feet:
        b = [x for x in net.bones if x.name == nm][0]
        p = (M[nm] @ np.r_[np.asarray(b.ctrl, float)[-1], 1.0])[:3]
        for z in (0.0005, 0.010):
            r = footprint(f, p[0], p[1], z)
            if r is None:
                print('  %-12s z=%5.1f mm  none in window' % (nm, 1000 * z)); continue
            print('  %-12s z=%5.1f mm  %6.1f x %6.1f  ratio %.2f   x %.3f..%.3f  y %.3f..%.3f' % (nm, 1000 * z, r[0], r[1], r[0] / r[1], r[2], r[3], r[4], r[5]))
