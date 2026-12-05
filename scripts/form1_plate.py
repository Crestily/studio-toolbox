"""Floor plates: a flat plate under a freeform body, and the three things that decide whether the joint is real.

A plate is the one part of a form whose declared dimension the build can hit exactly - it is bounded by planes - so it is
the right place to test the joint, not the plate. What has to be true:

  1. THE PLATE IS FLAT. Flatness is measured as the max distance of its top vertices from their own fitted plane, in cells.
     The instrument must read zero on a plane AND read large on the body above it, or it has not been shown to work.
  2. THE PLATE IS THICK. Declared thickness against the thickness the mesh carries, via precond1.declared_vs_measured.
  3. THE PLATE IS WELDED, NOT TOUCHING. A plate whose top face is exactly the plane the body was cut on is a coincident
     face pair: the union has no interior overlap, and the extractor resolves the contact ring as a pinhole or a doubled
     sheet. The body is therefore cut WELD below the plate top, so the union has real interior overlap one cell deep.
     The control that fires: the same scene with WELD = 0 must show a boundary edge or a second component.
  4. THE PLATE DOES NOT POKE THROUGH. Every plate side-wall vertex must lie outside the body (g_env > 0).

Usage: python3 scripts/form1_plate.py [h] [weld]
"""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scripts']
import formcheck1 as K, offset1 as O, precond1 as P1
import closure_ray as CR
import form2_envelope as ENV
from core12 import mesh_extract

OUT = ROOT + '/renders/form1'
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0045
WELD = float(sys.argv[2]) if len(sys.argv) > 2 else H          # one cell of real overlap, or 0 for the control
T = 0.012                                                       # plate thickness, declared
PAD = 0.030                                                     # footprint margin: the cove needs room on the plate top
COVE = 0.009                                                    # junction cove radius, raised below to two cells
RAD = 0.008                                                     # plate corner radius, raised below to clear the floor
FLOOR_FRAC = 0.35                                               # where the floor plane sits up the body

m, repE, Vf, clear = ENV.build()
f = m.field()
HS = min(H, 0.004)
g_env = O.redistance(f, f.bmin, f.bmax, h_surface=HS, far=max(0.02, 2.0 * T))
bmin, bmax = np.asarray(g_env.bmin, float), np.asarray(g_env.bmax, float)
# THE FLOOR PLANE MUST BE ON THE GRID. A plane that falls between nodes is extracted as a staircase, so the plate's
# "flat" top is a ramp of half-cells and the flatness test measures nothing (measured: an off-grid floor put 0 vertices
# on the plane). Snap the floor and the plate bottom to grid nodes, and print the snap.
z0_raw = float(bmin[2] + FLOOR_FRAC * (bmax[2] - bmin[2]))
# THE PHASE IS bmin, NOT ZERO: core12.mesh_extract samples the field at P = bmin + i*h, so a plane is on the grid only
# when it sits at bmin + k*h. Snapping to a multiple of h put the plate top between nodes (measured 0.46 cells out).
z0 = float(bmin[2] + round((z0_raw - bmin[2]) / H) * H)
T = float(round(T / H) * H)
RAD = max(RAD, 2.0 * H)
# EVERY CORNER, INSIDE OR OUTSIDE, NEEDS A DECLARED RADIUS OF AT LEAST TWO CELLS. The outside corner (the plate's own
# corner radius) was refused at 1.78 cells and accepted at 2.0. The inside corner - the junction where the body's wall
# crosses the plate top - is a zero-radius crease by construction and sheet_separation read 0.82 cells there. The cove
# is a smooth union with radius k, which is the only thing that puts a radius on a concave crease.
COVE = float(sys.argv[3]) if len(sys.argv) > 3 else COVE      # 0 = hard union: the control that must fire
if COVE > 0:
    COVE = max(COVE, 2.0 * H)      # a corner radius under two cells is not a radius, it is a facet: resolution_floor refused at 1.78 cells
print('floor: plane z = %.1f mm (snapped from %.1f mm), plate thickness %.1f mm = %.2f cells, weld %.2f mm = %.2f cells'
      % (1000 * z0, 1000 * z0_raw, 1000 * T, T / H, 1000 * WELD, WELD / H))
# feature_cells is NOT called here any more: precond1 refuses a cell count for a name that was never measured in
# this run (the capital's spec, now enforced). It is called on the MEASURED thickness after declared_vs_measured.

# --- footprint: the body's own cut section, padded, rounded --------------------------------------------------------------
gx = np.arange(bmin[0], bmax[0], 0.002); gy = np.arange(bmin[1], bmax[1], 0.002)
GX, GY = np.meshgrid(gx, gy)
P2 = np.stack([GX.ravel(), GY.ravel(), np.full(GX.size, z0)], 1)
inside = np.asarray(g_env(P2), float) < 0
if not inside.any():
    raise SystemExit('the floor plane misses the body')
xs, ys = P2[inside, 0], P2[inside, 1]
cx, cy = 0.5 * (xs.min() + xs.max()), 0.5 * (ys.min() + ys.max())
half = np.array([0.5 * (xs.max() - xs.min()) + PAD, 0.5 * (ys.max() - ys.min()) + PAD])
print('junction cove: radius %.1f mm = %.2f cells' % (1000 * COVE, COVE / H))
print('plate footprint: section %.1f x %.1f mm at the floor, plate %.1f x %.1f mm, corner radius %.1f mm'
      % (1000 * (xs.max() - xs.min()), 1000 * (ys.max() - ys.min()), 2000 * half[0], 2000 * half[1], 1000 * RAD))

def sd_rect(Q):
    q = np.abs(Q[:, :2] - np.array([cx, cy])) - (half - RAD)
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(np.max(q, axis=1), 0.0) - RAD

def plate(Q):
    Q = np.asarray(Q, float)
    return np.maximum(sd_rect(Q), np.maximum(Q[:, 2] - z0, (z0 - T) - Q[:, 2]))

def body_cut(Q):
    Q = np.asarray(Q, float)
    return np.maximum(np.asarray(g_env(Q), float), (z0 - WELD) - Q[:, 2])

def smin(a, b, k):
    """Polynomial smooth minimum: a union with a fillet of radius about k in every concave crease."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)

def union(Q):
    # MIN IS UNION, MAX IS INTERSECTION. max() here returns the plate's outside test above the plate top, which erases
    # the whole body: measured as a mesh that was only the slab (bbox z -67.7..-64.2, x 54.7..853) with 2 "components".
    Q = np.asarray(Q, float)
    return smin(body_cut(Q), plate(Q), COVE) if COVE > 0 else np.minimum(body_cut(Q), plate(Q))

r = mesh_extract(union, bmin - np.array([0, 0, T + 0.01]), bmax, h=H)
V, F = np.asarray(r[0], float), np.asarray(r[1], int)
tag = 'plate_weld' if WELD > 0 else 'plate_noweld'
np.savez(OUT + '/%s.npz' % tag, V=V, F=F)

# --- 3. closure: welded is one closed solid; touching is not ------------------------------------------------------------
cl = CR.closure(V, F, n=200)
for e in cl['edge']:
    print('closure comp %d: %d faces, %d edges, %d edges not shared by exactly two faces'
          % (e['component'], e['faces'], e['edges'], e['not_two']))
print('CLOSURE ray parity: %d/%d odd rays' % (cl['odd_rays'], cl['n_rays']))
M = K.Mesh(V, F)
rep0 = K.component_roles(M)
print('topology %d components, depth %s, roles %s, material volume %.5f m3'
      % (M.n_comp, rep0['depth'].tolist(), rep0['role'].tolist(), M.volume))

# --- 1. flatness, with its control --------------------------------------------------------------------------------------
def flatness(P, what):
    P = np.asarray(P, float)
    if len(P) < 4:
        return None
    c = P.mean(0)
    u, s, vt = np.linalg.svd(P - c, full_matrices=False)
    n = vt[2]
    return float(np.abs((P - c) @ n).max())

near_top = (np.abs(V[:, 2] - z0) < 0.5 * H)
outside = np.asarray(g_env(V), float) > 0
# and AWAY FROM THE RIM: within half a cell of the plane the corner shoulder also has vertices, and they are off the
# plane by construction. A flatness that includes the fillet measures the fillet (measured: 0.49 cells before this).
interior = sd_rect(V) < -H
# SELECT BY DISTANCE FROM THE FEATURE UNDER TEST, NOT BY DISTANCE TO THE PLANE. The cove's blend region reaches about
# COVE from the body surface, so every vertex within that reach of the body is fillet, not plate. The old window
# (clear of the body by more than one cell) swallowed the cove and reported the fillet as a wobble: 0.34 cells.
G_V = np.asarray(g_env(V), float)
clear_of_body = G_V > max(H, COVE)
top = V[near_top & interior & clear_of_body]
curved = V[np.abs(V[:, 2] - z0) > 1e-3]
ft = flatness(top, 'plate top'); fc = flatness(curved, 'body')
if len(top):
    at_plane = float(np.mean(np.abs(top[:, 2] - z0) < 1e-9))
    print('FLATNESS phase check: %.1f%% of the plate top vertices sit exactly on z0 = %.3f mm' % (100 * at_plane, 1000 * z0))
print('FLATNESS plate top: %s over %d vertices' % (
    ('%.3f mm = %s' % (1000 * ft, K.counts_in_units(ft, H, M.edge_median))) if ft is not None else 'no vertices on the plane', len(top)))
old = V[near_top & interior & (G_V > H)]
if len(old):
    fo = flatness(old, 'x')
    print('FLATNESS old selector (clear of the body by one cell, includes the cove): %.3f mm = %s'
          % (1000 * fo, K.counts_in_units(fo, H, M.edge_median)))
print('FLATNESS control (the body above the plate, same instrument): %.1f mm = %s'
      % (1000 * fc, K.counts_in_units(fc, H, M.edge_median)))

# --- 2. declared thickness against the mesh -----------------------------------------------------------------------------
bot = V[(np.abs(V[:, 2] - (z0 - T)) < 0.5 * H)]
meas = float(np.abs(bot[:, 2] - z0).max()) if len(bot) else float('nan')
try:
    if not np.isfinite(meas):
        raise P1.PreconditionError('measured thickness is NaN - nothing was measured')
    P1.declared_vs_measured('plate thickness', T, meas, tol_m=0.0005, h_m=H)
    THICK = 'PASS: declared %.2f mm, measured %.2f mm' % (1000 * T, 1000 * meas)
except P1.PreconditionError as e:
    THICK = 'REFUSED: ' + str(e)
print('DECLARED VS MEASURED ' + THICK)
if np.isfinite(meas):
    try:
        P1.feature_cells('plate thickness', meas, H, H, min_cells=2.0)
        print('FEATURE CELLS plate thickness: %.2f mm = %.2f cells (measured, not declared)' % (1000 * meas, meas / H))
    except P1.PreconditionError as e:
        print('FEATURE CELLS REFUSED: %s' % e)

# --- 4. the plate must not poke through the body ------------------------------------------------------------------------
side = V[(np.abs(V[:, 2] - (z0 - 0.5 * T)) < 0.6 * T) & (np.abs(sd_rect(V)) < 1e-9)]
gs = np.asarray(g_env(side), float) if len(side) else np.array([np.inf])
print('POKE-THROUGH plate side walls: %d vertices, closest to the body %.2f mm (positive = clear)'
      % (len(side), 1000 * gs.min()))

footer = ('floor plate: %.1f mm thick, floor at %.1f mm, weld %.2f cells; plate top flat to %.4f mm; body cut at the floor and '
          'unioned one cell deep' % (1000 * T, 1000 * z0, WELD / H, 1000 * (ft if ft is not None else 0)))
rep, M2 = K.analyse(V, F, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=18,
                    out_prefix=OUT + '/' + tag, title='floor plate: a %.1f mm plate under the body, welded %.1f mm' % (1000 * T, 1000 * WELD),
                    footer=footer, h=H)
rep['flags'].insert(0, 'CLOSURE %s: %d components, %d boundary edges, %d/%d odd rays' % (
    'PASS' if cl['closed'] else 'FAIL', M.n_comp, sum(e['not_two'] for e in cl['edge']), cl['odd_rays'], cl['n_rays']))
rep['flags'].insert(0, 'DECLARED VS MEASURED ' + THICK)
print('REP KEYS', sorted(rep.keys()))
for k in sorted(rep.keys()):
    if 'resol' in k.lower() or 'floor' in k.lower():
        print('resolution detail', k, rep[k])
print('VERDICT', rep['verdict'])
print('flags', rep['flags'][:4])
