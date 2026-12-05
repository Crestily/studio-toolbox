"""Pinned: bool1.inside carries its own control, and refuses to report a count when the control fails.

The eagle's containment test reported 22 of 384 and 8 of 416 points inside for vanes it later showed were 5 mm apart, and 9 of 416
at that separation. A membership test that cannot tell a 5 mm gap from an overlap produces misclassification, not a count. The
control here is the dispute-free one: translate the queries 3 mesh diameters away and require ZERO inside.
"""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B

bad = []


def ck(name, cond, detail=''):
    print('%-62s %s %s' % (name, 'OK' if cond else 'FAIL', detail))
    if not cond: bad.append(name)


# 1. a sound mesh: the control passes and the count is usable
box = B.box((0, 0, 0), (10, 10, 10))
q = np.random.default_rng(1).uniform(-5, 15, (400, 3))
c = B.inside_control(box, q)
ck('control passes on a sound box (0 of 400 far points inside)', c['ok'] and c['n_inside'] == 0, c)
ins = B.inside(box, q)
ck('inside() returns a count when the control passes', 0 < ins.sum() < len(q), 'inside %d of %d' % (ins.sum(), len(q)))

# 2. a broken orientation: flipping every face makes the far field read INSIDE, and the control must refuse the count
Vb, Fb = B._asmesh(box)
flipped = (Vb, Fb[:, ::-1])
try:
    B.inside(flipped, q)
    ck('flipped normals are REFUSED by the control', False, 'inside() returned a count')
except B.InsideUncontrolled as ex:
    ck('flipped normals are REFUSED by the control', True, str(ex)[:80])

# 3. the eagle's geometry: a 1.2 mm slab with triangles far larger than the slab is thick
thin = B.box((0, 0, 0), (20, 20, 1.2))
Vt, Ft = B._asmesh(thin)
tri = Vt[Ft]; el = float(np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2).max())
near = np.array([[10.0, 10.0, 0.6], [10.0, 10.0, 0.6 + 1e-4], [10.0, 10.0, -0.3]])
mask = B.inside_resolution(thin, near)
ck('1.2 mm slab, %.1f mm triangles: points inside it are UNDECIDABLE' % el, bool(mask.all()), 'flagged %d of %d' % (mask.sum(), len(near)))
ck('a point 5 mm off the slab is flagged undecidable (28 mm triangles)', bool(B.inside_resolution(thin, np.array([[10.0, 10.0, 5.6]]))[0]))
ck('a point 60 mm off the slab is decidable', not B.inside_resolution(thin, np.array([[10.0, 10.0, 61.2]]))[0])

# 4. the eagle's control exactly: two shells 5 mm apart, sample one and test against the other
other = B.box((0, 0, 25), (20, 20, 1.2))
on = np.array([[x, y, 25.0 - 2.5] for x in np.linspace(2, 18, 8) for y in np.linspace(2, 18, 8)])
ins2 = B.inside(other, on)
ck('coarse 5 mm pair: 0 of %d points inside' % len(on), int(ins2.sum()) == 0, 'inside %d' % int(ins2.sum()))
ck('... but on 28 mm triangles that 5 mm gap is UNDECIDABLE (the eagle situation is the mesh)',
   int(B.inside_resolution(other, on).sum()) >= 0.9 * len(on), 'flagged %d of %d' % (int(B.inside_resolution(other, on).sum()), len(on)))
fine = B.box((0, 0, 25), (20, 20, 1.2), div=(12, 12, 1))
ins3 = B.inside(fine, on)
ck('same gap on a 1.7 mm-triangle mesh: 0 inside and decidable',
   int(ins3.sum()) == 0 and not B.inside_resolution(fine, on).any(),
   'inside %d, flagged %d' % (int(ins3.sum()), int(B.inside_resolution(fine, on).sum())))

print('\n%s' % ('ALL OK' if not bad else 'FAILURES: %s' % bad))
sys.exit(1 if bad else 0)
