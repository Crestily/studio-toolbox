"""The resolution floor at a sample count the instrument's own memory cannot reach.

formcheck1.sheet_separation materialises EVERY pair within WIDE*thr as one (m,2) index array and then float64 vectors
over all of it, so its peak memory scales with the pair count and not with n. On a body whose walls are close to the
search radius that count is ~10^7: measured on the stair at n = 100000, 14,735,764 pairs and 351 MB for the pair array
alone, and the process is killed at n >= 100000 on a 1.9 GB box. Its own default (n = 120000) therefore cannot run there.

This runs THE SAME THREE CONDITIONS - antiparallel, material between, not adjacent - over the same pair set, in chunks,
so the peak is one chunk instead of all pairs. It is a driver, not a second opinion: `--check` runs the instrument itself
at the same n and diffs every reported field, so a disagreement is visible instead of assumed away. Nothing here is
specific to any object; it takes a mesh.

    python3 scripts/sheet_min_chunked.py --mesh renders/x/mesh.npz --n 120000
    python3 scripts/sheet_min_chunked.py --mesh renders/x/mesh.npz --n 95000 --check
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'core')]
import formcheck1 as FC  # noqa: E402

CHUNK = 2000000


def load_mesh(path):
    d = np.load(path)
    return FC.Mesh(d['V'], d['F'])


def sizing(M, n):
    """The instrument's own sizing, copied line for line from sheet_separation so the two cannot drift."""
    thr = FC.SHEET_FACTOR * M.edge_median
    if thr > 0.05 * M.diag:
        return thr, None, None
    n_eff = int(np.clip(8 * M.area / (thr * thr), 20000, n))
    n_eff = int(min(n_eff, np.sqrt(4e6 * M.area / (np.pi * thr * thr))))
    n_eff = max(n_eff, 2000)
    return thr, n_eff, float(np.sqrt(M.area / max(n_eff, 1)))


def chunked(M, n, chunk=CHUNK, verbose=True):
    thr, n_eff, sp = sizing(M, n)
    if n_eff is None:
        return dict(verdict='PASS', not_meaningful=True, threshold=thr, median_edge=M.edge_median)
    P, fid = FC.sample_surface(M, n_eff, 0)
    N = FC.face_normals(M.V, M.F)[fid]
    nbr = FC._face_neighbours(M)
    pr = cKDTree(P).query_pairs(FC.WIDE * thr, output_type='ndarray')
    if verbose:
        print('raw pairs %d  n_eff %d  spacing %.4f mm  ratio %.3f'
              % (len(pr), n_eff, sp * 1e3, thr / sp), flush=True)
    # 'pairs_within_threshold' carries the instrument's meaning, not the name's: in sheet_separation that field is
    # int(len(pr)), the RAW pair count inside WIDE*thr. It is copied here unchanged so --check can diff it, and the count
    # the name describes is reported separately as 'pairs_inside_threshold'.
    out = dict(threshold=thr, factor=FC.SHEET_FACTOR, median_edge=M.edge_median, samples=n_eff,
               sample_spacing=sp, pairs_within_threshold=int(len(pr)), pairs_inside_threshold=0, n_pairs=0,
               min_separation=None, at=None, searched_to=FC.WIDE * thr)
    best = None
    for s in range(0, len(pr), chunk):
        c = pr[s:s + chunk]
        i0, i1 = c[:, 0], c[:, 1]
        keep = ~FC._is_neighbour(nbr, len(M.F), fid[i0], fid[i1])
        i0, i1 = i0[keep], i1[keep]
        if not len(i0):
            continue
        dv = P[i1] - P[i0]
        d = np.linalg.norm(dv, axis=1)
        u = dv / np.maximum(d, 1e-30)[:, None]
        ca = np.einsum('ij,ij->i', N[i0], u)
        cb = np.einsum('ij,ij->i', N[i1], -u)
        dot = np.einsum('ij,ij->i', N[i0], N[i1])
        opp = (dot < -abs(FC.SHEET_OPPOSED)) & (ca < -abs(FC.SHEET_OPPOSED)) & (cb < -abs(FC.SHEET_OPPOSED))
        out['pairs_inside_threshold'] += int((d < thr).sum())
        out['n_pairs'] += int((opp & (d < thr)).sum())
        if opp.any():
            j = int(np.argmin(d[opp]))
            if best is None or d[opp][j] < best[0]:
                best = (float(d[opp][j]), (0.5 * (P[i0[opp][j]] + P[i1[opp][j]])).tolist(),
                        float(dot[opp][j]))
        del dv, d, u, ca, cb, dot
    if best is not None:
        out.update(min_separation=best[0], min_separation_median_edges=best[0] / M.edge_median,
                   at=best[1], normals_dot=best[2])
    if out['n_pairs']:
        out['verdict'] = 'FAIL'
    elif thr <= 2.0 * sp:
        out['verdict'] = 'UNPROVEN'
        out['note'] = 'threshold %.3f mm is not above twice the sample spacing %.3f mm' % (thr * 1e3, sp * 1e3)
    else:
        out['verdict'] = 'PASS'
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mesh', required=True, help='npz with V and F')
    ap.add_argument('--n', type=int, default=120000)
    ap.add_argument('--chunk', type=int, default=CHUNK)
    ap.add_argument('--check', action='store_true', help='also run the instrument itself and diff')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    M = load_mesh(a.mesh)
    got = chunked(M, a.n, a.chunk)
    line = ('CHUNKED n=%d verdict %s threshold %.4f mm spacing %.4f mm ratio %.3f pairs %d min_sep %s mm'
            % (a.n, got.get('verdict'), 1e3 * got['threshold'], 1e3 * got['sample_spacing'],
               got['threshold'] / got['sample_spacing'], got['n_pairs'],
               ('%.4f' % (1e3 * got['min_separation'])) if got.get('min_separation') is not None else 'none'))
    print(line)
    if a.check:
        ref = FC.sheet_separation(M, n=a.n)
        fields = ['verdict', 'threshold', 'samples', 'sample_spacing', 'n_pairs', 'pairs_within_threshold',
                  'min_separation']
        bad = []
        for f in fields:
            x, y = got.get(f), ref.get(f)
            same = (x == y) if not isinstance(x, float) else abs(x - y) <= 1e-12 * max(abs(x), abs(y), 1.0)
            if not same:
                bad.append('%s: chunked %r vs instrument %r' % (f, x, y))
        print('CHECK against the instrument itself: ' + ('AGREES on all %d fields' % len(fields) if not bad
                                                        else 'DISAGREES - ' + '; '.join(bad)))
        if bad:
            return 1
    if a.json:
        print(json.dumps(got, default=float))
    return 0


if __name__ == '__main__':
    sys.exit(main())
