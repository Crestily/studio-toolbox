"""BUILD PROVENANCE: which commit a number came from, and whether the tree could have moved under you.

The fault this exists for, twice in one night: scripts/commit.sh runs `git pull --rebase` inside a live session, so a push by
any agent rewrites the working tree under any other agent that is mid-run. One agent spent an hour chasing a "state leak
between builds" that does not exist; what changed its geometry was another agent's edit to core/core41.py landing in its
rebase at 15:39. Fourteen agents on one repo makes that the normal condition, not an edge case.

Three rules, all cheap:
  1. every number carries `stamp()` - the short commit and whether the tree was clean;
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


def _has_core(r):
    try:
        _git(r, 'rev-parse', 'HEAD:core')
        return True
    except RuntimeError:
        return False


def snapshot(root=None):
    """Call once at process start. Holds the core commit and whether the tree was clean, plus the wall clock."""
    r = _root(root)
    return dict(rev=rev(r, short=False), short=rev(r, short=True), dirty=dirty_paths(r),
                core_rev=_git(r, 'rev-parse', 'HEAD:core') if _has_core(r) else '', t=time.time())


def stamp(snap=None, root=None):
    """One line to put beside a number: '[core ab7a019 clean]' or '[core ab7a019 DIRTY 3 file(s): a, b, c]'."""
    if snap is None:
        snap = snapshot(root)
    if not snap['dirty']:
        return '[core %s clean]' % snap['short']
    files = ', '.join(snap['dirty'][:3]) + (', ...' if len(snap['dirty']) > 3 else '')
    return '[core %s DIRTY %d file(s): %s]' % (snap['short'], len(snap['dirty']), files)


def assert_clean(root=None, what=''):
    """Refuse to publish a number from a dirty tree."""
    d = dirty_paths(root)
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


def log_write(path, text, root=None, what=''):
    """Write a log entry, stamped, from a CLEAN tree only. Refuses with DirtyTree otherwise."""
    assert_clean(root, what or os.path.basename(path))
    line = text.rstrip() + '  ' + stamp(None, root) + '\n'
    with open(path, 'a') as f:
        f.write(line)
    return line


def log_append(path, text, root=None, what=''):
    """Alias of log_write: append a stamped line to a log, clean tree only."""
    return log_write(path, text, root=root, what=what)


if __name__ == '__main__':
    import sys
    s = snapshot()
    print(stamp(s))
    if '--strict' in sys.argv and s['dirty']:
        sys.exit(3)
