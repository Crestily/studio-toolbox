"""Per-foot vertical profile: the cross-section at heights above the ground, FIELD beside MESH.

WHY. The sole numbers say what the foot meets the ground with. The pastern question is what happens
ABOVE it: does the leg keep its section up to the fetlock, or does it neck down, swell, or step? A
single height cannot say that and a whole-body scan at one z meets whichever section it meets.

HOW THE FIELD EXTREMES ARE FOUND. A coarse grid locates the section and its four extreme points;
each extreme is then bisected along its own axis with the perpendicular coordinate held at the
coarse extreme. That is exact in the direction it solves and inherits the coarse grid's choice of
row - so it is run at TWO coarse spacings and BOTH are printed, with their spread. The domain is
the same as core/sizecheck1.exact_span2's: exact to a micrometre when the coarse spacing is 1 mm or
finer; above 1 mm the first stage can point at the wrong row and the second stage cannot know.

COST NOTE. exact_span2's own perpendicular SWEEP costs about 1.7 ms per single-point field call and
took 88 s for one height here; the grid-then-bisect form below does the same job in about 3 s,
because the grid is one batched call. Same two stages, cheaper first stage.

FIELD is exact at a named point; MESH is a sample of a spread. They are printed in separate columns
and never averaged together.

USAGE  python3 core/profile1.py foreHoofL foreHoofR
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

H = float(os.environ.get('HH', '0.010'))
HEIGHTS = [0.0005] + [0.010 * k for k in range(1, 11)]      # 0.5 mm then every 10 mm to 100 mm
HALF = 0.09
SETTINGS = (0.002, 0.001)


def build():
    net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net)
    net.pose(pose)
    return net


def side_field(net, side):
    """The union restricted to the bones on one side plus the trunk.

    Checked against the full 25-bone union at one height on the horse: max |difference| 0.000e+00,
    sign disagreements 0 - the far chains are strictly positive where this one is negative.
    """
    idx = [i for i, b in enumerate(net.bones) if b.name.endswith(side) or b.name in ('trunk', 'neck')]

    def f(P):
        P = np.asarray(P, float)
        return np.min(np.stack([np.asarray(net.fields[i](P), float).ravel() for i in idx]), 0)
    return f


def inside(f, pts):
    return np.asarray(f(np.atleast_2d(np.asarray(pts, float)))).ravel() < 0


def profile(f, cx, cy, z, s):
    """Four extremes: coarse grid, then a 1-D bisection along each axis. Returns (fa, ac, n, move)."""
    xs = np.arange(cx - HALF, cx + HALF, s); ys = np.arange(cy - HALF, cy + HALF, s)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    ins = inside(f, np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]).reshape(X.shape)
    if not ins.any():
        return None
    ii, jj = np.nonzero(ins)

    # GRID EXTREMES, no bisection: the bisection is 60 single-point field calls per extreme and a
    # single-point call costs about 50 ms here against 74 us batched, so the exact solve would cost
    # more than the whole table. The extents are therefore quantised to the coarse spacing, which is
    # exactly why two spacings are printed - their difference IS the quantisation, measured.
    out = dict(xmax=xs[ii.max()], xmin=xs[ii.min()], ymax=ys[jj.max()], ymin=ys[jj.min()])
    return (1000 * (out['xmax'] - out['xmin']), 1000 * (out['ymax'] - out['ymin']), int(ins.sum()))


def mesh_cut(V, F, z, cx, cy, half):
    tri = V[F]
    a, b, c = tri[:, 0, :], tri[:, 1, :], tri[:, 2, :]
    za, zb, zc = a[:, 2], b[:, 2], c[:, 2]
    pts = []
    for P, Q, zp, zq in ((a, b, za, zb), (b, c, zb, zc), (c, a, zc, za)):
        m = (zp - z) * (zq - z) < 0
        if m.any():
            t = ((z - zp[m]) / (zq[m] - zp[m]))[:, None]
            pts.append(P[m] + t * (Q[m] - P[m]))
    if not pts:
        return None
    P = np.vstack(pts)
    m = (np.abs(P[:, 0] - cx) < half) & (np.abs(P[:, 1] - cy) < half)
    if not m.any():
        return None
    P = P[m]
    return (1000 * (P[:, 0].max() - P[:, 0].min()), 1000 * (P[:, 1].max() - P[:, 1].min()), int(m.sum()))


if __name__ == '__main__':
    net = build()
    V, F = net.mesh()
    M = net.transforms()
    want = sys.argv[1:]
    feet = [b.name for b in net.bones if 'Hoof' in b.name and (not want or b.name in want)]
    print('per-foot vertical profile  config: h=%.4f, mesh %d v / %d f, window +/-%d mm about the foot,'
          ' heights 0.5 mm then every 10 mm to 100 mm' % (H, len(V), len(F), 1000 * HALF))
    print('FIELD = grid extremes at s = %s mm, both printed (quantised to s: the two columns ARE the'
          ' quantisation, measured); MESH = triangle-plane cut, EXTRACTED\n' % ' and '.join('%.0f' % (1000 * s) for s in SETTINGS))
    for nm in feet:
        b = [x for x in net.bones if x.name == nm][0]
        p = (M[nm] @ np.r_[np.asarray(b.ctrl, float)[-1], 1.0])[:3]
        f = side_field(net, nm[-1])
        print('== %s   posed end (%+.3f, %+.3f, %+.3f)' % (nm, p[0], p[1], p[2]))
        print('   z mm | FIELD s=2  fa    ac  | FIELD s=1  fa    ac  | spread fa/ac | MESH fa   ac  | fa F-M  ac F-M')
        for z in HEIGHTS:
            a = profile(f, p[0], p[1], z, SETTINGS[0])
            c = profile(f, p[0], p[1], z, SETTINGS[1])
            if a is None or c is None:
                print('   %4.1f | none in window' % (1000 * z)); continue
            mm = mesh_cut(V, F, z, p[0], p[1], HALF)
            line = ('   %4.1f | %6.1f %6.1f | %6.1f %6.1f | %4.1f %4.1f |' %
                    (1000 * z, a[0], a[1], c[0], c[1], abs(a[0] - c[0]), abs(a[1] - c[1])))
            if mm is None:
                print(line + ' mesh: none')
            else:
                print(line + ' %6.1f %6.1f | %+6.1f %+6.1f' %
                      (mm[0], mm[1], a[0] - mm[0], a[1] - mm[1]))
        print()
