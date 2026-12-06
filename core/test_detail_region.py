"""Pin for detailreg1: the check that separates detail that survived from detail that died inside an edited region.

WHAT THIS PIN ASSERTS, and why each half is needed:
  1. THE REAL CASE IS GREEN. On the L2 broad band the transferred detail reads 0.401 inside the edited region and 0.048 outside
     it - the numbers LOG_multires1.md records - and the check says SURVIVED.
  2. THE CHECK FIRES. A planted body whose detail is set to ZERO inside the region reads 1.000 inside and is reported DETAIL
     LOST, naming the inside number. Without this half the pin would assert only that a threshold nobody has ever crossed is
     not crossed.
  3. IT FIRES ON THE RIGHT CAUSE. A body whose detail is destroyed EVERYWHERE is red on the outside number and on the
     separation, not on the inside one - so the three limits are three checks and not one dressed as three.
  4. WHAT IT CANNOT SEE, asserted so the gap is recorded rather than discovered: a region that keeps HALF its amplitude reads
     0.5 inside and the check calls it SURVIVED. The check is a guard against detail that died, not a measure of detail that
     faded.
"""
import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(ROOT, 'scripts')]

import numpy as np

import detailreg1 as DR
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

load = open('/proc/loadavg').read().split()[0]
print('box %s nproc %s load %s' % (os.uname().nodename, os.cpu_count(), load))

V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
fi = int(np.argmax(V[Q].mean(1)[:, 2]))
V2, Q2, info = M3.extrude(V, Q, fi)

L = 2
Vb, Fb = MR.base(V, Q, L)
Vn, Fn = MR.base(V2, Q2, L)
centre = info['top_centre']
d_geom = M3.transfer(MR.apply(Vb, Fb, np.zeros(len(Vb)))[0], Fb, Vn, Fn)
band = M2.band1
Vd_old, Fd_old = MR.apply(Vb, Fb, band(Vb))
d_detail = M3.transfer(Vd_old, Fd_old, Vn, Fn) - d_geom
authored = band(Vn)

real = DR.split(Vn, d_detail, authored, centre, M3.AFFECT_R)
rv = DR.verdict(real)
print('REAL      inside %.3f  outside %.3f  separation %.2fx  -> %s' % (real['inside'], real['outside'], real['ratio'], rv['verdict']))
chk('1 the real case is green', rv['verdict'] == 'SURVIVED', 'inside %.3f outside %.3f ratio %.2fx' % (real['inside'], real['outside'], real['ratio']))
chk('1 and its inside number is the one the log records', abs(real['inside'] - 0.401) < 0.02, '%.3f' % real['inside'])

planted = d_detail.copy()
planted[real['mask']] = 0.0
pv = DR.verdict(DR.split(Vn, planted, authored, centre, M3.AFFECT_R))
print('PLANTED   inside %.3f  outside %.3f  -> %s  %s' % (pv['inside'], pv['outside'], pv['verdict'], '; '.join(pv['failed'])))
chk('2 the check FIRES on detail destroyed inside the region', pv['verdict'] == 'DETAIL LOST', '; '.join(pv['failed']))
chk('2 and it fires on the inside number', abs(pv['inside'] - 1.0) < 0.02, '%.3f' % pv['inside'])

everywhere = np.zeros_like(d_detail)
ev = DR.verdict(DR.split(Vn, everywhere, authored, centre, M3.AFFECT_R))
print('EVERYWHERE inside %.3f  outside %.3f  -> %s  %s' % (ev['inside'], ev['outside'], ev['verdict'], '; '.join(ev['failed'])))
chk('3 detail destroyed everywhere is red on the OUTSIDE number', ev['verdict'] == 'DETAIL LOST' and
    any(f.startswith('outside') for f in ev['failed']), '; '.join(ev['failed']))
chk('3 and on the separation, not on the inside number', any(f.startswith('separation') for f in ev['failed']))

half = d_detail.copy()
half[real['mask']] = 0.5 * authored[real['mask']]
hv = DR.verdict(DR.split(Vn, half, authored, centre, M3.AFFECT_R))
print('HALF      inside %.3f  outside %.3f  -> %s' % (hv['inside'], hv['outside'], hv['verdict']))
chk('4 half the amplitude inside is NOT caught, and the pin says so', hv['verdict'] == 'SURVIVED' and abs(hv['inside'] - 0.5) < 0.03,
    'inside %.3f' % hv['inside'])

print('%s  %.2f s' % ('PIN OK' if ok else 'PIN FAILED', time.time() - t0))
sys.exit(0 if ok else 1)
