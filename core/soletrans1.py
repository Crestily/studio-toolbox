"""The transition between h=0.010 and h=0.005: a step or a steep ramp, and does the sole stay a loop?

The shrink in cells is 3.00 above the threshold and 0.56 below. One constant cannot do that, so
either there are two mechanisms or the mechanism is not vertex placement alone. This probes the
gap and prints the sole's topology at each cell: a proper closed ring has a length, a width and an
area; a degenerate strip has a length and no width.

Prints per h: verts, footprint, shrink vs the field, shrink/h, and the sole ring's vertex count,
area and perimeter.
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S
import skin_horse as HH

CO = np.array([0.0, 0.0, 0.110]); SO = np.array([0.020, 0.0, 0.004])
GROUND = (np.zeros(3), np.array([0.0, 0.0, -1.0]))
FIELD_FA, FIELD_AC = 150.0, 133.0        # measured on the field, h-independent (see LOG)


def sole_stats(V, F, zcut=0.0015):
    m = V[:, 2] < zcut
    if not m.any():
        return None
    P = V[m]
    fa = 1000 * (P[:, 0].max() - P[:, 0].min()); ac = 1000 * (P[:, 1].max() - P[:, 1].min())
    fm = m[F].all(1)
    area = 0.0; per = 0.0
    if fm.any():
        Q = V[F[fm]]
        a = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0])
        area = 1e6 * 0.5 * np.linalg.norm(a.sum(0))
        per = 1e3 * float(np.linalg.norm(np.stack([Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 1], Q[:, 0] - Q[:, 2]], 1), axis=2).sum() / 2)
    return len(P), fa, ac, area, per


if __name__ == '__main__':
    print('sole on one hoof bone, cap plane at z = 0; field footprint %.1f x %.1f mm' % (FIELD_FA, FIELD_AC))
    print('%-8s %-7s %-9s %-9s %-9s %-9s %s' % ('h', 'verts', 'fore-aft', 'across', 'shrink', 'shrink/h', 'ring: verts / area mm2 / perimeter mm'))
    for h in (0.010, 0.00875, 0.0075, 0.00625, 0.005, 0.004):
        net = S.Network([S.Bone('hoof', [CO, SO], HH.hoof_section, up=(0, 1, 0), cap='flat', cap_plane=GROUND)], h=h)
        V, F = net.mesh()
        s = sole_stats(V, F)
        if s is None:
            print('%-8.5f %-7d none' % (h, len(V))); continue
        n, fa, ac, area, per = s
        print('%-8.5f %-7d %-9.1f %-9.1f %-9.1f %-9.2f %d / %.0f / %.0f' % (h, len(V), fa, ac, FIELD_FA - fa, (FIELD_FA - fa) / (1000 * h), n, area, per))
