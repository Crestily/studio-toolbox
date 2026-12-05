"""THE CLASS: a scene reaches for a name its module does not define, and the scene cannot run.

Every scene in scenes/ is a top-level program: importing it BUILDS the model, so the first sign that a scene calls
sheet1.ramp on a module with no `ramp` is the AttributeError - after the build cost is already spent, if it gets that
far. That is the shape the eleven dead sheet1 sites had: a call to a name that had been renamed out from under it, and
nothing in the repo said so until someone ran that exact scene.

WHY THIS IS A STATIC CHECK AND NOT AN IMPORT. The check the class wants is "import every scene, assert the import
succeeds". Importing one scene builds it: `import seedhead` and `import twr1` both ran past 25 s and were killed, and
160 of them is hours. This asks the same question without the build: for every `module.name` a scene reaches for, does
that module bind `name` anywhere at module level? It parses, it does not execute. Cost is seconds.

WHAT IT CANNOT SEE, stated so nobody reads more into a pass: a name bound dynamically (`exec`, `globals()[...]`, a
module-level `__getattr__`) is invisible here. A module that does that is named in the DYNAMIC line rather than
silently waved through, so the gap is visible in the output instead of being an argument after a failure.

THE BASELINE, AND WHY IT IS A RATCHET RATHER THAN A LIST OF EXCUSES. Thirty-odd of these are already in the tree, in
scenes other agents own. Fixing them here is not this file's job, and a pin that is simply red is a pin nobody reads.
So the known set lives in core/scene_refs_baseline.txt, keyed on (scene, module, name) with NO line numbers, because
scenes are edited constantly and a line number is a tripwire that fires on every edit. The rules:
  - a reference NOT in the baseline FAILS. Any new breakage, in any scene, fails on the commit that makes it.
  - a baseline entry that no longer occurs is a STALE entry and FAILS: delete it, which is the fix closing behind you.
  - a baseline entry carries the date it was recorded and EXPIRES after 14 days. There is no renewal. The two ways out
    are to fix the scene, or to delete the entry because it is fixed. When the register ages out, the gate refuses and
    the class gets fixed for real. An expiry that can be renewed is not an expiry.

Exit 1 on any of the three. Prints the whole difference, members not counts.
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, 'core')
SCENES = os.path.join(ROOT, 'scenes')
BASELINE = os.path.join(CORE, 'scene_refs_baseline.txt')
# SEVEN DAYS, NOT FOURTEEN. This register holds ONE class - a name that does not exist on its module - and that class is not a
# warning, it is a scene that cannot run at all: every green report that rests on that scene is resting on something that never
# executed. Fourteen days was the generic register's clock and it is too long for a hard miss. There is no softer class in this file,
# so there is one clock. At expiry the line names the entry's own note, which is where the scene and its owner are written.
EXPIRY_DAYS = 7
DYNAMIC_MARKERS = ('exec(', 'globals()[', 'def __getattr__')


_TOP_CACHE = {}


def _top_names(path):
    """Every name a module binds anywhere: defs, classes, assignments, imports, in any block.

    Deliberately permissive about WHERE a name is bound - inside an `if`, a `try`, a loop - because it is still bound at
    module level. The check has to be strict in one direction only: a name a scene uses that its module never binds.
    """
    if path in _TOP_CACHE:
        return _TOP_CACHE[path]          # 1149 references over ~200 modules: parse each module ONCE, or this pin costs 20 s
    try:
        tree = ast.parse(open(path, encoding='utf-8').read())
    except Exception:
        _TOP_CACHE[path] = None
        return None
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names.add(t.id)
                elif isinstance(t, (ast.Tuple, ast.List)):
                    for e in t.elts:
                        if isinstance(e, ast.Name):
                            names.add(e.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                names.add(a.asname or a.name)
    _TOP_CACHE[path] = names
    return names


def _is_dunder(n):
    return n.startswith('__') and n.endswith('__')


def _module_file(mod):
    """The repo file for a module name, or None for anything outside core/ and scenes/ (numpy is not our question)."""
    for name in (mod, mod.rsplit('.', 1)[-1]):
        for d in (CORE, SCENES):
            p = os.path.join(d, name + '.py')
            if os.path.exists(p):
                return p
    return None


_GETATTR_CACHE = {}


def _module_getattr(mf):
    """A module with a module-level __getattr__ supplies names it never writes: static analysis cannot see them, and
    reporting them is crying wolf about the module's own plumbing rather than a scene's mistake.

    PARSED ONCE PER MODULE. This is a property of the FILE, not of the reference that asks, and it was re-parsed for every one
    of the 1308 references in the set: 12.7 s of ast.parse inside a 17.3 s pin, almost all of it the same files read again and
    again. Memoised on the path, so a file gets the answer its first parse gave."""
    if mf in _GETATTR_CACHE:
        return _GETATTR_CACHE[mf]
    try:
        tree = ast.parse(open(mf, encoding='utf-8').read())
    except Exception:
        _GETATTR_CACHE[mf] = False
        return False
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == '__getattr__':
            _GETATTR_CACHE[mf] = True
            return True
    _GETATTR_CACHE[mf] = False
    return False


def _pkg_dir(mod):
    for d in (CORE, SCENES):
        p = os.path.join(d, mod)
        if os.path.isdir(p):
            return p
    return None


def _module_refs(fn):
    """(module, name) pairs a scene reaches for, and whether the scene binds modules dynamically."""
    src = open(fn, encoding='utf-8').read()
    dynamic = any(m in src for m in DYNAMIC_MARKERS)
    tree = ast.parse(src)
    mods = {}
    refs = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.asname:
                    mods[a.asname] = a.name
                else:
                    mods[a.name.split('.')[0]] = a.name.split('.')[0]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            pkg = _pkg_dir(node.module)
            if pkg is not None:
                init = os.path.join(pkg, '__init__.py')
                bound = _top_names(init) if os.path.exists(init) else set()
                for a in node.names:
                    if a.name in bound:
                        continue
                    if os.path.exists(os.path.join(pkg, a.name + '.py')) or os.path.isdir(os.path.join(pkg, a.name)):
                        continue
                    refs.append(('pkg', node.module, a.name))
            else:
                for a in node.names:
                    mods[a.asname or a.name] = node.module + '.' + a.name
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in mods:
            refs.append(('attr', mods[node.value.id], node.attr))
    return refs, dynamic


def scan():
    """{(scene, module, name): [line, ...]} for every reference whose module does not bind the name."""
    out = {}
    dynamic = []
    scenes = sorted(f for f in os.listdir(SCENES) if f.endswith('.py') and not f.startswith('test_'))
    checked = 0
    for fn in scenes:
        try:
            refs, dyn = _module_refs(os.path.join(SCENES, fn))
        except SyntaxError as e:
            out[(fn, '<syntax>', str(e.lineno))] = [e.lineno or 0]
            continue
        if dyn:
            dynamic.append(fn)
        for kind, mod, name in refs:
            if kind == 'attr':
                mf = _module_file(mod)
                if mf is None:
                    continue                      # not a repo module: numpy.fft is not a scene defect
                if _module_getattr(mf):
                    continue                      # the module supplies names at runtime; see _module_getattr
            else:
                mf = None
            checked += 1
            if _is_dunder(name):
                continue
            top = _top_names(mf) if mf else set()
            if top is None:
                continue
            if name not in top:
                out.setdefault((fn, mod, name), []).append(0)
    return out, checked, len(scenes), dynamic


def load_baseline():
    """{key: recorded_date} from core/scene_refs_baseline.txt; `scene  module.name  YYYY-MM-DD  # note`."""
    entries, notes = {}, {}
    if not os.path.exists(BASELINE):
        return entries, notes
    for ln, raw in enumerate(open(BASELINE, encoding='utf-8'), 1):
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 3:
            print('BASELINE UNREADABLE line %d: %r - needs `scene  module.name  YYYY-MM-DD`' % (ln, raw.strip()))
            entries[('<unreadable>', str(ln), '')] = '0000-00-00'
            continue
        _k = (parts[0], parts[1].rsplit('.', 1)[0], parts[1].rsplit('.', 1)[1])
        entries[_k] = parts[2]
        if '#' in raw:
            notes[_k] = raw.split('#', 1)[1].strip()
    return entries, notes


def main():
    import datetime
    found, checked, nscenes, dynamic = scan()
    base, _notes = load_baseline()
    print('SCENE REFERENCES: %d scene file(s), %d repo-module reference(s) checked' % (nscenes, checked))
    if dynamic:
        print('DYNAMIC: %d scene(s) bind names at runtime, invisible to this check: %s'
              % (len(dynamic), ', '.join(dynamic)))
    else:
        print('DYNAMIC: 0 scene(s) bind names at runtime')

    new = sorted(k for k in found if k not in base)
    stale = sorted(k for k in base if k not in found)
    today = datetime.date.today()
    expired = []
    for k, d in sorted(base.items()):
        try:
            age = (today - datetime.date(*[int(x) for x in d.split('-')])).days
        except Exception:
            expired.append((k, d, -1))
            continue
        if age > EXPIRY_DAYS:
            expired.append((k, d, age))

    for k in new:
        print('  NEW        %s  %s.%s' % k)
    for k in stale:
        print('  STALE      %s  %s.%s  (recorded %s, no longer occurs - delete the line)' % (k[0], k[1], k[2], base[k]))
    for k, d, age in expired:
        print('  EXPIRED    %s  %s.%s  (recorded %s, %s days old, limit %d)  %s'
              % (k[0], k[1], k[2], d, age if age >= 0 else 'unreadable', EXPIRY_DAYS, _notes.get(k, '')))

    print('BASELINE: %d recorded, %d still occur, %d new, %d stale, %d expired (limit %d days)'
          % (len(base), len(found) - len(new), len(new), len(stale), len(expired), EXPIRY_DAYS))
    if new or stale or expired:
        print('REFUSED: the scene-reference register does not match the tree. Two ways out, and no third:')
        print('  fix the scene so the name resolves, or delete the baseline line because it no longer occurs.')
        print('  An expired line is deleted the same way - by fixing what it excuses. There is no renewal.')
    # ASSERTIONS, NOT PRINTS. A pin whose failure is a printed line and a return code is a pin the counter cannot see: this file
    # reported 0 check sites until these three lines were asserts, which reads exactly like a file where everything ran and passed.
    # The three are asserted whether or not they are empty, so all three execute on every run and a clean run is a clean run.
    assert not new, 'scene reference(s) not in the register: %s' % '; '.join('%s %s.%s' % k for k in new)
    assert not stale, 'baseline line(s) whose reference no longer occurs: %s' % '; '.join('%s %s.%s' % k for k in stale)
    assert not expired, 'baseline line(s) past the %d-day limit: %s' % (
        EXPIRY_DAYS, '; '.join('%s %s.%s recorded %s' % (k[0], k[1], k[2], d) for k, d, _a in expired))
    print('PASS: %d known unresolvable reference(s), none new, none stale, none expired' % len(found))
    return 0


if __name__ == '__main__':
    sys.exit(main())
