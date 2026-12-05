"""Pin: a file the gate cannot open is a NAMED failure it reports, not an exception that ends the run.

The case: exports/twr1_mesh.npz was written and committed in the same step (eee6c78) and git stored it half-written - the PK
header intact, the end-of-central-directory record missing - so np.load raised BadZipFile at the top of the gate and the gate
exited 5 with no reason attached. Two agents stopped dead on it and one had three commits stranded. A gate that cannot name its
failure has not passed or failed, it has vanished.

So this pin tests the FAILURE MODE, not the happy path: it builds a truncated npz on purpose, and it also asserts that the whole
file next to it is read, so a gate that refused everything would not pass either.
"""
import os, sys, shutil, subprocess, tempfile, importlib.util
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
spec = importlib.util.spec_from_file_location('gate', os.path.join(ROOT, 'scripts', 'gate.py'))
gate = importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)

ok = True
def chk(name, cond, extra=''):
    global ok
    cond = bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + ('' if extra == '' else ' ' + str(extra)))
    ok = ok and cond

d = tempfile.mkdtemp()
good = os.path.join(d, 'whole.npz')
np.savez(good, X_V=np.zeros((4, 3)), X_F=np.array([[0, 1, 2]]))
raw = open(good, 'rb').read()
bad = os.path.join(d, 'half.npz')
open(bad, 'wb').write(raw[:len(raw) // 2])      # PK header, no end-of-central-directory: what git stored

rows = gate.rows_for_file(bad)
chk('a truncated npz is a NAMED failure, not an exception that ends the gate',
    len(rows) == 1 and rows[0]['verdict'] == 'UNREADABLE', rows[0]['verdict'] if rows else 'no rows')
chk('the row names the file and the exception',
    'half.npz' in rows[0]['open_list'][0] and ('Error' in rows[0]['open_list'][0] or 'BadZipFile' in rows[0]['open_list'][0]),
    rows[0]['open_list'][0][:110])
chk('and it does not claim a hash or a pass', rows[0]['hash'] == '-' and not rows[0]['ok'], (rows[0]['hash'], rows[0]['ok']))

rows2 = gate.rows_for_file(good)
chk('the whole file beside it IS read, so a gate that refused everything would not pass this pin',
    len(rows2) == 1 and rows2[0]['verdict'] != 'UNREADABLE' and rows2[0]['nf'] == 1, rows2[0]['verdict'] if rows2 else 'no rows')

p = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'gate.py'), '--check', bad],
                   capture_output=True, text=True)
out = p.stdout + p.stderr
chk('--check exits non-zero on it instead of dying with no reason', p.returncode == 1, p.returncode)
chk('and prints the reason and how many files it opened',
    'UNREADABLE INPUTS' in out and 'could not be opened' in out and 'opened 0 of 1 files' in out, out.strip().splitlines()[:3])

# ---- THE COMMITTED BLOB, which the working-tree read structurally cannot see: the truncation exists only in the object
d2 = tempfile.mkdtemp()
def git(*a):
    return subprocess.run(['git', '-C', d2] + list(a), capture_output=True, text=True)
git('init', '-q'); git('config', 'user.email', 'p@example.com'); git('config', 'user.name', 'pin')
os.makedirs(os.path.join(d2, 'exports'), exist_ok=True)
shutil.copy(good, os.path.join(d2, 'exports', 'ok.npz'))
git('add', '-A'); git('commit', '-q', '-m', 'the whole npz, in the object store')
open(os.path.join(d2, 'exports', 'ok.npz'), 'wb').write(raw[:len(raw) // 2])
git('add', '-A'); git('commit', '-q', '-m', 'the same path, half-written, in the object store')
blobs = gate.committed_blob_check(d2)
chk('the committed blob is checked, not the working tree', blobs['checked'] == 1, blobs['checked'])
chk('and the half-written object is NAMED even though the working copy is the same bytes',
    len(blobs['problems']) == 1 and 'exports/ok.npz' in blobs['problems'][0], blobs['problems'][:1])
git('rm', '-q', '--cached', 'exports/ok.npz'); git('commit', '-q', '-m', 'remove it')
chk('with the object gone the check is clean again, so the pin tests the object and not the path',
    gate.committed_blob_check(d2)['problems'] == [], gate.committed_blob_check(d2))


print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
