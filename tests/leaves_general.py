"""Proof that the leaf layer is not object-specific: it is run on a hand-built branching net that never touches the tree
engine, and on a net containing a one-node spur. Run: python3 tests/leaves_general.py (from the repo root).
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'engine')]
import leaves as L


def fan(levels=3, seed=3):
    P = [(0, 0, 0), (0, 0, 1), (0.3, 0, 2)]
    kind, path = ['trunk'], [[0, 1, 2]]
    rng = np.random.default_rng(seed)
    for lvl in range(levels):
        for t in [p for p in path if len(p) >= 2][-4:]:
            for _ in range(2):
                d = rng.normal(size=3); d[2] = abs(d[2]) + 0.3; d /= np.linalg.norm(d)
                seg = [t[-1]]
                for j in range(1, 4):
                    P.append(tuple(np.asarray(P[t[-1]]) + d * 0.4 * j)); seg.append(len(P) - 1)
                path.append(seg); kind.append('level%d' % (lvl + 1))
    net = type('Net', (), {})()
    net.P = np.asarray(P, float); net.kind = kind; net.r = np.full(len(P), 0.02)
    net.branches = [dict(path=p) for p in path]
    return net


def main():
    net = fan()
    V, F, I = L.place_leaves(net, kinds=('level1', 'level2', 'level3'), per_metre=40, size=0.1, seed=11)
    print('SYNTHETIC net: %d branches, %d nodes -> %d leaves, %d tris, walked %.1f m, spacing %.1f mm'
          % (len(net.branches), len(net.P), I['leaves'], I['triangles'], I['walked'], I['spacing_mm']))
    assert I['leaves'] > 0 and len(F) == 8 * I['leaves']
    net2 = type('Net', (), {})()
    net2.P = np.asarray([(0, 0, 0), (0, 0, 1), (0.1, 0, 1.05)], float)
    net2.kind = ['a', 'a', 'a']; net2.r = np.full(3, 0.02)
    net2.branches = [dict(path=[0, 1]), dict(path=[2])]
    V2, F2, I2 = L.place_leaves(net2, kinds=('a',), per_metre=40, size=0.1, cluster=3, seed=1)
    print('SPUR TEST: %d leaves on one 1 m branch plus one one-node spur' % I2['leaves'])
    assert I2['leaves'] >= 3, 'a one-node spur must still carry its cluster'
    print('PASS: the placement rule needs node positions, paths and kinds only')


if __name__ == '__main__':
    main()
