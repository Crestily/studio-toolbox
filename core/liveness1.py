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
  rejected        at least two values built and some raised: the comparison is valid, the errors are a note
  untested        FEWER THAN TWO values built, so there is nothing to compare. A perturbation test cannot prove liveness for a
                  parameter that is validated: "the builder refused every alternate value" is NOT "I tested this" - it is
                  "I could not test this", and it gets its own state. The chair's WALL and FADE are here, not in rejected.
                  Prove those the other way, with static_check() below.
  live            moved the hash at least once with no error

COVERAGE IS PRINTED, ALWAYS. A scan that finds nothing because it had nothing to look at must never report clean:
  coverage: 14 constants declared, 12 tested, 2 untested, 3 dead, 9 live
and a scene with no module-level constants says so as NOT EXAMINED rather than as a clean result. The ALL_CAPS convention is a
coverage gap, not a guarantee: chair_timber keeps its numbers in a dict, so the scan never looked at it.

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
        ok = [h for h in hashes if not h.startswith('ERROR')]
        changed = len(set(ok)) > 1
        untested = len(ok) < 2        # fewer than two values built: there is nothing to compare, so nothing was tested
        out[name] = dict(changed=changed, values=values, hashes=hashes, errors=errs, untested=untested)
        if verbose:
            print('%-28s %-8s %s' % (name, 'LIVE' if changed else 'DEAD',
                                     ' '.join('%s->%s' % (v, h) for v, h in zip(values, hashes))))
    part = dict(dead_geometry=[], non_geometry=[], rejected=[], untested=[], live=[])
    for n, r in out.items():
        if r['untested']:
            part['untested'].append(n)
        elif r['errors']:
            part['rejected'].append(n)
        elif not r['changed']:
            part['non_geometry' if _is_non_geometry(n, non_geometry) else 'dead_geometry'].append(n)
        else:
            part['live'].append(n)
    if verbose:
        print('DEAD GEOMETRY PARAMETERS (%d): %s' % (len(part['dead_geometry']), ', '.join(part['dead_geometry']) or 'none'))
        print('non-geometry, declared in the scene allowlist (%d): %s' % (len(part['non_geometry']), ', '.join(part['non_geometry']) or 'none'))
        if part['rejected']:
            print('REJECTED at some test values, partial evidence only (%d): %s' % (len(part['rejected']), ', '.join(part['rejected'])))
        if part['untested']:
            print('UNTESTED - fewer than two values built, so perturbation proved nothing (%d): %s - use static_check()'
                  % (len(part['untested']), ', '.join(part['untested'])))
    out['partition'] = part
    out['coverage'] = dict(declared=len(out) - 1, tested=len(out) - 1 - len(part['untested']),
                           untested=len(part['untested']), dead=len(part['dead_geometry']),
                           live=len(part['live']), non_geometry=len(part['non_geometry']), examined=True)
    if verbose:
        c = out['coverage']
        print('coverage: %d constants declared, %d tested, %d untested, %d dead, %d live'
              % (c['declared'], c['tested'], c['untested'], c['dead'], c['live']))
    return out


def static_reads(mod, builder='mesh'):
    """Names the builder actually READS, from the module's source. Works for a parameter that is validated (so every
    perturbation raises) and for one that is simply never mentioned."""
    import ast
    try:
        src = open(mod.__file__).read()
    except Exception:
        return set()
    tree = ast.parse(src)
    fns = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    seen, todo, names = set(), [builder], set()
    while todo:
        fn = todo.pop()
        if fn in seen or fn not in fns:
            continue
        seen.add(fn)
        for node in ast.walk(fns[fn]):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                names.add(node.id)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                todo.append(node.func.id)
    return names


def static_check(mod, builder='mesh', skip=(), non_geometry=()):
    """Declared constants that the builder never READS: the instrument for parameters perturbation cannot test.

    Returns dict(declared, read, never_read, non_geometry). `never_read` is the find - a declared number nothing reads is dead
    by pathway, and varying it will never show that, because the builder either ignores it or refuses the variation.
    """
    consts = {k for k, v in vars(mod).items()
              if k.isupper() and isinstance(v, (int, float)) and not isinstance(v, bool) and k not in skip}
    reads = static_reads(mod, builder)
    allow = set(non_geometry) | set(getattr(mod, 'NON_GEOMETRY', ()) or ())
    return dict(declared=sorted(consts), read=sorted(consts & reads),
                never_read=sorted(consts - reads - allow), non_geometry=sorted(consts & allow))


TAXONOMY = ('dead_by_pathway', 'dead_in_fact', 'live', 'non_deterministic', 'connected_unproven')


def taxonomy(mod, builder='mesh', values=None, skip=()):
    """The 2x2, crossed with what the builder actually reads. Every cell is a different verdict:

      not read, output does not move  -> DEAD BY PATHWAY. Nothing can make it live.
      read,     output does not move  -> DEAD IN FACT. The value is read and then discarded downstream.
      read,     output moves          -> LIVE.
      not read, output moves          -> NON-DETERMINISTIC BUILD. The perturbation is measuring something that is not the
                                         parameter. That is its own fault, not a pass - a parameter that looks live and is
                                         connected to nothing. The finding is the build, not the parameter.

    A validated parameter (fewer than two values built) is CONNECTED, UNPROVEN when the builder reads it: read and connected,
    unprovable by perturbation. It must never drift into live.
    """
    pert = scan_module(mod, builder=builder, values=values, skip=skip, verbose=False)
    stat = static_check(mod, builder=builder, skip=skip)
    reads = set(stat['read'])
    out = {}
    for name in stat['declared']:
        r = pert.get(name)
        if r is None:
            out[name] = 'untested'
            continue
        if r['untested']:
            out[name] = 'connected_unproven' if name in reads else 'untested'
        elif r['changed']:
            out[name] = 'live' if name in reads else 'non_deterministic'
        else:
            out[name] = 'dead_in_fact' if name in reads else 'dead_by_pathway'
    return dict(states=out, static=stat, perturbation=pert.get('partition'),
                counts={k: sum(1 for v in out.values() if v == k) for k in TAXONOMY + ('untested',)})


def scan_many(mods, builder='mesh', verbose=True):
    """Scan several scene modules and report the SCENE-level coverage: how many could be examined at all."""
    results, not_examined = {}, []
    for mod in mods:
        r = scan_module(mod, builder=builder, verbose=verbose)
        results[getattr(mod, '__name__', str(mod))] = r
        if not r.get('coverage', {}).get('tested'):
            not_examined.append(getattr(mod, '__name__', str(mod)))
    if verbose:
        print('SCENE COVERAGE: %d scanned, %d with a usable scan, %d NOT EXAMINED (%s)'
              % (len(mods), len(mods) - len(not_examined), len(not_examined), ', '.join(not_examined) or 'none'))
    return dict(results=results, not_examined=not_examined)


def scan_module(mod, builder='mesh', skip=(), values=None, hashfn=None, verbose=True):
    """Run check() over every module-level numeric constant of a scene module (ALL_CAPS names). The builder is
    looked up on the module (default `mesh`) and must read the constants off the module. Constants are restored
    afterwards. Import the scene module yourself first - scenes often render on import, and that is your call."""
    consts = {k: v for k, v in vars(mod).items()
              if k.isupper() and isinstance(v, (int, float)) and not isinstance(v, bool) and k not in skip}
    if not consts:
        print('liveness: NOT EXAMINED - %r has no module-level numeric constants (the ALL_CAPS convention is a coverage gap, '
              'not a clean result)' % getattr(mod, '__name__', mod))
        return dict(partition=dict(dead_geometry=[], non_geometry=[], rejected=[], untested=[], live=[]),
                    coverage=dict(declared=0, tested=0, untested=0, dead=0, live=0, non_geometry=0, examined=False))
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
