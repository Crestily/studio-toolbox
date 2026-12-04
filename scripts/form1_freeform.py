"""Double-curved freeform surface test: one field from a rail and cross-sections, no flat panels.

The rail bends in two planes and the sections change shape, size and roll along it, so the surface is doubly curved
everywhere and no view is a straight extrusion.

FEASIBILITY IS STATED BEFORE AUTHORING, not discovered afterwards. A swept solid passes through itself on the inside of
a bend when the rail's radius of curvature is smaller than the outline's reach in the bending plane. So this script:
  1. measures the outline's reach from a built mesh (the largest distance of any surface point from the spine),
  2. requires the smallest curvature radius along the rail to be at least MARGIN x that reach,
  3. opens the bend (scales its lateral offsets) until the requirement holds, keeping the keel and the ridge,
  4. only then builds and judges.
Usage: python3 scripts/form1_freeform.py [h]
"""
import os
import sys
import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core']
import form1 as F
import formcheck1 as K
import core41 as C

OUT = ROOT + '/renders/form1'
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.004
MARGIN = 1.5

# the rail: curvature in both the vertical plane and the plan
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
    return (sum(m[0] for m in ms), sum(m[1] for m in ms), sum(m[2] for m in ms))


def keys(keel_mid=0.12):
    return [
        F.Key(0.00, F.bump(0.0, 0.0, 24.0), 0.030, 0.030, roll=0.0),
        F.Key(0.22, keel(0.45), 0.072, 0.052, roll=14.0),
        F.Key(0.52, add(keel(keel_mid), ridge(0.42)), 0.100, 0.068, roll=38.0),
        F.Key(0.78, ridge(0.32), 0.068, 0.082, roll=16.0),
        F.Key(1.00, F.bump(0.0, 0.0, 24.0), 0.024, 0.024, roll=0.0),
    ]


def opened(f):
    """The same rail with its lateral offsets scaled by f: f = 1 is as authored, smaller f opens the bend."""
    out = SPINE.copy()
    out[:, 1:] = SPINE[:, 1:] * f
    return out


def reach(m):
    """Largest distance of any surface point from the spine, measured on a coarse build."""
    V, _ = m.mesh(h=0.012, k=0.01, feasible=False)
    P = np.asarray(C.spline(np.asarray(m.ctrl, float), ds=0.002), float)
    return float(cKDTree(P).query(V)[0].max())


ks = keys()
base = F.Mass(SPINE, ks, up=(0, 0, 1), cap='round')
REACH = reach(base)
R0 = base.min_curvature_radius()
print('as authored: reach %.4f m, min curvature radius %.4f m, ratio %.2f, required %.2f' % (REACH, R0, R0 / REACH, MARGIN))

# open the bend until the requirement holds, keeping the keel and the ridge
chosen = None
for f in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.45, 0.4, 0.35, 0.3):
    m = F.Mass(opened(f), ks, up=(0, 0, 1), cap='round')
    R = m.min_curvature_radius()
    if R >= MARGIN * REACH:
        chosen = (f, R)
        break
assert chosen is not None, 'no opening factor reached the required curvature radius'
f, R = chosen
SPINE2 = opened(f)
print('opened to f %.2f: min curvature radius %.4f m, ratio %.2f (>= %.2f)' % (f, R, R / REACH, MARGIN))

m = F.Mass(SPINE2, ks, up=(0, 0, 1), cap='round')
print('check_feasible:', m.check_feasible())
V, Fc = m.mesh(h=H, k=0.01)
os.makedirs(OUT, exist_ok=True)
np.savez(OUT + '/freeform.npz', V=V, F=Fc)
print('mesh', len(V), 'verts', len(Fc), 'faces')
# local-edit locality on the freeform: one key's keel deepened 50%, nothing else touched. Measured BEFORE the sheet so the
# number is printed on it.
m2 = F.Mass(SPINE2, keys(keel_mid=0.18), up=(0, 0, 1), cap='round')
V2, F2 = m2.mesh(h=H, k=0.01)
d = cKDTree(V).query(V2)[0]
diag = float(np.linalg.norm(V.max(0) - V.min(0)))
moved = 100.0 * float((d > 0.005 * diag).mean())
EDIT = ('local edit (one key keel 0.12 -> 0.18 m): max displacement %.1f mm; %.1f%% of the surface moved more than '
        '0.5%% of the diagonal (%.1f mm); %d -> %d vertices' % (d.max() * 1000, moved, 0.005 * diag * 1000, len(V), len(V2)))
print('edit:', EDIT)
rep, M = K.analyse(V, Fc, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=24,
                   out_prefix=OUT + '/freeform', title='double-curved freeform: opened rail, keel and ridge kept', footer=EDIT, h=H)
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

# PROVENANCE: the committed fixture must be regenerable from this file as it stands. A stale npz makes a test pass on geometry
# that no longer exists (it did once: 25,752 verts on disk against 57,966 from this script). test_form2 checks this hash.
import hashlib as _hl, json as _json
_meta = dict(script_sha256=_hl.sha256(open(__file__, 'rb').read()).hexdigest(),
             V_sha256=_hl.sha256(np.ascontiguousarray(V, np.float64).tobytes()).hexdigest(),
             F_sha256=_hl.sha256(np.ascontiguousarray(Fc, np.int64).tobytes()).hexdigest(),
             h=H, vertices=int(len(V)), faces=int(len(Fc)))
_json.dump(_meta, open(OUT + '/freeform.meta.json', 'w'), indent=1)
print('meta', _meta['script_sha256'][:12], _meta['V_sha256'][:12])
