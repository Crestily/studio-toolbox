"""The chain, in the order it must run: (1) measure the built wall, (2) precond1.declared_vs_measured against the declared value,
(3) precond1.feature_cells on the MEASURED number. check() runs all three and returns a dict; a refusal at any step is printed, not hidden.
General: takes any mesh and a declared wall."""
import sys; sys.path[:0]=['core','scripts']
import numpy as np, precond1 as P, wall_thickness as W
def check(name, V, F, declared_m, tol_m, h_m, reach=None):
    T = W.thickness(V, F, reach or 3 * declared_m)
    p5, med = float(np.percentile(T, 5)), float(np.median(T))
    out = dict(name=name, declared_mm=declared_m * 1e3, p5_mm=p5 * 1e3, median_mm=med * 1e3, n=len(T), declared_vs_measured='PASS', feature_cells='PASS')
    print('%s: declared %.2f mm, built p5 %.2f median %.2f mm over %d vertices (sampling %.1f mm)' % (name, declared_m * 1e3, p5 * 1e3, med * 1e3, len(T), h_m * 1e3))
    try: P.declared_vs_measured(name + ' p5', declared_m, p5, tol_m, h_m=h_m)
    except Exception as e: out['declared_vs_measured'] = 'REFUSED: ' + str(e)[:200]
    try: out['cells_measured'] = P.feature_cells(name + ' measured p5', p5, h_m, h_m)
    except Exception as e: out['feature_cells'] = 'REFUSED: ' + str(e)[:200]
    for k in ('declared_vs_measured', 'feature_cells'): print('  ', k, out[k])
    return out
