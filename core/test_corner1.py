"""Pin: the multi-surface corner blend.

The corner is where three or more surfaces meet. The tool already had the two-surface cove (`skin1.fillet_union`); this pins
what its N-surface generalisation is, what it is exactly, and - the point - WHERE IT STOPS BEING DEFINED.

1. N = 2 IS the two-surface operator, exactly. If this drifts, the generalisation is no longer a generalisation.
2. LOCALITY: where at most one field is within r, the operator is exactly min_i a_i. That is what makes it a cove and not a
   polynomial smooth-min, and it is what a caller relies on when it says "away from the joint nothing moves".
3. THE ANALYTIC CORNER: for three orthogonal planes the added material in the corner cube is r^3 (1 - pi/6). Asserted at 0.1
   per cent against a closed form, so the number cannot be a recorded run.
4. ASSOCIATIVITY: the six pairwise chains equal the symmetric form to machine precision. This was PREDICTED WRONG (the
   prediction said the chain would be order-dependent) and the measurement refuted it; the assertion records the refutation
   so that nobody re-derives the wrong premise.
5. UNEQUAL RADII ARE ORDER DEPENDENT, and that is the open gap rather than a bug: the six orders give three distinct corner
   volumes, and the test asserts the spread is at least 20 per cent of the largest. It is a gap assertion on purpose - the day
   a corner rule is built, this test must fail and be changed deliberately, not silently.
6. THE MESH: closed, 0 boundary, 0 non-manifold, 0 flipped at two cell sizes, and the corner vertices within h/2 of the
   analytic ball.
"""
import os
import sys
import itertools

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np                      # noqa: E402
import corner1 as K                     # noqa: E402
import skin1 as SK                      # noqa: E402
import bool1                            # noqa: E402

PASS = []
R = 3.0
R_F = 0.5


def chk(name, ok, detail=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('   ' + detail if detail else ''))
    PASS.append(bool(ok))


def boxf(c, half):
    c = np.asarray(c, float)
    half = np.asarray(half, float)

    def f(P):
        q = np.abs(P - c) - half
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(np.maximum(q[:, 0], np.maximum(q[:, 1], q[:, 2])), 0)
    f.bmin = c - half
    f.bmax = c + half
    return f


def quad(d, n=80, r=R_F):
    """volume of the corner cube [0,r]^3 that the field calls solid - the analytic comparison's instrument"""
    g = (np.arange(n) + 0.5) / n * r
    X, Y, Z = np.meshgrid(g, g, g, indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    return float((d(P) <= 0).mean() * r ** 3)


def main():
    A = boxf([-R / 2, 0, 0], [R / 2, R, R])
    B = boxf([0, -R / 2, 0], [R, R / 2, R])
    C = boxf([0, 0, -R / 2], [R, R, R / 2])
    fs = [A, B, C]
    P = np.random.RandomState(0).uniform(-R, R, (200000, 3))
    d = [A(P), B(P), C(P)]

    n2 = np.asarray(K.fillet_union_n([A, B], R_F)(P))
    dc = float(np.abs(n2 - np.asarray(SK.fillet_union(A, B, R_F)(P))).max())
    eu = SK.fillet_union(d[0], d[1], R_F)
    out = (d[0] >= 0) & (d[1] >= 0)
    de = float(np.abs(n2 - eu)[out].max())
    dsign = int(((n2 < 0) != (eu < 0)).sum())
    chk('1 N=2 is skin1.fillet_union (centre form) exactly, and the 90-degree form outside both operands to 1e-3, same sign everywhere',
          dc == 0.0 and de < 1e-3 and dsign == 0,
          'vs centre form %.1e, vs Euclidean %.1e outside both operands, %d sign differences anywhere' % (dc, de, dsign))

    near = sum((x < R_F).astype(int) for x in d)
    sel = near <= 1
    m = float(np.abs(K.fillet_union_n(fs, R_F)(P) - np.minimum(np.minimum(d[0], d[1]), d[2]))[sel].max())
    chk('2 locality: equals min where at most one field is within r', m == 0.0,
          '%d of %d points, max difference %.1e' % (sel.sum(), len(P), m))

    ana = K.corner_volume_analytic(R_F)
    q = quad(K.fillet_union_n(fs, R_F))
    chk('3 the corner is the ball: r^3 (1 - pi/6) within 0.1 per cent', abs(q / ana - 1) <= 1e-3,
          'quadrature %.6f, closed form %.6f (%+.3f per cent)' % (q, ana, 100 * (q / ana - 1)))

    sym = (np.maximum(R_F, np.minimum(np.minimum(d[0], d[1]), d[2]))
           - np.sqrt(np.maximum(R_F - d[0], 0) ** 2 + np.maximum(R_F - d[1], 0) ** 2 + np.maximum(R_F - d[2], 0) ** 2))
    worst = max(float(np.abs(K.chained(fs, R_F, o)(P) - sym).max()) for o in itertools.permutations(range(3)))
    chk('4 the six chains ARE the symmetric form (associativity, refuting the order-dependence prediction)', worst <= 1e-12,
          'max difference over six orders %.1e' % worst)

    radii = {(0, 1): 0.5, (0, 2): 0.25, (1, 2): 0.5}

    def chained_unequal(order):
        acc, name = fs[order[0]], order[0]
        for nxt in order[1:]:
            acc = K._two_euclid(acc, fs[nxt], radii[tuple(sorted((name, nxt)))])
            name = nxt
        return acc

    vols = [quad(chained_unequal(o)) for o in itertools.permutations(range(3))]
    spread = (max(vols) - min(vols)) / max(vols)
    chk('5 UNEQUAL RADII ARE ORDER DEPENDENT (the open gap): at least 3 answers, spread >= 20 per cent',
          len(set(round(v, 6) for v in vols)) >= 3 and spread >= 0.2,
          'volumes %s, spread %.1f per cent of the largest' % (', '.join('%.5f' % v for v in vols), 100 * spread))

    from slab1 import mesh_extract_slabs
    for h in (0.25, 0.125):
        pad = 3 * h
        V, F = mesh_extract_slabs(K.fillet_union_n(fs, R_F), np.array([-R - pad] * 3), np.array([R + pad] * 3),
                                  h=h, coarse=4, slabs=1)
        V = np.asarray(V, float)
        c = bool1.check((V, np.asarray(F, int)))
        m = np.all((V >= -1e-9) & (V <= R_F + 1e-9), axis=1) & (V.sum(1) > 0)
        err = float(np.abs(np.linalg.norm(V[m] - R_F, axis=1) - R_F).max()) if m.any() else float('nan')
        chk('6 mesh at h %.3f: closed, 0/0/0, corner within h/2' % h,
              bool(c['closed']) and int(c['boundary_edges']) == 0 and int(c['nonmanifold_edges']) == 0
              and int(c['flipped_edges']) == 0 and err <= h / 2,
              'bnd %d nm %d flip %d closed %s, corner error %.4f (h/2 = %.4f)'
              % (c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges'], c['closed'], err, h / 2))

    bad = PASS.count(False)
    print('\nVERDICT: %d pass, %d failure(s)' % (PASS.count(True), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
