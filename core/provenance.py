"""Provenance for any number this repo writes down.

Tonight's lesson, in one line: two runs of the same script with the same arguments produced different geometry
because core/core41.py was edited by another agent between them. A number is only comparable to another number
built on the same core, so every build records the core commit and whether the working tree was clean, and any
tool that writes a number REFUSES when the tree is dirty.

    import provenance as prov
    commit = prov.require_clean('handover/build_junction_cases.py')   # raises on a dirty tree
    np.savez(path, ..., **prov.stamp(commit))

Untracked files do not count as dirty: builds write their own outputs, and a tool that refuses because of its own
output would refuse forever. Only tracked modifications and staged changes make the tree dirty.
"""
import os, subprocess, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _git(*args):
    return subprocess.run(['git', '-C', ROOT] + list(args), capture_output=True, text=True).stdout.strip()


def git_state():
    """(commit, dirty_paths). dirty_paths lists tracked files modified or staged; untracked files are ignored."""
    commit = _git('rev-parse', 'HEAD') or 'unknown'
    out = _git('status', '--porcelain', '--untracked-files=no')
    dirty = [ln[2:].strip() for ln in out.splitlines() if ln.strip()]
    return commit, dirty


def require_clean(what='this script', ignore=()):
    """Return the short commit if the tracked tree is clean, raise otherwise. Call before measuring anything.

    ignore: paths this run writes itself. A build that writes a tracked output would otherwise dirty the tree and
    refuse its own next run; naming its own output keeps the check honest for everything else.
    """
    commit, dirty = git_state()
    ignore = tuple(ignore)
    if ignore:
        dirty = [d for d in dirty if not any(d == i or d.startswith(i) for i in ignore)]
    if dirty:
        raise RuntimeError(
            '%s refuses to write a number: the tracked tree is dirty (%s). A number from a dirty tree has no '
            'provenance and is not comparable to any other. Commit or stash first.'
            % (what, ', '.join(dirty[:8]) + (' ...' if len(dirty) > 8 else '')))
    return commit[:7]


def stamp(commit=None, extra=None, ignore=()):
    """Fields to store beside a build so the number carries its provenance.

    core_commit    the repo commit at build time
    core41_commit  the last commit that touched core/core41.py - the surface kernel, which changed under this
                   clone tonight and moved a count with no change to the scene. This is the hash two numbers must
                   share to be comparable.

    ignore works as in require_clean: the run's own outputs must not mark the build dirty, or every build after the
    first would be stamped +DIRTY for a file it wrote itself.
    """
    c, dirty = git_state()
    ignore = tuple(ignore)
    if ignore:
        dirty = [d for d in dirty if not any(d == i or d.startswith(i) for i in ignore)]
    kernel = _git('log', '-1', '--format=%h', '--', 'core/core41.py') or 'unknown'
    d = {'core_commit': (commit or c[:7]), 'core41_commit': kernel, 'tree_dirty': bool(dirty),
         'stamp_utc': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')}
    if extra:
        d.update(extra)
    return d


def describe(commit=None):
    c, dirty = git_state()
    return '%s%s' % ((commit or c[:7]), ' +DIRTY' if dirty else ' clean')
