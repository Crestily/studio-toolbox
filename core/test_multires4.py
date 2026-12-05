"""Pin for multires4: Level 3's band, the carrier the six-sample rule names for it, and the price of that carrier.

WHAT THIS PIN ASSERTS, in the order the failure would matter:
  1. THE RULE PREDICTS THE CARRIER: the 0.045 band is under Nyquist at level 4 (1.58 samples per wavelength) and there it
     aliases - relative error above 1.0, correlation under 0.4 - which is a different failure from attenuation and must not be
     read as one.
  2. ABOVE NYQUIST THE AMPLITUDE IS PREDICTABLE: at level 5 (3.15 samples per wavelength) the surface keeps 0.692 of the band
     against a kernel prediction of 0.710, and at level 6 (6.30) it keeps 0.888 against 0.920. The pin asserts the measurement
     against the kernel within 0.06, so the explanation stays tied to the number.
  3. TEST 3 STILL CANNOT FAIL: at level 6 the recovered field matches the stored one to 1e-12 - the identity, unchanged - while
     the representation number beside it is 0.151. Both bodies are SOLID.
  4. THE PRICE IS 256x THE BASE: triangles are exactly 4x per level, so the carrier that holds a Level 3 band is 256 times the
     level-2 base's 1,728 triangles.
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
M4 = _mod('multires4_level3', os.path.join(ROOT, 'scripts', 'multires4_level3.py'))

V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
NS = 60000
rp, tris, edges = {}, {}, {}
for L in (4, 5, 6):
    Vt, Ft = MR.base(V, Q, L)
    tris[L] = int(Ft.shape[0])
    edges[L] = M2.mean_edge(Vt, Ft)['mean']
    rp[L] = M2.representation(Vt, Ft, M4.band3, n=NS)

spw = {L: M4.WL3 / edges[L] for L in edges}
chk('1 the band is under Nyquist at level 4', spw[4] < 2.0, '%.2f samples/wavelength' % spw[4])
chk('1 and there it aliases rather than attenuating', rp[4]['rel'] > 1.0 and rp[4]['corr'] < 0.4,
    'rel %.3f corr %.3f' % (rp[4]['rel'], rp[4]['corr']))
chk('2 level 5 keeps what the kernel says', abs(rp[5]['amplitude'] - M2.kernel(spw[5])) < 0.06 and rp[5]['corr'] > 0.85,
    'measured %.3f kernel %.3f corr %.3f' % (rp[5]['amplitude'], M2.kernel(spw[5]), rp[5]['corr']))
chk('2 level 6 meets the six-sample rule', spw[6] > 6.0 and abs(rp[6]['amplitude'] - M2.kernel(spw[6])) < 0.06
    and rp[6]['corr'] > 0.99,
    'measured %.3f kernel %.3f corr %.3f' % (rp[6]['amplitude'], M2.kernel(spw[6]), rp[6]['corr']))

L = 6
Vb, Fb = MR.base(V, Q, L)
d = M4.band3(Vb)
Vd, Fd = MR.apply(Vb, Fb, d)
V2, Q2 = M2.edit_cage(V, Q)
Vb2, Fb2 = MR.base(V2, Q2, L)
Vd2, Fd2 = MR.apply(Vb2, Fb2, d)
s = MR.survival(d, MR.displace(Vd2, Vb2, Fb2))
chk('3 Test 3 passes by the identity, as F6 says', s['rel'] < 1e-12 and abs(s['amplitude'] - 1.0) < 1e-9,
    'rel %.2e' % s['rel'])
chk('3 while the representation number says what the surface holds', rp[6]['rel'] > 0.1,
    'representation rel %.3f' % rp[6]['rel'])
chk('3 both bodies are SOLID',
    bool1.check((Vd, Fd))['verdict'] == 'SOLID' and bool1.check(MR.apply(Vb2, Fb2, d))['verdict'] == 'SOLID')

V2base, F2base = MR.base(V, Q, 2)
chk('4 triangles are exactly 4x per level, so level 6 is 256x the level-2 base',
    tris[5] == 4 * tris[4] and tris[6] == 4 * tris[5] and tris[6] == 256 * F2base.shape[0],
    '%d / %d / %d against base %d' % (tris[4], tris[5], tris[6], F2base.shape[0]))

print('%s  %.2f s' % ('PIN OK' if ok else 'PIN FAILED', time.time() - t0))
sys.exit(0 if ok else 1)
