"""liveness1: a declared parameter that cannot move the output is not connected, and it looks exactly like a
parameter that is connected with a small effect. Nobody finds it by looking; a machine finds it in two builds.

Measured case (tree agent): the taper was written to the first stem BRANCH while the measured axis came from the
stem system, so LEADER_TIP_FRAC 0.0164 and 0.05 changed the taper's own print from 0.012 to 0.037 m and left the
measured axis IDENTICAL at every height. Two settings, same numbers.

  check(build, params, hashfn=None)      -> dict(name -> dict(changed, values, hashes))
      build(**overrides) returns geometry: (V, F), a V array, or anything hashfn accepts.
      params: dict name -> [value_a, value_b, ...] (at least two). Each parameter is varied on its own.
  scan_module(mod, builder='mesh', ...)  -> same, over a scene module's module-level numeric constants

A parameter whose hash does not change is DEAD: print it and fix the wiring, or delete the declaration. Do not
tune it - the model is not insensitive to it, the number is simply not reaching the geometry.

THREE-WAY PARTITION, because a dead list nobody reads is worse than none. Every scene has view, caption and style
constants that legitimately do not touch geometry; if they are mixed in with the real finds, the real finds die
with them:
  dead_geometry   ALL_CAPS numeric parameters that do not move the hash - the find, named individually
  non_geometry    names listed in the scene's own NON_GEOMETRY allowlist, and NOTHING ELSE. There is no prefix
                  rule: a name-based classifier is exactly the kind of guess this module exists to catch - WIDTH_MM
                  is geometry in some scenes and WIDTH_PX is a render constant, and a prefix rule would file the
                  first as non-geometry and keep it out of the dead list, a false negative in the one list that is
                  supposed to be the find. Unknown means geometry: it is reported as dead, and a person triages.
  rejected        a value the builder raised on: not evidence either way, never counted as LIVE
  live            moved the hash at least once with no error

LIMIT, stated so a clean scan is not over-read: this catches a parameter that does nothing at ANY value. It does
NOT catch a parameter that is connected but is not the controlling one - the face agent's lead taper changed its
own print while the measured axis stayed fixed. That fault has no automatic test; only a measurement of the thing
you actually care about catches it.
"""
import hashlib
import numpy as np


def default_hash(geom):
    """Hash of a mesh (V, F), a V array, or any numpy array: content, rounded, so float noise cannot fake liveness."""
    if isinstance(geom, (tuple, list)) and len(geom) == 2:
        V, F = np.asarray(geom[0], float), np.asarray(geom[1])
        return hashlib.sha256(np.round(V, 9).tobytes() + np.asarray(F, np.int32).tobytes()).hexdigest()[:12]
    return hashlib.sha256(np.round(np.asarray(geom, float), 9).tobytes()).hexdigest()[:12]


def _is_non_geometry(name, allow=()):
    """Allowlist only. No naming convention: unknown means geometry, so it is reported."""
    return name in set(allow)


def check(build, params, hashfn=None, base=None, non_geometry=(), verbose=True):
    """Vary each declared parameter on its own and report which ones leave the output hash unchanged."""
    hashfn = hashfn or default_hash
    base = dict(base or {})
    out = {}
    for name, values in params.items():
        values = list(values)
        if len(values) < 2:
            raise ValueError('liveness: parameter %r needs at least two values' % name)
        hashes, errs = [], []
        for v in values:
            try:
                hashes.append(hashfn(build(**dict(base, **{name: v}))))
            except Exception as e:                     # a value the builder rejects is not evidence of liveness
                hashes.append('ERROR:%s' % type(e).__name__); errs.append(str(e)[:80])
        changed = len(set(h for h in hashes if not h.startswith('ERROR'))) > 1
        out[name] = dict(changed=changed, values=values, hashes=hashes, errors=errs)
        if verbose:
            print('%-28s %-8s %s' % (name, 'LIVE' if changed else 'DEAD',
                                     ' '.join('%s->%s' % (v, h) for v, h in zip(values, hashes))))
    part = dict(dead_geometry=[], non_geometry=[], rejected=[], live=[])
    for n, r in out.items():
        if r['errors']:
            part['rejected'].append(n)
        elif not r['changed']:
            part['non_geometry' if _is_non_geometry(n, non_geometry) else 'dead_geometry'].append(n)
        else:
            part['live'].append(n)
    if verbose:
        print('DEAD GEOMETRY PARAMETERS (%d): %s' % (len(part['dead_geometry']), ', '.join(part['dead_geometry']) or 'none'))
        print('non-geometry, declared in the scene allowlist (%d): %s' % (len(part['non_geometry']), ', '.join(part['non_geometry']) or 'none'))
        if part['rejected']:
            print('REJECTED at a test value, not evidence either way (%d): %s' % (len(part['rejected']), ', '.join(part['rejected'])))
    out['partition'] = part
    return out


def scan_module(mod, builder='mesh', skip=(), values=None, hashfn=None, verbose=True):
    """Run check() over every module-level numeric constant of a scene module (ALL_CAPS names). The builder is
    looked up on the module (default `mesh`) and must read the constants off the module. Constants are restored
    afterwards. Import the scene module yourself first - scenes often render on import, and that is your call."""
    consts = {k: v for k, v in vars(mod).items()
              if k.isupper() and isinstance(v, (int, float)) and not isinstance(v, bool) and k not in skip}
    if not consts:
        print('liveness: no module-level numeric constants found in %r' % getattr(mod, '__name__', mod))
        return {}
    fn = getattr(mod, builder)
    saved = {k: consts[k] for k in consts}
    params = {}
    for k, v in consts.items():
        if values and k in values:
            params[k] = values[k]
        else:
            alt = v * 1.37 if v else 0.37
            params[k] = [v, alt]
    def build(**over):
        for k, v in saved.items():
            setattr(mod, k, over.get(k, v))
        return fn()
    allow = tuple(getattr(mod, 'NON_GEOMETRY', ()) or ())
    try:
        return check(build, params, hashfn=hashfn, non_geometry=allow, verbose=verbose)
    finally:
        for k, v in saved.items():
            setattr(mod, k, v)
