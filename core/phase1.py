"""Grid phase, isolated: hold h fixed, translate the extraction grid, print the footprint.

The only test that separates the two variables. If the footprint moves by the spread the h table
shows, phase is the mechanism and its size is measured. If it holds to a tenth of a millimetre,
phase is dead and the oscillation comes from somewhere else.
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH, core12 as C12

CO = np.array([0.0, 0.0, 0.110]); SO = np.array([0.020, 0.0, 0.004])
GROUND = (np.zeros(3), np.array([0.0, 0.0, -1.0]))

for h in ([float(v) for v in sys.argv[1:]] or [0.010, 0.0075]):
    net = S.Network([S.Bone('hoof', [CO, SO], HH.hoof_section, up=(0, 1, 0), cap='flat', cap_plane=GROUND)], h=h)
    f = net.fields[0]
    lo = np.asarray(f.bmin, float); hi = np.asarray(f.bmax, float)
    print('h = %.4f   field footprint 150.0 x 133.0 mm   grid translated by fractions of one cell' % h)
    out = []
    for frac in (0.0, 0.10, 0.25, 0.50, 0.75):
        off = np.array([frac * h, 0.3 * frac * h, 0.7 * frac * h])
        V, F, _ = C12.mesh_extract(f, lo + off, hi + off, h=h, coarse=4)
        m = V[:, 2] < 0.0015
        if not m.any():
            print('   offset %.2f cell: none' % frac); continue
        P = V[m]
        fa = 1000 * (P[:, 0].max() - P[:, 0].min()); ac = 1000 * (P[:, 1].max() - P[:, 1].min())
        out.append((fa, ac))
        print('   offset %.2f cell  %3d verts   fore-aft %6.1f   across %6.1f' % (frac, len(V), fa, ac))
    if out:
        a = np.array(out)
        print('   SPREAD at fixed h: fore-aft %.1f mm, across %.1f mm' % (a[:, 0].max() - a[:, 0].min(), a[:, 1].max() - a[:, 1].min()))
