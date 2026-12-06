"""Pinned: mesh_field(V, F, h), the mesh-to-signed-distance converter G5 needs.

The spec is docs/LAMP_complex1_CONVERTER_SPEC.md (branch lamp-complex1, 8680ee0). This file is the acceptance
criterion for it, and it is written so that every claim the spec makes about the field has a number beside it.

WHAT THIS FILE IS ALLOWED TO SAY "EXACT" ABOUT

Two different errors, and they are not added together:
  - the converter's own error, measured against the POLYHEDRON. It is exact: the field agrees with a brute-force
    all-triangles answer to the last bits, on 200 points against 5120 triangles.
  - the mesh's faceting error, measured against an ANALYTIC sphere. No converter can remove it. At 5120 faces the
    sagitta is 1.1367e-02 mm, and the spec's 1e-3 mm is only reachable once the mesh carries it (81920 faces here).

A CHECK CAN BE THE BROKEN THING. The reference in this file is the minimum over the seven features of a triangle,
with the interior candidate MASKED to inside barycentrics. Unmasked, that candidate is a point on the triangle's
plane outside the triangle and can be nearer to the probe than any point of the triangle; it once reported
23.756 mm as 0.0003 mm, in a reference that existed only to check the production path. So the reference is not the
only check here: the cube against its closed-form box SDF is an independent case that shares no code with either
path, and it is the one that caught the sign being wrong near corners while the magnitude stayed exact.

Run: python3 core/test_sdf1.py   (one vCPU, about a minute)
"""
import os
import signal
import sys
import time

import numpy as np

# THIS FILE'S OWN BUDGET. The pin runner holds one ceiling for every pin in the set (100 s by default); this is the
# slowest pin in the set at about 50 s, so it declares its own budget and fails for its own reason rather than one day
# going red because a shared ceiling was lowered for pins that run in a tenth of a second. A pin that fails for a
# reason that has nothing to do with what it tests is the worst kind of red.
BUDGET_S = 240   # 240, not 90 (main, 06:17): this pin exists to catch an order-of-magnitude regression, not to measure the box.
# 85 s of a 90 s ceiling on a 1-vCPU box at loadavg 0.65 is a 5 s margin, and a pin that dies on its own alarm reads as a red
# nobody can act on. The ray-cast pin lengthens it further. The assertions keep their margins; only the ceiling moved.
_HERE = ['start-up']


def _over(signum, frame):
    sys.stderr.write('BUDGET: test_sdf1 exceeded its own %d s budget inside pin %r. This is this file\'s budget, not the '
                     'runner\'s ceiling.\n' % (BUDGET_S, _HERE[0]))
    sys.exit(3)


signal.signal(signal.SIGALRM, _over)
signal.alarm(BUDGET_S)

sys.path[:0] = ['.', 'core']
import sdf1
from sdf1 import mesh_field, MeshNotClosed, MeshWindingInconsistent

FAILS = []
COUNT = [0]


def chk(name, ok, detail=''):
    COUNT[0] += 1
    _HERE[0] = name
    print(('PASS ' if ok else 'FAIL ') + name + ((' ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


# --- meshes -----------------------------------------------------------------------------------------------------

def icosphere(R=10.0, level=4):
    """A closed sphere of radius R with 20 * 4**level faces, outward normals, vertices exactly on the sphere."""
    t = (1.0 + 5.0 ** 0.5) / 2.0
    V = np.array([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0],
                  [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t],
                  [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], dtype=np.float64)
    F = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11],
                  [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
                  [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
                  [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]], dtype=np.int64)
    V = V / np.linalg.norm(V, axis=1)[:, None]
    for _ in range(level):
        edges = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        uniq = np.unique(np.sort(edges, axis=1), axis=0)
        mid = V[uniq[:, 0]] + V[uniq[:, 1]]
        mid /= np.linalg.norm(mid, axis=1)[:, None]
        start = len(V)
        V = np.vstack([V, mid])
        lut = {}
        for i, (a, b) in enumerate(uniq):
            lut[(a, b)] = start + i
        newF = []
        for (a, b, c) in F:
            ab = lut[(min(a, b), max(a, b))]
            bc = lut[(min(b, c), max(b, c))]
            ca = lut[(min(c, a), max(c, a))]
            newF.append([a, ab, ca])
            newF.append([b, bc, ab])
            newF.append([c, ca, bc])
            newF.append([ab, bc, ca])
        F = np.array(newF, dtype=np.int64)
    return V * R, F


def cube(half=10.0):
    """A closed cube [-half,half]^3, outward normals."""
    h = half
    V = np.array([[x, y, z] for x in (-h, h) for y in (-h, h) for z in (-h, h)], dtype=np.float64)
    # index of (x,y,z) sign bits: i = 4*ix + 2*iy + iz
    def i(ix, iy, iz):
        return 4 * ix + 2 * iy + iz
    F = []
    F += [[i(0, 0, 0), i(0, 1, 0), i(0, 1, 1)], [i(0, 0, 0), i(0, 1, 1), i(0, 0, 1)]]   # x = -h
    F += [[i(1, 0, 0), i(1, 0, 1), i(1, 1, 1)], [i(1, 0, 0), i(1, 1, 1), i(1, 1, 0)]]   # x = +h
    F += [[i(0, 0, 0), i(0, 0, 1), i(1, 0, 1)], [i(0, 0, 0), i(1, 0, 1), i(1, 0, 0)]]   # y = -h
    F += [[i(0, 1, 0), i(1, 1, 0), i(1, 1, 1)], [i(0, 1, 0), i(1, 1, 1), i(0, 1, 1)]]   # y = +h
    F += [[i(0, 0, 0), i(1, 0, 0), i(1, 1, 0)], [i(0, 0, 0), i(1, 1, 0), i(0, 1, 0)]]   # z = -h
    F += [[i(0, 0, 1), i(0, 1, 1), i(1, 1, 1)], [i(0, 0, 1), i(1, 1, 1), i(1, 0, 1)]]   # z = +h
    F = np.array(F, dtype=np.int64)
    # outward normals, asserted rather than assumed: the signed volume of the closed surface is positive exactly
    # when every face points out, and the converter refuses the mesh otherwise (as it should)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    if np.einsum('ij,ij->i', a, np.cross(b, c)).sum() < 0.0:
        F = F[:, ::-1]
    return V, F


def box_sdf(P, half=10.0):
    """The closed-form signed distance to a box: the independent case, sharing no code with the converter."""
    q = np.abs(P) - half
    outside = np.linalg.norm(np.maximum(q, 0.0), axis=1)
    inside = np.minimum(q.max(axis=1), 0.0)
    return outside + inside


# --- the reference ----------------------------------------------------------------------------------------------

def _seg(P, X, Y):
    d = Y - X
    dd = np.einsum('ij,ij->i', d, d)
    t = np.clip(np.einsum('ij,ij->i', P - X, d) / np.where(dd == 0.0, 1.0, dd), 0.0, 1.0)
    return X + d * t[:, None]


def ref_distance(P, V, F):
    """Brute force: the minimum over every triangle, of the minimum over that triangle's seven features.

    The interior candidate is the plane projection masked to inside barycentrics. Left unmasked it is a point of the
    plane outside the triangle, and can be nearer to the probe than any point of the triangle - this reference once
    reported 23.756 mm as 0.0003 mm. A check can be the broken thing.
    """
    best = np.full(len(P), np.inf)
    for f in range(len(F)):
        A = np.broadcast_to(V[F[f, 0]], P.shape)
        B = np.broadcast_to(V[F[f, 1]], P.shape)
        C = np.broadcast_to(V[F[f, 2]], P.shape)
        n = np.cross(B[0] - A[0], C[0] - A[0])
        n = n / np.linalg.norm(n)
        d = np.stack([
            _d(P, P - np.einsum('ij,j->i', P - A, n)[:, None] * n),   # interior, masked below
            _d(P, _seg(P, A, B)), _d(P, _seg(P, B, C)), _d(P, _seg(P, C, A)),
            _d(P, A), _d(P, B), _d(P, C)], axis=1)
        # mask the interior candidate to inside barycentrics
        ab = B[0] - A[0]
        ac = C[0] - A[0]
        Qf = P - np.einsum('ij,j->i', P - A, n)[:, None] * n
        ap = Qf - A[0]
        d00 = ab @ ab
        d01 = ab @ ac
        d11 = ac @ ac
        d20 = ap @ ab
        d21 = ap @ ac
        den = d00 * d11 - d01 * d01
        den = den if den != 0.0 else 1.0
        v = (d11 * d20 - d01 * d21) / den
        w = (d00 * d21 - d01 * d20) / den
        inside = (v >= -1e-12) & (w >= -1e-12) & (v + w <= 1.0 + 1e-12)
        d[:, 0] = np.where(inside, d[:, 0], np.inf)
        best = np.minimum(best, d.min(axis=1))
    return best


def _d(P, Q):
    return np.sqrt(np.einsum('ij,ij->i', P - Q, P - Q))


# --- the pins ---------------------------------------------------------------------------------------------------


def _ray_inside(Q, Vm, Fm, d=(0.3141, 0.2718, 0.9193)):
    """Sign by parity of ray crossings, Moller-Trumbore over EVERY triangle.

    A REFERENCE THAT SHARES NO CODE WITH THE CONVERTER, which is the point: the brute-force distance reference below
    uses the same seven-feature rule and the same pseudonormal table as the production path, so it cannot falsify the
    sign. This can. It is what caught the handed converter returning a NEGATIVE distance for six points 2 to 5 mm
    below the shade's bottom cap: the nearest distance was an exact tie between coplanar triangles that share the
    closest feature, the two paths picked different triangles, and the feature choice then flipped the sign.
    """
    A, B, C = Vm[Fm[:, 0]], Vm[Fm[:, 1]], Vm[Fm[:, 2]]
    e1, e2 = B - A, C - A
    dd = np.asarray(d, dtype=np.float64)
    dd = dd / np.linalg.norm(dd)
    hh = np.cross(dd, e2)
    aa = np.einsum('ij,ij->i', e1, hh)
    ok = np.abs(aa) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, aa, 1.0), 0.0)
    out = np.empty(len(Q), dtype=bool)
    for i, p in enumerate(Q):
        s = p - A
        u = inv * np.einsum('ij,ij->i', s, hh)
        q = np.cross(s, e1)
        vv = inv * (q @ dd)
        t = inv * np.einsum('ij,ij->i', e2, q)
        hit = ok & (u >= 0) & (vv >= 0) & (u + vv <= 1) & (t > 0)   # barycentric: u >= 0, v >= 0, u + v <= 1
        out[i] = (int(hit.sum()) % 2) == 1
    return out

def main():
    t0 = time.time()
    R = 10.0
    V, F = icosphere(R, 4)
    chk('the test sphere is 5120 faces', len(F) == 5120, '%d faces, %d vertices' % (len(F), len(V)))

    field = mesh_field(V, F, 0.34)
    chk('a closed sphere is accepted', True, str({k: field.info[k] for k in
                                                  ('components', 'boundary_edges', 'same_direction_edges')}))
    chk('bmin/bmax are the mesh box',
        np.allclose(field.bmin, V.min(axis=0)) and np.allclose(field.bmax, V.max(axis=0)),
        '%s .. %s' % (np.round(field.bmin, 6), np.round(field.bmax, 6)))

    # 1. exactness against the polyhedron
    rng = np.random.default_rng(7)
    P = rng.uniform(-14.0, 14.0, size=(200, 3))
    exact = np.abs(field(P))
    ref = ref_distance(P, V, F)
    err = np.abs(exact - ref).max()
    chk('EXACTNESS vs the polyhedron: |f| matches a brute-force all-triangles answer',
        err <= 1e-9, 'max %.3e mm on 200 points against %d triangles' % (err, len(F)))

    # 2. faceting: the mesh's error, not the converter's
    nrm = np.linalg.norm(V[F].mean(axis=1), axis=1)
    sag_bound = float((R - nrm).max())
    d = rng.normal(size=(10000, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    Q = d * (R + rng.uniform(-0.05, 0.05, size=(10000, 1)))
    sag = np.abs(field(Q) - (np.linalg.norm(Q, axis=1) - R)).max()
    chk("FACETING at 5120 faces is the mesh's own error, not the converter's",
        sag <= sag_bound, 'within the sagitta bound %.4e vs bound %.4e' % (sag, sag_bound))
    chk("the spec's 1e-3 mm is NOT reachable at 5120 faces, and this is the measurement that says so",
        sag > 1e-3, 'measured %.4e mm > 1e-3 mm' % sag)

    V2, F2 = icosphere(R, 6)
    f2 = mesh_field(V2, F2, 0.34)
    sag2 = np.abs(f2(Q) - (np.linalg.norm(Q, axis=1) - R)).max()
    chk("the spec's 1e-3 mm IS met at 81920 faces, so the tolerance and the face count were the inconsistent pair",
        sag2 <= 1e-3, '%.4e mm at %d faces' % (sag2, len(F2)))

    # 3. sign
    ins = rng.normal(size=(10000, 3))
    ins = ins / np.linalg.norm(ins, axis=1)[:, None] * rng.uniform(0.0, R - 0.1, size=(10000, 1))
    fi = field(ins)
    chk('every point strictly inside is NEGATIVE', bool((fi < 0).all()),
        'min %.4f max %.4f' % (fi.min(), fi.max()))
    outs = rng.normal(size=(10000, 3))
    outs = outs / np.linalg.norm(outs, axis=1)[:, None] * rng.uniform(R + 0.1, 2 * R, size=(10000, 1))
    fo = field(outs)
    chk('every point strictly outside is POSITIVE', bool((fo > 0).all()), 'min %.4f' % fo.min())

    Qr = rng.uniform(-15.0, 15.0, size=(4000, 3))
    frr = field(Qr)
    insr = _ray_inside(Qr, V, F)
    chk('ray-cast sign, sphere: 4000 points, against a reference that shares no code with the converter',
        bool(((frr < 0) == insr).all()), 'disagreements %d of 4000' % int(((frr < 0) != insr).sum()))

    # 4. Lipschitz
    a = rng.uniform(-15.0, 15.0, size=(10000, 3))
    b = a + rng.normal(size=(10000, 3)) * 0.5
    excess = (np.abs(field(a) - field(b)) - np.linalg.norm(a - b, axis=1)).max()
    chk('1-Lipschitz: |f(x)-f(y)| <= |x-y| + 1e-9 on 1e4 pairs', excess <= 1e-9, 'worst excess %.3e' % excess)

    # 5. the independent case: the cube, edges and corners included
    Vc, Fc = cube(10.0)
    fc = mesh_field(Vc, Fc, 0.34)
    Pc = rng.uniform(-14.0, 14.0, size=(20000, 3))
    # put a third of the probes on the edges and corners, where a sign chosen from barycentrics goes wrong
    e = rng.integers(0, 12, size=7000)
    t = rng.uniform(0.0, 1.0, size=7000)
    corners = np.array([[x, y, z] for x in (-10.0, 10.0) for y in (-10.0, 10.0) for z in (-10.0, 10.0)])
    Pc[:7000] = corners[e % 8] + t[:, None] * (corners[(e * 5 + 3) % 8] - corners[e % 8])
    ec = np.abs(fc(Pc) - box_sdf(Pc)).max()
    chk('cube: the field matches the closed-form box SDF everywhere, edges and corners included',
        ec <= 1e-12, 'max %.3e mm on 20000 points' % ec)

    Qrc = rng.uniform(-14.0, 14.0, size=(4000, 3))
    frc = fc(Qrc)
    insc = _ray_inside(Qrc, Vc, Fc)
    chk('ray-cast sign, cube: 4000 points, against a reference that shares no code with the converter',
        bool(((frc < 0) == insc).all()), 'disagreements %d of 4000' % int(((frc < 0) != insc).sum()))

    # THE MESH THE GATE ACTUALLY FIELDS (main, 07:17). data/lamp_shade_postbore.npz is the post-bore shade exported from the
    # gate's own build path: 11,573 verts / 23,146 faces, bbox 110.0 x 110.0 x 70.0 mm. THIS CASE IS RED TODAY and it is meant
    # to be red. Two samples, two counts, both recorded rather than one chosen: the lane that wrote the reference found 1
    # disagreement of 2000 at i=466, p=(-36.26, 10.54, 58.52), a bore-rim tie; THIS FILE'S OWN SAMPLE (seed 0, uniform over the
    # bbox) finds 4 of 2000, first at i=576, p=(-35.375, -18.225, 56.13), where the field says -8.69011 and all SEVEN ray
    # directions say outside. The other three are i=1297 (-24.37554, all seven outside), i=1383 (-10.48070) and i=1763
    # (-1.55524). Those are not rim ties: the magnitudes are 1.6 to 24.4 mm, so the sign is wrong away from any tie.
    # The reference was controlled before this was believed: on 40 randomly chosen faces, 0.15 mm into the material the field is
    # negative 40/40 and the ray cast inside 40/40, and 0.15 mm out it is positive 40/40 and outside 40/40 - so the four
    # disagreements are the converter's, not the adjudicator's. A pin that has to be softened to pass is the mistake the first
    # 22 pins made: their reference shared _feature_sign with the converter, so a sign defect could not falsify them.
    _zp = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'lamp_shade_postbore.npz')
    if not os.path.exists(_zp):
        chk('ray-cast sign, post-bore shade', False, 'data/lamp_shade_postbore.npz is missing, so the mesh the gate fields was NOT tested')
    else:
        _z = np.load(_zp)
        Vs = np.asarray(_z['V'], np.float64); Fs = np.asarray(_z['F'], np.int64)
        fs = mesh_field(Vs, Fs, 0.34)
        Qs = np.random.default_rng(0).uniform(fs.bmin, fs.bmax, size=(2000, 3))
        fsv = fs(Qs)
        ins = _ray_inside(Qs, Vs, Fs)
        _bad = np.nonzero((fsv < 0) != ins)[0]
        _det = '%d of 2000 disagree' % len(_bad)
        if len(_bad):
            _i = int(_bad[0])
            _det += (', first i=%d at %s: the field says %+.5f (%s), the ray cast says %s'
                     % (_i, np.round(Qs[_i], 3).tolist(), float(fsv[_i]), 'inside' if fsv[_i] < 0 else 'outside',
                        'inside' if ins[_i] else 'outside'))
        chk('ray-cast sign, post-bore shade: 2000 points on the mesh the gate fields, against the same independent reference',
            len(_bad) == 0, _det)

    # 6. refusals
    try:
        mesh_field(V, F[:, ::-1], 0.34)
        chk('a reversed sphere is REFUSED, not returned inverted', False)
    except MeshWindingInconsistent as exc:
        chk('a reversed sphere is REFUSED, not returned inverted', True, str(exc)[:60])
    Vr, Fr = V, F[:, ::-1]
    fr = mesh_field(Vr, Fr, 0.34, repair=True)
    # "the field is then correct" means it is the field of the original mesh, not merely a field with the right sign
    same_as_original = np.array_equal(fr(P), field(P))
    chk('repair=True repairs it, says how many faces it flipped, and the field is then correct',
        fr.info['flipped_faces'] == len(F) and same_as_original,
        'flipped %d faces, field identical to the unreversed mesh: %s' % (fr.info['flipped_faces'], same_as_original))

    # a hole: drop one face
    Fh = F[:-1]
    try:
        mesh_field(V, Fh, 0.34)
        chk('a mesh with a hole is REFUSED with the boundary count, not guessed', False)
    except MeshNotClosed as exc:
        chk('a mesh with a hole is REFUSED with the boundary count, not guessed', True,
            '%d boundary edges' % exc.boundary_count)
        chk('the refusal names the count and the first offending edge',
            exc.boundary_count == 3 and exc.first_edge is not None,
            '%d boundary edges, first %s' % (exc.boundary_count, exc.first_edge))

    # two disjoint shells
    V2s = np.vstack([V, V + np.array([40.0, 0.0, 0.0])])
    F2s = np.vstack([F, F + len(V)])
    fs = mesh_field(V2s, F2s, 0.34)
    mid = fs(np.array([[20.0, 0.0, 0.0]]))[0]
    chk('two disjoint shells are legal: 2 components, and the field is the minimum over them',
        fs.info['components'] == 2 and abs(mid - 10.0) < 1e-9,
        'components %d, f at the midpoint %.6f' % (fs.info['components'], mid))

    # 7. determinism and no mutation
    V0 = V.copy()
    F0 = F.copy()
    p1 = field(P)
    p2 = mesh_field(V, F, 0.34)(P)
    chk('deterministic: the same points give the same bits', np.array_equal(p1, p2))
    chk('the input mesh is not mutated', np.array_equal(V, V0) and np.array_equal(F, F0))

    # 8. cost, and the band that matters
    Qb = rng.uniform(-20.0, 20.0, size=(100000, 3))
    c0 = field.ball_candidates
    t = time.time()
    field(Qb)
    dt = time.time() - t
    rate = len(Qb) / dt
    cand = (field.ball_candidates - c0) / float(len(Qb))
    # The far-field rate is REPORTED, not asserted. The spec used to demand 3.8e5 points/s pointwise over the whole
    # box; that requirement was withdrawn (section 5) because exact evaluation at distance d needs every triangle whose
    # centroid is within d + rad, so the cost grows like d/edge and no body-scale box can be filled pointwise. Keeping
    # a pin on the withdrawn number would have the gate red for a requirement that no longer exists, and green it by
    # lowering the number quietly - both are worse than printing it.
    print('     far field, [-20,20]^3: %d points in %.3f s = %.3e points/s single core, %.0f candidates per point '
          '(reported, not asserted: the spec states cost per band)' % (len(Qb), dt, rate, cand))
    # the band, which is what a body-level blend actually evaluates, and which the spec does hold a floor on
    rates = {}
    for band in (0.34, 1.2):
        n = 30000
        dd = rng.normal(size=(n, 3))
        dd /= np.linalg.norm(dd, axis=1)[:, None]
        Pb = dd * (R + rng.uniform(-band, band, size=(n, 1)))
        t = time.time()
        field(Pb)
        dtb = time.time() - t
        rates[band] = n / dtb
        print('     band +-%.2f mm: %d points %.3f s = %.2e points/s' % (band, n, dtb, n / dtb))
    chk("the band rate meets the spec's per-band floor of 5e4 points/s at the gate's h", rates[0.34] >= 5e4,
        '%.2e points/s at +-0.34 mm, %.2e at +-1.2 mm' % (rates[0.34], rates[1.2]))

    # 9. grid
    slabs = 0
    total = 0
    for k0, k1, Zs, D in field.grid(np.array([-6.0, -6.0, -6.0]), np.array([6.0, 6.0, 6.0]), 2.0, slab=3):
        slabs += 1
        total += D.size
        assert D.shape[2] == k1 - k0
    chk('grid() yields slabs and the caller controls the march', slabs == 3 and total == 7 * 7 * 7,
        '%d slabs, %d points total, no 23M grid held' % (slabs, total))

    # 10. the banded march: exact inside the band, bounded outside it, sign propagated
    def run_grid(hg, half):
        bmin = np.array([-half, -half, -half])
        bmax = np.array([half, half, half])
        parts = []
        for k0, k1, Zs, D in field.grid(bmin, bmax, hg, slab=max(1, int(round(4.0 / hg))), far_tol=0.1):
            assert D.shape[2] == k1 - k0
            parts.append(D)
        g3 = np.concatenate(parts, axis=2)
        xs = bmin[0] + hg * np.arange(g3.shape[0])
        X, Y, Z = np.meshgrid(xs, xs, bmin[2] + hg * np.arange(g3.shape[2]), indexing='ij')
        Pg = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        return g3.reshape(-1), field(Pg), dict(field.last_grid)

    gv, ex, rep = run_grid(1.0, 13.0)
    inband = np.abs(ex) <= sdf1.BAND_MM
    e_band = np.abs(gv[inband] - ex[inband]).max()
    chk('grid() at h=1: every cell inside the 2 mm band is exact', e_band <= 1e-12,
        'max %.3e mm on %d cells' % (e_band, int(inband.sum())))

    gv34, ex34, rep34 = run_grid(0.34, 13.0)
    inband = np.abs(ex34) <= sdf1.BAND_MM
    far = ~inband
    e_band = np.abs(gv34[inband] - ex34[inband]).max()
    e_far = np.abs(gv34[far] - ex34[far]).max()
    sign_ok = bool((np.sign(gv34[far]) == np.sign(ex34[far])).all())
    chk('grid() at the gate h=0.34: exact in the band, within far_tol outside it, sign exact everywhere',
        e_band <= 1e-12 and e_far <= 0.1 and sign_ok,
        'band max %.3e mm on %d cells, far max %.4f mm on %d cells (far_tol 0.1), sign exact %s'
        % (e_band, int(inband.sum()), e_far, int(far.sum()), sign_ok))
    print('     grid reports: h=1 %s ; h=0.34 %s' % (
        {k: rep[k] for k in ('cells', 'exact', 'far', 'seeds')},
        {k: rep34[k] for k in ('cells', 'exact', 'far', 'seeds')}))

    print()
    print('%d PASS, %d FAIL in %.0f s' % (COUNT[0] - len(FAILS), len(FAILS), time.time() - t0))
    for f in FAILS:
        print('FAILED: ' + f)
    return 1 if FAILS else 0


if __name__ == '__main__':
    rc = main()
    signal.alarm(0)
    sys.exit(rc)
