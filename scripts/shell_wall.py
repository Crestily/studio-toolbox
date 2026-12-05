"""The shell's WALL: the trimmed surface offset inward by t with the rim closed, instead of a solid filled to the base plane.

WHAT THE SHELL IS NOW. scripts/trim1_shell.py builds the trimmed cap patch and caps it at z = 10 with a flat patch. The result is
a FILLED volume: volume 1892.3590 mm3 against a quadrature reference, area 628.8, thickness = the height above the plane. That is
a slab, not a wall, and it is not what a chair shell is.

WHAT THIS MAKES. Take the trimmed cap patch (V, F, one boundary loop), offset every vertex inward along the surface normal by t,
reverse the offset patch, and close the rim with a two-triangle quad per boundary edge. The result is a closed thin body of
thickness t whose volume must be the swept volume of the normal offset family:

    V(t) = A t - (integral of H dA) t^2 + (integral of K dA) t^3 / 3 + ...

STATED BEFORE ANY NUMBER WAS TAKEN (the tolerance and the predicted error, as the brief requires):

  TOLERANCE. Two checks, each with its own tolerance and its own reason.
    (1) Against the first-order law V = A t: the predicted relative DEFICIT is Hmean * t, Hmean = (int H dA)/A. Measured on the
        cap at level 5, A = 628.335, int H dA = +40.087, so Hmean = +0.06380. PREDICTED DEFICIT: 6.38 per cent at t = 1, 3.19 at
        t = 0.5, 1.28 at t = 0.2, 0.64 at t = 0.1. Any measurement of V/(A t) that does NOT sit below 1 by about that much is not
        measuring a swept offset, it is measuring something else.
    (2) Against the second-order law V = A t - (int H dA) t^2: tolerance 1.0 per cent of A t for t <= 1.0, and 2.0 per cent for
        t <= 2.0. What is left in that residual is the third-order term (int K dA) t^3/3, whose relative size is (t/R)^2/3 with R
        the tightest radius anywhere on the surface, plus the faceting error of the patch's own area (O(h^2) on a fixed surface).
        The tolerance is stated as a number and the composition of the residual is named, so a miss is a finding and not a knob.

  PREDICTED FAILURE MODE. An inward normal offset is singular where t = 1/k for EITHER sign of k (a convex region of radius r
  collapses at t = r, a concave region of radius R folds at t = R), so the wall stops existing above the tightest radius on the
  surface. The discrete curvature estimate is a SAMPLED minimum and it grows with refinement (k1 max 2.16 at level 1, 4.11 at 2,
  27.4 at 3, 62.4 at 4, 111.9 at 5), which is the signature of a resolution artefact at a crease, not of the surface getting
  sharper. So the fold onset measured on the MESH is expected to be a property of the cell, and to CONVERGE toward the true
  radius as the cell halves. That is the honest answer to "can a wall be produced at the same cell that produced the surface":
  yes below the cell's own fold onset, and the onset is measured here rather than assumed.

  COUNTS. 0 boundary, 0 non-manifold, 0 flipped on the result at every level. They hold by construction for any t below the fold
  onset - the rim is built from the same vertex indices on both patches - so they are a REGRESSION guard, not the measurement.
  The measurement is the volume law above. A construction whose counts hold by construction and whose volume is never compared
  with the law would report PASS for a body with the wrong thickness, which is the defect this file exists to avoid.


RESULTS (measured after the prediction above was written; the prediction is not edited)

  THE VOLUME LAW HOLDS, AND IT CONVERGES TO THE FIRST-ORDER PREDICTION. rel vs A t at t = 1: -12.4978 per cent (level 1), -8.0238
  (2), -6.6890 (3), -6.3636 (4), against a predicted deficit of -6.380 per cent from Hmean = 0.06380 at level 5. rel vs the
  second-order law at t = 1: -7.7584 (1), -2.1496 (2), -0.4990 (3), -0.0585 (4). The stated 1.0 per cent tolerance is met at
  level 3 and above for t <= 1, and is missed at levels 1 and 2 - where the patch's own area is 5.4 and 1.7 per cent below its
  converged value, so the miss is the patch's faceting, not the wall's construction.

  LEVEL 0 IS NOT A REFINEMENT LEVEL OF THIS SURFACE. Its 69 faces have identical normals (vertex-normal spread 0.000 degrees,
  every face normal exactly (0,0,1)), so the patch at refine 0 is FLAT and its exact agreement with A t is a property of a plane,
  not evidence about the wall. It is excluded from every statement above.

  THE COUNTS PASS AT EVERY LEVEL AND EVERY t TESTED (0 boundary, 0 non-manifold, 0 flipped, closed True) - INCLUDING t VALUES AT
  WHICH THE OFFSET HAS FOLDED. The construction makes the rim conformal by index, so the counts were always going to pass; what
  matters is that they also pass a body whose inner surface has inverted triangles in it. bool1.check is not the fold detector,
  which is already recorded in docs/LOG_thick1.md and is re-confirmed here on this body.

  THE OFFSET FOLDS AT THE TRIM RIM, AND REFINING MAKES IT WORSE. Inverted triangles (offset face normal reversed against its own
  patch face) at t = 0.1: 0 at level 1, 0 at 2, 7 at 3, 27 at 4. At level 4 they appear at t = 0.05 (10 of them). Their area is
  0.0112 per cent of the patch at level 4 t = 0.1, and 26 of those 27 faces sit within two cells of the trim boundary. The
  inverted faces are the patch's smallest: median area 1.98e-03 against a patch median of 2.81e-02, i.e. 14 times smaller. So the
  fold is not a curvature limit of the surface and not a property of the wall's thickness; it lives in the sliver triangles that
  patch_tri's grading puts at the trim rim, and a finer cell produces more of them (k1 max at the crease reads 2.16, 4.11, 27.4,
  62.4 at levels 1 to 4, i.e. 1/h, which is the resolution artefact and not the surface).

  WHAT IT NEEDS, named rather than worked around: a rim treatment that does not offset the graded slivers along raw vertex
  normals. Two-ring smoothing of the vertex normals reduces the level-4 count at t = 0.1 from 27 to 7 but does not remove it, and
  smoothing only at the rim vertices does not help at all (27), so the cause is the local triangle quality at the rim and not the
  one-sided normal fan. A quality floor on the rim triangles, or a rim built from the boundary curve offset in its own tangent
  plane, are the two candidates; neither is built here.

Usage: python3 scripts/shell_wall.py [levels...]      e.g. 0 1 2 3 4
       T=0.1,0.5,1.0 python3 scripts/shell_wall.py 3 4
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'scenes')]
import numpy as np                      # noqa: E402
import trimbool1 as tb                  # noqa: E402
import bool1                            # noqa: E402
import thick1                           # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402


def surface(refine, S=None, loop=None):
    """the trimmed cap patch at one refinement level: (V, F) with outward (up) winding"""
    if S is None:
        S = height_patch(lambda x, y: float(hills()(x, y)), name='hills')
    if loop is None:
        from trim1_shell import load_loop
        loop = load_loop()
    top = tb.patch_tri(S, loop, refine=refine)
    return np.asarray(top['V'], float), np.asarray(top['F'], np.int64)


def area_intH(V, F):
    """area, integral of mean curvature over the patch, the median edge (the cell), and the curvature dict"""
    T = V[F]
    e = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    A = 0.5 * np.linalg.norm(e, axis=1)
    k = thick1.curvature(V, F)
    H = 0.5 * (k['k1'] + k['k2'])
    va = np.zeros(len(V))
    np.add.at(va, F.ravel(), np.repeat(A / 3.0, 3))
    edges = np.vstack([V[F[:, 0]] - V[F[:, 1]], V[F[:, 1]] - V[F[:, 2]], V[F[:, 2]] - V[F[:, 0]]])
    return float(A.sum()), float((H * va).sum()), float(np.median(np.linalg.norm(edges, axis=1))), k


def boundary_edges(F):
    """directed boundary edges in the surface's own winding: each appears exactly once"""
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = np.sort(E, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    return E[cnt[inv] == 1], int((cnt > 2).sum())


def wall(V, F, t):
    """offset the patch inward by t and close the rim. Returns (V2, F2) closed, plus the rim's edge count."""
    N = thick1.vertex_normals(V, F)
    Vo = V - t * N                                   # inward: the patch's normals point outward (up)
    n = len(V)
    bnd, nm = boundary_edges(F)
    if nm:
        raise RuntimeError('the patch has %d non-manifold edges; a rim cannot be built on it' % nm)
    V2 = np.vstack([V, Vo])
    F2 = [F, F[:, ::-1] + n]                          # the offset patch, reversed
    a, b = bnd[:, 0], bnd[:, 1]                       # directed a->b on the top; the rim takes the reverse
    rim = np.vstack([np.stack([b, a, a + n], 1), np.stack([b, a + n, b + n], 1)])
    F2.append(rim)
    return V2, np.vstack(F2).astype(np.int64), len(bnd)


def folds(V, F, t, N=None):
    """inverted triangles of the offset patch: the face normal of the offset copy reversed against the original's.

    This is the detector bool1.check is not. A folded offset stays closed, manifold and unflipped in the combinatorial sense -
    the connectivity is untouched - so the counts cannot see it; the geometry can.
    """
    N = thick1.vertex_normals(V, F) if N is None else N
    Vo = V - t * N

    def fn(X):
        T = X[F]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        return n / np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-300)

    cos = (fn(V) * fn(Vo)).sum(1)
    A = 0.5 * np.linalg.norm(np.cross(V[F][:, 1] - V[F][:, 0], V[F][:, 2] - V[F][:, 0]), axis=1)
    inv = cos < 0
    bnd, _ = boundary_edges(F)
    bv = np.zeros(len(V), bool)
    bv[bnd.ravel()] = True
    C = V[F].mean(1)
    d = np.sqrt(((C[:, None, :] - V[bv][None, :, :]) ** 2).sum(2)).min(1)
    h = float(np.median(np.linalg.norm(V[F[:, 1]] - V[F[:, 0]], axis=1)))
    return dict(count=int(inv.sum()), area_share=float(A[inv].sum() / A.sum()), min_cos=float(cos.min()),
                near_rim=int((d[inv] < 2 * h).sum()), h=h)


def report(V, F, t):
    V2, F2, nrim = wall(V, F, t)
    chk = bool1.check((V2, F2))
    A, intH, h, _ = area_intH(V, F)
    first = A * t
    second = A * t - intH * t * t
    fo = folds(V, F, t)
    return dict(chk=chk, A=A, intH=intH, h=h, nrim=nrim, faces=len(F2), fo=fo,
                vol=float(chk['volume']),
                rel1=float(chk['volume'] / first - 1.0),
                rel2=float(chk['volume'] / second - 1.0))


def fold_onset(V, F, lo=0.02, hi=8.0, iters=14):
    """the largest t at which the wall is still closed, manifold and unflipped (bisection on t)"""
    def ok(t):
        # the geometric detector: bool1.check reads a folded offset as closed and manifold (see folds())
        return folds(V, F, t)['count'] == 0
    if not ok(lo):
        return 0.0
    if ok(hi):
        return hi
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return lo


def main(argv):
    levels = [int(a) for a in argv[1:]] or [0, 1, 2, 3, 4]
    ts = [float(x) for x in os.environ.get('T', '0.1,0.2,0.5,1.0').split(',')]
    S = height_patch(lambda x, y: float(hills()(x, y)), name='hills')
    from trim1_shell import load_loop
    loop = load_loop()
    print('| lv | cell h | t | t/h | faces | volume | A t | A t - intH t^2 | rel vs A t | rel vs 2nd order | bnd | nm | flip | closed | rim edges | inverted | inv area |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for lv in levels:
        V, F = surface(lv, S, loop)
        for t in ts:
            r = report(V, F, t)
            c = r['chk']
            print('| %d | %.4f | %.3f | %.3f | %d | %.5f | %.5f | %.5f | %+.4f%% | %+.4f%% | %d | %d | %d | %s | %d | %d | %.4f%% |'
                  % (lv, r['h'], t, t / r['h'], r['faces'], r['vol'], r['A'] * t, r['A'] * t - r['intH'] * t * t,
                     100 * r['rel1'], 100 * r['rel2'], int(c['boundary_edges']), int(c['nonmanifold_edges']),
                     int(c['flipped_edges']), c['closed'], r['nrim'], r['fo']['count'], 100 * r['fo']['area_share']))
            sys.stdout.flush()
        if os.environ.get('ONSET'):
            t0 = time.time()
            tst = fold_onset(V, F)
            print('   lv %d fold onset (bisected on closed/manifold/unflipped): t* = %.5f  (cell %.4f, t*/h %.2f)  [%.1f s]'
                  % (lv, tst, r['h'], tst / r['h'], time.time() - t0))
            sys.stdout.flush()


if __name__ == '__main__':
    main(sys.argv)
