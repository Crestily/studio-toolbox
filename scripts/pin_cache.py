"""PER-PIN VERDICT CACHE: skip a pin only when every input it reads is byte-identical to the run that was green.

One job. scripts/pins.py asks `lookup(rel)` before running a pin and calls `store(rel, ...)` after a clean green run.

THE KEY IS OVER THE UNION OF TWO CLOSURES, because each one alone has a hole.
  STATIC   the test file, its transitive repo imports (ast), every repo file named by a string literal in those sources, and the
           harness that runs and judges it (pins.py, this file, pinrun.py, pin_count.py, gate.py, expected_red.txt, never_ran_ok.txt,
           the pin's own pins.txt line). Misses a file opened through a computed path.
  OBSERVED the files the pin ACTUALLY opened for reading plus the repo modules it loaded plus the directories it listed, recorded
           by an audit hook inside core/pinrun.py on the run that was green. Cannot miss a file that was opened. Misses nothing the
           pin did in-process; sees nothing a CHILD process did.
A pin that starts a child process (subprocess, os.system, exec, spawn) is UNCACHEABLE: its reads happen where the hook is not, so
it keeps running every time. Four pins permanently slow is the correct price; one pin silently skipped is not.

WHAT IS CACHED: green, exit 0, assertions executed > 0, no problems (no never-ran sites). Red, killed, refused, zero-assertion and
problem-carrying runs are never stored, and storing one raises. State lives in .git/pin_cache.json and is never committed.
"""
import ast
import hashlib
import json
import os, subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEARCH_DIRS = ('core', 'scripts', 'tools', '')
HARNESS = ('scripts/pins.py', 'scripts/pin_cache.py', 'core/pinrun.py', 'core/pin_count.py', 'scripts/gate.py', 'expected_red.txt',
           'never_ran_ok.txt')
SPAWN_EVENTS = ('subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.spawn', 'os.fork', 'os.forkpty')
STATE_NAME = 'pin_cache.json'


def _git_dir(root):
    """The clone's own git dir. In a linked worktree root/.git is a FILE, so a path built from it cannot be written: every run
    died with NotADirectoryError before it recorded a cost. --absolute-git-dir is right in a clone and in a worktree (commit.sh and
    pins.py already use it)."""
    try:
        out = subprocess.run(['git', '-C', root, 'rev-parse', '--absolute-git-dir'], capture_output=True, text=True).stdout.strip()
        if out:
            return out
    except Exception:
        pass
    return os.path.join(root, '.git')


def _state_path(root):
    return os.path.join(_git_dir(root), STATE_NAME)


def _sha(path):
    try:
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except (OSError, IsADirectoryError):
        return 'MISSING'


def _resolve_module(root, name):
    parts = name.split('.')
    for d in SEARCH_DIRS:
        base = os.path.join(root, d, *parts)
        for cand in (base + '.py', os.path.join(base, '__init__.py')):
            if os.path.isfile(cand):
                return os.path.relpath(cand, root)
    return None


def static_closure(root, rel):
    """Repo-relative files the pin can be said to depend on from its source alone. Sorted list."""
    seen, todo = set(), [rel]
    while todo:
        cur = todo.pop()
        if cur in seen or not os.path.isfile(os.path.join(root, cur)):
            continue
        seen.add(cur)
        if not cur.endswith('.py'):
            continue
        try:
            tree = ast.parse(open(os.path.join(root, cur)).read(), cur)
        except SyntaxError:
            continue
        here = os.path.dirname(cur)
        for n in ast.walk(tree):
            mods = []
            if isinstance(n, ast.Import):
                mods = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                mods = [n.module] + [n.module + '.' + a.name for a in n.names]
            for m in mods:
                r = _resolve_module(root, m)
                if r:
                    todo.append(r)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and 0 < len(n.value) < 200 and '\n' not in n.value:
                for cand in (n.value, os.path.join(here, n.value)):
                    p = os.path.normpath(os.path.join(root, cand))
                    if p.startswith(root + os.sep) and os.path.isfile(p) and '.git' + os.sep not in p:
                        todo.append(os.path.relpath(p, root))
                if n.value.isidentifier():                       # 'sheet1' as a string: importlib or a module-name table
                    r = _resolve_module(root, n.value)
                    if r:
                        todo.append(r)
    seen.update(h for h in HARNESS if os.path.isfile(os.path.join(root, h)))
    return sorted(seen)


def _pins_line(root, rel):
    try:
        for ln in open(os.path.join(root, 'scripts', 'pins.txt')):
            if ln.split('#')[0].strip().split('::')[0] == rel.split('::')[0]:
                return ln.strip()
    except OSError:
        pass
    return ''


def key_of(root, rel, observed=(), dirs=()):
    """sha256 over (path, content hash) for static union observed, directory listings, the interpreter, and the pin's pins.txt line."""
    h = hashlib.sha256()
    h.update(sys.version.encode())
    h.update(b'\0' + _pins_line(root, rel).encode())
    files = sorted(set(static_closure(root, rel.split('::')[0])) | set(observed))
    for f in files:
        h.update(('\0F %s %s' % (f, _sha(os.path.join(root, f)))).encode())
    for d in sorted(set(dirs)):
        try:
            listing = sorted(os.listdir(os.path.join(root, d)))
        except OSError:
            listing = ['MISSING']
        h.update(('\0D %s %s' % (d, ','.join(listing))).encode())
    return h.hexdigest(), files


def load(root=ROOT):
    try:
        return json.load(open(_state_path(root)))
    except (OSError, ValueError):
        return {}


def lookup(rel, root=ROOT):
    """(entry, why). entry is the cached green record when EVERY input matches, else None with the reason it must run."""
    e = load(root).get(rel)
    if e is None:
        return None, 'no cached green run'
    if e.get('uncacheable'):
        return None, 'UNCACHEABLE: ' + e['uncacheable']
    k, _ = key_of(root, rel, e.get('observed', ()), e.get('dirs', ()))
    if k != e['key']:
        _, now = key_of(root, rel, e.get('observed', ()), e.get('dirs', ()))
        changed = [f for f in now if f not in e['files'] or _sha(os.path.join(root, f)) != e['hashes'].get(f)]
        return None, 'input changed: ' + (', '.join(changed[:4]) or 'a directory listing or the interpreter')
    return e, 'every input byte-identical to the green run'


def store(rel, result, reads, root=ROOT):
    """Record a green verdict. Raises on anything that is not clean: the cache must never be able to hold a red."""
    # a guard note ("N guard site(s) ... not counted") is information, not a problem; anything else in problems is
    if result.get('status') != 'green' or not result.get('n') or any('guard site(s)' not in q for q in (result.get('problems') or [])):
        raise ValueError('refusing to cache %s: only green, no problems, assertions executed > 0 is cacheable (status=%r n=%r)'
                         % (rel, result.get('status'), result.get('n')))
    st = load(root)
    if reads is None:
        st[rel] = dict(uncacheable='no read record came back from the run (the observer did not report)')
    elif reads.get('spawned'):
        st[rel] = dict(uncacheable='starts a child process (%s): its reads are outside the observer' % ', '.join(reads['spawned'][:3]))
    else:
        k, files = key_of(root, rel, reads['files'], reads['dirs'])
        st[rel] = dict(key=k, n=result['n'], parsed=result.get('parsed'), guards=result.get('guards'), problems=list(result.get('problems') or []), observed=sorted(reads['files']), dirs=sorted(reads['dirs']),
                       files=files, hashes={f: _sha(os.path.join(root, f)) for f in files},
                       extra_over_static=sorted(set(reads['files']) - set(static_closure(root, rel.split('::')[0]))))
    tmp = _state_path(root) + '.tmp'
    json.dump(st, open(tmp, 'w'), indent=1, sort_keys=True)
    os.replace(tmp, _state_path(root))
    return st[rel]


# ---- the observer, installed inside the pin's own process by core/pinrun.py ----------------------------------------------------
_OBS = {}


def install_observer(out_path, root=ROOT):
    """Record opens-for-reading, directory listings and process spawns until finish_observer(). An audit hook cannot be removed, so
    this is for a process that runs one pin and exits."""
    root = os.path.realpath(root)
    files, dirs, spawned = set(), set(), []

    def rel_in_root(p):
        try:
            rp = os.path.realpath(p)
        except (TypeError, ValueError):
            return None
        if rp.startswith(root + os.sep) and '__pycache__' not in rp and (os.sep + '.git' + os.sep) not in rp:
            return os.path.relpath(rp, root)
        return None

    def from_importlib():
        f = sys._getframe(2)
        for _ in range(8):
            if f is None:
                return False
            if f.f_code.co_filename.startswith('<frozen importlib'):
                return True
            f = f.f_back
        return False

    def hook(event, args):
        try:
            if event == 'open':
                path, mode = args[0], args[1]
                if isinstance(path, (str, bytes, os.PathLike)) and not isinstance(path, bytes):
                    m = mode if isinstance(mode, str) else 'r'
                    if not any(c in m for c in 'wax+'):
                        r = rel_in_root(path)
                        if r and os.path.isfile(os.path.join(root, r)):
                            files.add(r)
            elif event in ('os.listdir', 'os.scandir'):
                p = args[0] if args and args[0] is not None else '.'
                if not from_importlib():
                    r = rel_in_root(p)
                    if r is not None or os.path.realpath(p) == root:
                        dirs.add(r or '.')
            elif event in SPAWN_EVENTS:
                spawned.append(event)
        except Exception:
            pass

    sys.addaudithook(hook)
    _OBS.update(out=out_path, files=files, dirs=dirs, spawned=spawned, root=root)


def finish_observer():
    if not _OBS:
        return
    root = _OBS['root']
    files = set(_OBS['files'])
    for m in list(sys.modules.values()):                       # a module loaded from a .pyc never opens its source
        f = getattr(m, '__file__', None)
        if f and os.path.realpath(f).startswith(root + os.sep) and '__pycache__' not in f:
            files.add(os.path.relpath(os.path.realpath(f), root))
    json.dump(dict(files=sorted(files), dirs=sorted(_OBS['dirs']), spawned=_OBS['spawned']), open(_OBS['out'], 'w'))


if __name__ == '__main__':
    st = load()
    if len(sys.argv) > 1 and sys.argv[1] == '--list':
        for rel, e in sorted(st.items()):
            print('%-38s %s' % (rel, ('UNCACHEABLE: ' + e['uncacheable']) if e.get('uncacheable')
                                else 'cached n=%s, %d inputs, %d read beyond the static closure %s'
                                % (e['n'], len(e['files']), len(e['extra_over_static']), e['extra_over_static'][:3])))
        raise SystemExit(0)
    raise SystemExit('usage: python3 scripts/pin_cache.py --list')
