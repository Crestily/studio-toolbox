"""Subcell structure census: for every mesh vertex, sample the raw field at a quarter and three quarters of a cell along the
vertex normal, on both sides. Report every vertex where the sign at the quarter and the sign at the three quarters differ:
the field turns back inside one cell there, which is a pocket or a second sheet the mesh cannot show.

A closed mesh with zero boundary edges says nothing about this: the mesh can be watertight and still sit on a surface that has
a sheet of air underneath it, because a field that only reports inside or outside has no name for the air.

General by construction: it needs a field, a mesh and a cell size, and no knowledge of the object.
"""
import numpy as np


def vertex_normals(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    n = np.zeros_like(V)
    for k in range(3):
        np.add.at(n, F[:, k], fn)
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    ln[ln == 0] = 1.0
    return n / ln


def census(V, F, field, h, fracs=(0.25, 0.75), chunk=20000):
    V = np.asarray(V, float)
    n = vertex_normals(V, F)
    a, b = fracs
    flag = np.zeros(len(V), bool)
    detail = np.full(len(V), np.nan)
    for s in range(0, len(V), chunk):
        v = V[s:s + chunk]; nn = n[s:s + chunk]
        out0 = np.asarray(field(v + nn * (a * h)), float)
        out1 = np.asarray(field(v + nn * (b * h)), float)
        in0 = np.asarray(field(v - nn * (a * h)), float)
        in1 = np.asarray(field(v - nn * (b * h)), float)
        bad = (np.sign(out0) != np.sign(out1)) | (np.sign(in0) != np.sign(in1))
        flag[s:s + chunk] = bad
        # how far the field gets on the side that turns back: the depth of the pocket, in mm
        depth = np.where(np.sign(out0) != np.sign(out1), np.abs(out0), np.abs(in0))
        detail[s:s + chunk] = depth
    return flag, detail, n


if __name__ == '__main__':
    import sys, os
    sys.path[:0] = ['/tmp/studio-toolbox/core', '/tmp/studio-toolbox/scenes', '/tmp/studio-toolbox/scripts']
    os.chdir('/tmp/studio-toolbox')
    import capital as S, skin1
    npz = sys.argv[1]; h = float(sys.argv[2])
    z = np.load(npz); V = np.asarray(z['V'], float); F = np.asarray(z['F'], int)
    fs = [S.bell(), S.abacus(), S.volutes(), S.leaf('lower'), S.leaf('upper')]
    radii = [0, 0.02, 0.025, 0.012, 0.012]

    def d(Q):
        out = fs[0](Q)
        for f, r in zip(fs[1:], radii[1:]):
            out = skin1.fillet_union(out, f(Q), r)
        return out
    flag, depth, n = census(V, F, d, h)
    print('RES census %s h %.1f mm: vertices %d, subcell sign-turn %d (%.2f per cent)' % (os.path.basename(npz), h * 1e3, len(V), int(flag.sum()), 100.0 * flag.mean()), flush=True)
    if flag.any():
        P = V[flag]; dep = depth[flag] * 1e3
        r = np.hypot(P[:, 0], P[:, 1]); az = np.degrees(np.arctan2(P[:, 1], P[:, 0]))
        print('RES pocket depth (mm): median %.3f p90 %.3f max %.3f' % (np.median(dep), np.percentile(dep, 90), dep.max()), flush=True)
        print('RES where: r %.3f-%.3f, z %.3f-%.3f, azimuth bins %s' % (r.min(), r.max(), P[:, 2].min(), P[:, 2].max(), np.histogram(az, bins=np.arange(-180, 181, 45))[0].tolist()), flush=True)
        idx = np.argsort(-dep)[:8]
        for i in idx:
            print('   (%.4f,%.4f,%.4f) r %.4f z %.4f az %+.1f depth %.3f mm' % (P[i, 0], P[i, 1], P[i, 2], r[i], P[i, 2], az[i], dep[i]), flush=True)
