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



# 5. THE CONTROL VALIDATED AGAINST AN INDEPENDENTLY CONSTRUCTED ANSWER (main, 4:57 PM): two 1.2 mm slabs crossing by 0.2 mm.
#    Membership in the second slab is three inequalities - no mesh, no parity - so the analytic answer is the truth. A fine mesh must
#    reproduce it; a coarse one must report undecidable points rather than a number.
A_ = np.array([[0, 0, 0], [20, 20, 1.2]])
B_ = np.array([[5, 5, -1.0], [15, 15, 0.2]])
rng = np.random.default_rng(7)
pts = rng.uniform(A_[0], A_[1], (2000, 3))
truth = np.all((pts >= B_[0]) & (pts <= B_[1]), axis=1)
for label, div in (('fine 1.5 mm', (13, 13, 1)), ('coarse 14 mm', (1, 1, 1))):
    mB = B.box(tuple(0.5 * (B_[0] + B_[1])), tuple(B_[1] - B_[0]), div=div)   # box(center, size), not corner
    Vm, Fm = B._asmesh(mB); tri = Vm[Fm]
    el = float(np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2).max())
    und, got = B.inside_stability(mB, pts)
    dec = ~und; agree = int((got == truth).sum()); agree_dec = int((got[dec] == truth[dec]).sum())
    print('%-12s slab (%.1f mm tris): agreement %d of %d, analytic inside %d, undecidable %d'
          % (label, el, agree, len(pts), int(truth.sum()), int(und.sum())))
    ck('%s: where decidable, the analytic answer is reproduced' % label, agree_dec == int(dec.sum()),
       'decidable %d, agree %d' % (int(dec.sum()), agree_dec))
    if label.startswith('fine'):
        ck('fine mesh: every point decidable and all 2000 correct', not und.any() and agree == len(pts),
           'undecidable %d, agreement %d' % (int(und.sum()), agree))
    else:
        # HONEST NOTE: with interior query points the coarse mesh happens to be right too (2000 of 2000 here). The eagle's failure
        # needs points that make the ray GRAZE - on or within a triangle width of a surface - which is what inside_stability() flags
        # and what the near-surface cases above exercise. This case asserts only what it shows.
        ck('coarse mesh: interior points still answered correctly (grazing is the failure, not coarseness)', agree == len(pts),
           'agreement %d of %d' % (agree, len(pts)))



# 6. THE MEASURED CASE: rays that pass EXACTLY through a shared edge. Parity counts a crossing on a shared edge once or not at all, so
#    it misclassifies; the signed-distance test has no ray and gets all of them right. This is the eagle's signature - a fraction of
#    points near edges flipping - reproduced on a case where the truth is three inequalities.
Rd = B._rot(); ray = Rd.T @ np.array([0.0, 0.0, 1.0]); ray = ray / np.linalg.norm(ray)
box = B.box((0, 0, 0), (4, 4, 4)); Vb, Fb = B._asmesh(box)
edge_pts = np.array([[2, 2, z] for z in np.linspace(-1.8, 1.8, 60)] + [[2, y, 2] for y in np.linspace(-1.8, 1.8, 60)])
pts = np.vstack([e[None, :] - t * ray[None, :] for e in edge_pts for t in (0.5, 1.0, 2.0, 4.0)])
truth = np.all(np.abs(pts) <= 2.0, axis=1)
sdf_in, _ = B.inside_sdf((Vb, Fb), pts)
par_in = B.inside((Vb, Fb), pts, control=False, method='parity')
ck('edge-grazing rays: signed-distance test is exact (%d of %d)' % (int((sdf_in == truth).sum()), len(pts)),
   int((sdf_in == truth).sum()) == len(pts))
ck('edge-grazing rays: parity misclassifies %d of %d (the eagle signature)' % (int((par_in != truth).sum()), len(pts)),
   int((par_in != truth).sum()) > 0, 'parity correct %d of %d' % (int((par_in == truth).sum()), len(pts)))

# 7. THE GENERALISATION CHECK THAT OVERTURNED SECTION 6's CONCLUSION. Section 6 is measured on a 12-triangle box, where the signed-
#    distance test's 12 nearest triangle CENTROIDS are every triangle, so its sign is exact there and the result does not generalise.
#    On the real 70600-face tower the nearest centroid is not the nearest triangle and the sign goes wrong near the surface. Truth
#    here is the GENERALIZED WINDING NUMBER, an independent instrument: |w| = 1 inside a clean box, 0 outside (checked on 40 points).
Vt = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests', 'data', 'tower_merged_V.npy'))
Ft = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests', 'data', 'tower_merged_F.npy'))


def _winding(V, F, P):
    T = V[F]
    out = np.empty(len(P))
    for i in range(0, len(P), 25):
        p = P[i:i + 25, None, :]
        u, v, w = T[:, 0] - p, T[:, 1] - p, T[:, 2] - p
        nu, nv, nw = (np.linalg.norm(x, axis=2) for x in (u, v, w))
        num = (u * np.cross(v, w)).sum(2)
        den = nu * nv * nw + (u * v).sum(2) * nw + (u * w).sum(2) * nv + (v * w).sum(2) * nu
        out[i:i + 25] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return out


_bx = B.box((0, 0, 0), (2, 2, 2)); _bV, _bF = B._asmesh(_bx)
_rq = np.random.default_rng(3).uniform(-3, 3, (40, 3))
_w = _winding(_bV, _bF, _rq); _t = np.all(np.abs(_rq) <= 1.0, axis=1)
ck('winding-number truth is sound on a box (%d of 40)' % int(((np.abs(_w) > 0.5) == _t).sum()),
   int(((np.abs(_w) > 0.5) == _t).sum()) == 40)

cq = Vt.min(0) + np.random.default_rng(0).random((8000, 3)) * (Vt.max(0) - Vt.min(0))
par = B.inside((Vt, Ft), cq, control=False)          # the default path, named
sdf, _sd = B.inside_sdf((Vt, Ft), cq)
dis = np.nonzero(par != sdf)[0]
wt = np.abs(_winding(Vt, Ft, cq[dis])) > 0.5
ck('tower 70600 faces: default (parity) matches winding truth on every disputed point (%d of %d)' % (int((par[dis] == wt).sum()), len(dis)),
   bool((par[dis] == wt).all()) and len(dis) > 0, 'disputed %d of 8000' % len(dis))
ck('tower: signed-distance test is wrong on those points (%d of %d) - the reason it is not the default' % (int((sdf[dis] != wt).sum()), len(dis)),
   int((sdf[dis] != wt).sum()) == len(dis))

print('\n%s' % ('ALL OK' if not bad else 'FAILURES: %s' % bad))
sys.exit(1 if bad else 0)
