"""Provenance must be mechanical: it has to refuse a dirty tree, not warn about one."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import provenance as prov

c, dirty = prov.git_state()
assert len(c) == 40 and all(ch in '0123456789abcdef' for ch in c), 'git_state must return a full commit hash, got %r' % c
assert isinstance(dirty, list), 'dirty must be a list of tracked paths'
s = prov.stamp()
assert s['core_commit'] and isinstance(s['tree_dirty'], bool) and s['stamp_utc'].endswith('Z'), s
print('git_state: commit %s, dirty %d tracked path(s)' % (c[:7], len(dirty)))
print('stamp:', s)
if dirty:
    try:
        prov.require_clean('test')
    except RuntimeError as e:
        print('require_clean refused a dirty tree as it must:', str(e)[:80], '...')
    else:
        raise SystemExit('FAIL: require_clean did not refuse a dirty tree')
else:
    assert prov.require_clean('test') == c[:7]
    print('require_clean returned %s on a clean tree' % c[:7])
print('PASS')
