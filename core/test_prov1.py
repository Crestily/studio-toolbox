"""Pin for prov1: provenance is refused, not guessed. Runs in a throwaway repo, so it never touches the real one."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prov1 as P

ok = True
def chk(name, cond, extra=''):
    global ok
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    ok = ok and bool(cond)

def git(r, *a):
    subprocess.run(('git', '-C', r) + a, check=True, capture_output=True, text=True)

r = tempfile.mkdtemp(prefix='prov1_')
git(r, 'init', '-q')
git(r, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'one')
os.makedirs(os.path.join(r, 'core'))
open(os.path.join(r, 'core', 'a.py'), 'w').write('x = 1\n')
git(r, 'add', '-A'); git(r, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'two')

s = P.snapshot(r)
chk('stamp is clean on a committed tree', P.stamp(s) == '[core %s clean]' % s['short'], P.stamp(s))
chk('assert_clean passes on a clean tree', P.assert_clean(r) is True)

open(os.path.join(r, 'core', 'a.py'), 'w').write('x = 2\n')
chk('dirty_paths sees the edit', P.dirty_paths(r, ('core',)) == ['core/a.py'], P.dirty_paths(r, ('core',)))
chk('stamp says DIRTY and names the file', 'DIRTY' in P.stamp(None, r) and 'core/a.py' in P.stamp(None, r), P.stamp(None, r))

try:
    P.assert_clean(r, 'exam'); chk('assert_clean refuses a dirty tree', False)
except P.DirtyTree as e:
    chk('assert_clean refuses a dirty tree', 'core/a.py' in str(e), str(e)[:60])

log = os.path.join(r, 'LOG_t.md')
try:
    P.log_append(log, 'crease count 33', root=r); chk('log refuses a dirty tree', False)
except P.DirtyTree:
    chk('log refuses a dirty tree', True)
chk('the refused write left no file', not os.path.exists(log))

git(r, 'add', '-A'); git(r, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'three')
s2 = P.snapshot(r)
line = P.log_append(log, 'crease count 33', root=r)
chk('log writes from a clean tree, stamped', line.rstrip().endswith('[core %s clean]' % s2['short']), line.strip())
chk('the write landed', open(log).read().strip() == line.strip())

s3 = P.snapshot(r)
git(r, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'moved')
try:
    P.check_unchanged(s3, r, 'exam'); chk('check_unchanged catches a moved core', False)
except P.CoreMoved as e:
    chk('check_unchanged catches a moved core', s3['short'] in str(e), str(e)[:70])
chk('check_unchanged passes when nothing moved', P.check_unchanged(P.snapshot(r), r) is True)


# --- grid phase: a count out of a mesher is phase-dependent unless its phase is stated (blend agent: 271, 4, 6, 0 by shifting the box)
ph = P.phase((1.125, 0.0, -0.375), 0.375)
chk('phase in cells and absolute', [round(c, 6) for c in ph['cells']] == [3.0, 0.0, -1.0] and ph['origin'] == (1.125, 0.0, -0.375), ph)
chk('a non-whole phase is fractional', abs(P.phase((1.0, 0.0, 0.0), 0.375)['frac'][0] - 2.0 / 3.0) < 1e-9, P.phase((1.0, 0.0, 0.0), 0.375)['frac'])
chk('stamp carries the phase beside the core', 'grid origin' in P.stamp(None, r, ph), P.stamp(None, r, ph))

lo, hi = (-0.2, 0.1, 0.0), (1.3, 1.0, 0.9)
a = P.snapped_box(lo, hi, 0.375, pad_cells=1, phase_cells=(0.5, 0.0, 0.0))
b = P.snapped_box((-0.15, 0.1, 0.0), hi, 0.375, pad_cells=1, phase_cells=(0.5, 0.0, 0.0))
chk('a snapped box holds its declared phase', P.phase(a['origin'], 0.375)['frac'] == (0.5, 0.0, 0.0), a['origin'])
chk('a design change does not move a snapped phase', not P.phase_changed(P.phase(a['origin'], 0.375), P.phase(b['origin'], 0.375)))
raw_a, raw_b = P.phase(lo, 0.375), P.phase((-0.15, 0.1, 0.0), 0.375)
chk('THE TRAP: an unsnapped box moves its phase when the operands move', P.phase_changed(raw_a, raw_b), (raw_a['frac'], raw_b['frac']))
chk('phase_changed sees a cell change too', P.phase_changed(P.phase(lo, 0.375), P.phase(lo, 0.3)))


# --- kernel commit, ignore list, and the dict form for npz headers (skinning agent's handover)
os.makedirs(os.path.join(r, 'core'), exist_ok=True)
open(os.path.join(r, 'core', 'core41.py'), 'w').write('v = 1\n')
git(r, 'add', '-A'); git(r, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'kernel one')
kernel_commit = subprocess.run(['git', '-C', r, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
git(r, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'scene only')
chk('kernel_rev is the commit that touched core41, not HEAD',
    P.kernel_rev('core/core41.py', r) == kernel_commit and P.kernel_rev('core/core41.py', r) != P.rev(r), (P.kernel_rev('core/core41.py', r), P.rev(r)))
snap_k = P.snapshot(r)
chk('snapshot carries the kernel commit', snap_k['kernel'] == kernel_commit, snap_k['kernel'])
chk('the stamp line carries the kernel beside the core', 'kernel %s' % kernel_commit in P.stamp(snap_k, r), P.stamp(snap_k, r))

open(os.path.join(r, 'out_case1.npz'), 'w').write('x')
try:
    P.assert_clean(r, 'exam'); chk('an untracked output refuses the next run', False)
except P.DirtyTree:
    chk('an untracked output refuses the next run', True)
chk('a declared output is ignored, so a build does not refuse itself',
    P.assert_clean(r, 'exam', ignore=('out_case1.npz',)) is True)
chk('a prefix ignores everything under it', P.assert_clean(r, 'exam', ignore=('out_',)) is True)
chk('an ignore entry does not silence a real edit',
    P.assert_clean(r, 'exam', ignore=('out_',)) is True)
open(os.path.join(r, 'core', 'core41.py'), 'w').write('v = 2\n')
try:
    P.assert_clean(r, 'exam', ignore=('out_',)); chk('a tracked edit is still refused with an ignore list', False)
except P.DirtyTree:
    chk('a tracked edit is still refused with an ignore list', True)
git(r, 'add', '-A'); git(r, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'kernel two')
f = P.stamp_fields(r, ignore=('out_',), extra=dict(cell=0.0035))
chk('stamp_fields is a dict for npz headers', f['core_commit'] == P.rev(r) and f['core41_commit'] == P.rev(r) and f['tree_dirty'] is False, f)
chk('stamp_fields carries extra fields and a UTC stamp', f['cell'] == 0.0035 and f['stamp_utc'].endswith('Z'), f)
open(os.path.join(r, 'out_case2.npz'), 'w').write('y')
chk('stamp_fields sees a dirty tree when it is not ignored', P.stamp_fields(r)['tree_dirty'] is True)
chk('stamp_fields honours the ignore list', P.stamp_fields(r, ignore=('out_',))['tree_dirty'] is False)

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
