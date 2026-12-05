"""CUT THE BUILT MESH WITH A PLANE THROUGH A BONE STATION AND READ THE SECTION IT ACTUALLY HAS.

  python3 scenes/section_probe.py scenes/eagle.py hand 0.5

A vertex-pair search on the surface is the wrong instrument for a wall: the mesh has no vertices at the trailing edge
(there are none to have - the two sheets meet there), so the nearest opposite-facing pair is wherever the grid happened
to put points, and it is not the wall. The section curve is: cut the triangles that cross the station plane, take the
segment each one leaves, and the two sheets of the section are then exact polylines. The wall at the trailing edge is the
distance between the two sheets at the LAST chord station the mesh has, which is the only trailing edge a renderer can
see.

Reports, in mm: chord, max thickness, the chord where the wall first drops under the cell, the wall at the last chord
station, and the mesh's own cell, so a number can never be read without the resolution it was read at.
"""
import os
import sys
import importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

from core41 import spline, _frames, _resample      # noqa: E402


def path_of(bone, ds=0.002):
    return spline(bone.ctrl, ds) if len(bone.ctrl) > 2 else _resample(np.asarray(bone.ctrl, float), ds)[0]


def cut(V, F, c, T):
    """Every triangle that crosses the plane (p - c).T = 0 leaves one segment: the intersection of the plane with the
    triangle, which is a straight line between the two edge crossings."""
    d = (V - c) @ T
    s = np.sign(d)
    segs = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        ia, ib = F[:, a], F[:, b]
        cross = (s[ia] * s[ib]) < 0
        if not cross.any():
            continue
        ia, ib = ia[cross], ib[cross]
        t = d[ia] / (d[ia] - d[ib])
        segs.append(V[ia] + (V[ib] - V[ia]) * t[:, None])
    return np.vstack(segs) if segs else np.zeros((0, 3))


def main():
    argv = sys.argv[1:]
    args = [t for t in argv if not t.startswith('--')]
    opt = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith('--'):
            opt[argv[i]] = argv[i + 1]
            i += 1
        i += 1
    scene, bname = args[0], args[1]
    us = [float(t) for t in (args[2] if len(args) > 2 else '0.5').split(',')]

    spec = importlib.util.spec_from_file_location('probe_scene', scene)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    V, F = np.asarray(m.V, float), np.asarray(m.F, int)
    bones = {b.name: b for b in m.NET.bones0}
    sides = [bname] if bname in bones else [bname + 'R', bname + 'L']
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    cell = np.median(np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1))
    print('cell (median edge) %.2f mm  |  %d verts %d faces' % (1000 * cell, len(V), len(F)))

    for bn in sides:
        bone = bones[bn]
        P = path_of(bone)
        T, B, N = _frames(P, bone.up)
        for u in us:
            i = int(np.clip(round(u * (len(P) - 1)), 0, len(P) - 1))
            c, Ti, Bi, Ni = P[i], T[i], B[i], N[i]
            from core41 import _sect
            w, h, n_, dx, dy = _sect(bone.section, np.array([u]))
            w, h = float(w[0]), float(h[0])
            Q = cut(V, F, c, Ti)
            # keep the ring near the section's own centre: the cut plane also crosses whatever else is in its way
            q = Q - c
            # THE CUT PLANE ALSO CROSSES THE NEIGHBOURS. A wrist fillet or the forearm's own section lies in the same
            # plane and stretches the chord range, which made the chord bins index empty space on one wing and the
            # section on the other. Keep only points inside a box of the SECTION's own size: +-2.5 thickness and
            # -0.45..+0.85 chord about the bone.
            nb, nn = q @ Bi, q @ Ni
            keep = (np.abs(nb) < 2.5 * w) & (nn > -0.45 * 2 * h) & (nn < 0.85 * 2 * h)
            q = q[keep]
            n = q @ Ni
            b = q @ Bi
            chord = 2.0 * h
            xc = n / chord + 0.30
            print('\n%s u=%.2f  declared w %.2f h %.2f mm (chord %.1f mm)  |  cut %d points' %
                  (bn, u, 1000 * w, 1000 * h, 1000 * chord, len(q)))
            print('  built chord %.1f mm  (declared %.1f)   built max thickness %.2f mm (declared %.2f)'
                  % (1000 * (n.max() - n.min()), 1000 * chord, 1000 * (b.max() - b.min()), 2000 * w))
            print('  chord stations from the bone, mm: LE %+.1f (declared %+.1f)  TE %+.1f (declared %+.1f)'
                  % (1000 * n.min(), -300.0 * h, 1000 * n.max(), 700.0 * h))
            if len(q) < 6:
                continue
            # the wall at each chord station: the gap between the upper sheet (b>0) and the lower (b<0)
            order = np.argsort(n)
            ns, bs = n[order], b[order]
            lo_, hi_ = 0.0, 1.0
            bins = np.linspace(lo_, hi_, 21)
            rows = []
            for k in range(len(bins) - 1):
                lo2 = n.min() + (n.max() - n.min()) * bins[k]
                hi2 = n.min() + (n.max() - n.min()) * bins[k + 1]
                sel = (n >= lo2) & (n <= hi2)
                if sel.sum() < 2:
                    continue
                bb = b[sel]
                if (bb > 0).any() and (bb < 0).any():
                    rows.append((bins[k], bins[k + 1], 1000 * (bb.max() - bb.min())))
            for r in rows:
                print('    chord %.2f-%.2f of the built section: wall %6.2f mm%s'
                      % (r[0], r[1], r[2], '   <-- UNDER THE CELL' if r[2] < 1000 * cell else ''))
            if rows:
                last = rows[-1]
                print('  AT THE MESH\'S TRAILING EDGE (chord %.2f-%.2f): wall %.2f mm = %.2f cells'
                      % (last[0], last[1], last[2], last[2] / (1000 * cell)))


if __name__ == '__main__':
    main()
