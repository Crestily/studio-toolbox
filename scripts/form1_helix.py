"""Helix rail sweep: a Mass whose spine is a helix, judged like any other mass.

The helix is the case where the frame and the feasibility precondition earn their keep: the spine turns in two planes at
once, so the section frame twists continuously and the curvature radius is small against the section size. The margin is
stated before the mass is built, as form2 does for the envelope, and the mass is refused if it cannot be swept.
Usage: python3 scripts/form1_helix.py [h]
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core']
import form1 as F, form2 as E, formcheck1 as K

OUT = ROOT + '/renders/form1'
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0035   # the cell that resolves the 14 mm thin end; 0.006 folds on a cell artefact
TURNS, R, PITCH = 1.75, 0.16, 0.10
MARGIN = 1.5

n = 160
t = np.linspace(0, TURNS * 2 * np.pi, n)
CTRL = np.stack([R * np.cos(t), R * np.sin(t), PITCH * t / (2 * np.pi)], 1)
CTRL[0, 2] = 0.0


def keys():
    return [F.Key(0.00, F.bump(0.0, 0.0, 24.0), 0.016, 0.016),
            F.Key(0.18, F.bump(180.0, 0.35, 26.0), 0.034, 0.030, roll=10.0),
            F.Key(0.50, F.bump(180.0, 0.22, 26.0), 0.040, 0.034, roll=25.0),
            F.Key(0.82, F.bump(180.0, 0.12, 26.0), 0.030, 0.026, roll=40.0),
            F.Key(1.00, F.bump(0.0, 0.0, 24.0), 0.014, 0.014)]


m = F.Mass(CTRL, keys(), up=(0, 0, 1), cap='round')
Rmin = m.min_curvature_radius()
reach = m.reach()
print('helix: %.2f turns, radius %.3f m, pitch %.3f m' % (TURNS, R, PITCH))
print('curvature radius %.4f m, outline reach %.4f m, ratio %.2f, required %.2f' % (Rmin, reach, Rmin / reach, MARGIN))
# a helix has a SECOND infeasibility the curvature test cannot see: consecutive turns are one PITCH apart along the axis,
# and if the section is taller than the pitch the tube passes through its own neighbour a turn away
axial = 2.0 * max(k.h for k in m.keys)
print('pitch %.4f m vs section axial extent %.4f m: %s' % (PITCH, axial, 'OK' if PITCH > axial else 'OVERLAP'))
if PITCH <= axial:
    raise SystemExit('REFUSED: the pitch is smaller than the section axial extent, so neighbouring turns intersect')
# THE CELL PRECONDITION, stated before the mesh exists: the thinnest section must be resolved by the cell, or every fold and
# crease number that follows is the cell's and not the shape's (measured: this build folds at h 0.006 and h 0.0045, clean at
# h 0.0035). Refuse with both numbers rather than reporting a verdict the cell manufactured.
thin = 2.0 * min(min(k.w for k in m.keys), min(k.h for k in m.keys))
if H > thin / 2.5:
    raise SystemExit('REFUSED: the thinnest section is %.1f mm and h = %.1f mm (cell %.1f mm) does not resolve it by 2.5x; '
                     'build at h <= %.1f mm or thicken the section' % (1000 * thin, 1000 * H, 2500 * H, 1000 * thin / 2.5))
if Rmin / reach < MARGIN:
    raise SystemExit('REFUSED: the helix turns tighter than %g x the outline reach; widen it or thin the section' % MARGIN)

V, Fc = m.mesh(h=H, k=0.01)
os.makedirs(OUT, exist_ok=True)
np.savez(OUT + '/helix.npz', V=V, F=Fc)
rep, M = K.analyse(V, Fc, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=18,
                   out_prefix=OUT + '/helix', title='helix rail sweep: %.2f turns, keel fading and rolling along the spine' % TURNS,
                   footer='curvature radius %.3f m vs outline reach %.3f m (margin %.2f); %d verts' % (Rmin, reach, MARGIN, len(V)))
print('VERDICT', rep['verdict'])
print('mesh', rep['mesh'])
print('creases', len(rep['creases'].get('chains', [])), 'chains;', [(round(c['max_deg'], 1), c['edges']) for c in rep['creases'].get('chains', [])[:4]])
print('sections', dict(metric=rep['sections']['metric'], largest_rise=rep['sections']['largest_rise'],
                       largest_drop=rep['sections']['largest_drop'], pinches=rep['sections']['pinches'],
                       bulges=rep['sections']['bulges']))
b = E.band_report(m)
print('bands', b['verdict'], b['n_bands'], 'max %.2fx' % b['max_step'],
      [(round(x['u'], 2), round(x['step'], 1), x['n_phi']) for x in b['bands'][:5]])
