"""PIN: the NOT RUN ARM, in the shared place, so a pin asks a question instead of reimplementing the branch.

Why: the first pin to get the treatment (tools/studio_inspect/test_jointpin.py) carried its own copy of the question, the two
printed lines and the exit code, and the second pin that needed it (tools/studio_inspect/test_selfcontained.py) did not have
it and went RED on a box with no renderer. A branch each pin reimplements is a branch each pin gets subtly wrong.

What is asserted here:
  1. the exit code is 6, and scripts/pins.py really reads 6 as not_run (the two definitions agree, driven, not assumed)
  2. missing() answers with the FIRST reason this box cannot supply a capability, and None when it can
  3. an unknown capability is a KeyError, not a None: a typo must never read as 'present'
  4. THE SAFETY PROPERTY, which is why NOT RUN is allowed to exist at all: the renderer probe answers AVAILABILITY only. A
     Chrome binary that exists and cannot render (/bin/false) reads as PRESENT, so the pin runs and goes red on its own
     evidence. A probe that tried the work would turn a broken box into a box that 'could not run'
  5. not_run() prints the reason verbatim behind the one prefix and returns 6, and it cannot be reached without a reason
  6. no registered pin reimplements the arm: every pin file that prints a NOT RUN line imports notrun, with one documented
     exception (core/test_pin_notrun.py, which exists to assert how the GATE reads those words)
"""
import os, sys, io, contextlib, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import notrun

_ok = True


def chk(name, cond, extra=''):
    global _ok
    _ok = _ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % (extra,)) if extra else ''))
    return bool(cond)


def load_pins():
    """scripts/pins.py, loaded without running it: the gate's own status_for() is the other half of the exit-code contract."""
    spec = importlib.util.spec_from_file_location('_pins_for_the_arm', os.path.join(ROOT, 'scripts', 'pins.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


print('== 1. one exit code, and the gate agrees with it ==')
chk('the arm exits 6', notrun.RC == 6, str(notrun.RC))
_P = load_pins()
chk('scripts/pins.py reads 6 as not_run (driven, not assumed)', _P.status_for(6, False) == 'not_run', _P.status_for(6, False))
chk('and 6 is not 7: the harness killed-bound stays red', _P.status_for(7, False) == 'red' and _P.status_for(1, False) == 'red')

print('== 2. missing() answers with the first reason, or None ==')
notrun.probe('_present', lambda: None)
notrun.probe('_absent', lambda: 'the box has no widget (simulated)')
chk('a capability the box has answers None', notrun.missing('_present') is None)
chk('a capability the box lacks answers with its reason', notrun.missing('_absent') == 'the box has no widget (simulated)')
chk('several capabilities answer with the FIRST that is missing',
    notrun.missing('_present', '_absent') == 'the box has no widget (simulated)')

print('== 3. an unknown capability is an error, never a pass ==')
try:
    notrun.missing('_typo_the_box_does_not_have'); k = None
except KeyError as e:
    k = str(e)
chk('a capability name nobody registered raises KeyError', k is not None, (k or '')[:70])

print('== 4. the safety property: availability only, so a broken box still goes red ==')
_saved = os.environ.get('STUDIO_CHROME')
os.environ['STUDIO_CHROME'] = '/bin/false'
try:
    r = notrun.missing('renderer')
finally:
    if _saved is None: os.environ.pop('STUDIO_CHROME', None)
    else: os.environ['STUDIO_CHROME'] = _saved
# ONE SITE, TWO BRANCHES INSIDE THE CONDITION - not two chk calls in two branches, which can never both execute on one box and
# is the same fault as a check that never ran, written differently (the gate refused the first version of this pin for exactly
# that: 1 of 14 sites never ran). With playwright installed the probe must answer PRESENT for a binary that exists and cannot
# render; without playwright it stops one step earlier and must name the package. Only the first case can observe the property
# that matters, and on a box that cannot reach it this line says so rather than going quiet.
_has_pw = importlib.util.find_spec('playwright') is not None
chk('the renderer probe answers AVAILABILITY only: a Chrome binary that exists and cannot render reads as PRESENT (so the pin '
    'runs and goes red), and a missing playwright reads as missing - never as a box that could not run',
    (r is None) if _has_pw else (r is not None and 'playwright' in r),
    ('broken binary /bin/false read as %r' % (r,)) if _has_pw else ('no playwright here; the probe named %r' % ((r or '')[:60],)))

print('== 5. the arm prints the reason verbatim behind one prefix and returns 6 ==')
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rc = notrun.not_run('the box has no widget (simulated)', 'a widget')
out = buf.getvalue()
chk('the return value is the not-run code', rc == 6, str(rc))
chk('the reason is printed verbatim behind the one prefix',
    'NOT RUN: the box has no widget (simulated)' in out.replace('\r\n', '\n'),
    repr(out.splitlines()[0] if out.splitlines() else ''))
chk('it says what the pin would have needed, in the same words for every pin',
    'this pin needs a widget' in out and 'nothing here is proven and nothing here is broken' in out,
    out.splitlines()[-1][:80] if out.splitlines() else '')
try:
    notrun.not_run(); nor = None
except TypeError:
    nor = 'TypeError'
chk('it cannot be called without a reason, so "NOT RUN" can never be printed as a bare status', nor is not None)

print('== 6. no registered pin reimplements the arm ==')
allow = {'core/test_pin_notrun.py'}
own = []
for line in open(os.path.join(ROOT, 'scripts', 'pins.txt')):
    line = line.strip()
    if not line or line.startswith('#'): continue
    rel = line.split()[0]
    fp = os.path.join(ROOT, rel)
    if not os.path.isfile(fp): continue
    src = open(fp, encoding='utf-8', errors='replace').read()
    # "prints a NOT RUN line" is the literal print, not the words in a comment or an assertion about the gate's parsing
    prints_arm = ("print('NOT RUN" in src) or ('print("NOT RUN' in src)
    if prints_arm and 'import notrun' not in src and rel not in allow:
        own.append(rel)
chk('every pin that prints a NOT RUN line imports the arm instead of copying it', own == [], ', '.join(own) or 'none')

print('ALL OK' if _ok else 'FAIL')
sys.exit(0 if _ok else 1)
