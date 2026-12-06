"""THE NOT RUN ARM, IN ONE PLACE: what a pin says when the BOX cannot give it what it needs.

A pin that goes red because the box has no renderer has proven nothing and broken nothing. Tonight that red stopped three
lanes, and the cost was not the missing package - it was that the gate could not say "this was not measured here". So exit 6
is NOT RUN: a third status, neither green nor red (scripts/pins.py status_for()).

WHY THIS MODULE EXISTS AT ALL. The first pin to get the treatment carried its own copy of the branch: the question, the two
printed lines, the exit code. A branch each pin reimplements is a branch each pin gets subtly wrong, and the second pin to
need it (tools/studio_inspect/test_selfcontained.py) did not have it and went red. A pin now asks a question and gets an
answer:

    sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
    import notrun
    miss = notrun.missing('renderer')
    if miss:
        sys.exit(notrun.not_run(miss, 'a renderer for the real viewer page'))

and for a question the tool itself owns (the tool's own refusal message is the authoritative one):

    miss = sheets.renderer_missing()
    if miss:
        sys.exit(notrun.not_run(miss, 'a renderer'))

THE ONE RULE THIS MODULE ENFORCES: it answers about AVAILABILITY ONLY - a package that can be imported, a binary that
exists - and never about whether the thing WORKED. That is what keeps NOT RUN hard to reach. A capability that is present
and broken must go RED, and the standing proof is STUDIO_CHROME=/bin/false: the binary exists, so missing('renderer') is
None, the pin runs, and it fails on its own evidence. Every probe here must stay an availability question; a probe that
tried the work would turn a broken box into a box that "could not run", which is the exact hiding place this status must
not become.
"""
import importlib.util, os

RC = 6                  # scripts/pins.py status_for() reads this number as 'not_run'. NOT 7: 7 is the harness's killed
                        # bound, which is recorded as a FLOOR and would poison the plan with a price the box invented.
PREFIX = 'NOT RUN: '


def _renderer():
    """playwright importable AND a Chrome binary at STUDIO_CHROME or /usr/bin/google-chrome that EXISTS. Existence, not
    function: a binary that exists and cannot render is a pin that runs and goes red, by design.

    STUDIO_PIN_FORCE_NORENDER=1 forces the missing-playwright answer on a box that renders, by making find_spec lie about
    playwright and nothing else. The lever lives HERE, once, so any pin that asks the arm can have its branch observed: a
    branch nobody has ever taken is a sentence, and this one is the difference between a green here and a red on the kernel
    lane's box."""
    _forced = bool(os.environ.get('STUDIO_PIN_FORCE_NORENDER'))
    _spec = importlib.util.find_spec
    if _forced:
        importlib.util.find_spec = lambda n, *a: None if n == 'playwright' else _spec(n, *a)
    try:
        _pw = importlib.util.find_spec('playwright')
    finally:
        if _forced:
            importlib.util.find_spec = _spec
    if _pw is None:
        return ('python package "playwright" is not installed: it is needed to draw a sheet and to drive the viewer page '
                '(pip install playwright). It also needs Chrome at /usr/bin/google-chrome, or STUDIO_CHROME set to one.')
    chrome = os.environ.get('STUDIO_CHROME') or '/usr/bin/google-chrome'
    if not os.path.exists(chrome):
        return ('Chrome not found at %s: set STUDIO_CHROME to a Chrome/Chromium binary. A binary that exists but cannot '
                'run is NOT this case - it is present, so the pin runs and goes red.' % chrome)
    return None


def _scipy():
    """scipy is a module-level import of the kernel modules (topo, formcheck1, joincheck1), so a pin that reaches one
    cannot run without it - and today dies with an ImportError traceback, which the gate reads as red."""
    if importlib.util.find_spec('scipy') is None:
        return ('python package "scipy" is not installed: the kernel modules import it at module level, so a pin that '
                'reaches one cannot run (pip install scipy).')
    return None


CAPS = {'renderer': _renderer, 'scipy': _scipy}


def probe(name, fn):
    """Register a capability a pin needs that this module does not know about yet. fn() -> reason or None, and it must
    answer AVAILABILITY only."""
    CAPS[name] = fn


def missing(*caps):
    """The first reason this box cannot supply what was asked for, or None when it can. An unknown capability is a
    KeyError and not a None: a typo must never read as 'present'."""
    for c in caps:
        fn = CAPS.get(c)
        if fn is None:
            raise KeyError('notrun.missing does not know the capability %r: register it with notrun.probe(name, fn), '
                           'where fn answers availability only' % (c,))
        r = fn()
        if r:
            return r
    return None


def not_run(reason, what=''):
    """Print the arm and return the exit code. The reason is the box's own words, verbatim, because the gate prints it and
    a paraphrase is what made the first version's reasons unreadable."""
    print(PREFIX + str(reason))
    if what:
        print(PREFIX + 'this pin needs %s, so on a box without it none of its evidence exists. Nothing here was measured, '
                       'so nothing here is proven and nothing here is broken.' % what)
    return RC
