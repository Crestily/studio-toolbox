"""BUILD PROVENANCE: which commit a number came from, and whether the tree could have moved under you.

The fault this exists for, twice in one night: scripts/commit.sh runs `git pull --rebase` inside a live session, so a push by
any agent rewrites the working tree under any other agent that is mid-run. One agent spent an hour chasing a "state leak
between builds" that does not exist; what changed its geometry was another agent's edit to core/core41.py landing in its
rebase at 15:39. Fourteen agents on one repo makes that the normal condition, not an edge case.

Three rules, all cheap:
  1. every number carries `stamp()` - the short commit and whether the tree was clean - and, for any count that came out of a
     mesher, the extraction grid's phase: `stamp(snap, ph=phase(box_origin, cell))`;
  2. a dirty tree is not a number: `log_write` / `log_append` REFUSE from one (a clean HEAD is reproducible, a dirty tree is
     a number with no provenance);
  3. a build snapshots the core at process start and `check_unchanged` refuses to publish if it moved.

Usage in a scene or exam script:

    import prov1
    snap = prov1.snapshot()                     # at process start
    ...
    prov1.log_append('LOG_chair.md', 'crease count 33 ' + prov1.stamp(snap))   # refuses if the tree is dirty
    prov1.check_unchanged(snap, what='chair exam')                            # refuses if the core moved under us

LIMIT: it proves the commit and the working-tree state, nothing about whether a dependency outside the repo changed, and it
cannot see an edit that was committed and then reverted inside the same run. It catches a moved core, not a stale idea.
"""
import math
import os
import subprocess
import time

ROOT_DEFAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DirtyTree(RuntimeError):
    """The working tree has uncommitted changes: a number measured here has no provenance."""


class CoreMoved(RuntimeError):
    """The core commit changed while this process was running: another agent's push rewrote the tree under it."""


def _root(root=None):
    return root or os.environ.get('STUDIO_ROOT') or ROOT_DEFAULT


def _git(root, *args):
    out = subprocess.run(('git', '-C', _root(root)) + args, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError('git %s failed: %s' % (' '.join(args), out.stderr.strip()))
    return out.stdout.strip()


def rev(root=None, short=True):
    """The commit this build is running on."""
    return _git(root, 'rev-parse', '--short', 'HEAD') if short else _git(root, 'rev-parse', 'HEAD')


def dirty_paths(root=None, paths=()):
    """Uncommitted paths, optionally limited to a subtree such as ('core',).

    Porcelain v1 puts the two status columns first, and an unstaged edit begins with a SPACE, so the raw stdout is used here and
    never stripped: stripping the first line's leading space ate the first character of the first path ('core/a.py' -> 'ore/a.py').
    """
    args = ['status', '--porcelain']
    if paths:
        args += ['--'] + list(paths)
    out = subprocess.run(('git', '-C', _root(root)) + tuple(args), capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError('git status failed: %s' % out.stderr.strip())
    return [ln[3:] for ln in out.stdout.splitlines() if ln.strip()]


def kernel_rev(path='core/core41.py', root=None):
    """The last commit that touched the file under test. THIS is the hash that has to match for two numbers to be comparable.

    The repo commit only says when a build ran. core41 changed under one clone at 15:36-15:39 and moved a count with no change
    to the scene, and the agent's own commits sat on top of it, so HEAD alone would not have caught it.
    """
    try:
        return _git(root, 'log', '-1', '--format=%h', '--', path)
    except RuntimeError:
        return ''


def _has_core(r):
    try:
        _git(r, 'rev-parse', 'HEAD:core')
        return True
    except RuntimeError:
        return False


def snapshot(root=None, kernel_path='core/core41.py'):
    """Call once at process start. Holds the core commit, the KERNEL commit, the dirty list and the wall clock."""
    r = _root(root)
    return dict(rev=rev(r, short=False), short=rev(r, short=True), dirty=dirty_paths(r),
                kernel=kernel_rev(kernel_path, r), kernel_path=kernel_path,
                core_rev=_git(r, 'rev-parse', 'HEAD:core') if _has_core(r) else '', t=time.time())


def phase(origin, cell):
    """Where the extraction grid sits, for any count that came out of a mesher.

    The blend agent measured that the non-manifold count of a plain hard union is set by the EXTRACTION BOX'S GRID PHASE: same
    union, same cell, same operands, and the count went 271, 4, 6, 0 purely by shifting the box. So a mesh count can be a
    property of where the grid sits rather than of the geometry, and every non-manifold, boundary and degenerate-face count is
    phase-dependent unless its phase is stated. This returns the phase to print beside the count.
    """
    o = tuple(float(x) for x in origin)
    cells = tuple(x / float(cell) for x in o)
    return dict(origin=o, cell=float(cell), cells=cells,
                frac=tuple(c - math.floor(c) for c in cells))


PHASE_AXIS_NOTE = ('phase stamped as a record, not a caution: the phase axis was retracted as a fault 2026-12-04 (int32 edge-key '
                    'overflow in the counter, fixed; mesh_extract 0/0/0 at every phase)')


def phase_line(ph, note=True):
    """The phase as one printable clause: origin in cells, its fractional part, and the absolute coordinate.

    AND THE RETRACTION, by default. A field stamped for a reason that was withdrawn must carry the withdrawal, or the stamp
    resurrects the reason: a reader who sees a phase on every count with no note concludes the phase is load-bearing, and it is
    not - it is stamped because it is cheap and the axis is clean. The sentence lives here rather than in one agent's notes module,
    because every agent that stamps a phase needs the same sentence and one agent's notes cover only that agent's tools.
    note=False is for a caller that prints the retraction itself, so it cannot appear twice in one header.
    """
    line = ('grid origin %s cells (frac %s) at (%s) m'
            % (', '.join('%+.3f' % c for c in ph['cells']), ', '.join('%.3f' % f for f in ph['frac']),
               ', '.join('%+.4g' % x for x in ph['origin'])))
    return line + '; ' + PHASE_AXIS_NOTE if note else line


def snapped_box(bounds_min, bounds_max, cell, pad_cells=1, phase_cells=(0.0, 0.0, 0.0)):
    """An extraction box whose grid phase is DECLARED, so a design change cannot move the phase as a side effect.

    If the box defaults to bounds minus a pad, then any change to the operands moves the phase, and two builds that differ in
    one design parameter differ in two ways. Snapping the origin to whole cells plus a declared fractional phase keeps the
    phase fixed while the bounds move; `phase(snapped['origin'], cell)['frac']` is the declared phase every time.
    """
    c = float(cell)
    lo, hi = tuple(float(x) for x in bounds_min), tuple(float(x) for x in bounds_max)
    ph = tuple(float(x) for x in phase_cells)
    origin = tuple((math.floor(lo[i] / c) - pad_cells + ph[i]) * c for i in range(3))
    top = tuple((math.ceil(hi[i] / c) + pad_cells + ph[i]) * c for i in range(3))
    return dict(origin=origin, size=tuple(top[i] - origin[i] for i in range(3)), cell=c, pad_cells=pad_cells,
                phase_cells=ph, frac=ph)


def phase_changed(a, b, tol=1e-9):
    """True when two builds' grid phases differ, which alone can move a mesh count."""
    if a is None or b is None:
        return False
    return any(abs(x - y) > tol for x, y in zip(a['frac'], b['frac'])) or abs(a['cell'] - b['cell']) > tol


def stamp(snap=None, root=None, ph=None, config=None):
    """One line to put beside a number: '[core ab7a019 clean]' or '[core ab7a019 DIRTY 3 file(s): a, b, c]'."""
    if snap is None:
        snap = snapshot(root)
    tail = '; ' + phase_line(ph) if ph is not None else ''
    if config:
        tail += '; config ' + ' '.join('%s=%s' % (k, v) for k, v in sorted(config.items()))
    k = (' kernel %s' % snap['kernel']) if snap.get('kernel') else ''
    if not snap['dirty']:
        return '[core %s%s clean%s]' % (snap['short'], k, tail)
    files = ', '.join(snap['dirty'][:3]) + (', ...' if len(snap['dirty']) > 3 else '')
    return '[core %s%s DIRTY %d file(s): %s%s]' % (snap['short'], k, len(snap['dirty']), files, tail)


def _ignored(path, ignore):
    """An ignore entry is a path or a PREFIX of one: 'out_' silences out_case1.npz and out/case2.npz alike."""
    return any(path.startswith(i) for i in ignore)


def assert_clean(root=None, what='', ignore=()):
    """Refuse to publish a number from a dirty tree.

    `ignore` is a tuple of repo-relative paths or prefixes. Without it a build refuses its own next run: the build script writes
    tracked npz outputs, so the second case refuses on the first case's uncommitted output.
    """
    d = [p for p in dirty_paths(root) if not _ignored(p, ignore)]
    if d:
        raise DirtyTree('%s: working tree is dirty (%d file(s): %s). Commit or stash first - a number from a dirty tree has '
                        'no provenance.' % (what or 'build', len(d), ', '.join(d[:5])))
    return True


def check_unchanged(snap, root=None, what=''):
    """Refuse to publish when the core moved during the run (another agent pushed and our rebase pulled it in)."""
    now = snapshot(root)
    if now['rev'] != snap['rev']:
        raise CoreMoved('%s: core commit moved during the run, %s -> %s. Another agent\'s push was pulled into this clone. '
                        'The numbers are not from one tree: re-run on the new commit, or report them with BOTH stamps.'
                        % (what or 'build', snap['short'], now['short']))
    return True


def log_write(path, text, root=None, what='', ignore=()):
    """Write a log entry, stamped, from a CLEAN tree only. Refuses with DirtyTree otherwise."""
    assert_clean(root, what or os.path.basename(path), ignore=ignore)
    line = text.rstrip() + '  ' + stamp(None, root) + '\n'
    with open(path, 'a') as f:
        f.write(line)
    return line


def log_append(path, text, root=None, what='', ignore=()):
    """Alias of log_write: append a stamped line to a log, clean tree only."""
    return log_write(path, text, root=root, what=what, ignore=ignore)


def stamp_fields(root=None, ignore=(), extra=None, kernel_path='core/core41.py'):
    """The same provenance as a DICT, for npz headers: a mesh file cannot hold a printed line."""
    snap = snapshot(root, kernel_path)
    d = [p for p in snap['dirty'] if not _ignored(p, ignore)]
    out = dict(core_commit=snap['short'], core41_commit=snap['kernel'], kernel_path=snap['kernel_path'],
               tree_dirty=bool(d), dirty_files=','.join(d[:10]),
               stamp_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(snap['t'])))
    if extra:
        out.update(extra)
    return out


if __name__ == '__main__':
    import sys
    s = snapshot()
    print(stamp(s))
    if '--strict' in sys.argv and s['dirty']:
        sys.exit(3)
