"""Pin for the scene cache's KEY: it must be keyed on the CODE that computes the mesh, not only on the input.

The case behind it: a scene file did not change all night while the boolean under it changed four times, and the cache
served the mesh it had computed under the FIRST one. Six renders agreed with each other because they were one mesh
loaded six times - not because six measurements agreed. A cache keyed on the input alone is a cache that serves stale
output after any code change, and it cannot tell you: the reload is fast, quiet and numerically plausible.

So the assertions here are on the failure mode, not on the label:
  1. Same module bytes, same camera, same env, DIFFERENT code -> different key. (A key that ignored the code passes every
     other test in this file and fails this one, which is the point of writing it.)
  2. Same code -> same key, or nothing would ever hit.
  3. A hand-picked reload (find_cached) REFUSES an entry built under other code instead of warning about it - a stale body
     that prints a warning still gets measured.
  4. The per-region checkpoint's stem changes with the code even when the caller passes the same region name, because the
     caller's key names WHERE in the build, not what the build is made of.
  5. The header names the commit, the core hash and the boolean's default repair flag on both paths.
"""
import io, json, os, sys, contextlib, tempfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import numpy as np
import scenecache as SC

ok = True
def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = 'scenecache'          # any module with a __file__; the key only reads its bytes
CAM = (0.3, 0.1, 1.2)

base = SC.code_stamp()
chk('the code stamp names a commit, a core hash and the repair flag',
    base['commit'] not in ('', None) and len(base['core']) == 16 and base['repair'] in ('True', 'False'),
    'commit %s core %s repair=%s dirty=%s over %d files' % (base['commit'], base['core'], base['repair'], base['dirty'], base['nfiles']))
chk('the stamp covers every module under core/, not a hand-kept list',
    base['nfiles'] == len([f for f in os.listdir(HERE) if f.endswith('.py')]), '%d files' % base['nfiles'])

# 1 and 2. THE DECISIVE ONE: the same input under different code.
code_a = dict(base)
code_b = dict(base); code_b['core'] = '0000000000000000'
code_c = dict(base); code_c['repair'] = 'True' if base['repair'] == 'False' else 'False'
k_a, _ = SC._key(MOD, CAM, False, code=code_a)
k_b, _ = SC._key(MOD, CAM, False, code=code_b)
k_c, _ = SC._key(MOD, CAM, False, code=code_c)
chk('identical input under different CORE bytes gets a different key', k_a != k_b, '%s vs %s' % (k_a, k_b))
chk('identical input under a flipped repair flag gets a different key', k_a != k_c, '%s vs %s' % (k_a, k_c))
chk('identical input under identical code gets the SAME key', k_a == SC._key(MOD, CAM, False, code=dict(base))[0])
# the control: the input axis still moves the key, so test 1 is not passing because the key is random
chk('control: a different camera still gets a different key', k_a != SC._key(MOD, (0.3, 0.1, 1.3), False, code=code_a)[0])
chk('control: clay still gets a different key', k_a != SC._key(MOD, CAM, True, code=code_a)[0])

# 3. find_cached refuses a stale body rather than warning about it.
tmp = tempfile.mkdtemp(prefix='scenecache_pin_')
def _entry(module, code, key='deadbeefdeadbeef'):
    stem = os.path.join(tmp, key)
    np.savez_compressed(stem + '.npz', p0_verts=np.zeros((3, 3)))
    json.dump(dict(key=key, names=['a'], parts=[dict(verts=[3, 3])], info={}, cam=list(CAM), module=module,
                   code=code, built_at='pin'), open(stem + '.json', 'w'))
    return stem
stale = _entry('pin_scene', dict(base, core='ffffffffffffffff'))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    got = SC.find_cached('pin_scene', out_dir=tmp)
chk('find_cached REFUSES an entry built under other code', got is None, 'returned %s' % got)
chk('...and says which commit it refused and which tree it is', 'REFUSED' in buf.getvalue() and base['core'] in buf.getvalue(),
    buf.getvalue().strip().splitlines()[-1][:120] if buf.getvalue().strip() else 'no output')
fresh = _entry('pin_scene', dict(base), key='00112233445566aa')
chk('find_cached still returns an entry built under this code', SC.find_cached('pin_scene', out_dir=tmp) == fresh)
chk('find_cached ignores other modules entirely', SC.find_cached('some_other_scene', out_dir=tmp) is None)

# 4. The per-region checkpoint: same caller key, different code -> different file.
os.environ['STUDIO_REGION_CACHE'] = '1'
saved_dir, saved_stamp = SC.CACHE_DIR, SC.code_stamp
SC.CACHE_DIR = os.path.join(tmp, 'regions')
def _region(code):
    SC.code_stamp = lambda root=None, files=None: code
    return SC.region_cached('pin_r0', lambda: (np.zeros((4, 3)), np.array([[0, 1, 2]]), np.zeros((1, 3))))
before = sorted(os.listdir(SC.CACHE_DIR)) if os.path.isdir(SC.CACHE_DIR) else []
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    _region(dict(base))
    _region(dict(base, core='ffffffffffffffff'))
after = sorted(os.listdir(SC.CACHE_DIR))
chk('the region checkpoint writes a DIFFERENT file under different code, for the same region name',
    len(after) == 2 and after[0] != after[1], ' '.join(after))
with contextlib.redirect_stdout(io.StringIO()):
    _region(dict(base))
chk('...and HITS the same file again under the same code', sorted(os.listdir(SC.CACHE_DIR)) == after)
SC.CACHE_DIR, SC.code_stamp = saved_dir, saved_stamp
os.environ.pop('STUDIO_REGION_CACHE', None)

# 5. The header. Both paths must name the commit, the core hash and the flag.
parts = [dict(verts=np.zeros((5, 3)), faces=np.array([[0, 1, 2]]))]
meta = dict(code=dict(base), module=MOD)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    SC._header('RELOADED', os.path.join(tmp, 'x'), 'abc123', os.path.join(HERE, 'scenecache.py'), 0.24, parts, meta)
line = buf.getvalue().strip()
chk('the reload header names the commit, the core hash and repair=',
    all(t in line for t in ('commit %s' % base['commit'], 'core %s' % base['core'], 'repair=%s' % base['repair'])),
    line[:160])
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    SC._header('RELOADED', os.path.join(tmp, 'x'), 'abc123', os.path.join(HERE, 'scenecache.py'), 0.24, parts, {})
chk('an entry written before the code axis existed is called UNSTAMPED, not silently trusted',
    'UNSTAMPED' in buf.getvalue(), buf.getvalue().strip()[:120])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
