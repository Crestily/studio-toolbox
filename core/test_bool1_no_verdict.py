"""union_many_verdict: a verdict, or a refusal. Run as a script: python3 core/test_bool1_no_verdict.py

The rule under test (main, 9:37 PM): a boolean that can give two answers for one body has no verdict to give, and picking one of
them is not a result. Determinism is not correctness.
"""
import sys, os, warnings, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bool1 as B
warnings.simplefilter('ignore')

FAIL = []
def ok(name, cond, detail=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + (('  ' + detail) if detail else ''), flush=True)
    if not cond: FAIL.append(name)

def fixture():
    z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests', 'data', 'bool1_windows_176_cutters.npz'))
    n = len([k for k in z.files if k.startswith('V')])
    return [(z['V%03d' % k], z['F%03d' % k]) for k in range(n)]

Ms = fixture()
three = [Ms[0], Ms[1], Ms[2]]          # three window cutters: they share face planes, so they are DEGENERATE
loose = [B.box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), div=(1, 1, 1)),
         B.box((5.0, 5.0, 5.0), (0.7, 0.8, 0.9), div=(1, 1, 1))]   # no shared face plane: NON-degenerate
_orig = B.union_many

# 1. NON-degenerate population: the pre-flight proves it, the second merge is skipped, and the reason is stated
calls = {'n': 0}
def counted(Ms_, tol=None, verify=False):
    calls['n'] += 1; return _orig(Ms_, tol, verify=verify)
B.union_many = counted
u = B.union_many_verdict(loose)
note = B.LAST.get('verdict_note', '')
B.union_many = _orig
ok('non-degenerate population: one merge, reason stated', calls['n'] == 1 and 'one order was enough' in note,
   'merges=%d faces=%d' % (calls['n'], len(np.asarray(u[1]))))

# 1b. DEGENERATE population: the pre-flight finds a shared plane and both orders are merged
calls['n'] = 0
B.union_many = counted
u2 = B.union_many_verdict(three)
note2 = B.LAST.get('verdict_note', '')
B.union_many = _orig
ok('degenerate population: two merges, shared plane named', calls['n'] == 2 and 'share the plane' in note2,
   'merges=%d faces=%d note=%s' % (calls['n'], len(np.asarray(u2[1])), note2[:70]))

# 2. two orders, ONE address -> the original error propagates (one reproducible defect, one verdict)
def same(Ms_, tol=None, verify=False):
    B.MANY_TRACE[:] = [dict(level=3, faces_out=100, nm=1, flipped=0, boundary=0)]
    raise B.OutputError('stub: same address every time')
B.union_many = same
try:
    B.union_many_verdict(three); ok('same address propagates', False, 'no raise')
except B.NoVerdict:
    ok('same address propagates', False, 'refused a reproducible defect')
except B.OutputError:
    ok('same address propagates the original error', True)
B.union_many = _orig

# 3. two orders, TWO addresses -> NoVerdict
k = {'n': 0}
def diff(Ms_, tol=None, verify=False):
    k['n'] += 1
    B.MANY_TRACE[:] = [dict(level=(3 if k['n'] == 1 else 6), faces_out=100 + k['n'], nm=1, flipped=0, boundary=0)]
    raise B.OutputError('stub: address %d' % k['n'])
B.union_many = diff
try:
    B.union_many_verdict(three); ok('two addresses refused', False, 'no raise')
except B.NoVerdict as e:
    ok('two addresses refused', 'level 3' in str(e) and 'level 6' in str(e), str(e)[:90])
B.union_many = _orig

# 4. clean in the caller's order, raising in the canonical one. strict=True must refuse it; strict=False cannot see it (documented)
k['n'] = 0
def half(Ms_, tol=None, verify=False):
    k['n'] += 1
    if k['n'] == 1: return _orig(Ms_, tol, verify=verify)
    B.MANY_TRACE[:] = [dict(level=2, faces_out=50, nm=0, flipped=0, boundary=4)]
    raise B.OutputError('stub: canonical order raises')
B.union_many = half
try:
    B.union_many_verdict(three, strict=True); ok('strict refuses clean-vs-raise', False, 'returned a mesh')
except B.NoVerdict:
    ok('strict refuses clean-vs-raise', True)
k['n'] = 0
try:
    B.union_many_verdict(three); ok('default refuses clean-vs-raise on a degenerate population', False, 'returned a mesh')
except B.NoVerdict:
    ok('default refuses clean-vs-raise on a degenerate population', True)
k['n'] = 0
try:
    B.union_many_verdict(three, strict=False); ok('strict=False returns the clean first pass (the caller owns that choice)', True)
except B.NoVerdict:
    ok('strict=False returns the clean first pass (the caller owns that choice)', False, 'refused')
B.union_many = _orig

# 5. real geometry: the captured 176 window cutters, caller order = shuffle seed 0. Both orders raise, at different addresses.
idx = list(np.random.default_rng(0).permutation(len(Ms)))
t = time.time()
try:
    U = B.union_many_verdict([Ms[i] for i in idx])
    ok('captured 176 cutters are refused', False, 'returned %d faces in %.1fs' % (len(np.asarray(U[1])), time.time() - t))
except B.NoVerdict as e:
    s = str(e)
    ok('captured 176 cutters are refused', 'NO VERDICT' in s and 'Caller order' in s and 'Canonical geometry order' in s,
       '%.1fs; %s' % (time.time() - t, s[s.find('Caller order'):][:150]))
except Exception as e:
    ok('captured 176 cutters are refused', False, '%s: %s' % (type(e).__name__, str(e)[:120]))

print('\n%d failure(s)' % len(FAIL))
sys.exit(1 if FAIL else 0)
