"""Eye slot probe: front-most surface y (mm) near the eye, with the slot carve and with the same masses and no slot. usage: python3 scripts/eye_probe.py"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import head_masses as H
src = open(ROOT + '/scenes/head_masses.py').read()
open('/tmp/hm_noslot.py', 'w').write('\n'.join(l for l in src.split('\n') if '# eye slot' not in l).replace("ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))", "ROOT = %r" % ROOT))
sys.path.insert(0, '/tmp'); import hm_noslot as N
def front(V, x, z, r=0.0015):
    m = (np.abs(V[:, 0] - x) < r) & (np.abs(V[:, 2] - z) < r); return V[m, 1].min() * 1e3 if m.any() else float('nan')
Va, _ = H.head(h=0.0016, ears=False); Vb, _ = N._head(0.0016, False)
for s in (1, -1):
    c = H.eye_center(s); o = H.asym(); zc = H.SLOT_Z + o['eye_z'][s] if hasattr(H, 'SLOT_Z') else 0.0195 + o['eye_z'][s]
    print('side', s, 'eyeball front y %.1f mm' % ((c[1] - H.EYE_R) * 1e3))
    for lab, dx, dz in (('centre', 0, 0), ('5mm lateral', s * .005, 0), ('10mm lateral', s * .010, 0), ('15mm lateral', s * .015, 0), ('5mm up', 0, .005), ('5mm down', 0, -.005)):
        print('  %-13s slot %.1f   no slot %.1f' % (lab, front(Va, c[0] + dx, zc + dz), front(Vb, c[0] + dx, zc + dz)))
