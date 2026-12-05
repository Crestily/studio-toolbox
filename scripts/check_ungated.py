"""Print every commit on this branch that was never gated, from ungated_commits.json. Exit 1 if any is listed.

A machine reads this so nobody has to read a log paragraph to know which commits were checked. It answers one question:
is there a commit on this branch whose provenance is NOT a gate run? Today the answer is yes, and the entries name them.
"""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fn = os.path.join(ROOT, 'ungated_commits.json')
doc = json.load(open(fn))
rows = doc.get('ungated', [])
print('ungated commits on this branch: %d' % len(rows))
for r in rows:
    ok = subprocess.call(['git', '-C', ROOT, 'cat-file', '-e', r['commit'] + '^{commit}'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    print('  %s  %s  %s%s' % (r['short'], r['date'], 'present' if ok else 'MISSING FROM HISTORY',
                              '' if r.get('cleared_by') is None else '  cleared by %s' % r['cleared_by']))
    print('      %s' % r['content'])
sys.exit(1 if any(r.get('cleared_by') is None for r in rows) else 0)
