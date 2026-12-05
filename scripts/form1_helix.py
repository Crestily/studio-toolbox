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
import form1 as F, form2 as E, formcheck1 as K, precond1 as P1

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
# THE CELL PRECONDITION, from the one place in the repo that decides what a cell can resolve (core/precond1.py). One rule,
# one implementation: a local refusal here would disagree with the next one written.
thin = 2.0 * min(min(k.w for k in m.keys), min(k.h for k in m.keys))
# THE SECTION IS THIS SCENE'S INPUT, NOT ITS OUTPUT, SO THERE IS NO DECLARED-VS-BUILT CHECK TO RUN HERE. The thinnest section is
# declared in keys() above (0.014 m half-extent, 0.028 m across) and the sweep interpolates it, so precond1.feature_cells - which
# refuses a name that has not been measured in this run - correctly refuses: registering this as a measured wall would be a name
# with no instrument behind it. The design value is printed with its source, NO PASS OR FAIL IS CLAIMED, and the built sections are
# measured further down by formcheck1's own analysis (18 stations, pinches and bulges), which is the instrument for this body.
# What stood here was a call that could never evaluate, and it aborted the script with "a wall that was not built".
print('section precondition: thinnest DECLARED section %.1f mm across (keys() in this file), cell %.2f mm = %.2f cells '
      '(the rule asks for >= 2.5). Arithmetic on the DECLARED section, not a measurement of the build: no pass or fail claimed '
      'here; the built sections are measured by formcheck1 below.' % (1000 * thin, 1000 * H, thin / H))
if Rmin / reach < MARGIN:
    raise SystemExit('REFUSED: the helix turns tighter than %g x the outline reach; widen it or thin the section' % MARGIN)

V, Fc = m.mesh(h=H, k=0.01)
os.makedirs(OUT, exist_ok=True)
np.savez(OUT + '/helix.npz', V=V, F=Fc)
rep, M = K.analyse(V, Fc, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=18,
                   out_prefix=OUT + '/helix', title='helix rail sweep: %.2f turns, keel fading and rolling along the spine' % TURNS,
                   footer='curvature radius %.3f m vs outline reach %.3f m (margin %.2f); %d verts. CELL RANGE: this verdict '
                          'holds at h = %.2f mm. The same build folds at h = 6.00 mm (closest approach 1.56 mm = 0.26 cells = '
                          '0.27 median edges) and at h = 4.50 mm (0.83 mm), so the verdict is stated for the cell it was measured '
                          'at, not for the shape.' % (Rmin, reach, MARGIN, len(V), 1000 * H),
                   h=H)
print('VERDICT', rep['verdict'])
print('mesh', rep['mesh'])
print('creases', len(rep['creases'].get('chains', [])), 'chains;', [(round(c['max_deg'], 1), c['edges']) for c in rep['creases'].get('chains', [])[:4]])
print('sections', dict(metric=rep['sections']['metric'], largest_rise=rep['sections']['largest_rise'],
                       largest_drop=rep['sections']['largest_drop'], pinches=rep['sections']['pinches'],
                       bulges=rep['sections']['bulges']))
b = E.band_report(m)
print('bands', b['verdict'], b['n_bands'], 'max %.2fx' % b['max_step'],
      [(round(x['u'], 2), round(x['step'], 1), x['n_phi']) for x in b['bands'][:5]])
