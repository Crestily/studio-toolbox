"""Pinned: the harness reports a parameter that does not reach the geometry as DEAD, reports a live one as LIVE, and
does not mistake float noise or a builder that rejects a value for liveness. The dead-parameter case is the tree
agent's: two settings, identical output."""
import sys
import numpy as np
sys.path.insert(0, '.')
import liveness1 as L
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

def build(taper=1.0, unused=1.0, height=2.0, **extra):   # view/style constants are accepted and ignored
    n = 24
    z = np.linspace(0, height, n)
    r = taper * (1 - z / height) + 0.1                      # `unused` deliberately not wired to anything
    V = np.stack([r * np.cos(np.linspace(0, 6.28, n)), r * np.sin(np.linspace(0, 6.28, n)), z], 1)
    F = np.array([[i, (i + 1) % n, (i + 2) % n] for i in range(n - 2)])
    return V, F

res = L.check(build, dict(taper=[0.5, 2.0], unused=[1.0, 5.0], height=[2.0, 3.0], VIEW_SCALE=[1.0, 2.0], LABEL_PAD=[0.0, 0.5]), verbose=False)
chk('live parameter reported LIVE', res['taper']['changed'] and res['height']['changed'])
res_a = L.check(build, dict(taper=[0.5, 2.0], unused=[1.0, 5.0], height=[2.0, 3.0], VIEW_SCALE=[1.0, 2.0], LABEL_PAD=[0.0, 0.5]), non_geometry=['VIEW_SCALE', 'LABEL_PAD'], verbose=False)
chk('dead geometry parameter named in the partition, declared constants excluded', res_a['partition']['dead_geometry'] == ['unused'] and sorted(res_a['partition']['non_geometry']) == ['LABEL_PAD', 'VIEW_SCALE'], str(res_a['partition']))
chk('unknown names default to GEOMETRY, never filtered by name', sorted(res['partition']['dead_geometry']) == ['LABEL_PAD', 'VIEW_SCALE', 'unused'], str(res['partition']))
r3 = L.check(build, dict(unused=[1.0, 5.0], VIEW_SCALE=[1.0, 2.0]), non_geometry=['VIEW_SCALE'], verbose=False)
chk('the allowlist is the only way out, and it works', r3['partition']['non_geometry'] == ['VIEW_SCALE'] and r3['partition']['dead_geometry'] == ['unused'], str(r3['partition']))
chk('float noise does not fake liveness', L.default_hash(build(taper=1.0)) == L.default_hash(build(taper=1.0 + 1e-12)))
def rejecting(v=1.0):
    if v > 1.5:
        raise ValueError('out of range')
    return np.zeros((3, 3))
r2 = L.check(rejecting, dict(v=[1.0, 1.0, 2.0]), verbose=False)
chk('rejected is its own bucket, never LIVE', not r2['v']['changed'] and 'v' in r2['partition']['rejected'] and 'v' not in r2['partition']['live'], str(r2['partition']))

# --- a validated parameter is UNTESTED, not rejected, and a scan that looked at nothing never reports clean
def build_strict(taper=1.0, WALL=1.0):
    if WALL != 1.0:
        raise ValueError('WALL out of range')          # a validated parameter: perturbation can never test it
    return (np.array([[0, 0, 0], [taper, 0, 0], [0, 1, 0]], float), np.array([[0, 1, 2]]))

r5 = L.check(build_strict, dict(taper=[1.0, 2.0], WALL=[1.0, 1.37]), verbose=False)
chk('a validated parameter is UNTESTED, not rejected', r5['partition']['untested'] == ['WALL'] and r5['partition']['rejected'] == [], r5['partition'])
chk('coverage counts the untested parameter', r5['coverage']['untested'] == 1 and r5['coverage']['tested'] == 1, r5['coverage'])

def build_partial(taper=1.0, WALL=1.0):
    if WALL > 1.2:
        raise ValueError('too big')                     # one value builds, one raises: partial evidence
    return (np.array([[0, 0, 0], [taper, 0, 0], [0, WALL, 0]], float), np.array([[0, 1, 2]]))
r6 = L.check(build_partial, dict(WALL=[1.0, 2.0]), verbose=False)
chk('one build and one raise is UNTESTED too: nothing to compare', r6['partition']['untested'] == ['WALL'], r6['partition'])
r6b = L.check(build_partial, dict(WALL=[1.0, 1.1, 2.0]), verbose=False)
chk('two builds and one raise is rejected with the comparison intact', r6b['partition']['rejected'] == ['WALL'], r6b['partition'])

# static_check: the instrument for what perturbation cannot test
import tempfile, textwrap, importlib.util, os as _os
d = tempfile.mkdtemp()
path = _os.path.join(d, 'scene_static.py')
open(path, 'w').write(textwrap.dedent("""
    import numpy as np
    HEIGHT = 2.0
    UNREAD = 7.0
    NON_GEOMETRY = ('VIEW_SCALE',)
    VIEW_SCALE = 3.0
    def mesh():
        return (np.array([[0, 0, 0], [HEIGHT, 0, 0], [0, 1, 0]], float), np.array([[0, 1, 2]]))
"""))
spec = importlib.util.spec_from_file_location('scene_static', path)
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
sc = L.static_check(mod)
chk('static_check clears a constant the builder reads', 'HEIGHT' in sc['read'] and 'HEIGHT' not in sc['never_read'], sc)
chk('static_check names a declared constant nothing reads', sc['never_read'] == ['UNREAD'], sc['never_read'])
chk('static_check respects the scene allowlist', 'VIEW_SCALE' in sc['non_geometry'] and 'VIEW_SCALE' not in sc['never_read'], sc)

class _NoConst:
    __name__ = 'scene_none'
    __file__ = __file__
r7 = L.scan_module(_NoConst, verbose=False)
chk('a scene with no constants is NOT EXAMINED, not clean', r7['coverage']['examined'] is False and r7['coverage']['tested'] == 0, r7['coverage'])


# --- the 2x2: every cell is a different verdict, and the fourth cell is a fault in the BUILD, not a pass
import textwrap as _tw, tempfile as _tf, importlib.util as _iu, os as _os2
def _mod(src, name):
    d = _tf.mkdtemp(); pth = _os2.path.join(d, name + '.py'); open(pth, 'w').write(_tw.dedent(src))
    sp = _iu.spec_from_file_location(name, pth); m = _iu.module_from_spec(sp); sp.loader.exec_module(m); return m

m_det = _mod("""
    import numpy as np
    READ_MOVES = 1.0
    READ_STILL = 2.0
    UNREAD_STILL = 4.0
    def mesh():
        return (np.array([[0, 0, 0], [READ_MOVES, 0, 0], [0, READ_STILL * 0, 1]], float), np.array([[0, 1, 2]]))
""", 'scene_det')
tx = L.taxonomy(m_det)
st = tx['states']
chk('read + moves -> LIVE', st['READ_MOVES'] == 'live', st)
chk('read + does not move -> DEAD IN FACT', st['READ_STILL'] == 'dead_in_fact', st)
chk('not read + does not move -> DEAD BY PATHWAY', st['UNREAD_STILL'] == 'dead_by_pathway', st)

m_nd = _mod("""
    import numpy as np
    import random
    UNREAD_MOVES = 3.0
    def mesh():
        return (np.array([[0, 0, 0], [1.0 + random.random(), 0, 0], [0, 1, 0]], float), np.array([[0, 1, 2]]))
""", 'scene_nd')
nd = L.taxonomy(m_nd)['states']
chk('not read + MOVES -> NON-DETERMINISTIC BUILD, never a pass', nd['UNREAD_MOVES'] == 'non_deterministic', nd)
chk('the counts add up to the declared constants', sum(tx['counts'].values()) == len(tx['static']['declared']), tx['counts'])

# THE TAXONOMY ITSELF, which is a different path from check(): a validated parameter the builder READS is CONNECTED, UNPROVEN
# and must never drift into live. Found by mutation - that drift survived every case above, because none of them called
# taxonomy() at all.
path2 = _os.path.join(d, 'scene_taxonomy.py')
open(path2, 'w').write(textwrap.dedent('''
    import numpy as np
    HEIGHT = 2.0
    UNREAD = 7.0
    def mesh():
        if HEIGHT != 2.0:
            raise ValueError('validated: only 2.0 builds')
        return (np.array([[0, 0, 0], [HEIGHT, 0, 0], [0, 1, 0]], float), np.array([[0, 1, 2]]))
'''))
spec2 = importlib.util.spec_from_file_location('scene_taxonomy', path2)
mod2 = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(mod2)
tax = L.taxonomy(mod2)['states']
chk('a validated parameter the builder reads is CONNECTED, UNPROVEN', tax.get('HEIGHT') == 'connected_unproven', tax)
chk('and never drifts into live', tax.get('HEIGHT') != 'live', tax)
chk('a declared constant nothing reads is DEAD BY PATHWAY', tax.get('UNREAD') == 'dead_by_pathway', tax)

print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
