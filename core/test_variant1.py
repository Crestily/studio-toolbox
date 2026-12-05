"""Pin for the VARIANT RESOLVER: a STUDIO_-prefixed key must not be readable as a mesh variant.

The fault it exists to stop: a variant is a MESH input (TEST_VARIANT=blue changes scenes/shade1_test_tube.py from 16 points
to 6505), while STUDIO_* is the RENDERER's namespace, read by the render path and globbed by every cache key. A resolver
that accepted or globbed the STUDIO_ prefix would leave the mesh reading its default while the key moved - a scene served
the wrong variant by a key it should not have been able to read, which shows up as a picture nobody can explain.

Every assertion here is written so it FAILS if the resolver starts reading the prefix:
  1. a STUDIO_-prefixed twin set to 'blue' does NOT change the answer (this is the one that goes red if resolve() globs)
  2. the twin is NAMED as ignored, with both values, rather than dropped silently
  3. asking for a STUDIO_ name RAISES instead of returning a value
  4. the control: the plain name DOES change the answer, so 1 is not passing because the resolver ignores everything
  5. a value outside the declared set RAISES, naming the value and the set, instead of rendering a silent default
"""
import io, os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import variant1

ok = True
def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))

# 1 and 2. A STUDIO_-prefixed twin must not be readable as a variant, and must be reported.
buf = io.StringIO()
got = variant1.resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'),
                       environ={'STUDIO_VARIANT': 'blue', 'STUDIO_TEST_VARIANT': 'blue'}, stream=buf)
chk('a STUDIO_-prefixed key is NOT readable as a variant', got == 'raw', 'resolved %r' % got)
chk('...and it is named as IGNORED, with both values, instead of being dropped silently',
    'IGNORED STUDIO_TEST_VARIANT' in buf.getvalue() and 'IGNORED STUDIO_VARIANT' in buf.getvalue()
    and "'blue'" in buf.getvalue() and "'raw'" in buf.getvalue(), buf.getvalue().strip()[:160])

# 3. Asking for a STUDIO_ name raises.
for bad in ('STUDIO_TEST_VARIANT', 'STUDIO_VARIANT'):
    try:
        variant1.resolve(bad, 'raw', environ={'STUDIO_TEST_VARIANT': 'blue'}, stream=io.StringIO())
        chk('resolve(%r) RAISES' % bad, False, 'returned a value')
    except ValueError as e:
        chk('resolve(%r) RAISES, and says the prefix is a renderer knob' % bad,
            'RENDERER KNOB' in str(e) and bad in str(e), str(e).splitlines()[0][:150])

# 4. The control: the plain name is read, so test 1 is not passing because the resolver ignores everything.
chk('control: the plain name IS read', variant1.resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'),
                                                        environ={'TEST_VARIANT': 'blue'}, stream=io.StringIO()) == 'blue')
chk('control: the default applies when nothing is set',
    variant1.resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'), environ={}, stream=io.StringIO()) == 'raw')

# 5. A value outside the declared set raises rather than rendering a silent third thing.
try:
    variant1.resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'), environ={'TEST_VARIANT': 'blu'}, stream=io.StringIO())
    chk('a typo in the variant value RAISES', False, 'returned the default')
except ValueError as e:
    chk('a typo in the variant value RAISES, naming the value and the set',
        "'blu'" in str(e) and "('raw', 'blue')" in str(e), str(e).splitlines()[0][:160])

# 6. The same rules hold against the REAL os.environ, not only a dictionary: this is the path a scene takes.
saved = {k: os.environ.get(k) for k in ('TEST_VARIANT', 'STUDIO_TEST_VARIANT', 'STUDIO_VARIANT')}
for k in saved:
    os.environ.pop(k, None)
os.environ['STUDIO_TEST_VARIANT'] = 'blue'
buf = io.StringIO()
_saved_err, sys.stderr = sys.stderr, buf
try:
    got = variant1.resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'))
finally:
    sys.stderr = _saved_err
chk('through the real os.environ: a STUDIO_-prefixed twin does not reach the variant, and is reported',
    got == 'raw' and 'IGNORED STUDIO_TEST_VARIANT' in buf.getvalue(), 'resolved %r' % got)
for k, v in saved.items():
    if v is None:
        os.environ.pop(k, None)
    else:
        os.environ[k] = v


# 7. ENFORCEMENT, NOT JUST A RESOLVER. A module that reads a variant inline bypasses every rule above, so the tree is
# scanned: outside core/variant1.py and the tests, nothing under core/ or scenes/ may name the variant variable directly.
# A resolver nobody is required to use is a convention, and this one has to be a boundary.
import glob, re
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = ('TEST_VARIANT',)
offenders = []
for d in ('core', 'scenes'):
    for f in sorted(glob.glob(os.path.join(REPO, d, '*.py'))):
        if os.path.basename(f) in ('variant1.py', 'test_variant1.py'):
            continue
        src = open(f).read()
        for n in NAMES:
            if re.search(r"environ\.(get|setdefault)\(\s*['\"]%s['\"]|environ\[\s*['\"]%s['\"]" % (n, n), src):
                offenders.append('%s/%s' % (d, os.path.basename(f)))
chk('no module outside core/variant1.py reads a variant inline', not offenders,
    'offenders: %s' % ', '.join(offenders) if offenders else 'scanned core/ and scenes/')

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
