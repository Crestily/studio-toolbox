"""The chain, in the order it must run: (1) measure the built wall, (2) precond1.declared_vs_measured against the declared value,
(3) precond1.feature_cells on the MEASURED number. check() runs all three and returns a dict; a refusal at any step is printed, not hidden.
General: takes any mesh and a declared wall.

TWO INSTRUMENTS, AND NEITHER IS PRIMARY ON EVERY BODY. This chain used to measure with the vertex pairing alone
(scripts/wall_thickness.py), which makes every wall verdict it produced a verdict against a FLOOR: a pairing cannot measure a gap
wider than its own sampling step, so past that width it returns its resolution and reads like a measurement. It now measures with
BOTH and says which reading produced the verdict.

  RAY (scripts/wall_ray.py, face centroids along the inward face normal, glancing first hits rejected) - independent of vertex
  sampling, exact on a flat wall, and the reading to quote when the two agree.

  PAIRING (scripts/wall_thickness.py) - reported beside it as a LOWER BOUND with its sampling step, never as the verdict on its own.

WHY THE RAY IS NOT SIMPLY BETTER, MEASURED: the ray's direction is the FACE normal, and on a coarsely sampled curved shell the face
is a chord, so the ray leaves the surface and crosses the lumen. A 2 mm shell at r 20 mm with 8 segments reads 0.036955 m by ray
(the chord) and 0.0020 m by pairing. So when the two readings disagree by more than `disagree_frac` of the declared wall, this
function REFUSES TO GIVE A WALL VERDICT and prints both numbers with that explanation - because on that body it does not know which
instrument is wrong, and a wall verdict from the wrong one is worse than none.
"""
import sys; sys.path[:0] = ['core', 'scripts']
import numpy as np, precond1 as P, wall_thickness as W, wall_ray as R, wallroute1 as WR


def _field_route(name, field, points, declared_m, step_m):
    """STEP 0: THE DECLARED OFFSET AGAINST THE FIELD IT WAS DECLARED IN (core/wallroute1.py), before any wall is measured.

    The other two instruments measure the BUILT surface, so both agree on a body built from a field that is not a distance: they can
    tell you the wall you got, never whether the number you declared means what it says. This reads the field's own gradient and
    compares it with the offset the field claims, and it runs FIRST because a declared number that is not a distance is not a wall to
    measure - it is a number with no referent.

    NO FIELD IS NOT A PASS. A caller that has no field gets a line saying the check did not run, and the line is in the returned dict,
    so the gap is visible in every verdict this chain prints rather than in the one somebody remembers to look at."""
    if field is None:
        return ('NOT RUN: no field was supplied, so the declared %.2f mm was not checked against the field it was declared in. A '
                'caller that has the field must pass field= and field_points=; a wall number from a field nobody checked is the number '
                'this step exists to distrust' % (declared_m * 1e3))
    if points is None:
        return ('REFUSED: a field was supplied with no point to evaluate it at, so the declared %.2f mm was checked nowhere. Silence '
                'here would read as agreement' % (declared_m * 1e3))
    pts = np.atleast_2d(np.asarray(points, float))
    # A field built on a grid may refuse a batch of one (the envelope's does), so every evaluation is padded to two copies of the
    # same point and the first row is kept: the value is the field's own value at the point, never an interpolation between points.
    def fld(Q):
        Q = np.atleast_2d(np.asarray(Q, float))
        return np.asarray(field(np.vstack([Q, Q])), float)[:len(Q)]
    try:
        r = WR.wall_two_routes_many(fld, pts, declared_m, step_m, name=name)
    except WR.WallRouteRefused as e:
        return 'REFUSED: ' + str(e)[:400]
    return ('PASS: the declared %.2f mm agrees with the field at %d point(s) sampled from %d, |grad f| %.4f to %.4f, central-difference '
            'step %.2f mm, worst route difference %.2e mm against its derived bound %.2e mm'
            % (declared_m * 1e3, r['n_points'], r['n_supplied'], r['grad_min'], r['grad_max'], step_m * 1e3,
               1e3 * r['worst']['delta'], 1e3 * r['worst']['tol']))


field_route = _field_route      # the public name: scenes that declare a wall call this at the point they declare it


def check(name, V, F, declared_m, tol_m, h_m, reach=None, disagree_frac=0.20, min_ray_frac=0.10,
          field=None, field_points=None, field_step_m=1e-4):
    reach = reach or 3 * declared_m
    out = dict(name=name, declared_mm=declared_m * 1e3, declared_vs_measured='PASS', feature_cells='PASS')
    # STEP 0 FIRST: a declared number that is not a distance is refused before any wall is measured, so a wall whose two routes
    # disagree never reaches declared_vs_measured at all.
    out['field_route'] = _field_route(name, field, field_points, declared_m, field_step_m)
    print('  field route:', out['field_route'])
    if out['field_route'].startswith('REFUSED'):
        out['declared_vs_measured'] = (
            'REFUSED: the declared wall was refused at the field route, so no wall number was measured and no wall verdict is given')
        out['feature_cells'] = 'NOT RUN: the wall was refused before it was measured, so a cell count would be a count for a wall that failed'
        return out
    d = R.wall_ray_faces(V, F, max_t=max(reach, 2 * declared_m))
    th = d['thickness']; ok = th[~np.isnan(th)]
    ray_frac = len(ok) / max(d['n_faces'], 1)
    T = W.thickness(V, F, reach)                      # the pairing: kept, and labelled a floor wherever it is printed
    out.update(n_ray=len(ok), n_pair=len(T), ray_frac=ray_frac)
    ray_txt = ('p5 %.2f median %.2f mm over %d of %d faces' % (np.percentile(ok, 5) * 1e3, np.median(ok) * 1e3, len(ok), d['n_faces'])) if len(ok) else 'NO ACCEPTED RAYS'
    pair_txt = ('p5 %.2f median %.2f mm over %d vertices' % (np.percentile(T, 5) * 1e3, np.median(T) * 1e3, len(T))) if len(T) else 'NO MEASUREMENT (nothing within reach)'
    print('%s: declared %.2f mm | RAY %s | PAIRING (LOWER BOUND, step %.1f mm) %s' % (name, declared_m * 1e3, ray_txt, h_m * 1e3, pair_txt))
    out.update(ray_p5_mm=float(np.percentile(ok, 5) * 1e3) if len(ok) else float('nan'),
               ray_median_mm=float(np.median(ok) * 1e3) if len(ok) else float('nan'),
               pair_p5_mm=float(np.percentile(T, 5) * 1e3) if len(T) else float('nan'),
               pair_median_mm=float(np.median(T) * 1e3) if len(T) else float('nan'))

    # A RAY THAT BARELY LANDS IS NOT A MEASUREMENT. The coverage is checked before the number is used, because a handful of
    # accepted rays on a body of thousands of faces is a sample of the few faces that happen to face the right way.
    if ray_frac < min_ray_frac:
        out['declared_vs_measured'] = out['feature_cells'] = 'REFUSED: ray covered %.1f%% of faces (min %.0f%%): no wall verdict' % (100 * ray_frac, 100 * min_ray_frac)
        print('  ', out['declared_vs_measured']); return out
    # THE DISAGREEMENT IS THE VERDICT-KILLER: it means one instrument is reading a different thing than the other.
    if len(T) and abs(np.percentile(ok, 5) - np.percentile(T, 5)) > disagree_frac * declared_m:
        out['declared_vs_measured'] = out['feature_cells'] = (
            'REFUSED: the two instruments disagree by %.2f mm on a declared %.2f mm wall (ray p5 %.2f, pairing p5 %.2f) - on a '
            'coarsely sampled curved shell the ray runs along a chord and crosses the lumen, so neither reading is trusted here'
            % (1e3 * abs(np.percentile(ok, 5) - np.percentile(T, 5)), declared_m * 1e3, np.percentile(ok, 5) * 1e3, np.percentile(T, 5) * 1e3))
        print('  ', out['declared_vs_measured']); return out

    p5, med = float(np.percentile(ok, 5)), float(np.median(ok))     # THE RAY'S, since the two agree
    out.update(p5_mm=p5 * 1e3, median_mm=med * 1e3)
    # ONE NAME FOR BOTH STEPS, because precond1.feature_cells refuses unless declared_vs_measured ran under the SAME name.
    # The chain used to pass two different names ('... p5' and '... measured p5'), so STEP 3 COULD NEVER EVALUATE: every
    # feature_cells line it ever printed was a refusal for the name, not a count for the wall - including the capital's
    # "feature_cells on measured REFUSED (1.74 cells)", whose 1.74 is arithmetic and whose refusal was the mismatch.
    step = name + ' measured p5 (ray)'
    try:
        P.declared_vs_measured(step, declared_m, p5, tol_m, h_m=h_m)
    except Exception as e:
        out['declared_vs_measured'] = 'REFUSED: ' + str(e)[:200]
        out['feature_cells'] = 'NOT RUN: the wall was refused first, so a cell count would be a count for a wall that failed'
    else:
        try: out['cells_measured'] = P.feature_cells(step, p5, h_m, h_m)
        except Exception as e: out['feature_cells'] = 'REFUSED: ' + str(e)[:200]
    for k in ('declared_vs_measured', 'feature_cells'): print('  ', k, out[k])
    return out
