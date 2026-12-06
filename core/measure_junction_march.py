"""Equivalence, measured: at an h where the pointwise lattice is affordable, does the march find the same junction set?

Main's condition (07:17): the set of junction points the march-based selection finds must be the same set the pointwise lattice
finds, point for point, or the differences must be named and explained. This measures that at h = 1.0 on the analytic shade/collar
fixture, refines both sets onto the curve A = B = 0, and matches them with a KD tree.

Two planted controls, both of which must be seen to FAIL before the match is trusted:
  1. a disjoint pair: neither selection may report a junction;
  2. a march with a 4h step: the same match must go red, which is what makes the match a test rather than a formality.
"""
import sys, os, time
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scenes')]
import blend1 as BL
import lamp_complex1_junction as J
from scipy.spatial import cKDTree


def capped_cone(P, h, r1, r2):
    q = np.stack([np.hypot(P[:, 0], P[:, 1]), P[:, 2]], 1)
    k1 = np.array([r2, h]); k2 = np.array([r2 - r1, 2 * h])
    ca = np.stack([q[:, 0] - np.minimum(q[:, 0], np.where(q[:, 1] < 0, r1, r2)), np.abs(q[:, 1]) - h], 1)
    cb = q - k1 + k2 * np.clip(((k1 - q) @ k2) / (k2 @ k2), 0, 1)[:, None]
    s = np.where((cb[:, 0] < 0) & (ca[:, 1] < 0), -1.0, 1.0)
    return s * np.sqrt(np.minimum((ca * ca).sum(1), (cb * cb).sum(1)))


def capped_cyl(P, p0, p1, r):
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); ab = p1 - p0; L = np.linalg.norm(ab); u = ab / L
    w = P - p0; t = w @ u; rad = w - np.outer(t, u)
    d = np.stack([np.linalg.norm(rad, axis=1) - r, np.abs(t - L / 2) - L / 2], 1)
    return np.minimum(np.maximum(d[:, 0], d[:, 1]), 0) + np.linalg.norm(np.maximum(d, 0), axis=1)


class F:
    def __init__(s, fn, bmin, bmax): s.fn = fn; s.bmin = np.asarray(bmin, float); s.bmax = np.asarray(bmax, float)
    def __call__(s, P): return s.fn(np.asarray(P, float))


def shade_field():
    dr = 3.0 / np.cos(np.arctan((55.0 - 20.0) / 70.0))

    def fn(P):
        Z = P[:, 2] - 35.0
        out = capped_cone(np.stack([P[:, 0], P[:, 1], Z], 1), 35.0, 55.0, 20.0)
        inn = capped_cone(np.stack([P[:, 0], P[:, 1], Z], 1), 35.0, 55.0 - dr, 20.0 - dr)
        return np.maximum(out, -inn)
    return F(fn, [-56, -56, -1], [56, 56, 71])


def collar_field():
    pc, d = J.collar_axis(); pc = np.asarray(pc, float); d = np.asarray(d, float)
    p0 = pc + (-12.0) * d; p1 = pc + 22.0 * d
    return F(lambda P: capped_cyl(P, p0, p1, 10.0), np.minimum(p0, p1) - 11, np.maximum(p0, p1) + 11)


def match(Pa, Pb, tol):
    """Nearest-neighbour distances both ways, and the unmatched counts at tol."""
    if len(Pa) == 0 or len(Pb) == 0:
        return dict(n_a=len(Pa), n_b=len(Pb), max_a=np.inf, max_b=np.inf, unmatched_a=len(Pa), unmatched_b=len(Pb), med_a=np.inf, med_b=np.inf)
    da = cKDTree(Pb).query(Pa)[0]; db = cKDTree(Pa).query(Pb)[0]
    return dict(n_a=len(Pa), n_b=len(Pb), max_a=float(da.max()), max_b=float(db.max()),
                med_a=float(np.median(da)), med_b=float(np.median(db)),
                unmatched_a=int((da > tol).sum()), unmatched_b=int((db > tol).sum()),
                worst_a=Pa[int(np.argmax(da))].tolist(), worst_b=Pb[int(np.argmax(db))].tolist())


def main(h=1.0):
    tol = 0.25 * h
    A, B = BL._union(shade_field()), BL._union(collar_field())
    print('box %s  load %s' % (np.round([os.cpu_count()], 0), np.round(os.getloadavg(), 2)))
    t0 = time.time(); L = BL.junction_points(A, B, h, max_pts=int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 6); tl = time.time() - t0
    Lr, okL = BL.refine_curve(A, B, L, h); Lr = Lr[okL]
    t0 = time.time(); M, info = BL.junction_march(A, B, h); tm = time.time() - t0
    Mr, okM = BL.refine_curve(A, B, M, h); Mr = Mr[okM]
    print('h %.2f  lattice: %d raw -> %d refined on the curve in %.1f s' % (h, len(L), len(Lr), tl))
    print('h %.2f  march:   %d raw -> %d refined on the curve in %.1f s  %s' % (h, len(M), len(Mr), tm, info))
    r = match(Lr, Mr, tol)
    print('MATCH lattice vs march at tol %.3f: %s' % (tol, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}))
    print('EQUIVALENT' if (r['unmatched_a'] == 0 and r['unmatched_b'] == 0) else 'NOT EQUIVALENT: %d lattice points and %d march points have no partner within %.3f' % (r['unmatched_a'], r['unmatched_b'], tol))

    # control 1: disjoint pair. Neither may report a junction.
    b1 = BL._union(F(lambda P: np.max(np.abs(P - np.array([0., 0., 0.])), 1) - 5.0, [-6, -6, -6], [6, 6, 6]))
    b2 = BL._union(F(lambda P: np.max(np.abs(P - np.array([30., 0., 0.])), 1) - 5.0, [24, -6, -6], [36, 6, 6]))
    Ld = BL.junction_points(b1, b2, h, max_pts=10 ** 6); Md, infod = BL.junction_march(b1, b2, h)
    print('CONTROL disjoint pair: lattice %d, march %d %s -> %s' % (len(Ld), len(Md), infod, 'both empty, as required' if (len(Ld) == 0 and len(Md) == 0) else 'FAILED: a selection invented a junction'))

    # control 2: the same march with a 4h step. The match must go red, or the match proves nothing.
    M2, info2 = BL.junction_march(A, B, h, step=4 * h)
    M2r, ok2 = BL.refine_curve(A, B, M2, h); M2r = M2r[ok2]
    r2 = match(Lr, M2r, tol)
    print('CONTROL coarse march (step 4h): %d raw -> %d refined, %s' % (len(M2), len(M2r), info2))
    print('CONTROL match: unmatched lattice %d, unmatched march %d, max gap %.4f -> %s'
          % (r2['unmatched_a'], r2['unmatched_b'], r2['max_a'], 'GOES RED as required' if (r2['unmatched_a'] or r2['unmatched_b']) else 'DID NOT GO RED, so the match is not a test'))
    print('load at end %s' % np.round(os.getloadavg(), 2))


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0)
