"""Measurements for the eagle exam: joint creases, cross sections against their own nominal, and the local-edit test.

  python3 scenes/eagle_probe.py crease
  python3 scenes/eagle_probe.py section
  python3 scenes/eagle_probe.py local        # beak 1.00 vs 1.10, everything else identical
  python3 scenes/eagle_probe.py thin         # resolution arithmetic for a stiff blade at body scale
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

import skin1 as S           # noqa: E402
import eagle as E           # noqa: E402


def creases(net, V, F, span=1.2):
    ang, ca, mid = S.edge_dihedral(V, F)
    rows = []
    for (i, j, rho, q, reach, gate, bis, rm) in net.joints:
        d = np.linalg.norm(mid - q, axis=1) < span * max(rm, rho * 2.0, 0.004)
        rows.append(dict(joint=net.bones[j].name, parent=net.bones[i].name, rho=float(rho),
                         gate=float(gate), n=int(d.sum()),
                         concave=float(ca[d].max()) if d.any() else 0.0,
                         planar=float(ang[d].max()) if d.any() else 0.0))
    return rows


def section_area(net, name, us=(0.3, 0.6, 0.9), nphi=48, up=None):
    """The union's own cross-section, cast as rays out from the bone axis, against the bone's nominal section."""
    i = net.index[name]
    b = net.bones[i]
    path = net.paths[i]
    ub = b.up if not isinstance(b.up, str) else (0, 0, 1)
    up0 = np.array(up if up is not None else ub, float)
    phi = np.linspace(0.0, 2.0 * np.pi, nphi, endpoint=False)
    rows = []
    for u in us:
        k = int(round(u * (len(path) - 1)))
        p = path[k]
        T = S._tangent(b.ctrl, u)
        B = up0 - (up0 @ T) * T
        B = B / max(np.linalg.norm(B), 1e-12)
        N = np.cross(T, B)
        D = np.cos(phi)[:, None] * B + np.sin(phi)[:, None] * N
        lo = np.full(nphi, 1e-4)
        hi = np.full(nphi, 0.40)
        for _ in range(42):
            mid = 0.5 * (lo + hi)
            inside = net.field(p + mid[:, None] * D) < 0.0
            lo = np.where(inside, mid, lo)
            hi = np.where(inside, hi, mid)
        r = 0.5 * (lo + hi)
        P = p + r[:, None] * D
        x = (P - p) @ B
        y = (P - p) @ N
        A = 0.5 * abs(float(np.sum(x * np.roll(y, -1) - y * np.roll(x, -1))))
        a0 = S.nominal_area(b.section, u)
        rows.append((name, u, A, a0, 100.0 * (A / a0 - 1.0)))
    return rows


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'crease'
    net, V, F = E.build()
    print('stage %d, %d bones, %d verts, h %.4f' % (E.STAGE, len(net.bones0), len(V), E.H))
    if mode == 'crease':
        for r in creases(net, V, F):
            ang, ca, mid = S.edge_dihedral(V, F)
            j = [x for x in net.joints if net.bones[x[1]].name == r['joint']][0]
            d = np.linalg.norm(mid - j[3], axis=1) < 1.2 * max(j[7], 2 * j[2], 0.004)
            c = ca[d] if d.any() else np.zeros(1)
            print('  %-14s <- %-11s rho %.4f gate %.2f n %5d  concave p50 %.1f p99 %.1f max %.1f  edges>60deg %d'
                  % (r['joint'], r['parent'], r['rho'], r['gate'], r['n'], np.percentile(c, 50),
                     np.percentile(c, 99), c.max(), int((c > 60).sum())))
    elif mode == 'section':
        for nm, us in (('trunk', (0.25, 0.55, 0.85)), ('neck', (0.4, 0.8)), ('tail', (0.15, 0.6, 0.95)),
                       ('keel', (0.5,)), ('tibiaR', (0.3, 0.9)), ('tarsusR', (0.5,))):
            for row in section_area(net, nm, us):
                print('  %-10s u=%.2f  area %.6f  nominal %.6f  %+6.1f%%' % (nm, row[1], row[2], row[3], row[4]))
    elif mode == 'body':
        # the section progression down the body: rays in the plane perpendicular to the trunk axis
        i = net.index['trunk']
        b = net.bones[i]
        path = net.paths[i]
        print('  station   x       depth   width   area     (perpendicular to the trunk axis, union of all bones)')
        for u in np.linspace(0.05, 0.95, 10):
            k = int(round(u * (len(path) - 1)))
            p0 = path[k]
            T = S._tangent(b.ctrl, u)
            B = np.array([0.0, 0.0, 1.0]) - (np.array([0.0, 0.0, 1.0]) @ T) * T
            B /= np.linalg.norm(B)
            N = np.cross(T, B)
            phi = np.linspace(0, 2 * np.pi, 96, endpoint=False)
            D = np.cos(phi)[:, None] * B + np.sin(phi)[:, None] * N
            lo = np.full(96, 1e-4)
            hi = np.full(96, 0.40)
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                ins = net.field(p0 + mid[:, None] * D) < 0
                lo = np.where(ins, mid, lo)
                hi = np.where(ins, hi, mid)
            r = 0.5 * (lo + hi)
            P = p0 + r[:, None] * D
            x = (P - p0) @ B
            y = (P - p0) @ N
            A = 0.5 * abs(float(np.sum(x * np.roll(y, -1) - y * np.roll(x, -1))))
            dep = r[0] + r[48]
            wid = r[24] + r[72]
            print('  u=%.2f  x%+.3f  %.4f  %.4f  %.6f   depth/width %.2f' % (u, p0[0], dep, wid, A, dep / wid))
    elif mode == 'save':
        np.save('/tmp/eagle_%s.npy' % (sys.argv[2] if len(sys.argv) > 2 else 'A'), V)
        print('  saved %d verts' % len(V))
    elif mode == 'local':
        # one number changes: the beak's length scale. Everything else identical.
        A = V
        t = time.time()
        net2, V2, F2 = E.build(h=E.H)
        # rebuild with the beak scaled
        os.environ['EBEAK'] = '1.10'
        import importlib
        importlib.reload(E)
        net3, V3, F3 = E.build()
        print('  rebuild %.1f s; verts %d -> %d' % (time.time() - t, len(V2), len(V3)))
        lo2, hi2 = V2.min(0), V2.max(0)
        lo3, hi3 = V3.min(0), V3.max(0)
        print('  bbox A %s .. %s' % (lo2.round(4), hi2.round(4)))
        print('  bbox B %s .. %s' % (lo3.round(4), hi3.round(4)))
        print('  bbox change %s' % (hi3 - hi2).round(4))
        from scipy.spatial import cKDTree
        d, idx = cKDTree(V3).query(V2)
        beak = (V2[:, 0] > 0.20) & (V2[:, 2] > 0.36)
        far = V2[:, 0] < -0.25
        for nm, m in (('whole mesh', np.ones(len(V2), bool)), ('beak region', beak), ('tail, x<-0.25', far)):
            if m.any():
                print('  %-16s n %6d  move p50 %.5f  p99 %.5f  max %.5f  (in cells: %.2f %.2f %.2f)'
                      % (nm, m.sum(), np.percentile(d[m], 50), np.percentile(d[m], 99), d[m].max(),
                         np.percentile(d[m], 50) / E.H, np.percentile(d[m], 99) / E.H, d[m].max() / E.H))
        print('  share of the whole mesh moving more than half a cell: %.1f%%' % (100.0 * (d > 0.5 * E.H).mean()))
    elif mode == 'thin':
        # how fine a grid a stiff blade needs, and what that costs at wing scale
        span = 2.02
        for t_blade in (0.0016, 0.0008, 0.0004):
            h = 0.5 * t_blade
            for name, box in (('folded bird 0.62 x 0.19 x 0.42', (0.62, 0.19, 0.42)),
                              ('spread wings 0.72 x 2.02 x 0.45', (0.72, 2.02, 0.45))):
                cells = np.prod([b / h for b in box])
                print('  blade half-thickness %.4f m -> h %.4f: %-34s %.3g cells (%.1f GB at 1 byte/cell)'
                      % (t_blade, h, name, cells, cells / 1e9))
        print('  for reference the body mesh above is built at h %.4f' % E.H)


if __name__ == '__main__':
    main()
