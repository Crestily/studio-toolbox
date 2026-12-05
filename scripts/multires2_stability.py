"""multires2 stability: are the four sweep rows reproducible, and did any of them succeed only because the engine nudged?

Run: python3 scripts/multires2_stability.py [row ...] [--reps N]
Unit-free: every number is a count, a ratio or a time.

WHY. The sweep recorded 2 faces lost / 3 unrecorded at 22.85 s for the no-detail row on one run and 0 / 0 at 36.25 s on
another. The engine has a retry loop that perturbs the SECOND operand, so the leading explanation is two different attempts
rather than two runs. This script answers it by repetition plus the engine's own declaration: `bool1.declared_shift()` returns
the translation applied to the second operand, its magnitude and the attempt number, and zeros when no nudge was taken.

CONDITIONS, so a difference is a difference in the row and not in the operands: the cage, the base, the field and the cutter
are built ONCE, before any row runs, and every repetition is handed the same arrays in the same order. Nothing is cached
between rows by this script; the engine's own state is reported per row through LAST['retries'] and declared_shift().
"""
import contextlib
import importlib.util
import io
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import numpy as np
import bool1
import multires1 as MR
import subdiv1 as SD

_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(HERE, 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)
_spec2 = importlib.util.spec_from_file_location('multires2_chain', os.path.join(HERE, 'multires2_chain.py'))
M2 = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(M2)
_spec3 = importlib.util.spec_from_file_location('subdiv1_bool_wall', os.path.join(HERE, 'subdiv1_bool_wall.py'))
BW = importlib.util.module_from_spec(_spec3)
_spec3.loader.exec_module(BW)

LEVEL = 4
ROWS = dict(none=lambda V: np.zeros(len(V)), b25=M2.band2, broad=M2.band1, both=lambda V: M2.band1(V) + M2.band2(V))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    reps = 3
    for a in sys.argv[1:]:
        if a.startswith('--reps'):
            reps = int(a.split('=')[1])
    rows = args or list(ROWS)

    V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
    Vb, Fb = MR.base(V, Q, LEVEL)
    cutter = bool1.box(center=BW.CUTTER['center'], size=BW.CUTTER['size'])
    print('operands built once: %d tris at level %d, cutter %s' % (Fb.shape[0], LEVEL, BW.CUTTER), flush=True)
    print('row     rep  verdict   boundary edges  midpoints (rounded 1e-6, sorted, first 3)          retries  nudge  attempt  seconds', flush=True)
    sets = {}
    for name in rows:
        Vd, Fd = MR.apply(Vb, Fb, ROWS[name](Vb))
        sets[name] = []
        for r in range(reps):
            t0 = time.perf_counter()
            # allow_defect returns the mesh the strict call would REFUSE, so the defect can be measured instead of described.
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                res = bool1.subtract((Vd, Fd), cutter, allow_defect=True)
            dt = time.perf_counter() - t0
            sh = bool1.declared_shift()
            rb = bool1.check(res)
            be, mid = boundary_edges(*res)
            sets[name].append(mid.tolist())
            print('%-7s %3d  %-9s %14d  %-46s %7d  %.1e  %7d  %8.2f'
                  % (name, r + 1, rb['verdict'], len(be),
                     ' '.join('(%.4f,%.4f,%.4f)' % tuple(m) for m in mid[:3]), sh['retries'], sh['magnitude'], sh['attempt'], dt),
                  flush=True)
        same = all(k == sets[name][0] for k in sets[name])
        print('        %s: %d run(s), sets %s; count %s'
              % (name, len(sets[name]), 'IDENTICAL' if same else 'DIFFER',
                 ('stable at %d' % len(sets[name][0])) if len({len(k) for k in sets[name]}) == 1
                 else ('moves: %s' % [len(k) for k in sets[name]])), flush=True)


def boundary_edges(V, F):
    """The edges used by exactly one face, and their midpoints rounded to 1e-6 and sorted - the SET, because a count that
    agrees can still be a different set, and a set that moves between runs is an order-dependent retriangulation."""
    F = np.asarray(F, int)
    E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    uniq, cnt = np.unique(E, axis=0, return_counts=True)
    be = uniq[cnt == 1]
    mid = np.round(0.5 * (np.asarray(V, float)[be[:, 0]] + np.asarray(V, float)[be[:, 1]]), 6)
    order = np.lexsort((mid[:, 2], mid[:, 1], mid[:, 0]))
    return be, mid[order]


if __name__ == '__main__':
    main()
