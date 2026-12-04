"""Purity contract for every curve: the value at u must not depend on which other u values were asked for in the same call.
python3 scenes/curve_pure_test.py   (add new curve constructors to CURVES)"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import core41
CURVES = {}
if os.environ.get('OLD'): sys.path.insert(0, '/tmp'); from old_curve import curve1d_old; CURVES['OLD curve1d (expect FAIL)'] = curve1d_old([(0, 0.1), (0.5, 0.285), (1, 0.1)])
CURVES.update({'curve1d smooth': core41.curve1d([(0, 0.1), (0.3, 0.28), (0.6, 0.15), (1, 0.2)]), 'curve1d raw': core41.curve1d([(0, 0.1), (0.3, 0.28), (0.6, 0.15), (1, 0.2)], smooth=False)})
bad = 0
def safe(fn):
    def g(x):
        try: return fn(x)
        except Exception: return np.full(np.shape(x), np.nan) if np.ndim(x) else np.nan   # a crash on a 1-element or scalar query is also a failure
    return g
for name, fn in CURVES.items():
    fn = safe(fn)
    rng = np.random.default_rng(0)
    for u0 in (0.0, 0.5, 0.123456, 1.0):
        alone = np.asarray(fn(np.array([u0])))[0]; scalar = float(fn(u0))
        # u0 goes INTO the sorted array, not at its end: an implementation that pins the last element would otherwise pass by accident
        def inside(n): g = np.sort(np.concatenate([np.linspace(0, 1, n), [u0]])); return np.asarray(fn(g))[np.argmax(g == u0)]
        a9 = inside(8); a101 = inside(100)
        sh = np.concatenate([rng.random(57), [u0], rng.random(40)]); perm = rng.permutation(len(sh)); sh = sh[perm]; ash = np.asarray(fn(sh))[np.argmax(sh == u0)]
        same = len({alone, scalar, a9, a101, ash}) == 1 and not np.isnan(alone); bad += not same
        print('%-16s u=%.6f alone %.17g | in 9 %.17g | in 101 %.17g | shuffled %.17g | scalar %.17g  -> %s' % (name, u0, alone, a9, a101, ash, scalar, 'BIT-IDENTICAL' if same else 'DEPENDS ON THE QUERY'))
print('RESULT', 'all curves pure' if not bad else '%d FAILURES' % bad); sys.exit(1 if bad else 0)
