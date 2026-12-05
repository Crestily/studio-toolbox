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
import numpy as np, precond1 as P, wall_thickness as W, wall_ray as R


def check(name, V, F, declared_m, tol_m, h_m, reach=None, disagree_frac=0.20, min_ray_frac=0.10):
    reach = reach or 3 * declared_m
    d = R.wall_ray_faces(V, F, max_t=max(reach, 2 * declared_m))
    th = d['thickness']; ok = th[~np.isnan(th)]
    ray_frac = len(ok) / max(d['n_faces'], 1)
    T = W.thickness(V, F, reach)                      # the pairing: kept, and labelled a floor wherever it is printed
    out = dict(name=name, declared_mm=declared_m * 1e3, n_ray=len(ok), n_pair=len(T), ray_frac=ray_frac,
               declared_vs_measured='PASS', feature_cells='PASS')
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
