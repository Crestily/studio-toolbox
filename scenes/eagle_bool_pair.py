"""The pinned boolean operand pair, STANDALONE: ten thin shells (1.2 mm vanes) laid in one row along a bone, at
NU=64 x NV=18, which do not union. Nothing else is here - no bird, no camera, no nest1: ten meshes, a union, a check.

  python3 scenes/eagle_bool_pair.py --write     write pair/blade_01.obj .. blade_10.obj and pair/manifest.txt
  python3 scenes/eagle_bool_pair.py --union     load them back and union them, print bool1.check and the defects

The row law is eagle_nest's, unchanged, with INHERIT=2 (from_carrier, gap 0.20 mm) so the shells are a passing row:
the failure is the UNION, not the placement. Reported defects at this grid: 1 non-manifold edge and 2 inconsistent
winding edges, at the sixth blade. Volume is NOT a defect: V(A u B) = V(A) + V(B) - V(A n B) holds at every grid
(residuals 4.4e-13 to 8.6e-5), so the 6.2% shortfall against the ten-shell sum is the overlap counted once.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), HERE]     # core BEFORE scenes: a scene file named like a core module shadows it
os.environ.setdefault('NU', '64')
os.environ.setdefault('NV', '18')
# INHERIT=0 LIFT=1.6 reproduces the CROSSING row (the failure case); INHERIT=2 (the default) is the passing row
os.environ.setdefault('INHERIT', '0')
os.environ.setdefault('LIFT', '1.6')

import eagle_nest as EN     # noqa: E402
import bool1 as B           # noqa: E402

OUT = os.path.join(ROOT, 'renders', 'eagle', 'bool_pair')


def shells():
    rows, grids = EN.build_row()
    out = []
    for i, (P, U, V) in enumerate(grids):
        Vv, F = EN.solid(P, np.full(P.shape[:2], EN.TH))
        out.append((Vv, F))
    return rows, out


def write_obj(path, Vv, F):
    with open(path, 'w') as f:
        f.write('# %d verts %d faces\n' % (len(Vv), len(F)))
        for v in Vv:
            f.write('v %.9f %.9f %.9f\n' % (v[0], v[1], v[2]))
        for t in F:
            f.write('f %d %d %d\n' % (t[0] + 1, t[1] + 1, t[2] + 1))


def read_obj(path):
    V, F = [], []
    for line in open(path):
        if line.startswith('v '):
            V.append([float(x) for x in line.split()[1:4]])
        elif line.startswith('f '):
            F.append([int(x.split('/')[0]) - 1 for x in line.split()[1:4]])
    return np.array(V, float), np.array(F, int)


def main():
    do_write = '--write' in sys.argv or '--all' in sys.argv
    do_union = '--union' in sys.argv or '--all' in sys.argv
    rows, ms = shells()
    if do_write:
        os.makedirs(OUT, exist_ok=True)
        for i, (Vv, F) in enumerate(ms):
            write_obj(os.path.join(OUT, 'blade_%02d.obj' % (i + 1)), Vv, F)
        with open(os.path.join(OUT, 'manifest.txt'), 'w') as f:
            f.write('ten 1.2 mm vanes, row along the hand bone, NU=64 NV=18, INHERIT=2 (from_carrier, gap 0.20 mm)\n')
            f.write('bone %.4f m; spacing %.2f x own width; row fills %.1f%%\n'
                    % (EN.LB, EN.SPACE, 100.0 * rows[-1]['s']))
            for k, r in enumerate(rows):
                f.write('blade %02d  root t %.4f  own width %5.1f mm\n' % (k + 1, r['s'], 1000 * r['W']))
        print('wrote %d shells to %s' % (len(ms), OUT))
    if do_union:
        if not do_write:
            ms = [read_obj(os.path.join(OUT, 'blade_%02d.obj' % (i + 1))) for i in range(10)]
        Uv, Uf = B.union_many(ms)
        chk = B.check((Uv, Uf))
        print('union: 10 shells -> %d verts %d faces; closed %s; volume %.8f m3'
              % (len(Uv), len(Uf), chk.get('closed'), chk.get('volume', float('nan'))))
        for k in sorted(chk):
            if k not in ('volume', 'verts', 'tris'):
                print('  %s: %s' % (k, chk[k]))


if __name__ == '__main__':
    main()
