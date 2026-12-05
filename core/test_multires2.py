"""Pin for multires2: detail finer than the base - what a carrier can hold, what it costs, and what Test 3 cannot see.

WHAT THIS PIN ASSERTS, in the order the failure would matter:
  1. A CARRIER HAS A SPACING AND IT BOUNDS WHAT IT CAN HOLD. The level-2 base offers 0.79 samples per wavelength for a
     0.09 band, level 3 offers 1.57, level 4 offers 3.15. The first two are under Nyquist, and a band sampled under Nyquist
     is an alias, not an attenuated copy - asserted by the measured correlation being below 0.3 there.
  2. THE MEASUREMENT THAT SEES IT. The field the SURFACE has between its vertices, against the intended band: relative
     error above 1.0 at levels 2 and 3 (the error is at least as large as the signal) and 0.49 at level 4 with correlation
     0.894. A number Test 3 does not contain.
  3. TEST 3 CANNOT SEE IT. On all three carriers the recovered field matches the stored field to 3e-15 with amplitude
     1.000, because in the hierarchy path that identity is algebraic: Vd = B + d n, so (Vd - B).n = d. Test 3 measures the
     hierarchy's arithmetic, not the model's content, and a detail the base never carried passes it at 1.000.
  4. THE LOSS AT LEVEL 4 IS THE CARRIER'S OWN KERNEL, NOT A DEFECT: the piecewise-linear surface keeps (sin x / x)^2 of a
     sinusoid's amplitude, x = pi/(samples per wavelength). Predicted 0.709 against measured 0.695 at level 4; 0.958
     against 0.938 and 0.839 against 0.790 on the 0.25 band. So the number is explained, and the design rule follows: about
     6 samples per wavelength keeps detail to within ten per cent.
  5. THE COST IS THE LEVEL, AND THE LEVEL IS 16x, NOT 4x. Triangles are exactly 4x per level (1728 / 6912 / 27648);
     vertices are 3.993x, not 4x, because each level adds one face point per face and one edge point per edge.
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


_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(ROOT, 'scripts', 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)

_spec2 = importlib.util.spec_from_file_location('multires2_chain', os.path.join(ROOT, 'scripts', 'multires2_chain.py'))
M2 = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(M2)

V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
bases, edges, tris = {}, {}, {}
for L in (2, 3, 4):
    Vt, Ft = MR.base(V, Q, L)
    bases[L] = (Vt, Ft)
    edges[L] = M2.mean_edge(Vt, Ft)['mean']
    tris[L] = int(Ft.shape[0])

# 1. the carrier's spacing against the fine band
spw = {L: M2.WL3 / edges[L] for L in bases}
chk('1 a level-2 base is under Nyquist for a 0.09 band', spw[2] < 1.0, '%.2f samples/wavelength' % spw[2])
chk('1 a level-3 base is still under Nyquist', spw[3] < 2.0, '%.2f samples/wavelength' % spw[3])
chk('1 a level-4 base is above it', spw[4] > 3.0, '%.2f samples/wavelength' % spw[4])

rp3 = {L: M2.representation(*bases[L], M2.band3) for L in bases}
chk('1 under Nyquist the recovered band is an alias, not an attenuated copy',
    rp3[2]['corr'] < 0.3 and rp3[3]['corr'] < 0.3, 'corr L2 %.3f  L3 %.3f' % (rp3[2]['corr'], rp3[3]['corr']))

# 2. the representation measure
chk('2 at L2 and L3 the band error is at least as large as the band',
    rp3[2]['rel'] > 1.0 and rp3[3]['rel'] > 1.0, 'rel L2 %.3f  L3 %.3f' % (rp3[2]['rel'], rp3[3]['rel']))
chk('2 at L4 the band is on the surface',
    rp3[4]['rel'] < 0.55 and rp3[4]['corr'] > 0.85, 'rel %.3f corr %.3f' % (rp3[4]['rel'], rp3[4]['corr']))

# 3. Test 3 cannot see any of it
V2, Q2 = M2.edit_cage(V, Q)
for L in (2, 3, 4):
    Vt, Ft = bases[L]
    d = M2.band1(Vt) + M2.band2(Vt) + M2.band3(Vt)
    Vd2, Fd2 = MR.apply(*MR.base(V2, Q2, L), d)
    s = MR.survival(d, MR.displace(Vd2, *MR.base(V2, Q2, L)))
    chk('3 Test 3 passes a detail the level-%d carrier never held' % L,
        s['rel'] < 1e-12 and abs(s['amplitude'] - 1.0) < 1e-9 and rp3[L]['rel'] > 0.4,
        'survival rel %.2e, representation rel %.3f' % (s['rel'], rp3[L]['rel']))
    chk('3 the level-%d detailed body is SOLID' % L, bool1.check((Vd2, Fd2))['verdict'] == 'SOLID')

# 4. the level-4 loss is the interpolation kernel
for name, fn, wl in (('0.09 band', M2.band3, M2.WL3), ('0.25 band', M2.band2, M2.WL2)):
    rp = M2.representation(*bases[4], fn)
    k = M2.kernel(wl / edges[4])
    chk('4 the level-4 loss of the %s is (sin x/x)^2' % name, abs(rp['amplitude'] - k) < 0.03,
        'measured %.3f  kernel %.3f' % (rp['amplitude'], k))

# 5. the cost of the level
chk('5 triangles are exactly 4x per level', abs(tris[3] / tris[2] - 4.0) < 1e-12 and abs(tris[4] / tris[3] - 4.0) < 1e-12,
    '%d / %d / %d' % (tris[2], tris[3], tris[4]))
chk('5 vertices are NOT 4x - one face point per face and one edge point per edge',
    3.98 < bases[3][0].shape[0] / bases[2][0].shape[0] < 4.0,
    '%.4f' % (bases[3][0].shape[0] / bases[2][0].shape[0]))

print('%s  %.2f s' % ('PIN OK' if ok else 'PIN FAILED', time.time() - t0))
sys.exit(0 if ok else 1)
