"""Offset / thickening: a hollow wall inside the envelope, with the budget checked BEFORE the field is built.

The three things that decide whether a wall exists at all, in the order they bite:
  1. wall_budget   - a wall of `wall` from each face leaves a core of t - 2*wall between the two cavity sheets; under the
                     minimum core the two sheets meet and the extractor has nothing to resolve.
  2. feature_cells - the wall itself must be at least two cells across, or the wall is a slab.
  3. wall_on_grid  - a wall that is an exact multiple of the cell puts the isosurface on grid nodes.
Then the wall is MEASURED against the wall that was requested: the cavity's surface is meshed separately and every cavity
vertex's distance to the outer surface is the achieved thickness. Requested, achieved and the core are the three numbers.

Usage: python3 scripts/form1_offset.py [h] [wall]
"""
import os, sys
import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scripts']
import form1 as F, formcheck1 as K, offset1 as O, precond1 as P1
from core12 import mesh_extract
import form2_envelope as ENV

OUT = ROOT + '/renders/form1'
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.004
WALL = float(sys.argv[2]) if len(sys.argv) > 2 else 0.010
CORE_MIN = 0.008

m, repE, Vf, clear = ENV.build()
f = m.field()
t_thin = 2.0 * min(min(k.w for k in m.keys), min(k.h for k in m.keys))
print('envelope: %d keys, thinnest section %.1f mm, achieved margin %.2f mm = %s' % (
    repE['n_keys'], 1000 * t_thin, 1000 * clear, K.counts_in_units(clear, H, H)))

# --- the budget, before anything is built -------------------------------------------------------------------------------
core = O.wall_budget(t_thin, WALL, core=CORE_MIN)
print('wall budget: t = %.1f mm, wall = %.1f mm from each face -> core %.1f mm (minimum %.1f mm), the most a two-sided wall '
      'can carry here is %.1f mm' % (1000 * t_thin, 1000 * WALL, 1000 * core, 1000 * CORE_MIN, 1000 * (t_thin - CORE_MIN) / 2))
O.cell_coincidence(WALL, H, what='wall')

# --- build --------------------------------------------------------------------------------------------------------------
# BOUNDED-BAND REDISTANCE OF THE BASE FIELD, the only way a declared wall can mean metres: the envelope's own field is not a
# distance at a cove (6.53 mm for a declared 10.00 mm). g_env = sign(f) * distance to the envelope surface, exact to about
# h_surface/4 inside the band. THEN the wall is built from it: hollow = max(g_env, -(g_env + WALL)), so the cavity sheet sits
# exactly WALL inside the skin by construction rather than by hope. Redistancing the HOLLOW would not help: its zero set is both
# sheets, so a distance to it says nothing about the wall.
HS = min(H, 0.004)
FAR = max(0.02, 2.0 * WALL)
g_env = O.redistance(f, f.bmin, f.bmax, h_surface=HS, far=FAR)
print('redistance: h_surface %.2f mm, band |field| < %.1f mm, %d surface samples (exact to about %.2f mm)' % (
    1000 * HS, 1000 * FAR, g_env.n_samples, 1000 * HS / 4))

def hollow(Q):
    q = np.asarray(Q, float)
    gq = np.asarray(g_env(q), float)
    return np.maximum(gq, -(gq + WALL))

r = mesh_extract(hollow, g_env.bmin, g_env.bmax, h=H)
V, Fc = np.asarray(r[0], float), np.asarray(r[1], int)
np.savez(OUT + '/offset.npz', V=V, F=Fc)

# --- the achieved wall, measured: every cavity vertex against the outer surface ------------------------------------------
mV, mF = m.mesh(h=H, k=0.01)
outer = O.surface_samples(mV, mF)
# the cavity must be extracted from the SAME distance field as the shell, or the measurement compares two different constructions
cav = mesh_extract(lambda Q: np.asarray(g_env(np.asarray(Q, float)), float) + WALL, g_env.bmin, g_env.bmax, h=H)
cv = np.asarray(cav[0], float)
d, _ = cKDTree(outer).query(cv)
print('wall achieved: requested %.2f mm = %.2f cells; measured from %d cavity vertices to the outer surface: min %.2f mm, '
      'median %.2f mm, p95 %.2f mm' % (1000 * WALL, WALL / H, len(cv), 1000 * d.min(), 1000 * np.median(d), 1000 * np.percentile(d, 95)))

# the declared dimension is a claim, and this is where it is checked against the measurement
try:
    P1.declared_vs_measured('wall thickness', WALL, float(d.min()), tol_m=0.001, h_m=H)
    # THE CELL CHECK RUNS AFTER THE MEASUREMENT, not before it. precond1.feature_cells refuses a name that has not been measured
    # in this run (80c3be5), so the call used to sit above this line and could never evaluate: it aborted the script with "a wall
    # that was not built" on a wall that was about to be measured sixty lines later. Inside the success path it can only run when
    # the wall it counts cells across has actually been measured.
    P1.feature_cells('wall thickness', float(d.min()), H, H, min_cells=2.0)
    DECLARED = 'PASS: declared %.2f mm, measured min %.2f mm' % (1000 * WALL, 1000 * d.min())
except P1.PreconditionError as e:
    DECLARED = 'REFUSED: ' + str(e)
print(DECLARED)

ME = K.Mesh(V, Fc).edge_median
footer = ('hollow wall: requested %.2f mm = %.2f cells; core %.1f mm (minimum %.1f mm); measured thickness from the cavity '
          'surface min %.2f mm = %s, median %.2f mm' % (
              1000 * WALL, WALL / H, 1000 * core, 1000 * CORE_MIN, 1000 * d.min(), K.counts_in_units(d.min(), H, ME), 1000 * np.median(d)))
rep, M = K.analyse(V, Fc, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=18,
                   out_prefix=OUT + '/offset', title='hollow envelope: a %.1f mm wall inside the envelope' % (1000 * WALL),
                   footer=footer, h=H)
if rep.get('walls'):
    for w in rep['walls']['pairs']:
        if w['min'] is not None:
            print('WALL %s<->%s: closest %s, median %.2f mm, %d/%d vertices facing (%.0f%%)' % (
                w['role_a'], w['role_b'], K.counts_in_units(w['min'], H, M.edge_median), 1000 * w['median'],
                w['n'], w['vertices'], 100 * w['facing']))
print('topology', rep['topology']['components'], 'components, nesting depth', rep['topology']['nesting_depth'],
      'roles', rep['topology']['roles'], 'material volume %.5f m3' % rep['topology']['volume'])
rep['flags'].insert(0, 'DECLARED VS MEASURED ' + DECLARED)
print('VERDICT', rep['verdict'])
print('mesh', rep['mesh'])
print('flags', rep['flags'][:3])
