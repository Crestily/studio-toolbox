"""AUDIT THE ENVIRONMENT NAMESPACE: every env read under scenes/ and core/, and which of them are mesh inputs.

The hazard this exists for is not an env read outside some boundary. It is ONE NAME READ IN TWO PLACES WITH TWO MEANINGS:
a render knob and a mesh input sharing a name is a declared parameter silently overridden by whoever writes it, and
whichever side wins, the other one lies about what it is.

Two questions, both answered by reading call sites rather than by reasoning about the code:
  1. Is any name read in more than one place, or with a different meaning in two places? A name read as a FLAG (compared
     to a literal, `os.environ.get('X') == '1'`) in one file and as a NUMBER (`float(os.environ.get('X', 36))`) in
     another is the sharp form of that: both readings are live, and neither module knows about the other.
  2. Is every MESH INPUT in the cache key? core/test_env_audit.py proves that per name, by building a module that reads
     exactly the names the scenes read and checking the cut key moves for each one.

    python3 scripts/env_audit.py            # the report
    python3 scripts/env_audit.py --json     # the same as data
"""
import ast, collections, glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KNOB = 'STUDIO_'


def reads_in(path):
    """Every env read in one file: (name, file, line, default, how). `how` is 'flag' when the result is compared to a
    literal, 'number' when it is wrapped in float()/int(), else 'raw'."""
    try:
        src = open(path).read()
        tree = ast.parse(src)
    except Exception:
        return []
    out = []
    for node in ast.walk(tree):
        name, default, how = None, None, 'raw'
        if isinstance(node, ast.Call):
            fn = node.func
            if (isinstance(fn, ast.Attribute) and fn.attr in ('get', 'setdefault', 'pop')
                    and isinstance(fn.value, ast.Attribute) and fn.value.attr == 'environ'):
                if node.args and isinstance(node.args[0], ast.Constant):
                    name = node.args[0].value
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    default = node.args[1].value
            elif isinstance(fn, ast.Attribute) and fn.attr == 'getenv':
                if node.args and isinstance(node.args[0], ast.Constant):
                    name = node.args[0].value
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    default = node.args[1].value
            elif isinstance(fn, ast.Name) and fn.id in ('float', 'int') and node.args:
                a = node.args[0]
                if isinstance(a, ast.Call) and isinstance(a.func, ast.Attribute) and a.func.attr in ('get', 'getenv'):
                    how = 'number'
            elif isinstance(fn, ast.Attribute) and fn.attr == 'split':
                pass
        elif (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute)
              and node.value.attr == 'environ' and isinstance(node.slice, ast.Constant)):
            name = node.slice.value
        if name is None:
            continue
        # A read is a FLAG when its own node is compared to a literal anywhere in the tree.
        out.append((name, path, node.lineno, default, how))
    return out


def _annotate(rows, path):
    """Mark each read as 'flag' (its value is compared to a literal) or 'number' (it is wrapped in float()/int()).
    A name that is a flag in one file and a number in another has TWO MEANINGS, and both readings are live."""
    try:
        tree = ast.parse(open(path).read())
    except Exception:
        return rows

    def getname(call):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr in ('get', 'getenv'):
            if call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
                return call.args[0].value, call.lineno
        return None

    flags, numbers = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for side in [node.left] + list(node.comparators):
                g = getname(side)
                if g:
                    flags.add(g)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('float', 'int', 'bool'):
            for a in node.args:
                g = getname(a)
                if g:
                    numbers.add(g)
    out = []
    for (n, p, ln, d, how) in rows:
        key = (n, ln)
        out.append((n, p, ln, d, 'flag' if key in flags else ('number' if key in numbers else how)))
    return out


def scan(dirs=('core', 'scenes')):
    rows = []
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(ROOT, d, '*.py'))):
            if os.path.basename(f).startswith('test_'):
                continue
            rows.extend(_annotate(reads_in(f), f))
    return rows


def by_name(rows):
    m = collections.defaultdict(list)
    for n, p, ln, d, how in rows:
        m[n].append(dict(file=os.path.relpath(p, ROOT), line=ln, default=d, how=how))
    return m


def meaning_collisions(rows):
    """Names read BOTH as a flag and as a number. That is the sharp collision: one name, two meanings, both live."""
    m = by_name(rows)
    out = {}
    for n, sites in m.items():
        hows = {s['how'] for s in sites}
        if 'flag' in hows and 'number' in hows:
            out[n] = sites
    return out


def multi_file(rows):
    m = by_name(rows)
    return {n: s for n, s in m.items() if len({x['file'] for x in s}) > 1}


def render_path_nonknob():
    """Non-STUDIO_ reads on the render path. This is the namespace boundary: a mesh input read by the renderer, or a
    renderer knob read by a scene, is the same fault from either side."""
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'core', '*.py'))):
        if os.path.basename(f) == 'shade1.py':
            out[os.path.basename(f)] = [r for r in reads_in(f) if not r[0].startswith(KNOB)]
    return out


def main(argv):
    rows = scan()
    m = by_name(rows)
    coll = meaning_collisions(rows)
    multi = multi_file(rows)
    report = dict(sites=len(rows), distinct=len(m),
                  meaning_collisions={k: v for k, v in sorted(coll.items())},
                  multi_file=sorted(multi),
                  render_path={k: [r[0] for r in v] for k, v in render_path_nonknob().items()})
    if '--json' in argv:
        print(json.dumps(report, indent=1))
        return 0
    print('env reads under core/ and scenes/: %d call sites, %d distinct names' % (report['sites'], report['distinct']))
    print('\nMEANING COLLISIONS (one name, read as a flag in one file and as a number in another):')
    for n, sites in report['meaning_collisions'].items():
        print('  %s' % n)
        for s in sites:
            print('     %-34s line %-5d %-7s default=%r' % (s['file'], s['line'], s['how'], s['default']))
    print('\nnames read in more than one file: %d (%s)' % (len(report['multi_file']), ', '.join(report['multi_file'])))
    print('\nnon-STUDIO_ reads on the render path: %s' % (report['render_path'] or 'none'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
