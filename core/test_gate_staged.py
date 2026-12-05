"""Pin: a binary is opened at COMMIT time, from the STAGED bytes, before the commit exists.

The case: exports/twr1_mesh.npz was written and committed in the same step (eee6c78) and the object store kept a half-written file
- PK header intact, no end-of-central-directory record. Nothing opened it on the way in; the first reader was a gate in somebody
else's clone, days later, and it died with a traceback instead of naming the file. A binary that is only validated on the way out is
validated too late: the commit that made it is the only moment the agent that made it is still awake and still has the build.

So this pin stages a truncated npz in a throwaway repo and asserts four things: the STAGED bytes are what is read (a good working
copy does not save it), the failure is NAMED with its size, a whole file staged beside it passes, and the exact command commit.sh
runs exits 1. It also asserts an unstaged file is not counted - the check is about what the commit contains.
"""
import os, sys, shutil, subprocess, tempfile, importlib.util
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, 'scripts', 'gate.py')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
spec = importlib.util.spec_from_file_location('gate', GATE)
gate = importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)

ok = True
def chk(name, cond, extra=''):
    global ok
    cond = bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + ('' if extra == '' else ' ' + str(extra)))
    ok = ok and cond

d = tempfile.mkdtemp()
def git(*a):
    return subprocess.run(['git', '-C', d] + list(a), capture_output=True, text=True)
git('init', '-q'); git('config', 'user.email', 'p@example.com'); git('config', 'user.name', 'pin')
os.makedirs(os.path.join(d, 'exports'), exist_ok=True)

src = tempfile.mkdtemp()                                   # the source npz lives OUTSIDE the repo, so it is not itself staged
whole = os.path.join(src, 'whole.npz')
np.savez(whole, X_V=np.zeros((4, 3)), X_F=np.array([[0, 1, 2]]))
raw = open(whole, 'rb').read()
target = os.path.join(d, 'exports', 'mesh.npz')
open(target, 'wb').write(raw[:len(raw) // 2])          # PK header, no end-of-central-directory: the fault that blocked the repo
open(os.path.join(d, 'notes.txt'), 'w').write('not a binary\n')
git('add', '-A')

st = gate.staged_blob_check(d)
chk('the staged half-written npz is NAMED before the commit exists',
    len(st['problems']) == 1 and 'exports/mesh.npz' in st['problems'][0], st['problems'][:1])
chk('the name carries the exception and the size, so a reader does not have to open it to know what happened',
    'BadZipFile' in st['problems'][0] and ('bytes' in st['problems'][0] or 'kB' in st['problems'][0] or 'MB' in st['problems'][0]),
    st['problems'][0][:120])
chk('a staged text file is not counted as a blob', st['checked'] == 1, (st['checked'], st['staged']))

open(target, 'wb').write(raw)                          # the working copy is now GOOD; the index still holds the truncated bytes
st2 = gate.staged_blob_check(d)
chk('a good working copy does not save the commit: the STAGED bytes are what is read',
    len(st2['problems']) == 1 and 'exports/mesh.npz' in st2['problems'][0], st2['problems'][:1])

git('add', '-A')                                       # now stage the whole file
st3 = gate.staged_blob_check(d)
chk('with the whole npz staged the check is clean', st3['problems'] == [] and st3['checked'] == 1, st3)

# The exact command commit.sh runs, run the way commit.sh runs it (cwd = the repo), on a fresh truncated stage.
open(target, 'wb').write(raw[:len(raw) // 2]); git('add', '-A')
r = subprocess.run([sys.executable, GATE, '--staged'], cwd=d, capture_output=True, text=True)
chk('the command commit.sh runs exits 1 and names the file', r.returncode == 1 and 'BROKEN' in r.stdout and 'exports/mesh.npz' in r.stdout,
    (r.returncode, r.stdout.strip().splitlines()[-1][:90] if r.stdout.strip() else ''))
chk('and it says the commit was refused rather than that the file is bad in some unnamed way',
    'NOT COMMITTED' in r.stdout, r.stdout.strip().splitlines()[-1][:60])
open(target, 'wb').write(raw); git('add', '-A')
r2 = subprocess.run([sys.executable, GATE, '--staged'], cwd=d, capture_output=True, text=True)
chk('and with the whole file staged the same command exits 0', r2.returncode == 0, (r2.returncode, r2.stdout.strip()))

# An unstaged bad file is not this check's business: the commit does not contain it.
open(os.path.join(d, 'exports', 'loose.npz'), 'wb').write(raw[:len(raw) // 2])
chk('a bad file that is NOT staged is not counted - the check is about what the commit contains',
    gate.staged_blob_check(d)['problems'] == [], gate.staged_blob_check(d))

shutil.rmtree(d, ignore_errors=True); shutil.rmtree(src, ignore_errors=True)
print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
