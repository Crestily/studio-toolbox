"""contactfind1: FIND where a pair of bodies comes closest, instead of subdividing the whole box toward it.

This is a finder, not a certificate. It makes no soundness claim and proves nothing: it reports candidate near-contact
poses, the distance there, and how flat the valley is around it. A certificate still has to be earned separately.

What it fixes: a verification whose scope was set by where the last fault was found is silent about everywhere else. A
bound-driven sweep will spend 12,000 nodes descending toward a contact it was never told to look for, and a scan that only
covers the last fault's neighbourhood reports nothing about the rest of the box.

TWO distance functions, because one of them is 100x the price of the other:

  dist_sur  CHEAP surrogate. An UPPER bound on the true surface distance: the smallest vertex-to-vertex distance between
            the two posed meshes. Vertex-vertex distance can only overestimate a surface distance, so
                d_true(q) <= d_sur(q) <= d_true(q) + bias
            where bias is a fixed number the caller supplies (for a triangle mesh, the sum of the two bodies' longest
            triangle edges: the nearest point on a triangle is at most one edge length from one of its vertices).
  dist_ex   EXACT surface distance. Used only where a candidate minimum has to be confirmed and reported.

The two stages exist so the expensive function is spent on candidates, not on cells:

  1. COARSE GRID over the box. A cell is FLAGGED when d_sur(centre) - bias - motion_bound(cell) <= 0. Because d_sur is
     an upper bound, subtracting both the bias and the bound keeps every cell that could contain a zero: the test is
     conservative in the direction that matters, so a coarse grid stays safe. The bound, not luck, is what makes a coarse
     grid able to reach a narrow feature.
  2. SURROGATE DESCENT from every flagged cell centre, on the cheap function, down to min_step. Cheap enough to run from
     all of them.
  3. EXACT POLISH on dist_ex from each DISTINCT surrogate minimum only (clustered by cluster_deg). This is where the
     exact function is spent: a handful of poses, not 30.
  4. BAND, reported per axis, measured on the surrogate and LABELLED as such: the extent around the pose over which the
     surrogate stays within tol_band of its floor. It says how flat the valley is; it is not an exact-function claim.

RESUMABLE BY CONSTRUCTION. State is a plain dict (JSON-serialisable) that the caller persists. Each call runs at most
`starts_per_chunk` surrogate descents or one exact polish and returns (state, contacts, done). A call limit then costs one
chunk, not the run, and the partial state says exactly where to resume. A finder that must finish a whole box inside one
call is the same defect as a certificate that must finish a whole box.
"""
import numpy as np


def new_state():
    return dict(phase='coarse', coarse_done=False, coarse_i=0, skipped=0, flagged=[], start_i=0, minima=[],
                polish_i=0, contacts=[], evals_sur=0, evals_ex=0)


def _box_project(q, lo, hi):
    return {k: min(max(q[k], lo[k]), hi[k]) for k in q}


def _pattern(dist, q0, lo, hi, step, tol, max_evals, zero_is_floor=True, shrink=0.4):
    """3^d pattern search: evaluate every neighbour at the current step, move to the best, shrink only when none improves.

    Coordinate descent (try one axis at a time, keep the first improvement) was tried first and it stalls on this lamp: the
    base-shade distance falls in TWO directions at once, so a single-axis rule walks along the shallower one and never
    refines the axis that holds the narrow feature. Measured on the real body: from base 60 / elbow 135 / head 59.90 deg it
    converged to 0.033 mm at base 58.62 with head untouched, missing the 0.006 deg zero band at head 59.74. The pattern
    search explores all 26 neighbours at each scale, so a valley that is shallow in one axis and narrow in another still
    gets refined in both.

    Returns (q, d, evals). Stops early on an exact 0.0 when zero_is_floor (a crossing cannot improve)."""
    keys = sorted(q0)
    q = _box_project(dict(q0), lo, hi)
    d = dist(q)
    n = 1
    if zero_is_floor and d == 0.0:
        return q, d, n
    while step > tol and n < max_evals:
        best_q, best_d = q, d
        for off in np.ndindex(3, 3, 3):
            if all(o == 1 for o in off):
                continue
            t = {}
            for k, o in zip(keys, off):
                t[k] = min(max(q[k] + (o - 1) * step, lo[k]), hi[k])
            if all(t[k] == q[k] for k in keys):
                continue
            dt = dist(t)
            n += 1
            if dt < best_d - 1e-12:
                best_q, best_d = t, dt
            if n >= max_evals or (zero_is_floor and best_d == 0.0):
                break
        if best_d < d - 1e-12:
            q, d = best_q, best_d
        else:
            step *= shrink
        if zero_is_floor and d == 0.0:
            break
    return q, d, n


def _grid(lo, hi, coarse_deg):
    keys = sorted(lo)
    grid = {}
    for k in keys:
        n = max(1, int(round(np.degrees(hi[k] - lo[k]) / coarse_deg)))
        grid[k] = np.linspace(lo[k], hi[k], n + 1)
    return keys, grid


def _band_sur(dist_sur, q, lo, hi, d0, tol, keys, lim, step0_deg=0.01):
    """Per-axis extent over which the SURROGATE stays within tol of its floor, by geometric growth (O(log) evals, not O(1/step))."""
    band = {}
    step = np.radians(step0_deg)
    while step * 2 < lim and step * 40 < lim:
        step *= 2
    for k in keys:
        e = 0.0
        for sgn in (+1, -1):
            while e < lim:
                t = dict(q); t[k] = min(max(q[k] + sgn * (e + step), lo[k]), hi[k])
                if t[k] == q[k] or dist_sur(t) > d0 + tol:
                    break
                e += step
        band[k] = float(np.degrees(e))
    return band


def find_contacts(dist_sur, dist_ex, bound_fn, lo, hi, state=None, coarse_deg=30.0, min_step_deg=0.01,
                  tol_band_mm=0.25, bias_mm=0.0, max_sur_evals=260, max_ex_evals=120, cluster_deg=2.0,
                  polish_step_deg=None,
                  starts_per_chunk=6, cells_per_chunk=40, seeds=(), cheap_skip=None, zero_is_floor=True,
                  verbose=True):
    """One chunk of the finder. Returns (state, contacts_so_far, done).

    dist_sur(q) -> cheap upper bound on the true distance (mm); dist_ex(q) -> exact distance (mm), 0.0 when the bodies
    cross. bound_fn(half) -> the motion bound over a cell of half-widths `half` (radians). lo/hi are dicts of radians.
    bias_mm must be >= max over the box of (dist_sur - dist_ex); it is what makes the coarse flag rule conservative.
    zero_is_floor: True when dist_ex clamps a crossing to exactly 0.0 (a mesh distance does; an unclamped signed formula
    does not), so the search may stop the moment it reaches the floor.
    """
    st = state if state is not None else new_state()
    keys, grid = _grid(lo, hi, coarse_deg)

    # ---- 1. coarse grid, surrogate only, chunked by cell
    if not st['coarse_done']:
        half = {k: 0.5 * (grid[k][1] - grid[k][0]) for k in keys}
        bnd = bound_fn(half)
        sizes = [len(grid[k]) for k in keys]
        total = int(np.prod(sizes))
        idx0 = st['coarse_i']
        while st['coarse_i'] < total and st['coarse_i'] - idx0 < cells_per_chunk:
            rem, coord = st['coarse_i'], []
            for n in reversed(sizes):
                coord.append(rem % n); rem //= n
            coord.reverse()
            q = {k: float(grid[k][c]) for k, c in zip(keys, coord)}
            st['coarse_i'] += 1
            if cheap_skip is not None and cheap_skip(q, bnd):
                st['skipped'] += 1        # the cell is provably clear: its lower bound already exceeds the motion bound
                continue
            ds = dist_sur(q)
            st['evals_sur'] += 1
            if ds - bias_mm - bnd <= 0.0:
                st['flagged'].append([float(ds), q])
        if st['coarse_i'] < total:
            if verbose:
                print('  NOT FINISHED: coarse grid %d/%d cells, %d flagged, %d skipped by the cheap prefilter, '
                      'resume from here (phase=coarse)' % (st['coarse_i'], total, len(st['flagged']), st['skipped']),
                      flush=True)
            return st, st['contacts'], False
        for sd in seeds:                  # caller-supplied starting poses (a self-check, not a shortcut)
            q = _box_project(dict(sd), lo, hi)
            st['flagged'].append([float(dist_sur(q)), q])
            st['evals_sur'] += 1
        st['flagged'].sort(key=lambda t: t[0])
        st['coarse_done'] = True
        st['phase'] = 'starts'
        if verbose:
            print('  coarse grid %s deg, %d cells (%d skipped by the cheap prefilter), %d flagged '
                  '(bias %.3f mm + bound %.3f mm)'
                  % ('/'.join('%.2f' % coarse_deg for _ in keys), total, st['skipped'], len(st['flagged']), bias_mm,
                     bnd), flush=True)

    # ---- 2. surrogate descent, chunked
    if st['start_i'] < len(st['flagged']):
        st['phase'] = 'starts'
        n0 = st['start_i']
        while st['start_i'] < len(st['flagged']) and st['start_i'] - n0 < starts_per_chunk:
            _d0, q0 = st['flagged'][st['start_i']]
            q, ds, n = _pattern(dist_sur, q0, lo, hi, np.radians(coarse_deg) * 0.5, np.radians(min_step_deg),
                                max_sur_evals, zero_is_floor)
            st['evals_sur'] += n
            st['minima'].append(dict(q={k: float(q[k]) for k in keys}, d_sur=float(ds), evals=n))
            st['start_i'] += 1
        if st['start_i'] < len(st['flagged']):
            if verbose:
                print('  NOT FINISHED: descent %d/%d, resume from here (phase=starts)'
                      % (st['start_i'], len(st['flagged'])), flush=True)
            return st, st['contacts'], False

    # ---- 3. cluster the surrogate minima, then exact-polish one distinct cluster per chunk
    clusters = []
    for m in sorted(st['minima'], key=lambda t: t['d_sur']):
        if not any(all(abs(np.degrees(m['q'][k] - c['q'][k])) <= cluster_deg for k in keys) for c in clusters):
            clusters.append(m)
    st['phase'] = 'polish'
    if st['polish_i'] < len(clusters):
        m = clusters[st['polish_i']]
        pstep = np.radians(polish_step_deg if polish_step_deg is not None else coarse_deg * 0.5)
        q, d_ex, n = _pattern(dist_ex, m['q'], lo, hi, pstep, np.radians(min_step_deg), max_ex_evals, zero_is_floor)
        st['evals_ex'] += n
        cls = 'CROSSING' if d_ex <= 0.0 else ('NEAR' if d_ex < tol_band_mm else 'clear')
        band = _band_sur(dist_sur, q, lo, hi, m['d_sur'], tol_band_mm, keys, np.radians(coarse_deg * 2))
        rec = dict(q={k: float(np.degrees(q[k])) for k in keys},  # degrees, the unit the caller reports in
                   d_ex=float(d_ex), d_sur=float(m['d_sur']),
                   cls=cls, band=band, evals=n)
        st['contacts'].append(rec)
        st['polish_i'] += 1
        if verbose:
            print('   exact %9.6f mm at %s  [%s]  band_sur %s deg  (%d exact evals)'
                  % (d_ex, ' / '.join('%s %.3f' % (k.split('_')[1], np.degrees(q[k])) for k in keys), cls,
                     {k.split('_')[1]: round(v, 3) for k, v in band.items()}, n), flush=True)
        if st['polish_i'] < len(clusters):
            if verbose:
                print('  NOT FINISHED: exact polish %d/%d clusters, resume from here (phase=polish)'
                      % (st['polish_i'], len(clusters)), flush=True)
            return st, st['contacts'], False
    st['phase'] = 'done'
    if verbose:
        print('  %d distinct surrogate minima -> %d exact results, %d surrogate evals, %d exact evals'
              % (len(clusters), len(st['contacts']), st['evals_sur'], st['evals_ex']), flush=True)
    return st, st['contacts'], True
