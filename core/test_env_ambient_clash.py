"""A SCENE MAY NOT READ A NAME THAT IS PROCESS-SURROUNDINGS.

The cut key excludes the ambient names (COLUMNS, HOME, HOSTNAME, LANG, LINES, SHELL...), so a scene that reads one as its own knob gets
a cache entry that ignores it: build with it set, build again without it, and the second build is served the first one's body. That is
how scenes/twr1.py read SHELL as a boolean flag while the name was also process-surroundings.

This is the STATIC half of the check, and it closes the common case at the price of one file: a literal name in a scene source. The
dynamic half is core/test_env_audit.py, which prints the names excluded as process-surroundings on every run - it is the only thing
that can see a scene reading an env name through a computed expression, so it stays.

A pin, because a rule with no pin is a comment. It fails on the next os.environ.get('HOME') written as a scene knob, which is the
failure that matters: not a wrong number, a body out of the wrong cache.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import scenecache as SC

READ = re.compile(r"""(?:environ\s*(?:\.get\(|\[)|getenv\(\s*)['"]([A-Za-z_][A-Za-z0-9_]*)['"]""")
SCENES = os.path.join(ROOT, 'scenes')

clashes, files, total = [], 0, 0
for f in sorted(os.listdir(SCENES)):
    if not f.endswith('.py'):
        continue
    files += 1
    src = open(os.path.join(SCENES, f), encoding='utf-8', errors='replace').read()
    for m in READ.finditer(src):
        total += 1
        n = m.group(1)
        if n.startswith('STUDIO_'):
            continue
        if n in SC._AMBIENT or SC._interpreterish(n):
            ln = src[:m.start()].count('\n') + 1
            clashes.append('scenes/%s:%d reads %s, which is process-surroundings and is kept out of the cut key'
                           % (f, ln, n))

print('scanned %d scene file(s), %d literal env read(s)' % (files, total))
for c in clashes:
    print('CLASH %s' % c)
# THE COUNT IS PART OF THE CHECK: a scan that reads no files passes vacuously, which is the same false green as a pin whose
# assertions never executed.
ok = files > 10 and total > 100 and not clashes
print('AMBIENT CLASH %s' % ('PASS - no scene reads a process-surroundings name' if ok
                            else 'FAIL - %d clash(es), or the scan itself saw nothing' % len(clashes)))
raise SystemExit(0 if ok else 1)
