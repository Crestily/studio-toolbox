"""THE WALL, MEASURED ON THE BUILT MESH: at a station along a bone, the distance from a surface point to the nearest
surface point on the OPPOSITE side of the section. Not a band, not a sample spacing, not a projection: two points on the
two sheets, the distance between them.

  python3 scenes/wall_probe.py scenes/eagle.py handR 0.5 [--slab 0.0015] [--up 0,0,1]

Why not read it off the section function: the section is the caller's INTENT. The mesh is what the kernel built from it,
after the frame, the resampling, the fillet union and the grid. When the two disagree the mesh is the bird.

A wall under one cell cannot be resolved by any renderer (the same law that made the vanes 1.2 mm and not zero), so every
report carries the cell size beside the number. `slab` is how thick a slice of the section is taken about the station;
it must be thin enough that the section does not change across it and thick enough to hold a few vertex rings.
"""
import os
import sys
import importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

from core41 import spline, _frames, _resample      # noqa: E402


def vnormals(V, F):
    """Area-weighted vertex normals: the cross product is twice the triangle area, so summing un-normalised face
    normals weights each face by its area without a second pass."""
    e1 = V[F[:, 1]] - V[F[:, 0]]
    e2 = V[F[:, 2]] - V[F[:, 0]]
    fn = np.cross(e1, e2)
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def station_frame(bone, u, up):
    # a two-control-point bone (the hand) has no spline to resample: spline() needs three. _resample gives the same
    # path the sweep uses, so the station is on the bone and not at one of its ends.
    P = spline(bone.ctrl, 0.002) if len(bone.ctrl) > 2 else _resample(np.asarray(bone.ctrl, float), 0.002)[0]
    T, B, N = _frames(P, up)
    i = int(np.clip(round(u * (len(P) - 1)), 0, len(P) - 1))
    w, h, n_, dx, dy = _sect(bone.section, np.array([u]))
    return P[i], T[i], B[i], N[i], float(w[0]), float(h[0])


def _sect(section, u):
    from core41 import _sect as s
    return s(section, u)


def main():
    argv = sys.argv[1:]
    opt = {}
    args = []
    i = 0
    while i < len(argv):
        t = argv[i]
        if t.startswith('--'):
            opt[t] = argv[i + 1]
            i += 1
        else:
            args.append(t)
        i += 1
    scene, bname = args[0], args[1]
    us = [float(t) for t in (args[2] if len(args) > 2 else '0.5').split(',')]
    slab = float(opt.get('--slab', 0.0015))

    spec = importlib.util.spec_from_file_location('probe_scene', scene)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    V, F = np.asarray(m.V, float), np.asarray(m.F, int)
    NV = vnormals(V, F)
    bones = {b.name: b for b in m.NET.bones0}
    sides = [bname] if bname[-1] in 'RL' and bname in bones else [bname + 'R', bname + 'L']
    missing = [t for t in sides if t not in bones]
    if missing:
        print('bones: %s' % ', '.join(sorted(bones)))
        raise SystemExit('no bone %s' % ', '.join(missing))

    # the cell: the longest edge in the mesh, which is what a renderer has to resolve
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    print('mesh %d verts %d faces  edge median %.4f p95 %.4f max %.4f m  (scene h %s)'
          % (len(V), len(F), np.median(L), np.percentile(L, 95), L.max(),
             os.environ.get('EH', 'default')))
    print('%-6s %-22s %-14s %8s %8s %8s  %s' % ('bone', 'station (m)', 'section w,h (mm)', 'wall mm',
                                                'xc', 'at u', 'n pairs'))

    for bname2 in sides:
        bone = bones[bname2]
        for u in us:
            c, T, B, N, w, h = station_frame(bone, u, bone.up)
            d = (V - c) @ T
            sel = np.abs(d) < slab
            P, Nn = V[sel], NV[sel]
            if len(P) < 8:
                print('  %-6s u=%.2f: only %d verts in the slab' % (bname2, u, len(P)))
                continue
            b = (P - c) @ B
            n = (P - c) @ N
            c_chord = 2.0 * h
            xc = n / c_chord + 0.30
            up_, dn_ = b > 0, b < 0
            print('%-6s u=%.2f station %s  section w %.1f h %.1f mm  chord %.1f mm  %d verts in slab'
                  % (bname2, u, str(c.round(4)), 1000 * w, 1000 * h, 1000 * c_chord, len(P)))
            if up_.sum() == 0 or dn_.sum() == 0:
                print('        no straddling pair in the slab')
                continue
            # THE WALL AT A CHORD STATION: the nearest distance between a point on the upper sheet and a point on the
            # lower sheet of the SAME chord station. Straddling the chord line is what makes them opposite sides; two
            # points that merely face each other round a fillet are on the same sheet.
            Pu, Pd = P[up_], P[dn_]
            xcu, xcd = xc[up_], xc[dn_]
            rows = []
            for lo_, hi_ in ((0.0, 0.05), (0.05, 0.15), (0.15, 0.30), (0.30, 0.50), (0.50, 0.70),
                             (0.70, 0.85), (0.85, 0.95), (0.95, 1.01)):
                ku = (xcu >= lo_) & (xcu < hi_)
                kd = (xcd >= lo_) & (xcd < hi_)
                if ku.sum() == 0 or kd.sum() == 0:
                    continue
                D = np.linalg.norm(Pu[ku][:, None, :] - Pd[kd][None, :, :], axis=2)
                k = np.unravel_index(int(np.argmin(D)), D.shape)
                rows.append((lo_, hi_, float(D[k]), float(xcu[ku][k[0]]), float(xcd[kd][k[1]])))
            for lo_, hi_, dd, xu, xd in rows:
                flag = '  <-- UNDER A CELL' if dd < 0.006 else ''
                print('        xc %.2f-%.2f  wall %6.3f mm  (upper xc %.3f, lower xc %.3f)%s'
                      % (lo_, hi_, 1000 * dd, xu, xd, flag))
            if rows:
                wmin = min(rows, key=lambda r: r[2])
                print('        THINNEST %6.3f mm at xc %.2f-%.2f' % (1000 * wmin[2], wmin[0], wmin[1]))


if __name__ == '__main__':
    main()
