"""Pinned: the pins gate runs from a linked git worktree and records a cost for a pin it cannot cache.
Before: scripts/pin_cache.py built its path from root/.git, a FILE in a worktree, so --check died with NotADirectoryError before the
cost record was written and no pin got a cost. The old behaviour is run as the control (the same file with the fix reverted)."""
import json, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, '.')
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

ROOT = os.getcwd()
PIN = 'core/test_env_audit.py'            # a cheap pin; the cost row must be written whether or not the cache can store it
wt = tempfile.mkdtemp(prefix='wtpin_')
os.rmdir(wt)
subprocess.run(['git', 'worktree', 'add', '-q', '--detach', wt, 'HEAD'], check=True, cwd=ROOT)
try:
    for rel in ('scripts/pin_cache.py', 'scripts/pins.py', 'scripts/gate_state.sh', PIN):   # the tree under test, not HEAD
        shutil.copy(os.path.join(ROOT, rel), os.path.join(wt, rel))
    # THE PLANTED PIN IS PRICED BY AN EXPLICIT '@cost' CLAIM, and that is load-bearing: an UNPRICED pin is a MEASURE unit, whose
    # run bypasses the cache by design (a cached pin writes no cost row, so the unknown would never end). With the pin unpriced this
    # scenario never reached pin_cache.lookup/store at all, so all four assertions below about the cache path silently became
    # assertions about a path the run no longer takes - green on the tree it was written on, red once the measure path existed.
    open(os.path.join(wt, 'scripts', 'pins.txt'), 'w').write(PIN + '  # @cost 1s: priced so this scenario exercises the CACHE path\n')
    chk('this really is a linked worktree: .git is a file', os.path.isfile(os.path.join(wt, '.git')))
    # AND THE PIN MUST BE PRICED, or the scenario silently stops testing the cache: an unpriced pin is a MEASURE unit and its run
    # bypasses the cache by design. This assertion is what makes the four cache assertions below fail loudly if that ever changes.
    _pr = subprocess.run([sys.executable, 'scripts/pins.py', '--plan', '--of', '1'], cwd=wt, capture_output=True, text=True,
                         env=dict(os.environ, STUDIO_PIN_CACHE='on'))
    _pl = _pr.stdout
    chk('the planted pin is PRICED, so this scenario reaches the cache path at all', 'MEASURE unit' not in _pl and 'group 1/1' in _pl,
        ((_pl.splitlines() or ['no plan'])[0][:70] + ' rc=%s err=%s' % (_pr.returncode, (_pr.stderr or '')[-120:].replace(chr(10), ' '))))
    gd = subprocess.run(['git', '-C', wt, 'rev-parse', '--absolute-git-dir'], capture_output=True, text=True).stdout.strip()
    costs = os.path.join(gd, 'pin_costs.json')

    def run_check():
        if os.path.exists(costs): os.remove(costs)
        return subprocess.run([sys.executable, 'scripts/pins.py', '--check', '--group', '1', '--of', '1'], cwd=wt,
                              capture_output=True, text=True, env=dict(os.environ, STUDIO_PIN_CACHE='on'))

    # CONTROL 1: BOTH fixes reverted (state path from root/.git, and the store failure uncaught) must fail the way the lane saw
    src = open(os.path.join(wt, 'scripts', 'pin_cache.py')).read()
    srcp = open(os.path.join(wt, 'scripts', 'pins.py')).read()
    old_cache = src.replace('os.path.join(_git_dir(root), STATE_NAME)', "os.path.join(root, '.git', STATE_NAME)")
    open(os.path.join(wt, 'scripts', 'pin_cache.py'), 'w').write(old_cache)
    open(os.path.join(wt, 'scripts', 'pins.py'), 'w').write(srcp.replace('except Exception as ex:\n            # A CACHE THAT', 'except ZeroDivisionError as ex:\n            # A CACHE THAT'))
    r0 = run_check()
    chk('CONTROL 1: both reverted, the worktree run dies with NotADirectoryError and exits non-zero', 'NotADirectoryError' in (r0.stderr + r0.stdout) and r0.returncode != 0, 'rc=%s' % r0.returncode)
    chk('CONTROL 1: and no cost row was written for the pin', not (os.path.exists(costs) and PIN in json.load(open(costs))))
    # CONTROL 2: only the path reverted. The store fails, the failure is PRINTED, and the run and its cost survive (the second fix).
    open(os.path.join(wt, 'scripts', 'pins.py'), 'w').write(srcp)
    r2 = run_check()
    chk('CONTROL 2: path reverted only, the store failure is visible as CACHE STORE FAILED', 'CACHE STORE FAILED' in r2.stdout and 'NotADirectoryError' in r2.stdout)
    chk('CONTROL 2: and the run still exits 0 with its cost recorded', r2.returncode == 0 and PIN in (json.load(open(costs)) if os.path.exists(costs) else {}))
    # FIXED
    open(os.path.join(wt, 'scripts', 'pin_cache.py'), 'w').write(src)
    r1 = run_check()
    chk('fixed: the worktree run exits 0', r1.returncode == 0, 'rc=%s %s' % (r1.returncode, (r1.stderr or '')[-160:].replace('\n', ' ')))
    c = json.load(open(costs)) if os.path.exists(costs) else {}
    chk('fixed: a cost row with seconds and n is written for the pin', isinstance(c.get(PIN), dict) and c[PIN].get('n') == 1 and c[PIN].get('seconds', 0) > 0, str(c.get(PIN)))
    chk('fixed: the pin cache state landed in the worktree git dir, not in a path under .git/', os.path.exists(os.path.join(gd, 'pin_cache.json')) or 'UNCACHEABLE' in r1.stdout)
finally:
    subprocess.run(['git', 'worktree', 'remove', '--force', wt], cwd=ROOT, capture_output=True)
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
