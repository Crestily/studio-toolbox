"""scripts/pin_cache.py: the cache may skip a pin only when EVERY input it read is byte-identical, in both directions.

A mini repo is built in a temp dir; the pin is run for real under the audit-hook observer (a subprocess), its green verdict is stored,
and each case below mutates one thing and asks whether the pin would be skipped. Printed as numbers so the claim is a measurement:
  MUST RERUN  : an imported helper changed; a data file read through a COMPUTED path changed (the static closure cannot see it);
                a directory the pin listed gained a file; a pin that starts a child process (never skipped).
  MUST SKIP   : a file no pin reads changed; a file appeared in a directory nothing listed.
  MUST REFUSE : storing a red, a zero-assertion run, or a run with a real problem.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
import pin_cache

REAL_SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')

PIN = '''import helper
def chk(*a): pass
name = "ta" + "ble"                       # a COMPUTED path: no string literal names data/table.txt
rows = open("data/" + name + ".txt").read().split()
assert helper.K == 3
assert rows == ["1", "2"]
print(sorted(__import__("os").listdir("lists")))
print("ASSERTIONS EXECUTED: 2")
'''
SPAWNER = '''import subprocess
assert subprocess.run(["true"]).returncode == 0
print("ASSERTIONS EXECUTED: 1")
'''
RUNNER = '''import sys, os, runpy
sys.path.insert(0, %r)
import pin_cache
pin_cache.install_observer(sys.argv[2], sys.argv[1])
os.chdir(sys.argv[1]); sys.path.insert(0, os.path.join(sys.argv[1], "core"))
try:
    runpy.run_path(sys.argv[3], run_name="__main__")
finally:
    pin_cache.finish_observer()
''' % REAL_SCRIPTS

n_checks = [0]


def chk(label, cond):
    n_checks[0] += 1
    assert cond, label
    print('  ok  %s' % label)


def make(root):
    for d in ('core', 'data', 'lists', 'junk', 'scripts', '.git'):
        os.makedirs(os.path.join(root, d))
    w = lambda rel, t: open(os.path.join(root, rel), 'w').write(t)
    w('core/helper.py', 'K = 3\n')
    w('core/test_a.py', PIN)
    w('core/test_spawn.py', SPAWNER)
    w('data/table.txt', '1\n2\n')
    w('lists/one.txt', 'x\n')
    w('junk/unused.txt', 'nobody reads this\n')
    w('scripts/pins.txt', 'core/test_a.py        # 1 s\ncore/test_spawn.py    # 1 s\n')


def observe(root, rel):
    out = os.path.join(root, 'reads.json')
    p = subprocess.run([sys.executable, '-c', RUNNER, root, out, os.path.join(root, rel)], capture_output=True, text=True, cwd=root)
    assert p.returncode == 0, p.stderr[-400:]
    return json.load(open(out))


def green(n=2, problems=()):
    return dict(status='green', n=n, parsed=n, problems=list(problems))


root = tempfile.mkdtemp(prefix='pincache_')
try:
    make(root)
    reads = observe(root, 'core/test_a.py')
    static = pin_cache.static_closure(root, 'core/test_a.py')
    print('static closure: %s' % static)
    print('observed files: %s   dirs: %s   spawned: %s' % (reads['files'], reads['dirs'], reads['spawned']))
    chk('the COMPUTED-path data file is in the observed set', 'data/table.txt' in reads['files'])
    chk('and the static closure MISSES it (the hole the observer closes)', 'data/table.txt' not in static)
    chk('the imported helper is in both', 'core/helper.py' in reads['files'] and 'core/helper.py' in static)
    chk('the listed directory is recorded, the importlib listings are not', reads['dirs'] == ['lists'])
    chk('nothing spawned', reads['spawned'] == [])

    ent = pin_cache.store('core/test_a.py', green(), reads, root)
    e, why = pin_cache.lookup('core/test_a.py', root)
    chk('baseline: same inputs -> SKIPPED (hit)', e is not None and e['n'] == 2)

    open(os.path.join(root, 'junk/unused.txt'), 'w').write('changed, still unread\n')
    open(os.path.join(root, 'junk/another.txt'), 'w').write('new file in an unlisted dir\n')
    e, why = pin_cache.lookup('core/test_a.py', root)
    chk('MUST SKIP: a file nothing reads changed and a file appeared in an unlisted dir -> still a hit (0 reruns)', e is not None)

    open(os.path.join(root, 'data/table.txt'), 'w').write('1\n2\n3\n')
    e, why = pin_cache.lookup('core/test_a.py', root)
    chk('MUST RERUN: the computed-path data file changed -> miss, and it names the file (%s)' % why, e is None and 'data/table.txt' in why)
    open(os.path.join(root, 'data/table.txt'), 'w').write('1\n2\n')
    e, _ = pin_cache.lookup('core/test_a.py', root)
    chk('restoring the bytes restores the hit (the key is the content, not a timestamp)', e is not None)

    open(os.path.join(root, 'core/helper.py'), 'w').write('K = 4\n')
    e, why = pin_cache.lookup('core/test_a.py', root)
    chk('MUST RERUN: the imported helper changed -> miss (%s)' % why, e is None and 'core/helper.py' in why)
    open(os.path.join(root, 'core/helper.py'), 'w').write('K = 3\n')

    open(os.path.join(root, 'lists/two.txt'), 'w').write('y\n')
    e, why = pin_cache.lookup('core/test_a.py', root)
    chk('MUST RERUN: the directory the pin LISTED gained a file -> miss (%s)' % why, e is None)
    os.remove(os.path.join(root, 'lists/two.txt'))

    open(os.path.join(root, 'scripts/pins.txt'), 'a').write('# a harness-adjacent edit that is not this pin\n')
    e, _ = pin_cache.lookup('core/test_a.py', root)
    chk('an edit to pins.txt on ANOTHER pin line does not rekey this pin', e is not None)
    open(os.path.join(root, 'scripts/pins.txt'), 'w').write('core/test_a.py        # 99 s now\ncore/test_spawn.py    # 1 s\n')
    e, why = pin_cache.lookup('core/test_a.py', root)
    chk("MUST RERUN: this pin's own pins.txt line changed -> miss", e is None)

    sreads = observe(root, 'core/test_spawn.py')
    ent = pin_cache.store('core/test_spawn.py', green(1), sreads, root)
    chk('a pin that starts a child process is stored UNCACHEABLE (%s)' % ent.get('uncacheable'), bool(ent.get('uncacheable')))
    e, why = pin_cache.lookup('core/test_spawn.py', root)
    chk('and is never skipped: lookup says %s' % why, e is None and 'UNCACHEABLE' in why)

    for label, res in (('a red', dict(status='red', n=2, problems=[])), ('a timeout', dict(status='timeout', n=None, problems=[])),
                       ('a zero-assertion green', dict(status='green', n=0, problems=[])),
                       ('a green with 1 of 3 sites NEVER RAN', green(2, ['1 of 3 check site(s) NEVER RAN (line 9)']))):
        try:
            pin_cache.store('core/test_a.py', res, reads, root)
            refused = False
        except ValueError:
            refused = True
        chk('MUST REFUSE: storing %s' % label, refused)
    e, _ = pin_cache.lookup('core/test_a.py', root)
    chk('a green that carries only a guard note IS storable', pin_cache.store('core/test_a.py', green(2, ['3 guard site(s) (chk(..., False))']), reads, root).get('key') is not None)
    chk('no read record at all -> stored UNCACHEABLE, never keyed on a guess', pin_cache.store('core/test_a.py', green(), None, root).get('uncacheable') is not None)
finally:
    shutil.rmtree(root, ignore_errors=True)
print('%d checks' % n_checks[0])
