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
  6. WHICH STUDIO_* VARIABLES CAN REACH THE BUILD IS MEASURED: the build's own reads of os.environ are recorded, and a knob
     the build never reads stays out of the cut key. No evidence about a build (it ran before the cache could watch it)
     keeps every variable in, because no evidence is not evidence of absence.
  7. TWO KEYS, not one: the CUT key (what the point set is made of) and the DRAW key (camera, clay, look knobs). A camera
     change must reload the point set, not rebuild it - and a cut change must still rebuild with the camera held still.
     One key for both is a key broader than its subject: measured, a camera move cost a 48 s rebuild of an unchanged mesh.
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
# the control: an input axis still moves a key, so test 1 is not passing because the digest is random. The camera is an
# axis of the DRAW key for every module and of the CUT key only where the build reads it (section 6 below proves both);
# scenecache.py itself has no assemble(), so its cut key has no camera axis and this control belongs on the draw key.
chk('control: a different camera still moves the DRAW key', SC._draw_key(MOD, CAM, False, code=code_a) != SC._draw_key(MOD, (0.3, 0.1, 1.3), False, code=code_a))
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


# 6-9. THE SPLIT: a CUT key and a DRAW key, because the camera is not part of what the mesh is.
# The fault: one key for both meant a camera move rebuilt an unchanged point set - 48 s of build for a change that only
# affects how the points are drawn. A cache keyed more broadly than its subject is a cache that never hits.
scenes_tmp = os.path.join(tmp, 'scenes')
os.makedirs(scenes_tmp, exist_ok=True)
sys.path.insert(0, scenes_tmp)
counter = os.path.join(tmp, 'builds.txt')
open(os.path.join(scenes_tmp, 'pin_scene_import.py'), 'w').write(
    "import numpy as np\n"
    "open(%r, 'a').write('build\\n')\n"
    "PARTS = [dict(verts=np.zeros((4, 3)), faces=np.array([[0, 1, 2]]))]\n"
    "NAMES = ['a']\nINFO = {}\n" % counter)
open(os.path.join(scenes_tmp, 'pin_scene_assemble.py'), 'w').write(
    "import numpy as np\n"
    "def assemble(cam_pos, clay=False):\n"
    "    cp = np.asarray(cam_pos, float)\n"
    "    return [dict(verts=np.zeros((4, 3)), faces=np.array([[0, 1, 2]]))], ['a'], {}\n")
CAM_A, CAM_B = (0.0, -2.0, 0.5), (2.4, 0.0, 0.6)

cut_i, draw_i, path_i = SC._axes('pin_scene_import', CAM_A, False)
cut_a, draw_a, path_a = SC._axes('pin_scene_assemble', CAM_A, False)
chk('a module that builds at import has NO camera axis in its cut key', 'cam' not in cut_i, SC._build_uses(path_i)[2])
chk('a module whose assemble() names cam_pos KEEPS the camera axis (scenes/calla.py culls against it)',
    'cam' in cut_a, SC._build_uses(path_a)[2])
chk('the control on the other side: the camera is always an axis of the DRAW key',
    'cam' in draw_i and 'cam' in draw_a)
chk('two cameras, one cut key (import-time module)', SC._digest(cut_i) == SC._digest(SC._axes('pin_scene_import', CAM_B, False)[0]),
    '%s vs %s' % (SC._digest(cut_i), SC._digest(SC._axes('pin_scene_import', CAM_B, False)[0])))
chk('...and two draw keys', SC._digest(draw_i) != SC._digest(SC._axes('pin_scene_import', CAM_B, False)[1]))

# 8. A draw-only change RELOADS. The build counter is the assertion: a rebuild that also reloads would pass a key test.
saved_cache = SC.CACHE_DIR
SC.CACHE_DIR = os.path.join(tmp, 'split_cache')
if os.path.exists(counter):
    os.remove(counter)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    SC.build_or_load('pin_scene_import', CAM_A)
    SC.build_or_load('pin_scene_import', CAM_B)
builds = len(open(counter).read().split()) if os.path.exists(counter) else 0
chk('a DRAW-ONLY change reloads the point set instead of rebuilding it', builds == 1, '%d build(s)' % builds)
chk('...and the header names the draw axis that moved, with both values',
    'DRAW KEY MOVED' in buf.getvalue() and '(0, -2, 0.5)' in buf.getvalue() and '(2.4, 0, 0.6)' in buf.getvalue(),
    [l for l in buf.getvalue().splitlines() if 'RELOADED' in l][-1][:200] if 'RELOADED' in buf.getvalue() else 'no reload')

# 9. A CUT change still rebuilds with the camera held still, and the miss says which axis moved.
saved_stamp2 = SC.code_stamp
SC.code_stamp = lambda root=None, files=None: dict(base, core='ffffffffffffffff')
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    SC.build_or_load('pin_scene_import', CAM_B)
SC.code_stamp = saved_stamp2
# The counter counts IMPORTS, and a module already in sys.modules cannot be re-imported inside one process - so a cut
# change here is counted by the cache files it writes, one per build. (Across processes the import does re-run.)
entries = sorted(f for f in os.listdir(SC.CACHE_DIR) if f.endswith('.npz')) if os.path.isdir(SC.CACHE_DIR) else []
chk('a CUT change rebuilds even when the camera is unchanged', len(entries) == 2, '%d cache entr(y/ies): %s' % (len(entries), ' '.join(entries)))
chk('...and the miss names the cut axis that moved',
    'CUT KEY MOVED' in buf.getvalue() and 'code ' in buf.getvalue(), [l for l in buf.getvalue().splitlines() if 'CUT KEY' in l][0][:200])
SC.CACHE_DIR = saved_cache


# 10-12. WHICH STUDIO_* VARIABLES BELONG IN THE CUT KEY IS MEASURED, NOT GUESSED FROM THEIR NAMES. The build's own reads of
# os.environ are recorded during the build; a knob the build never reads cannot change the mesh, so it stays out of the cut
# key. Guessing instead would be the same fault in the other direction: a key narrower than its subject, serving a stale mesh.
open(os.path.join(scenes_tmp, 'pin_scene_envread.py'), 'w').write(
    "import os, numpy as np\n"
    "K = os.environ.get('STUDIO_PIN_KNOB', '0')\n"
    "PARTS = [dict(verts=np.zeros((4, 3)) + float(K), faces=np.array([[0, 1, 2]]))]\nNAMES = ['a']\nINFO = {}\n")
open(os.path.join(scenes_tmp, 'pin_scene_noknob.py'), 'w').write(
    "import numpy as np\n"
    "PARTS = [dict(verts=np.zeros((4, 3)), faces=np.array([[0, 1, 2]]))]\nNAMES = ['a']\nINFO = {}\n")
env_saved = {k: os.environ.get(k) for k in ('STUDIO_PIN_KNOB', 'STUDIO_COV_KERNEL')}
SC.CACHE_DIR = os.path.join(tmp, 'env_cache')
os.environ['STUDIO_PIN_KNOB'] = '1'
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_scene_envread', CAM_A)
ent = [json.load(open(os.path.join(SC.CACHE_DIR, f))) for f in os.listdir(SC.CACHE_DIR) if f.endswith('.json')]
chk('a STUDIO_* variable the BUILD reads is recorded on the entry',
    len(ent) == 1 and ent[0].get('env_watched') and 'STUDIO_PIN_KNOB' in (ent[0].get('env_reads') or []),
    'env_reads=%s watched=%s' % (ent[0].get('env_reads'), ent[0].get('env_watched')) if ent else 'no entry')
chk('...and changing it moves the CUT key, because the build can see it',
    'STUDIO_PIN_KNOB=1' in (SC._axes('pin_scene_envread', CAM_A, False, env_keys=SC._recorded_env('pin_scene_envread')[0])[0]['env'] or ''))
os.environ['STUDIO_PIN_KNOB'] = '2'
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_scene_envread', CAM_A)
n_env = len([f for f in os.listdir(SC.CACHE_DIR) if f.endswith('.npz')])
chk('a value change on a variable the build reads REBUILDS', n_env == 2, '%d entries' % n_env)

# 11. A render knob the build never reads: no rebuild, but the draw key moves.
os.environ.pop('STUDIO_PIN_KNOB', None)
os.environ['STUDIO_COV_KERNEL'] = '3'
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_scene_noknob', CAM_A)
before_k = SC._draw_key('pin_scene_noknob', CAM_A, False, env_keys=SC._recorded_env('pin_scene_noknob')[0])
os.environ['STUDIO_COV_KERNEL'] = '5'
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    SC.build_or_load('pin_scene_noknob', CAM_A)
def _n(mod):
    return len([f for f in os.listdir(SC.CACHE_DIR) if f.endswith('.json')
                and json.load(open(os.path.join(SC.CACHE_DIR, f))).get('module') == mod])
n_nok = _n('pin_scene_noknob')
chk('a render knob the build never reads does NOT rebuild the point set', n_nok == 1, '%d entries for pin_scene_noknob' % n_nok)
chk('...and it moves the DRAW key instead', before_k != SC._draw_key('pin_scene_noknob', CAM_A, False, env_keys=SC._recorded_env('pin_scene_noknob')[0]))

# 12. The module was already imported before the cache could watch it (the scripts/cache_scene.py shape): no evidence about
# what the build reads, so EVERY variable stays in the cut key. No evidence is not the same as evidence of absence.
open(os.path.join(scenes_tmp, 'pin_scene_prebuilt.py'), 'w').write(
    "import numpy as np\n"
    "PARTS = [dict(verts=np.zeros((4, 3)), faces=np.array([[0, 1, 2]]))]\nNAMES = ['a']\nINFO = {}\n")
import pin_scene_prebuilt            # noqa: F401  - the build runs here, before the cache has seen this module at all
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_scene_prebuilt', CAM_A)
ent = [json.load(open(os.path.join(SC.CACHE_DIR, f))) for f in os.listdir(SC.CACHE_DIR) if f.endswith('.json')]
unwatched = [e for e in ent if e.get('module') == 'pin_scene_prebuilt' and not e.get('env_watched')]
chk('a build the cache could not watch keeps every STUDIO_* variable in the cut key',
    len(unwatched) == 1 and 'STUDIO_COV_KERNEL=5' in (unwatched[0]['cut_axes'].get('env') or ''),
    (unwatched[0]['cut_axes'].get('env') or '')[:120] if unwatched else 'no unwatched entry')
# 13. A build input OUTSIDE the STUDIO_ prefix. scenes/shade1_test_tube.py reads TEST_VARIANT and its mesh changes with it,
# so a key that globs only STUDIO_* is narrower than its subject - the other direction of the same fault.
open(os.path.join(scenes_tmp, 'pin_scene_othervar.py'), 'w').write(
    "import os, numpy as np\n"
    "K = os.environ.get('PIN_VARIANT', 'raw')\n"
    "PARTS = [dict(verts=np.zeros((4, 3)) + (1.0 if K == 'blue' else 0.0), faces=np.array([[0, 1, 2]]))]\n"
    "NAMES = ['a']\nINFO = {}\n")
os.environ['PIN_VARIANT'] = 'raw'
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    SC.build_or_load('pin_scene_othervar', CAM_A)
chk('a build input outside the STUDIO_* prefix is carried in the cut key, and said out loud',
    'PIN_VARIANT' in buf.getvalue() and 'NOT a STUDIO_* name' in buf.getvalue(),
    [l for l in buf.getvalue().splitlines() if 'NOT a STUDIO' in l][0][:160] if 'NOT a STUDIO' in buf.getvalue() else 'no line')
os.environ['PIN_VARIANT'] = 'blue'
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_scene_othervar', CAM_A)
n_other = _n('pin_scene_othervar')
chk('...so changing it REBUILDS instead of serving the mesh built under the other value', n_other == 2,
    '%d entries for pin_scene_othervar' % n_other)
os.environ.pop('PIN_VARIANT', None)
for k, v in env_saved.items():
    if v is None:
        os.environ.pop(k, None)
    else:
        os.environ[k] = v
SC.CACHE_DIR = saved_cache      # restored LAST: a test that writes into the repo's real cache dir leaves junk behind it


# 14. THE READ SET IS A UNION ACROSS BUILDS OF THE SAME CODE, not the latest build's answer. Two builds can take different
# paths through the same code and read different variables. If the second one's set replaced the first's, a later switch
# back to the first path would serve the second path's mesh - a permanent stale serve, not one bad render.
# The two paths are taken INSIDE assemble(), which the cache can watch on every call. An import-time module's body runs
# once per process, so a second path through it is not observable in-process at all - a limit of the instrument, stated
# here rather than discovered later by someone trusting it.
open(os.path.join(scenes_tmp, 'pin_scene_twopath.py'), 'w').write(
    "import os, numpy as np\n"
    "def assemble(cam_pos, clay=False):\n"
    "    flag = os.path.exists(os.environ.get('PIN_FLAG', '/nonexistent'))\n"
    "    K = os.environ.get('PIN_PATH_A', 'x') if flag else os.environ.get('PIN_PATH_B', 'y')\n"
    "    return [dict(verts=np.zeros((4, 3)) + float(len(K)), faces=np.array([[0, 1, 2]]))], ['a'], {}\n")
SC.CACHE_DIR = os.path.join(tmp, 'twopath_cache')   # its own dir: a test must not write into the repo's real cache
flagfile = os.path.join(tmp, 'flag_on')
os.environ['PIN_FLAG'] = flagfile
os.environ['PIN_PATH_A'] = 'aaa'
os.environ['PIN_PATH_B'] = 'bbb'
if os.path.exists(flagfile):
    os.remove(flagfile)
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_scene_twopath', CAM_A)          # path B: reads PIN_PATH_B
open(flagfile, 'w').write('1')
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_scene_twopath', CAM_A, force=True)   # path A, SAME key, forced rebuild
ents = [json.load(open(os.path.join(SC.CACHE_DIR, f))) for f in os.listdir(SC.CACHE_DIR)
        if f.endswith('.json') and json.load(open(os.path.join(SC.CACHE_DIR, f))).get('module') == 'pin_scene_twopath']
reads = set()
for e in ents:
    reads |= set(e.get('env_reads') or []) | set(e.get('env_reads_other') or [])
chk('the read set UNIONS across builds of the same code, so a variable that mattered once still matters',
    {'PIN_PATH_A', 'PIN_PATH_B'} <= reads, '%d entr(ies) in %s, read set %s' % (len(ents), SC.CACHE_DIR, sorted(reads)))
os.environ['PIN_PATH_B'] = 'zzz'
_st, _ot = SC._recorded_env('pin_scene_twopath')
_env_now = SC._axes('pin_scene_twopath', CAM_A, False, env_keys=_st, env_extra=_ot)[0]['env']
chk('...so switching back to the first path still moves the cut key', 'PIN_PATH_B=zzz' in _env_now, _env_now)
for k in ('PIN_FLAG', 'PIN_PATH_A', 'PIN_PATH_B'):
    os.environ.pop(k, None)
os.remove(flagfile)
SC.CACHE_DIR = saved_cache

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
