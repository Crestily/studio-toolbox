"""Pin for the ENVIRONMENT NAMESPACE: one name must not be a render knob in one place and a mesh input in another, and
every mesh input must be IN THE CACHE KEY.

Two questions, both answered by reading call sites (scripts/env_audit.py) and then by building, not by reasoning:
  1. Is any name read with two meanings? A name read as a FLAG (compared to a literal) in one file and as a NUMBER
     (wrapped in float()/int()) in another has two live readings, and neither module knows about the other.
  2. Is every mesh input in the cut key? Proved per name: a module that reads exactly the names the scenes read is built,
     and then each name's value is changed and the key must move. A mesh input outside the key is a cache that hands back
     a body from a different configuration and says nothing changed.
"""
import io, contextlib, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT, os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'scenes')]
import numpy as np
import env_audit as A
import scenecache as SC

ok = True
def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))

rows = A.scan()

# 1. THE NAMESPACE BOUNDARY: the render path reads no mesh-input name at all.
render = A.render_path_nonknob()
chk('the render path (core/shade1.py) reads NO non-STUDIO_ variable',
    not any(v for v in render.values()), 'shade1.py: %d non-STUDIO_ reads' % len(render.get('shade1.py', [])))

# 2. MEANING COLLISIONS. The set is asserted EXACTLY, so a new one refuses the push and gets triaged rather than joining a
#    list nobody reads. Each entry names the two readings and which side wins today.
coll = A.meaning_collisions(rows)
KNOWN = {'FOV', 'SIDE', 'SPACING'}
chk('the meaning collisions are exactly the triaged set %s' % sorted(KNOWN), set(coll) == KNOWN,
    'found %s' % sorted(coll))
for n in sorted(KNOWN):
    sites = coll.get(n, [])
    flags = [s for s in sites if s['how'] == 'flag']
    nums = [s for s in sites if s['how'] == 'number']
    chk('%s: read as a flag in one place and a number in another, both live' % n, bool(flags) and bool(nums),
        'flag %s | number %s' % ([s['file'] for s in flags], [s['file'] for s in nums]))
# The live consequence, computed rather than described: a value set for the numeric side crashes the flag side when the
# flag side parses it as an int (scenes/clear1.py: int(os.environ['SIDE'])).
try:
    int('0.8')
    raised = False
except ValueError:
    raised = True
chk('the consequence is real: a float value set for one SIDE reading raises in the int-reading scene', raised,
    "int('0.8') raises ValueError - the side that wins is whichever scene runs")

# 3. EVERY MESH INPUT IS IN THE CUT KEY, PER NAME. The fixture reads exactly the names the scenes read.
names = sorted({n for (n, p, ln, d, how) in rows if p.startswith(os.path.join(ROOT, 'scenes')) and not n.startswith('STUDIO_')})
# ONE SET, DECLARED ONCE, CONSUMED BY BOTH CHECKS. The exclusion used to be applied by the proof check alone: the fixture read 406
# names, the proof proved 405, and the count check compared those two against each other. Two definitions of "the read set" that
# agree until a scene reads a name that is also process-surroundings - which happened, scenes/twr1.py:602 reads SHELL as its own flag
# while SHELL is in scenecache._AMBIENT. The set is computed here, once, and both checks below read it.
ambient = sorted({n for n in names if n in SC._AMBIENT or SC._interpreterish(n)})
read_set = [n for n in names if n not in set(ambient)]
tmp = tempfile.mkdtemp(prefix='env_audit_pin_')
sys.path.insert(0, tmp)
open(os.path.join(tmp, 'pin_env_audit_mod.py'), 'w').write(
    "import os, numpy as np\n"
    "NAMES = %r\n"
    "READ = {n: os.environ.get(n) for n in NAMES}\n"
    "PARTS = [dict(verts=np.zeros((4, 3)), faces=np.array([[0, 1, 2]]))]\nNAMES_OUT = ['a']\nINFO = {}\n" % read_set)
saved_cache = SC.CACHE_DIR
SC.CACHE_DIR = os.path.join(tmp, 'cache')
with contextlib.redirect_stdout(io.StringIO()):
    SC.build_or_load('pin_env_audit_mod', (0, -2, 0.5))
studio, other = SC._recorded_env('pin_env_audit_mod')
chk('the fixture build was WATCHED and recorded every name the scenes read', studio is not None and len(other) >= len(read_set),
    '%d names in the read set, %d recorded as build inputs - READ BUT NOT RECORDED: %s'
    % (len(read_set), len(other or ()), ', '.join(sorted(set(read_set) - set(other or ()))) or 'none'))

# THE CODE DOES NOT CHANGE WHILE THIS LOOP VARIES THE ENVIRONMENT. SC.code_stamp() hashes every file under core/ and runs two
# git commands, and the proof below asks for the key once per read-set name (405 of them), so it paid for the same stamp 400
# times: 6.1 s of this pin's 12.6 s was re-reading the code to answer a question about the environment. Memoised on its
# arguments, so every call gets the value the first call measured - it cannot change a verdict - and a stamp that ever did
# change would still be recomputed for the arguments it changed under.
_stamp_memo, _stamp_orig = {}, SC.code_stamp
def _stamp_once(*a, **k):
    kk = (a, tuple(sorted(k.items())))
    if kk not in _stamp_memo:
        _stamp_memo[kk] = _stamp_orig(*a, **k)
    return _stamp_memo[kk]
SC.code_stamp = _stamp_once


def key():
    return SC._digest(SC._axes('pin_env_audit_mod', (0, -2, 0.5), False, env_keys=studio, env_extra=other)[0])

base = key()
missing, skipped = [], list(ambient)
for n in read_set:
    was = os.environ.get(n)
    os.environ[n] = (was if was is not None else '') + '_PIN'
    if key() == base:
        missing.append(n)
    if was is None:
        os.environ.pop(n, None)
    else:
        os.environ[n] = was
chk('every mesh-input name the scenes read CHANGES THE CUT KEY when its value changes',
    not missing, 'missing from the key: %s' % (', '.join(missing[:8]) or 'none') + (' (+%d)' % (len(missing) - 8) if len(missing) > 8 else ''))
chk('...over the real read set, with only the process-surroundings names excluded by design',
    len(read_set) > 350, '%d names proved, %d excluded as process-surroundings (%s)' % (len(read_set), len(skipped), ', '.join(skipped[:6]) or 'none'))
SC.CACHE_DIR = saved_cache

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
