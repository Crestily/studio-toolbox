"""Pinned: EVERY DECLARING SITE IS IN THE ROUTE REGISTRY, and a row that claims two routes is backed by source that runs the second one.

This replaces an assertion about an ABSENCE. core/test_declared_wall_field.py used to be able to say only that the chain prints
'NOT RUN' when a scene passes no field; a pin that asserts the gap exists stops watching the day the gap closes. This one reads the
scenes: a site that passes field= must be registered as two-routes, a site that does not must be registered as one-route WITH A REASON,
and a site that is in neither state fails by file name. The registry's counts are the state of the thing, printed on every run.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REG = os.environ.get('ROUTE_REGISTRY') or os.path.join(ROOT, 'scripts', 'route_registry.txt')
SCAN = [os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'scenes')]
SKIP = {'declared_wall_check.py'}
ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


def sites():
    """Non-comment call sites of the wall chain: declared_vs_measured( and a .check( on the declared_wall_check module alias."""
    out = {}
    for d in SCAN:
        for fn in sorted(os.listdir(d)):
            if not fn.endswith('.py') or fn.startswith('test_') or fn in SKIP:
                continue
            path = os.path.join(d, fn)
            txt = open(path, errors='replace').read()
            alias = re.findall(r'declared_wall_check\s+as\s+(\w+)', txt)
            pat = [r'declared_vs_measured\(']
            if alias:
                pat.append(r'\b%s\.check\(' % re.escape(alias[0]))
            hits = []
            for i, line in enumerate(txt.splitlines(), 1):
                code = line.split('#', 1)[0]
                if any(re.search(p, code) for p in pat) and 'def ' not in code:
                    hits.append((i, code))
            if hits:
                out[os.path.relpath(path, ROOT)] = (hits, txt)
    return out


def passes_field(txt, hits):
    """Does any call site pass field= a real name? Reads the statement from the call line to the line that balances its parentheses
    (strings are not parsed, so a ')' inside a quoted label is skipped by matching only the keyword and a name after it)."""
    L = txt.splitlines()
    for i, _ in hits:
        stmt = ' '.join(l.split('#', 1)[0] for l in L[i - 1:i + 6])
        if re.search(r'\bfield\s*=\s*[A-Za-z_]', stmt) and not re.search(r'\bfield\s*=\s*None', stmt):
            return True
    return 'field_route(' in txt


def rows():
    out = []
    for line in open(REG):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        c = [x.strip() for x in line.rstrip('\n').split(' | ')]
        out.append(c)
    return out


R = rows()
chk('every row has 8 columns', all(len(r) == 8 for r in R), str([len(r) for r in R if len(r) != 8]))
R = [r for r in R if len(r) == 8]
chk('status is one of two-routes / one-route / none-named', all(r[6] in ('two-routes', 'one-route', 'none-named') for r in R),
    str([r[6] for r in R if r[6] not in ('two-routes', 'one-route', 'none-named')]))
chk('the fault-class column is YES / NO / N-A', all(r[5] in ('YES', 'NO', 'N-A') for r in R))
S = sites()
by_file = {}
for r in R:
    by_file.setdefault(r[0], []).append(r)

for f, (hits, txt) in S.items():
    chk('%s: %d declaring site(s) in source, %d registry row(s)' % (f, len(hits), len(by_file.get(f, []))),
        len(by_file.get(f, [])) == len(hits), 'a site with no row is a number entering a verdict with nobody having said how many routes')
for f in by_file:
    if f != '-':
        chk('%s: registry row names a file that still has a declaring site' % f, f in S, 'a stale row reads as coverage that is gone')

for r in R:
    f, num, status, reason = r[0], r[1], r[6], r[7]
    if status == 'two-routes':
        wired = passes_field(S[f][1], S[f][0]) if f in S else False
        chk('%s / %s: registered TWO routes and the source passes a field' % (f, num), wired,
            'a two-route claim whose source does not run the second route is a false green with a table behind it')
    else:
        chk('%s / %s: registered %s with a reason in the row' % (f, num, status), len(reason) >= 40, reason[:60])
        if f in S:
            passes = passes_field(S[f][1], S[f][0])
            chk('%s / %s: registered one route and the source does not already run a field route' % (f, num), not passes,
                'the row is stale: the second route arrived and the table still says one')
    if status == 'two-routes':
        chk('%s / %s: a two-route row says whether its field is the one the fault class lives on' % (f, num), r[5] in ('YES', 'NO'))

n2 = sum(1 for r in R if r[6] == 'two-routes'); n1 = sum(1 for r in R if r[6] == 'one-route'); n0 = sum(1 for r in R if r[6] == 'none-named')
n2yes = sum(1 for r in R if r[6] == 'two-routes' and r[5] == 'YES')
print('REGISTRY COUNTS: %d verdict numbers registered: %d with two routes (%d of them on the field the fault class lives on), %d with one '
      'route, %d with none named. Only registered numbers are counted: the universe is NOT enumerated.' % (len(R), n2, n2yes, n1, n0))
print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
