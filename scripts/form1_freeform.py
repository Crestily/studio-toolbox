"""Double-curved freeform surface test: one field from a rail and cross-sections, no flat panels.
A spine that bends in two planes, sections that change shape, size and roll along it, then four orthographic views plus sections.
Usage: python3 scripts/form1_freeform.py [h]
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core']
import form1 as F
import formcheck1 as K
import core41 as C

OUT = ROOT + '/renders/form1'
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.004

# the rail: a curve with curvature in both the vertical plane and the plan, so no view is a straight extrusion
SPINE = np.array([[0.00, 0.00, 0.00],
                  [0.22, 0.055, 0.075],
                  [0.50, 0.030, 0.115],
                  [0.76, -0.055, 0.070],
                  [0.98, -0.020, -0.020]])


def keel(h_, w_=24.0):
    return F.bump(180.0, h_, w_)


def ridge(h_, w_=30.0):
    return F.bump(0.0, h_, w_)


def add(*ms):
    a0 = sum(m[0] for m in ms)
    Cc = sum(m[1] for m in ms)
    Ss = sum(m[2] for m in ms)
    return a0, Cc, Ss


# ends taper to a small round section with no bump, so the round cap is a clean ellipsoid and there is no flat panel anywhere
keys = [
    F.Key(0.00, F.bump(0.0, 0.0, 24.0), 0.030, 0.030, roll=0.0),
    F.Key(0.22, keel(0.45), 0.072, 0.052, roll=14.0),
    F.Key(0.52, add(keel(0.12), ridge(0.42)), 0.100, 0.068, roll=38.0),
    F.Key(0.78, ridge(0.32), 0.068, 0.082, roll=16.0),
    F.Key(1.00, F.bump(0.0, 0.0, 24.0), 0.024, 0.024, roll=0.0),
]
m = F.Mass(SPINE, keys, up=(0, 0, 1), cap='round')
V, Fc = m.mesh(h=H, k=0.01)
os.makedirs(OUT, exist_ok=True)
np.savez(OUT + '/freeform.npz', V=V, F=Fc)
print('mesh', len(V), 'verts', len(Fc), 'faces')
rep, M = K.analyse(V, Fc, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=24,
                   out_prefix=OUT + '/freeform', title='double-curved freeform: rail plus cross-sections, no flat panels')
print('VERDICT', rep['verdict'])
print('mesh', rep['mesh'])
print('silhouette', {k: round(v, 4) for k, v in rep['silhouette'].items() if isinstance(v, float)})
print('sections', dict(metric=rep['sections']['metric'], largest_rise=rep['sections']['largest_rise'],
                       largest_drop=rep['sections']['largest_drop'], pinches=rep['sections']['pinches'],
                       bulges=rep['sections']['bulges']))
print('creases', len(rep['creases'].get('chains', [])), 'chains;',
      [(round(c['max_deg'], 1), c['edges']) for c in rep['creases'].get('chains', [])[:6]])
print('left-right', {k: rep['left_right'][k] for k in ('max', 'max_frac_diag', 'p99_frac_diag')})
print('flags', rep['flags'])
