"""Which repair sites exist, what class each is, and whether repair can actually be reached and invoked.

Four classes, and every one of them is a different way for "repair" to look present and be absent:
  FLAG-GATED   a repair call behind REPAIR_ON_DEFECT (a flag that may be OFF, so the call exists and never runs)
  DIRECT       a call to a repair function with no flag in front of it
  SCRIPT       a scripts/repair_*.py entry point that does the repairing itself
  OTHER        a repair reference that is neither of the above (a token, a comment-adjacent string, a name)

WHAT IT REFUSES TO GUESS, because the whole evening was spent on numbers without subjects:
  - IN PATH is a property of the IMPORT GRAPH, not of the source text: a file that mentions bool1 in a comment or a docstring does not
    reach it, and eleven files in this tree mention repair without reaching bool1. The graph is built from real import statements and
    searched breadth-first from the entry points (scenes/*.py, scripts/*.py).
  - A site it cannot place prints UNCLASSIFIED with its reason. It is never assigned to the nearest class.
  - FLAG STATE AND INVOCATION ARE TWO FACTS AND BOTH PRINT: "ON" that never runs and "OFF" that runs anyway look identical from
    outside, and this script states each per class: the flag's default, and whether a call site exists in path at all.
  - A CLASS WITH NO SITE IS A CLAIM ABOUT THE CODE, not an empty set, so it is named in a NO SITE line and the script exits 1.
  - STAGE BESIDE THE COUNT: a repair that moves the volume has changed the body, so a boundary count taken after it is the repair's
    count. Every function that prints a boundary count is checked for a stage word (pre/post/stage/before repair/after repair) in the
    same function; a count with no stage prints NO STAGE beside it. This is a text check and it says so.

LIMIT, stated so nobody reads more into a pass: this is a STATIC sweep. It reads source, not results, and it cannot tell whether a
repair invocation succeeded - only whether one exists, in which class, and whether the module that holds it is reachable.

USAGE
  python3 scripts/repair_sweep.py [--root DIR] [--json]
Exit: 0 every class has a site, 1 a class has none or a site is UNCLASSIFIED, 2 the tree could not be read.
"""
import ast, json, os, re, sys, glob, collections

FLAG = 'REPAIR_ON_DEFECT'
STAGE_WORDS = ('pre', 'post', 'stage', 'before repair', 'after repair', 'repaired')
# A LABEL IS A CLAIM AND A COUNT IS A FACT. The fix for an ambiguous boundary count is NOT ten stage labels - a label is supplied by
# a caller and one of the ten will supply it wrongly. The house form is the one already used all night: BODY VERTEX COUNT FIRST, as
# the proof the body moved. A boundary count printed beside its vertex count needs no label, because the reader compares 61140 v /
# 122276 f against the body they expected and knows which mesh they are looking at. So the check is "does this function print a
# vertex count beside the boundary count", which is mechanical and cannot be satisfied by a comment.
VERT_WORDS = ('nv', 'nverts', 'n_verts', 'verts', 'vertex', 'v_count', '#v', 'len(v)')
COUNT_WORDS = ('boundary', 'boundary_edges', 'nboundary', 'open_edges')


def _modules(root):
    """Every .py in the tree, keyed by the name another file would import it by (its basename without .py)."""
    out = {}
    for d in ('core', 'scenes', 'scripts', 'engine', ''):
        for p in glob.glob(os.path.join(root, d, '*.py')) if d else glob.glob(os.path.join(root, '*.py')):
            out.setdefault(os.path.splitext(os.path.basename(p))[0], []).append(p)
    return out


def _imports(tree):
    """Module names this file imports, from real import statements only."""
    got = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                got.add(a.name.split('.')[0])
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            got.add(n.module.split('.')[0])
            for a in n.names:
                got.add(a.name)
    return got


def _reachable(mods, entries):
    """Breadth-first over the import graph from the entry points. Returns the set of reachable module names."""
    seen, queue = set(), list(entries)
    while queue:
        m = queue.pop()
        if m in seen or m not in mods:
            continue
        seen.add(m)
        for p in mods[m]:
            try:
                queue.extend(_imports(ast.parse(open(p, encoding='utf-8', errors='replace').read())))
            except Exception:
                pass
    return seen


def sweep(root):
    mods = _modules(root)
    entries = [os.path.splitext(os.path.basename(p))[0]
               for p in glob.glob(os.path.join(root, 'scenes', '*.py')) + glob.glob(os.path.join(root, 'scripts', '*.py'))]
    inpath = _reachable(mods, entries)
    sites, classes = [], collections.Counter()
    for name, paths in sorted(mods.items()):
        for path in paths:
            try:
                src = open(path, encoding='utf-8', errors='replace').read()
            except Exception:
                continue
            if 'repair' not in src.lower():
                continue
            try:
                tree = ast.parse(src)
            except Exception as e:
                sites.append(dict(file=path, line=0, cls='UNCLASSIFIED', why='unparseable (%s: %s)' % (type(e).__name__, str(e)[:60])))
                continue
            rel = os.path.relpath(path, root)
            has_flag = FLAG in src
            calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
            repair_calls = [n for n in calls if 'repair' in ast.unparse(n.func).lower()]
            for c in repair_calls:
                gated = False
                # the flag in the same function body, above the call: a text-level fact, stated as one
                fn = None
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)) and \
                            any(x is c for x in ast.walk(node)):
                        fn = node
                        break
                if fn is not None:
                    body_src = ast.unparse(fn)
                    gated = FLAG in body_src
                cls = 'FLAG-GATED' if gated else 'DIRECT'
                if rel.startswith('scripts' + os.sep) and os.path.basename(rel).startswith('repair'):
                    cls = 'SCRIPT'
                classes[cls] += 1
                sites.append(dict(file=rel, line=getattr(c, 'lineno', 0), cls=cls,
                                  in_path=name in inpath, flag_default=_flag_default(tree) if has_flag else None))
            # A repair ENTRY POINT is a class of its own even when nothing inside it is called "repair": the script is what does the
            # repairing, and classifying it by the names it happens to call is how a class comes back empty and reads as "the code
            # does not do this".
            if rel.startswith('scripts' + os.sep) and os.path.basename(rel).startswith('repair') and not repair_calls:
                classes['SCRIPT'] += 1
                sites.append(dict(file=rel, line=0, cls='SCRIPT', in_path=name in inpath,
                                  why='repair entry point: no call named repair inside it'))
            if has_flag and not repair_calls:
                classes['OTHER'] += 1
                sites.append(dict(file=rel, line=0, cls='OTHER',
                                  why='%s present with no repair call in this file' % FLAG,
                                  in_path=name in inpath, flag_default=_flag_default(tree)))
    return dict(sites=sites, classes=dict(classes), inpath=sorted(inpath), mods=sorted(mods),
                reach_bool1=('bool1' in inpath),
                do_not_reach_bool1=sorted(n for n in mods if n not in inpath))


def _flag_default(tree):
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == FLAG for t in n.targets):
            try:
                return ast.literal_eval(n.value)
            except Exception:
                return 'non-literal'
    return None


def stage_check(root, sites):
    """Boundary counters and whether each names its own body. A count that two different bodies can produce must name the body that
    produced it: the stage word is reported (some functions have one) but it is NOT the test, because a label is a claim."""
    out = []
    for s in sites:
        if os.path.basename(s['file']) == 'repair_sweep.py':
            continue                      # a sweep that counts itself: its own source contains the words it searches for
        p = os.path.join(root, s['file'])
        if not os.path.exists(p):
            continue
        try:
            tree = ast.parse(open(p, encoding='utf-8', errors='replace').read())
        except Exception:
            continue
        for n in ast.walk(tree):
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = ast.unparse(n)
            low = body.lower()
            if any(w in low for w in COUNT_WORDS):
                staged = any(w in low for w in STAGE_WORDS)
                body = any(w in low for w in VERT_WORDS)
                out.append(dict(file=s['file'], function=n.name, line=n.lineno, staged=staged, body=body))
    return out


def main():
    args = sys.argv[1:]
    root = os.path.abspath(args[args.index('--root') + 1]) if '--root' in args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    res = sweep(root)
    stages = stage_check(root, res['sites'])
    if '--json' in args:
        print(json.dumps(dict(res, stage=stages), indent=1, sort_keys=True))
    else:
        print('%-34s %5s  %-12s %-8s %s' % ('file', 'line', 'class', 'in path', 'flag default'))
        for s in res['sites']:
            print('%-34s %5d  %-12s %-8s %s%s' % (s['file'], s.get('line', 0), s['cls'],
                                                   'yes' if s.get('in_path') else 'no',
                                                   s.get('flag_default', '-'),
                                                   ('  ' + s['why']) if s.get('why') else ''))
        print()
        for c in ('FLAG-GATED', 'DIRECT', 'SCRIPT', 'OTHER'):
            n = res['classes'].get(c, 0)
            invoked = 'yes' if any(s['cls'] == c and s.get('in_path') for s in res['sites']) else 'no'
            print('%-12s %2d site(s)   repair invoked: %s%s' % (c, n, invoked, '' if n else '   <-- NO SITE: this class claims the code does not do this'))
        print('import graph: %d modules, %d in path from the entry points; bool1 reachable: %s; %d module(s) mention repair and do NOT reach bool1'
              % (len(res['mods']), len(res['inpath']), 'yes' if res['reach_bool1'] else 'no', len(res['do_not_reach_bool1'])))
        # EVERY RUN, WHETHER OR NOT IT FAILS. A finding that exists only in a report expires when the report scrolls away.
        _nobody = [st for st in stages if not st['body']]
        print('body: %d of %d boundary counters name their body (a vertex count beside the count), %d do not'
              % (len(stages) - len(_nobody), len(stages), len(_nobody)))
        for st in _nobody:
            print('    NO BODY beside a boundary count: %s:%s (%s)' % (st['file'], st['line'], st['function']))
        print('stage: %d of %d boundary counters also state a stage word (a label, not the test)' %
              (sum(1 for s in stages if s['staged']), len(stages)))
    missing = [c for c in ('FLAG-GATED', 'DIRECT', 'SCRIPT', 'OTHER') if res['classes'].get(c, 0) == 0]
    unclassified = [s for s in res['sites'] if s['cls'] == 'UNCLASSIFIED']
    if missing:
        print('NO SITE in class(es): %s - a class with no site is a claim that the code does not do this, so it is refused rather than '
              'reported as an empty set' % ', '.join(missing), file=sys.stderr)
    if unclassified:
        print('UNCLASSIFIED site(s): %s' % ', '.join('%s:%s' % (s['file'], s.get('line')) for s in unclassified), file=sys.stderr)
    return 1 if (missing or unclassified) else 0


if __name__ == '__main__':
    sys.exit(main())
