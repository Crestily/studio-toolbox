import sys, time, traceback
sys.path[:0] = ['/downloads', '/downloads/core', '/downloads/scripts']
import bool1
bool1.DEBUG = True
import os as _os, subprocess as _sp
# A RUN THAT DOES NOT PRINT ITS COMMIT CANNOT BE COMPARED WITH ANOTHER RUN: two timings from tonight (112 s and 96 s) could
# not be attributed to a tree. This line is now the first thing every run says, with the boolean's default flag beside it,
# because REPAIR_ON_DEFECT changes the output for an identical input.
print('[run] commit %s  REPAIR_ON_DEFECT=%s  FRESHCUT=%s  bool1 %s'
      % (_sp.check_output(['git', '-C', '/downloads', 'rev-parse', '--short', 'HEAD']).decode().strip(),
         getattr(bool1, 'REPAIR_ON_DEFECT', '?'), _os.environ.get('FRESHCUT', '0'),
         _sp.check_output(['git', '-C', '/downloads', 'log', '-1', '--format=%h', '--', 'core/bool1.py']).decode().strip()),
      flush=True)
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
import signal
# A CUT-OFF RUN MUST STILL ANSWER. The run gets a SIGALRM before the shell's own timeout, and on it the wrapper prints the
# boolean's own counters and exits: LAST['retries'] says whether the retry ladder is long, and the t_* entries say whether
# one pass got expensive. Those are the two different faults and a silent kill distinguishes neither.
_ALARM = int(_os.environ.get('ALARM', '85'))
def _on_alarm(sig, frm):
    try:
        L = dict(bool1.LAST)
    except Exception as e:
        L = {'unreadable': repr(e)}
    keep = {k: (round(float(v), 3) if isinstance(v, (int, float)) else v) for k, v in L.items()
            if isinstance(v, (int, float)) or k in ('retries', 'stage', 'op')}
    print('[run] ALARM at %ds - cut off. LAST (retries / stage timings): %s' % (_ALARM, keep), flush=True)
    sys.exit(0)
import threading
# PER-RUNG TIMING, which needs no counter in a file I must not touch: a sampler reads bool1.LAST while the build runs and prints
# t_total whenever it changes, so one line per pass. A t_total that HOLDS across rungs is a hard body and a ladder that will
# converge; a t_total that RISES is the hole factory, measured directly. A rung count derived from wall/t_total undercounts
# exactly when the body is degrading, so this series is worth more than the count it replaces.
_seen = [None]
def _sample():
    while True:
        time.sleep(1.5)
        try:
            tt = bool1.LAST.get('t_total')
        except Exception:
            continue
        if tt is not None and tt != _seen[0]:
            _seen[0] = tt
            print('[rung] t_total %.3f s  boundary? %s  tris %s' % (float(tt), bool1.LAST.get('boundary_edges', '-'),
                  bool1.LAST.get('tris', '-')), flush=True)
threading.Thread(target=_sample, daemon=True).start()
signal.signal(signal.SIGALRM, _on_alarm)
signal.alarm(_ALARM)
t = time.time()
import importlib.util
spec = importlib.util.spec_from_file_location('twr1', '/downloads/scenes/twr1.py')
m = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(m)
    signal.alarm(0)
    print('[repair] BUILD OK in %.0f s, %d _repair calls' % (time.time() - t, len(_calls)), flush=True)
except Exception as e:
    print('[repair] BUILD FAILED after %d _repair calls: %s: %s' % (len(_calls), type(e).__name__, e), flush=True)
    traceback.print_exc()
