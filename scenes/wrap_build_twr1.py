import sys, time, traceback
sys.path[:0] = ['/downloads', '/downloads/core', '/downloads/scripts']
import bool1
_orig = bool1._repair
_calls = []
def _wrapped(V, F, *a, **k):
    n0 = len(F)
    r = _orig(V, F, *a, **k)
    n1 = len(r[1]) if isinstance(r, tuple) and len(r) > 1 else -1
    _calls.append((n0, n1, n1 - n0))
    print('[repair] call %d: faces %d -> %d (%+d)' % (len(_calls), n0, n1, n1 - n0), flush=True)
    return r
bool1._repair = _wrapped
t = time.time()
import importlib.util
spec = importlib.util.spec_from_file_location('twr1', '/downloads/scenes/twr1.py')
m = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(m)
    print('[repair] BUILD OK in %.0f s, %d _repair calls' % (time.time() - t, len(_calls)), flush=True)
except Exception as e:
    print('[repair] BUILD FAILED after %d _repair calls: %s: %s' % (len(_calls), type(e).__name__, e), flush=True)
    traceback.print_exc()
