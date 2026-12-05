#!/usr/bin/env python3
"""THE EXCLUSION'S OWN TEST: a vertex-to-face index must agree with brute force on every vertex.

The reverse pass printed a 0.0000 mm minimum between two triangles that share a vertex, because its one-ring exclusion was
built from a vertex-to-face lookup that disagreed with brute force. The lesson is not "be careful": it is that an exclusion
has to be tested against a pair that MUST be excluded, and the index it is built from has to be tested against brute force.
This checks the CSR against np.nonzero on every vertex and reports the first disagreement.
usage: python3 scripts/check_face_csr.py [--cell 0.0016]
"""
import argparse, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H


def csr(V, F):
    fl = F.ravel(); fo = np.repeat(np.arange(len(F)), 3); o = np.argsort(fl, kind='stable')
    fl = fl[o]; fo = fo[o]
    start = np.searchsorted(fl, np.arange(len(V) + 1))
    return fo, start


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=0.0016)
    a = ap.parse_args()
    V, F = H._head(a.cell, True)
    fo, start = csr(V, F)
    bad = 0
    for v in (0, 1, 18936, 18905, 18935, 18975, 18976, len(V) - 1):
        got = set(fo[start[v]:start[v + 1]].tolist())
        want = set(np.nonzero((F == v).any(1))[0].tolist())
        ok = got == want
        if not ok:
            bad += 1
            print('vertex %d: CSR has %d faces, brute force has %d, missing %s, extra %s'
                  % (v, len(got), len(want), sorted(want - got)[:5], sorted(got - want)[:5]))
        else:
            print('vertex %d: %d faces, agrees' % (v, len(got)))
    # every vertex, cheaply: the counts must agree
    counts_csr = np.diff(start)
    counts_brute = np.bincount(F.ravel(), minlength=len(V))
    diff = np.nonzero(counts_csr != counts_brute)[0]
    print('\ncounts agree on %d of %d vertices' % (len(V) - len(diff), len(V)))
    if len(diff):
        print('first disagreements: %s' % diff[:10].tolist())
        print('CSR start array: does it have %d entries? %s' % (len(V) + 1, start.shape))
    # and the pair that exposed it
    print('\ntriangles 5917 and 308299 share vertex: %s' % (set(F[5917].tolist()) & set(F[308299].tolist())))
    v = list(set(F[5917].tolist()) & set(F[308299].tolist()))[0]
    got = set(fo[start[v]:start[v + 1]].tolist())
    print('the CSR says vertex %d is in %d faces and lists 5917: %s, 308299: %s' % (v, len(got), 5917 in got, 308299 in got))
    print('VERDICT: %s' % ('the index agrees with brute force' if not bad and not len(diff) else 'THE INDEX IS WRONG'))


if __name__ == '__main__':
    main()
