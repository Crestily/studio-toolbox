"""Pin for multires3: a topology-changing cage edit, the projection that replaces vertex identity, and where the detail dies.

WHAT THIS PIN ASSERTS, in the order the failure would matter:
  1. THE EDIT IS A REAL TOPOLOGY CHANGE AND IT IS CLEAN: one quad becomes a roof, the cage goes 54 quads / 56 verts to 58 / 60,
     and both cages are closed and manifold. The new base has MORE vertices than the old one (930 against 866 at level 2), so
     vertex identity is gone by construction and the correspondence below can only be a projection.
  2. THE PROJECTION DOES NOT LOSE DETAIL: the same transfer run with no topology change recovers each band to under 3e-2
     relative. This is the number the design predicted would be large for the fine band and it is not - a projection is not a
     resampling at a coarser rate, so it does not re-charge the sampling loss.
  3. THE DETAIL DIES IN THE EDITED REGION, NOT IN THE PROJECTION: outside the affected radius every band survives at under 0.30
     relative, and inside it the two finer bands are destroyed (above 1.5 relative) while the broad band survives in shape
     (under 0.5 relative, correlation above 0.9).
  4. THE RESULTING BODIES ARE SOLID: the transferred field applied to the new base is closed, manifold, no boundary, no
     non-manifold, no flipped faces.
"""
import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(ROOT, 'scripts')]
import numpy as np
import bool1
import multires1 as MR
import subdiv1 as SD

ok = True
t0 = time.time()


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CH = _mod('subdiv1_chain', os.path.join(ROOT, 'scripts', 'subdiv1_chain.py'))
M2 = _mod('multires2_chain', os.path.join(ROOT, 'scripts', 'multires2_chain.py'))
M3 = _mod('multires3_topo', os.path.join(ROOT, 'scripts', 'multires3_topo.py'))

V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
c0 = SD.cage_check(V, Q)
cen = V[Q].mean(1)
fi = int(np.argmax(cen[:, 2]))
V2, Q2, info = M3.extrude(V, Q, fi)
c1 = SD.cage_check(V2, Q2)
chk('1 the roof is a real topology change', Q2.shape[0] - Q.shape[0] == 4 and V2.shape[0] - V.shape[0] == 4,
    'faces %+d verts %+d' % (Q2.shape[0] - Q.shape[0], V2.shape[0] - V.shape[0]))
chk('1 both cages are closed and manifold', c0['closed'] and c0['manifold'] and c1['closed'] and c1['manifold'])

L = 2
Vb, Fb = MR.base(V, Q, L)
Vn, Fn = MR.base(V2, Q2, L)
chk('1 the new base has more vertices, so identity is gone', Vn.shape[0] > Vb.shape[0],
    '%d -> %d verts, %d -> %d tris' % (Vb.shape[0], Vn.shape[0], Fb.shape[0], Fn.shape[0]))

m = M3.region(Vn, info['top_centre'])
d_geom = M3.transfer(MR.apply(Vb, Fb, np.zeros(len(Vb)))[0], Fb, Vn, Fn)

rows = {}
for name, fn in (('broad', M2.band1), ('0.25', M2.band2), ('0.09', M2.band3)):
    Vd, Fd = MR.apply(Vb, Fb, fn(Vb))
    d_floor = M3.transfer(Vd, Fd, Vb, Fb)
    d_detail = M3.transfer(Vd, Fd, Vn, Fn) - d_geom
    rows[name] = dict(floor=MR.survival(fn(Vb), d_floor),
                      rest=MR.survival(fn(Vn)[~m], d_detail[~m]),
                      aff=MR.survival(fn(Vn)[m], d_detail[m]),
                      body=bool1.check(MR.apply(Vn, Fn, d_detail + d_geom))['verdict'])

chk('2 the projection loses nothing on any band', all(r['floor']['rel'] < 3e-2 for r in rows.values()),
    ' / '.join('%s %.2e' % (k, r['floor']['rel']) for k, r in rows.items()))
chk('3 outside the edited region every band survives', all(r['rest']['rel'] < 0.30 for r in rows.values()),
    ' / '.join('%s %.3f' % (k, r['rest']['rel']) for k, r in rows.items()))
chk('3 inside it the two finer bands are destroyed',
    rows['0.25']['aff']['rel'] > 1.5 and rows['0.09']['aff']['rel'] > 1.5,
    '0.25 %.2f  0.09 %.2f' % (rows['0.25']['aff']['rel'], rows['0.09']['aff']['rel']))
chk('3 the broad band survives the edited region in shape',
    rows['broad']['aff']['rel'] < 0.5 and rows['broad']['aff']['corr'] > 0.9,
    'rel %.3f corr %.3f' % (rows['broad']['aff']['rel'], rows['broad']['aff']['corr']))
chk('4 every transferred body is SOLID', all(r['body'] == 'SOLID' for r in rows.values()),
    ' / '.join('%s %s' % (k, r['body']) for k, r in rows.items()))

print('%s  %.2f s' % ('PIN OK' if ok else 'PIN FAILED', time.time() - t0))
sys.exit(0 if ok else 1)
