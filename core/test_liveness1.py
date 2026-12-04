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
r2 = L.check(rejecting, dict(v=[1.0, 2.0]), verbose=False)
chk('rejected is its own bucket, never LIVE', not r2['v']['changed'] and 'v' in r2['partition']['rejected'] and 'v' not in r2['partition']['live'], str(r2['partition']))
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
