"""Resolve a MESH VARIANT from exactly one named environment variable, and refuse the renderer's knob prefix.

A variant is an input to the MESH. TEST_VARIANT=blue changes how many points a scene builds - measured on
scenes/shade1_test_tube.py, 16 points at raw against 6505 at blue. A STUDIO_* variable is a RENDERER KNOB: the render path
reads it and every cache key globs it. Those are two different namespaces, and the boundary has to be EXPLICIT, because a
variant expressed as a STUDIO_* variable is a mesh input that the variant path does not read: the scene renders its
default while the key moves, and the picture is of something nobody asked for.

So this module is the one place a variant is read:

    from variant1 import resolve
    V_ = resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'))

Each rule has a test in core/test_variant1.py that can FAIL, which is the only kind worth writing:
  1. ONE NAME. resolve() reads the name it is given and nothing else. A STUDIO_-prefixed twin (STUDIO_VARIANT,
     STUDIO_TEST_VARIANT) is NOT read; if one is set it is named on stderr as ignored, with both values, so the mistake is
     visible instead of silent. Reading the twin to report it does put that name in the cache's cut key, which is the
     behaviour wanted: a build under a mistaken twin moves once and says why, rather than serving a mesh nobody can explain.
  2. A STUDIO_ NAME IS REFUSED. resolve('STUDIO_TEST_VARIANT') raises. The renderer's prefix is not a place to put a mesh
     input, and a resolver that quietly accepted it would put the variant where the mesh path never looks.
  3. A VALUE OUTSIDE THE DECLARED SET IS REFUSED, naming the value and the set. A typo ('blu') must not render as if it had
     asked for the default - that is the same silent-default failure one level down.
"""
import os, sys

KNOB_PREFIX = 'STUDIO_'
TWINS = ('STUDIO_VARIANT',)


def resolve(name='TEST_VARIANT', default='raw', allowed=None, environ=None, stream=None):
    """The variant for `name`: exactly that variable, or `default`. Raises on a STUDIO_ name and on a value outside
    `allowed`. `environ` and `stream` exist so a test can set up its own world instead of the process's."""
    env = os.environ if environ is None else environ
    out = sys.stderr if stream is None else stream
    if not isinstance(name, str) or not name:
        raise ValueError('variant1.resolve: a variant needs ONE explicit variable name, got %r' % (name,))
    if name.startswith(KNOB_PREFIX):
        raise ValueError(
            'variant1.resolve: %r is a RENDERER KNOB, not a mesh variant. A variant named %s is read by the render path '
            'and by every cache key, and NOT by the mesh path - so a scene asked for this way renders its default while '
            'the key moves. Name the variant without the %s prefix (e.g. TEST_VARIANT) and pass it here.'
            % (name, name, KNOB_PREFIX))
    value = env.get(name, default)
    if allowed is not None and value not in allowed:
        raise ValueError('variant1.resolve: %s=%r is not one of %s. A value outside the declared set would render as a '
                         'silent third thing; refusing it names the value and the set.' % (name, value, tuple(allowed)))
    # THE TWIN IS REPORTED, NOT USED. A STUDIO_-prefixed near-miss is the mistake this module exists to make loud.
    twins = [KNOB_PREFIX + name] + [t for t in TWINS if t != KNOB_PREFIX + name]
    for t in twins:
        if t in env:
            print('variant1: IGNORED %s=%r - a %s variable is a renderer knob, not a mesh variant; %s=%r is what this '
                  'build uses' % (t, env[t], KNOB_PREFIX, name, value), file=out, flush=True)
    return value
