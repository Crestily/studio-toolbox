"""bool1.check must not answer closed True about a body that is not there.

An empty mesh passed closed and manifold with 0 boundary edges, which is the empty-set defect in its purest form: a check that
examined nothing and reported green. Every caller that asks "is this closed" now gets False, and a caller that wants to know
why gets verdict EMPTY instead of having to guess from a zero face count.

Run: python3 core/pinrun.py core/test_bool1_empty.py
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import numpy as np
import bool1


def chk(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    assert ok, name


def main():
    empty = (np.zeros((0, 3)), np.zeros((0, 3), int))
    c = bool1.check(empty)
    chk('an empty mesh is NOT reported closed', c['closed'] is False)
    chk('an empty mesh is NOT reported manifold', c['manifold'] is False)
    chk('the empty input gets its own verdict', c['empty'] is True and c['verdict'] == 'EMPTY', c['verdict'])
    chk('every key a caller reads is still there',
        all(k in c for k in ('closed', 'manifold', 'boundary_edges', 'nonmanifold_edges', 'flipped_edges', 'volume', 'tris', 'verts')))
    chk('the pattern that passed on nothing now fails: closed AND manifold is False for an empty body',
        not (c['closed'] and c['manifold']))

    B = bool1.box(center=(0, 0, 0), size=(2, 2, 2), div=(2, 2, 2))
    s = bool1.check(B)
    chk('a real box is still a SOLID with the same keys', s['closed'] and s['manifold'] and s['verdict'] == 'SOLID' and s['empty'] is False,
        '%s %s' % (s['verdict'], s['tris']))
    chk('the box volume is unchanged by the empty check', abs(s['volume'] - 8.0) < 1e-9, '%.6f' % s['volume'])

    V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
    F = np.array([[0, 1, 2]])
    d = bool1.check((V, F))
    chk('a single triangle is a DEFECT, not a SOLID', d['verdict'] == 'DEFECT' and d['closed'] is False, d['verdict'])
    print('CHECKS PASSED')


if __name__ == '__main__':
    main()
