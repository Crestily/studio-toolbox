"""PIN: the gate's THIRD status. A pin that cannot run on this box is neither green nor red.

Why this exists: test_jointpin.py needs a renderer, and on a box without one it used to die inside run.py with a missing-package
error, which the gate read as RED. That made a full-scope run impossible on any box short one package, and a red everybody expects
is a gate everybody pushes through. The other way out - reading it as green - is worse: uninstalling a package would pass a gate.
So exit 6 means NOT RUN: counted, named, and never the word ALL OK.

Everything here is observed on any box, because the not-run branch is reached through the pin's own STUDIO_PIN_FORCE_NORENDER
lever rather than by the box happening to lack a renderer. A branch that only runs on somebody else's machine is a sentence.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import pins

ok = True
def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % (extra,)) if extra else ''))

chk('1 exit 6 is the third status, not_run', pins.status_for(6, []) == 'not_run', pins.status_for(6, []))
chk('1 exit 0 is green, 1 and 7 are red - 7 is the killed bound and must never read as not_run',
    [pins.status_for(x, []) for x in (0, 1, 7)] == ['green', 'red', 'red'],
    [pins.status_for(x, []) for x in (0, 1, 7)])
chk('1 a malformed verdict line still makes exit 0 red', pins.status_for(0, ['VERDICT x ARM UNSTATED']) == 'red')
chk('2 the reason is the pin\'s own words, taken verbatim from a NOT RUN: line',
    pins.notrun_reason('noise\nNOT RUN: no renderer here\nASSERTIONS EXECUTED: 0') == 'no renderer here',
    pins.notrun_reason('noise\nNOT RUN: no renderer here\nASSERTIONS EXECUTED: 0'))
chk('2 a pin that says nothing gets no invented reason', pins.notrun_reason('ALL OK') == '')
_b = pins.box_id()
chk('3 the verdict names the box it ran on', 'nproc' in _b and 'py' in _b and len(_b) > 12, _b)

# THE WHOLE CHAIN, through the gate's own runner and the real pin: pinrun -> exit 6 -> status_for -> notrun_reason.
_saved = os.environ.get('STUDIO_PIN_FORCE_NORENDER')
os.environ['STUDIO_PIN_FORCE_NORENDER'] = '1'
try:
    r = pins.run_pin('tools/studio_inspect/test_jointpin.py')
finally:
    if _saved is None: os.environ.pop('STUDIO_PIN_FORCE_NORENDER', None)
    else: os.environ['STUDIO_PIN_FORCE_NORENDER'] = _saved
chk('4 a pin that exits 6 reads not_run through run_pin', r.get('status') == 'not_run', r.get('status'))
chk('4 and it carries the reason the pin printed, not a generic one',
    'playwright' in (r.get('notrun') or '').lower() and 'chrome' in (r.get('notrun') or '').lower(), r.get('notrun'))
chk('4 it is NOT a regression and NOT broken: neither list may hold it',
    r.get('status') != 'red' and not any('NEVER RAN' in q or 'ZERO check sites' in q for q in (r.get('problems') or [])),
    (r.get('status'), (r.get('problems') or [])[:2]))

# 5. THE VERDICT WORD, which is the whole point: over a set that contains a pin that did not run, the gate must not say ALL OK.
import io, contextlib
_saved2 = os.environ.get('STUDIO_PIN_FORCE_NORENDER')
os.environ['STUDIO_PIN_FORCE_NORENDER'] = '1'
_real_set = pins.gate_set
pins.gate_set = lambda: ['tools/studio_inspect/test_jointpin.py']
_buf = io.StringIO()
try:
    with contextlib.redirect_stdout(_buf), contextlib.redirect_stderr(io.StringIO()):
        _rc = pins.main(['--check', '--scope', 'origin/main'])
finally:
    pins.gate_set = _real_set
    if _saved2 is None: os.environ.pop('STUDIO_PIN_FORCE_NORENDER', None)
    else: os.environ['STUDIO_PIN_FORCE_NORENDER'] = _saved2
_out = _buf.getvalue()
chk('5 the verdict over a set with a pin that did not run reads PASS ON WHAT RAN, 1 NOT RUN',
    'PASS ON WHAT RAN, 1 NOT RUN' in _out and 'tools/studio_inspect/test_jointpin.py' in _out.split('PASS ON WHAT RAN')[1][:120], _out.strip().splitlines()[-4:])
chk('5 and it never says ALL OK while something did not run', 'ALL OK' not in _out)
chk('5 the reason is printed on the verdict, not only on the pin\'s own line',
    'NOT RUN tools/studio_inspect/test_jointpin.py: ' in _out and 'playwright' in _out.lower())
chk('5 the verdict names the box', 'BOX ' in _out and 'nproc' in _out)
chk('5 NOT RUN does not refuse the push: the gate exits 0', _rc == 0, _rc)

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
