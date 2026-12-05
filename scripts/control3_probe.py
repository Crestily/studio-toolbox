"""CONTROL 3, PROBE FIRST (main, 7:08 PM): does the containment walk or the probe rule get the depth wrong?

The body is three nested shells built by CONCATENATION, not by a boolean: 20-cube surface at +-10, 14-cube surface at +-7, 8-cube surface at
+-4. Concatenating them keeps the walk under test away from the boolean, which currently drops the innermost solid before orient() runs
(96 faces, 10744.0000 against a closed form of 144 faces and 5768.0000). Truth for this body: outer depth 0, middle depth 1, inner depth 2.

Three probe rules are measured on the same shells and printed side by side:
  A  the rule in docs/orient_parity_attempt.py: centroid of the largest face, offset 1e-7 of the span along the STORED face normal
  B  the same face, stepped to whichever side is inside that shell's OWN closed surface - orientation-free, so it cannot be fooled by
     the very winding it is trying to decide
  C  a fixed point on the x axis at the middle of each region: 9.0 (outer material), 6.0 (between the two shells), 2.0 (inner solid)

Every line prints the probe's coordinates, which shells contain it, the depth it reads, and the depth it should read.

STATUS: written 7:26 PM and run once in the same session. A harness nobody has run is a hypothesis about a harness.
"""
import os, sys, warnings
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core'))
import numpy as np
import bool1 as B
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
warnings.simplefilter('ignore')

def concat(meshes):
    Vs, Fs, off = [], [], 0
    for V, F in meshes:
        Vs.append(np.asarray(V, float)); Fs.append(np.asarray(F, np.int64) + off); off += len(V)
    return np.vstack(Vs), np.vstack(Fs)

def shells_of(M):
    V, F = B._asmesh(M); n = len(V)
    g = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n))
    nc, lab = connected_components(g, directed=False); comp = lab[F[:, 0]]
    return V, F, [np.nonzero(comp == c)[0] for c in range(nc)]

def contained(V, F, fs, q):
    try:
        return bool(B.inside((V, F[fs]), np.asarray(q, float)[None, :], method='parity')[0])
    except Exception as e:
        return 'RAISE %s' % type(e).__name__

def main():
    o = B.box(center=(0, 0, 0), size=(20, 20, 20), div=(2, 2, 2))
    c1 = B.box(center=(0, 0, 0), size=(14, 14, 14), div=(2, 2, 2))
    s3 = B.box(center=(0, 0, 0), size=(8, 8, 8), div=(2, 2, 2))
    M = concat([o, c1, s3])
    V, F, shells = shells_of(M)
    span = float(np.linalg.norm(V.max(0) - V.min(0))) or 1.0
    expected = {0: 0, 1: 1, 2: 2}          # outer, middle, inner - by construction, largest to smallest
    order = sorted(range(len(shells)), key=lambda c: -float(np.abs(V[F[shells[c]]].reshape(-1, 3)).max()))
    print('shells %d, span %.4f, expected depth outer 0 / middle 1 / inner 2' % (len(shells), span))
    for rank, c in enumerate(order):
        fs = shells[c]
        p = V[F[fs]]
        ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
        tri = p[int(np.argmax(ar))]
        nrm = np.cross(tri[1] - tri[0], tri[2] - tri[0]); ln = float(np.linalg.norm(nrm)) or 1.0
        eps = 1e-7 * span
        qa = tri.mean(0) + eps * (nrm / ln)
        qb = None
        for sgn in (1.0, -1.0):
            cand = tri.mean(0) + sgn * eps * (nrm / ln)
            if contained(V, F, fs, cand) is True:
                qb = cand; break
        qc = np.array([9.0, 0.0, 0.0]) if rank == 0 else (np.array([6.0, 0.0, 0.0]) if rank == 1 else np.array([2.0, 0.0, 0.0]))
        for tag, q in (('A stored-normal', qa), ('B inside-own-surface', qb), ('C known-interior', qc)):
            if q is None:
                print('  shell %d (%s) %-20s NO PROBE - neither side of the face is inside the shell' % (c, ['outer', 'middle', 'inner'][rank], tag)); continue
            ins = [d for d in range(len(shells)) if d != c and contained(V, F, shells[d], q) is True]
            amb = [d for d in range(len(shells)) if d != c and not isinstance(contained(V, F, shells[d], q), bool)]
            print('  shell %d (%s) %-20s probe (%.6f, %.6f, %.6f) inside shells %s%s -> depth %d, expected %d %s'
                  % (c, ['outer', 'middle', 'inner'][rank], tag, q[0], q[1], q[2], ins,
                     (' [ambiguous %s]' % amb) if amb else '', len(ins), expected[rank],
                     'OK' if len(ins) == expected[rank] else 'WRONG'))

if __name__ == '__main__':
    main()
