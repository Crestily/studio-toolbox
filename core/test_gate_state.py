"""Pinned: the gate's done-record cannot skip a unit whose file set changed, and a unit that looked at nothing is not done.
Control: the OLD name-only rule is run on the same planted records and is seen to call them done (the defect, executed)."""
import os, subprocess, sys, tempfile
sys.path.insert(0, '.')
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

def sh(script, *args):
    return subprocess.run(['bash', '-c', '. scripts/gate_state.sh; ' + script, 'x'] + list(args), capture_output=True, text=True)

# two plans of the same set at different --of, as a cost rewrite or a re-cut produces. Same unit name, different files.
plan8 = 'group 5/8  60 s  test_a.py, test_b.py\ngroup 6/8  40 s  test_c.py'
plan16 = 'group 5/16  30 s  test_a.py\ngroup 6/16  30 s  test_b.py, test_c.py'
fp8 = sh('gs_fp pin5 "$1"', plan8).stdout.strip()
fp16 = sh('gs_fp pin5 "$1"', plan16).stdout.strip()
chk('a unit named pin5 has a different fingerprint under a different plan', fp8 and fp16 and fp8 != fp16, '%s vs %s' % (fp8, fp16))
chk('the fingerprint ignores order and spacing', sh('gs_fp pin5 "$1"', 'group 5/8  60 s  test_b.py,test_a.py').stdout.strip() == fp8)

def state(lines):
    f = tempfile.NamedTemporaryFile('w', suffix='.state', delete=False)
    f.write('treehash\n' + '\n'.join(lines) + '\n'); f.close(); return f.name

def new_done(st, u, fp):
    return sh('gs_done "$1" "$2" "$3"', u, st, fp).returncode == 0

OLD = 'awk -v u="$1" \'NR>1 && $1==u {f=1} END{exit(f?0:1)}\' "$2"'
def old_done(st, u):
    return sh(OLD, u, st).returncode == 0

# planted: pin5 recorded under the --of 8 plan; the gate now runs under the --of 16 plan (a failing file would sit in test_b.py)
st = state(['pin5 2 3 ' + fp8])
chk('CONTROL: the old name-only rule calls pin5 done under a different plan (the false green)', old_done(st, 'pin5'))
chk('the fingerprint rule does NOT call pin5 done under the different plan', not new_done(st, 'pin5', fp16))
chk('the fingerprint rule calls pin5 done under the SAME plan', new_done(st, 'pin5', fp8))

# records written by the old gate have no fingerprint: they are invalid, never trusted
st_old = state(['pin5 2 3'])
chk('an old-format record (no fingerprint) is not done', not new_done(st_old, 'pin5', fp8))

# a unit with files in scope and 0 assertions looked at nothing
st0 = state(['pin8 2 0 ' + fp8, 'pin9 0 0 ' + fp8, 'pin7 3 12 ' + fp8, 'mesh 0 0 mesh'])
chk('2 files and 0 assertions is not done', not new_done(st0, 'pin8', fp8))
chk('0 files in scope (all skipped by scope) is done', new_done(st0, 'pin9', fp8))
chk('3 files and 12 assertions is done', new_done(st0, 'pin7', fp8))
chk('mesh has no counts and is done by name and its fixed fingerprint', new_done(st0, 'mesh', 'mesh'))

# A CACHE-SERVED UNIT EXECUTED NOTHING AND LOOKED AT EVERYTHING. All its pins byte-identical to their green runs, it records
# "7 files, 0 assertions executed, 72 served from cache"; without the served field the gate re-ran it forever and said only
# GATES INCOMPLETE. Control: the same record with 0 served is still not done, so the field cannot be used to launder a unit that
# looked at nothing.
stc = state(['pin5 7 0 ' + fp8 + ' 72'])
chk('a cache-served unit (0 executed, 72 served) IS done', new_done(stc, 'pin5', fp8))
stz = state(['pin5 7 0 ' + fp8 + ' 0'])
chk('CONTROL: 0 executed and 0 served is still NOT done', not new_done(stz, 'pin5', fp8))
stq = state(['pin5 7 0 ' + fp8])
chk('an old 4-field record with 0 assertions is still NOT done', not new_done(stq, 'pin5', fp8))
for f in (stc, stz, stq): os.unlink(f)

# the planner reads the frozen snapshot when given one: a snapshot that prices things differently changes the plan, and the
# live file is not what it read
import json
base = subprocess.run([sys.executable, 'scripts/pins.py', '--plan', '--of', '8'], capture_output=True, text=True).stdout
live = subprocess.run([sys.executable, 'scripts/pins.py', '--plan', '--of', '8'], capture_output=True, text=True,
                      env=dict(os.environ, STUDIO_PIN_COSTS_PLAN='/nonexistent/none.json')).stdout
chk('a snapshot path that cannot be read changes the plan (the override is actually read)', base != live)
for f in (st, st_old, st0): os.unlink(f)
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
