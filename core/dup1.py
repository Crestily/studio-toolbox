"""DUPLICATE DEFINITIONS: the cheapest way for a fix to be a no-op.

A Python module keeps the LAST definition of a name and silently discards the earlier one. So a function defined
twice is a function with a dead copy, and a fix applied to the dead copy looks applied and does nothing. The eagle
had `_vane` defined twice - a delegated ten-line version and a hand-written thirty-line one - and the hand-written
one had been running the whole time.

  python3 core/dup1.py scenes/eagle.py       list every top-level name defined more than once
  from dup1 import duplicates; duplicates('scenes/eagle.py')   -> {name: [(start, end), ...]}
"""
import ast
import sys


def duplicates(path):
    tree = ast.parse(open(path).read())
    seen = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            seen.setdefault(node.name, []).append((node.lineno, node.end_lineno))
    return {k: v for k, v in seen.items() if len(v) > 1}


def main():
    bad = 0
    for path in (sys.argv[1:] or ['scenes/eagle.py']):
        d = duplicates(path)
        if not d:
            print('  %-28s no duplicate top-level definitions' % path)
            continue
        for name, spans in d.items():
            bad += 1
            print('  %-28s DUPLICATE %s defined %d times at lines %s - ONLY THE LAST ONE RUNS'
                  % (path, name, len(spans), ', '.join('%d..%d' % s for s in spans)))
    print('  GATE duplicate top-level definitions %d (limit 0)' % bad)
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
