"""ONE reader for the build's declared parameters, and a resolved table printed on every build.

WHY THIS EXISTS. Three controls in one night silently ignored the value they were given: TIP_FORK (overwritten by the
lateral-density law), the renderer's minimum stroke (its radius source was never passed), and PIPE_N (a constant in the
scene while the environment looked like it set it). Each one produced a run that looked like evidence and was not. The
fault is not the three knobs, it is that a build never stated which values it actually used.

So: every build prints the parameters it ran with, and any parameter set in the environment that NO source file reads
stops the build instead of being ignored. The second half is what catches a new knob that was never wired up, which is
the case that a resolved table alone cannot catch.

The check is a static scan of the source text for os.environ.get('KEY' / os.environ['KEY'], so it costs nothing at run
time and it cannot drift from the code the way a hand-maintained list would.
"""
import os
import re
import sys

# The prefixes that belong to the BUILD. Render-only knobs (INSET_*, DENS_*, LEAF_DENS_SCALE) are deliberately not here:
# they are read by the renderer, and a build is not the place to police them.
BUILD_PREFIXES = ('TIP_', 'PIPE_', 'BUMP_', 'PROFILE_', 'TRUNK_', 'ATTR_', 'RIDGE_', 'FLARE_', 'GROUND_',
                  'CLIP_', 'MODE', 'SOCKET_', 'STEP_')

_READ = re.compile(r"os\.environ(?:\.get\(\s*|\[)\s*['\"]([A-Z0-9_]+)['\"]")


def keys_read(paths):
    """Every environment key any of these source files mentions."""
    seen = set()
    for p in paths:
        try:
            with open(p, 'r', encoding='utf-8') as fh:
                seen |= set(_READ.findall(fh.read()))
        except OSError:
            continue
    return seen


def check(paths, prefixes=BUILD_PREFIXES, verbose=True):
    """Raise on a build parameter that is set but never read, then print the resolved table. Returns the table."""
    read = keys_read(paths)
    set_keys = sorted(k for k in os.environ if k.startswith(prefixes))
    unread = [k for k in set_keys if k not in read]
    if unread:
        raise SystemExit(
            'PARAMETER READER: these build parameters are set in the environment but NO source file reads them, so they '
            'would be silently ignored: %s\n'
            'Either wire the key to a code path or remove it from the configuration. A knob that ignores its value is '
            'worse than no knob: it produces runs that look like evidence.' % ', '.join(unread))
    if verbose:
        print('  PARAMETERS RESOLVED (%d set, all read): %s'
              % (len(set_keys), '  '.join('%s=%s' % (k, os.environ[k]) for k in set_keys)))
    return {k: os.environ[k] for k in set_keys}
