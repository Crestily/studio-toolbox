#!/usr/bin/env python3
"""The mesh against the field, in the neck band: is the 0.01 mm between the widest vertex and the envelope a sampler gap, a print
rounding, or a real disagreement?

WHAT THE 0.01 mm IS. The width row at 2.0 mm bins reads a mean of 48.99 mm against a field envelope of 49.000000 mm. Three
candidate explanations, and this file separates them:
  (a) NO VERTEX AT THE EQUATOR. The widest point of the section is one point; the mesher's vertices are scattered, so the widest
      vertex in any z bin sits a little off the equator, where the ellipse is genuinely narrower. Then the vertex is still ON the
      surface and the gap is a sampling fact about where vertices land, not an error.
  (b) PRINT ROUNDING. The row printed 48.99 with two decimals, so a gap of up to 0.005 mm is invisible in it.
  (c) A REAL DISAGREEMENT: the mesh sits inside the field by more than the mesher's tolerance.
THE TEST THAT SEPARATES THEM: evaluate the field AT THE VERTICES. If the vertices are on the surface, the field there is zero to the
mesher's tolerance and (a) is the answer. If the field at the vertices is negative by a systematic amount, the mesh is inside the
field and (c) is the answer, with that amount as its size.

AND THE SCALING: the same numbers at h 1.6, 0.8 and 0.4, because a sampler gap shrinks with the cell and a real disagreement does
not have to. usage: python3 scripts/neck_mesh_field_gap.py [--cells 1.6 0.8] [--out renders/neck/gap.json]
"""
import argparse, json, os, sys, time
import numpy as np
sys.path[:0] = ['core', 'scenes']
import mass1, head_masses as H

NECK_Z = -0.095 - 0.079
LO, HI = -170.0, -110.0            # mm: the band, clear of the mandible body (its lowest point is -107 mm)


def column():
    zn = NECK_Z * 1e3
    zf = zn - 76.0; zb = zf - 60.0
    zz = np.concatenate([[0.0, zn], zn - 76.0 * np.linspace(0, 1, 9)[1:], [zf - 35.0, zb + 15.0, zb]])
    ss = lambda t: t * t * (3 - 2 * t)
    t = np.clip((zn - zz) / 76.0, 0, 1); sh = ss(t) ** 0.8
    hw = 0.049 + (0.165 - 0.049) * sh
    hd = 0.050 + 0.024 * sh
    yc = 0.026 + 0.006 * sh
    hw[-2:] *= (0.8, 0.45); hd[-2:] *= (0.9, 0.6)
    return mass1.column(zz * 1e-3, hw, hd, yc)


def width(f, z, y=0.026, lo=0.0, hi=0.2):
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if f(np.array([[mid, y, z]]))[0] < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def column_band():
    """The SAME envelope as column(), cut to the band: a straight 49.0 x 50.0 mm cylinder over z -180..-100 mm. Used for the
    third scaling point, because the full 310 mm column at h 0.4 was killed on memory (exit 137) in this box."""
    zz = np.array([-0.180, -0.100])
    return mass1.column(zz, np.array([0.049, 0.049]), np.array([0.050, 0.050]), np.array([0.026, 0.026]))


def run(cell, mesh=None):
    t0 = time.time()
    f = column()
    if mesh == 'column':
        V, F = mass1.fillet_fuse([f], [0.0], h=cell * 1e-3)
    elif mesh == 'band':
        V, F = mass1.fillet_fuse([column_band()], [0.0], h=cell * 1e-3)
    elif mesh:
        d = np.load(mesh); V = d['V']; F = d['F']
    else:
        V, F = H._head(cell * 1e-3, True)
    Vm = V * 1e3
    m = (Vm[:, 2] >= LO) & (Vm[:, 2] <= HI) & (np.abs(Vm[:, 0]) < 60)
    P = V[m]
    fv = f(P)
    zs = np.arange(LO, HI, 1.0) * 1e-3
    wf = np.array([width(f, z) for z in zs]) * 1e3
    k = np.argmax(np.abs(Vm[m, 0]))
    vmax = Vm[m][k]
    af = np.abs(fv)
    # THE COLUMN'S OWN VERTICES: 23 per cent of the band's vertices belong to the mandible and the chin, whose field values are
    # metres away from the column's. Statistics on the column's surface are taken on |f| < 0.05 mm; the rest are counted, not used.
    own = af < 5e-5
    fv = fv[own]; af = af[own]
    out = dict(cell_mm=cell, n_column_verts=int(own.sum()), n_verts=int(len(V)), n_in_band=int(m.sum()), seconds=round(time.time() - t0, 1),
               field_at_verts=dict(mean_mm=float(1e3 * fv.mean()), median_mm=float(1e3 * np.median(fv)),
                                   max_abs_mm=float(1e3 * np.abs(fv).max()),
                                   min_mm=float(1e3 * fv.min()), max_mm=float(1e3 * fv.max()),
                                   frac_inside=float((fv < 0).mean()),
                                   frac_beyond_tol=float((af > 1e-8).mean()),
                                   p95_abs_mm=float(1e3 * np.percentile(af, 95)), p99_abs_mm=float(1e3 * np.percentile(af, 99)),
                                   frac_off_column=float((af > 5e-5).mean())),
               widest_vertex=dict(x_mm=float(vmax[0]), y_mm=float(vmax[1]), z_mm=float(vmax[2]),
                                  field_there_mm=float(1e3 * f(vmax[None, :] * 1e-3)[0])),
               field_width=dict(mean_mm=float(wf.mean()), max_mm=float(wf.max()), min_mm=float(wf.min())))
    print('h %.1f mm: %d verts, %d in the band, built in %.1f s' % (cell, len(V), m.sum(), out['seconds']))
    print('   THE COLUMN\'S OWN VERTICES IN THE BAND: %d of %d (the rest belong to the mandible/chin)' % (own.sum(), m.sum()))
    print('   FIELD AT THOSE VERTICES (mm): mean %+.6f  median %+.6f  min %+.6f  max %+.6f  max|f| %.6f'
          % (out['field_at_verts']['mean_mm'], out['field_at_verts']['median_mm'], out['field_at_verts']['min_mm'],
             out['field_at_verts']['max_mm'], out['field_at_verts']['max_abs_mm']))
    print('   fraction of band vertices INSIDE the field (f<0): %.3f   |f| p95 %.6f mm, p99 %.6f mm, fraction |f| > 0.05 mm (not the column): %.3f'
          % (out['field_at_verts']['frac_inside'], out['field_at_verts']['p95_abs_mm'], out['field_at_verts']['p99_abs_mm'],
             out['field_at_verts']['frac_off_column']))
    print('   WIDEST VERTEX IN THE BAND: x %.4f mm at (y %.2f, z %.2f) mm; the FIELD there is %+.6f mm'
          % (out['widest_vertex']['x_mm'], out['widest_vertex']['y_mm'], out['widest_vertex']['z_mm'], out['widest_vertex']['field_there_mm']))
    print('   FIELD WIDTH over the band (1 mm steps): mean %.6f mm, max %.6f, min %.6f'
          % (out['field_width']['mean_mm'], out['field_width']['max_mm'], out['field_width']['min_mm']))
    print('   GAP: field max %.6f mm - |widest vertex| %.4f mm = %+.4f mm'
          % (out['field_width']['max_mm'], abs(out['widest_vertex']['x_mm']),
             out['field_width']['max_mm'] - abs(out['widest_vertex']['x_mm'])))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cells', type=float, nargs='+', default=[1.6])
    ap.add_argument('--mesh', default='/tmp/head_sym_v2.npz')
    ap.add_argument('--band-only', action='store_true', help='mesh the band\'s 80 mm of the same cylinder, for a third cell size')
    ap.add_argument('--column-only', action='store_true', help='mesh the column ALONE at each cell: the sampler on the same cylinder')
    ap.add_argument('--out', default='renders/neck/gap.json')
    a = ap.parse_args()
    res = []
    for c in a.cells:
        res.append(run(c, 'band' if a.band_only else ('column' if a.column_only else (a.mesh if abs(c - 1.6) < 1e-9 else None))))
    if len(res) > 1:
        print('\nSCALING, cell %.1f -> %.1f mm (cells ratio %.3f):' % (res[0]['cell_mm'], res[-1]['cell_mm'], res[-1]['cell_mm'] / res[0]['cell_mm']))
        for r in res:
            print('   h %.1f: median field at the vertices %+.6f mm, |f| p95 %.6f mm, widest |x| %.4f mm, gap to the envelope %+.4f mm'
                  % (r['cell_mm'], r['field_at_verts']['median_mm'], r['field_at_verts']['p95_abs_mm'], abs(r['widest_vertex']['x_mm']),
                     r['field_width']['max_mm'] - abs(r['widest_vertex']['x_mm'])))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(res, open(a.out, 'w'), indent=1)
    print('wrote %s' % a.out)


if __name__ == '__main__':
    main()
