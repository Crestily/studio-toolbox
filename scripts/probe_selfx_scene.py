"""Both arms of the self-intersection test on a SCENE-SCALE body that already exists.

Every control in scripts/probe_exact_controls.py is a hand-built pair or one sphere. A condition proven on two triangles
and a sphere is not proven on a horse, and this is the same shape as the switch that pin never ran: a claim about one
arm of a two-armed thing, made on a body the tool will never judge.

For each mesh: face count, the verdict and pair count from exact=True and from exact=False, the wall time of each, and
WHETHER THE TWO ARMS AGREE. If they disagree, the first face pair where they differ is printed with its centroid, so the
disagreement has an address. Nothing here fixes anything: it reports.

Run: python3 scripts/probe_selfx_scene.py [mesh.npz ...]      (default: the freeform and the capital at its built h)
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]

import formcheck1 as FC

DEFAULT = ['renders/form1/freeform.npz',
           'renders/capital/p09_c6e21e5b/capital_p09_c6e21e5b_h4.5mm.npz']


def one(path, budget=None):
    p = path if os.path.isabs(path) else os.path.join(ROOT, path)
    if not os.path.exists(p):
        print('%s: MISSING' % path); return None
    z = np.load(p)
    V, F = z['V'], z['F']
    t0 = time.time(); M = FC.Mesh(V, F); t_mesh = time.time() - t0
    print('== %s' % path)
    print('   %d faces, %d vertices, %d components, all closed %s, mesh build %.2f s'
          % (len(M.F), len(M.V), M.n_comp, M.all_closed, t_mesh))
    out = {}
    for exact in (True, False):
        t0 = time.time()
        r = FC.self_intersections(M, exact=exact)
        dt = time.time() - t0
        out[exact] = (r, dt)
        print('   exact=%-5s %-4s  crossing %6d  dup %4d  plane-straddle-only %6d  (before pierce %6d)  %7.2f s'
              % (exact, r['verdict'], r['n_crossing_pairs'], r['n_duplicate_faces'],
                 r['n_plane_straddle_pairs'], r['n_straddle_pairs_before_pierce'], dt))
        if budget is not None and dt > budget:
            print('   (over the %.0f s budget - reporting the time, not finishing the other arm)' % budget)
    a, b = out[True][0], out[False][0]
    agree = a['verdict'] == b['verdict']
    print('   ARMS %s: exact %s against plane-only %s; %d of %d straddle pairs are pierces (%.1f per cent are adjacency)'
          % ('AGREE' if agree else 'DISAGREE', a['verdict'], b['verdict'],
             a['n_crossing_pairs'], b['n_plane_straddle_pairs'],
             100.0 * (1 - a['n_crossing_pairs'] / max(b['n_plane_straddle_pairs'], 1))))
    if not agree and a['crossing_at'] is not None:
        print('   first confirmed crossing at centroid %s' % (a['crossing_at'],))
    return out


def main():
    paths = sys.argv[1:] or DEFAULT
    for p in paths:
        one(p)
        print()


if __name__ == '__main__':
    main()
