"""Does the mesher shrink a flat disc's rim by one cell per side? One hoof bone, five cells.

The whole horse is not needed to answer this and would cost minutes per h: a single capped bone
carrying the hoof's own section and the ground plane is the same field and the same extractor.

For each h: the field's sole footprint (analytic, h-independent) beside the mesh's, the difference,
and the difference divided by h. If the shrink is one cell per side the last column is a constant.
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

CO = np.array([0.0, 0.0, 0.110]); SO = np.array([0.020, 0.0, 0.004])
GROUND = (np.zeros(3), np.array([0.0, 0.0, -1.0]))


def field_footprint(f, z=0.0005, half=0.14, step=0.0005):
    xs = np.arange(-half, half, step); ys = np.arange(-half, half, step)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    ins = (np.asarray(f(np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)])).ravel() < 0).reshape(X.shape)
    if not ins.any():
        return None
    i, j = np.nonzero(ins)
    return 1000 * (xs[i.max()] - xs[i.min()]), 1000 * (ys[j.max()] - ys[j.min()])


def mesh_footprint(V, F, z=0.0015):
    m = V[:, 2] < z
    if not m.any():
        return None
    P = V[m]
    return 1000 * (P[:, 0].max() - P[:, 0].min()), 1000 * (P[:, 1].max() - P[:, 1].min())


if __name__ == '__main__':
    print('one hoof bone, section = the horse\'s hoof_section, cap plane = the ground')
    net0 = S.Network([S.Bone('hoof', [CO, SO], HH.hoof_section, up=(0, 1, 0), cap='flat', cap_plane=GROUND)], h=0.010)
    fp = field_footprint(net0.fields[0])
    print('FIELD sole at z = 0.5 mm: %.1f x %.1f mm (analytic; the field does not know h)' % fp)
    print('%-8s %-9s %-9s %-18s %-12s %-10s' % ('h', 'verts', 'mesh f-a', 'shrink vs field', 'shrink/h', 'mesh across'))
    rows = []
    for h in (0.040, 0.020, 0.010, 0.005, 0.0025):
        net = S.Network([S.Bone('hoof', [CO, SO], HH.hoof_section, up=(0, 1, 0), cap='flat', cap_plane=GROUND)], h=h)
        V, F = net.mesh()
        mp = mesh_footprint(V, F)
        if mp is None:
            print('%-8.4f %-9d none' % (h, len(V))); continue
        sh = fp[0] - mp[0]
        rows.append((h, sh))
        print('%-8.4f %-9d %-9.1f %-18.1f %-12.2f %-10.1f' % (h, len(V), mp[0], sh, sh / (1000 * h), mp[1]))
    if len(rows) > 2:
        a = np.array(rows, float)
        k, b = np.polyfit(1000 * a[:, 0], a[:, 1], 1)
        print('fit: shrink_mm = %.2f * h_mm + %.2f   (one cell per side would be 2.00 * h + 0)' % (k, b))
