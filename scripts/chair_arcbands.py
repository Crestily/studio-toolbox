"""ARC-MATCHED BAND COUNT: the facet bands along a scanline, against the surface the scanline actually crosses.

A flat-shaded curved surface changes tone once per triangle it crosses, so a scanline's band count is a statement about
how many cells the line travelled across, not about the shape. This measures both numbers on the SAME scanline: the
plateaus in the flat render, the triangles the line crosses, the 3D arc length of the surface under it, and the arc in
cells. Then the same scanlines in the split render, where the bands should be gone.

usage: python3 scripts/chair_arcbands.py [mesh.npz]        (DITHER is forced off: a plateau count needs exact plateaus)
"""
import sys, os, json
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(ROOT, 'core')]
import formcheck1 as FC

NPZ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'renders', 'chair', 'measure_moulded_p6_4e40ffd5', 'mesh_h4.0mm.npz')
SPLIT = FC.shading_split_deg()
COVE = np.array([-0.202, -0.192, 0.425])
DIR = np.array([-0.55, -0.75, 0.36]); d = DIR / np.linalg.norm(DIR)
u = np.array([0.0, 0.0, 1.0]); u = u - (u @ d) * d; u /= np.linalg.norm(u)
R = np.stack([np.cross(u, d), u, d])
SCALE, SIZE, SS = 2800.0, 480, 2
CELL = float(os.environ.get('H', '0.004'))

z = np.load(NPZ); M = FC.Mesh(z['V'].astype(float), z['F'].astype(int))
NC = FC.sheet_normals(M, 'split', SPLIT)
rows = [int(SIZE * f) for f in (0.30, 0.40, 0.50, 0.60)]

def world(rr, X, Y):
    """the 3D point under a pixel of the supersampled buffer"""
    S = SIZE * SS; s = SCALE * SS
    xc = (X + 0.5 - S / 2) / s
    yc = (S / 2 - (Y + 0.5)) / s
    zc = rr['zbuf'][Y, X]
    return COVE + xc * R[0] + yc * R[1] + zc * R[2]

def bands_and_jumps(v, vis):
    """A BAND is a plateau of at least 3 px at one grey level with a step at each end: a facet under flat shading. A
    smooth gradient is not a band however many levels it passes through - consecutive pixels differ by one level, so its
    plateaus are 1-2 px and its jumps are 1 level. Counting distinct levels instead would call a smooth ramp 77 bands,
    which is the measurement mistake this function exists to avoid."""
    runs, jumps2, cur, n = 0, 0, None, 0
    for i in range(len(v)):
        if not vis[i]:
            if cur is not None and n >= 3: runs += 1
            cur, n = None, 0
            continue
        q = int(round(float(v[i]) * 255.0))
        if cur is None or q != cur:
            if cur is not None and n >= 3: runs += 1
            if cur is not None and abs(q - cur) >= 2: jumps2 += 1
            cur, n = q, 1
        else:
            n += 1
    if cur is not None and n >= 3: runs += 1
    return runs, jumps2


def segments(vis):
    """contiguous visible runs: a scanline can cross two surfaces, and an arc that jumps between them is not an arc"""
    out, i = [], 0
    while i < len(vis):
        if not vis[i]:
            i += 1; continue
        j = i
        while j + 1 < len(vis) and vis[j + 1]:
            j += 1
        out.append((i, j)); i = j + 1
    return out


res = {}
for mode in ('flat', 'split'):
    rr = FC.rasterise(M.V, M.F, R, COVE, SCALE, SIZE, SS, shading=mode, Nc=(None if mode == 'flat' else NC))
    im = FC.shade(rr)
    if im.shape[0] != rr['mask'].shape[0]:        # supersampled buffers: work on the buffer, not the downsampled image
        im = np.repeat(np.repeat(im, SS, 0), SS, 1)
    for row in rows:
        Y = int(row * SS)
        line = {}
        vis = rr['mask'][Y].copy()
        segs = segments(vis)
        if not segs:
            res['%s row %d' % (mode, row)] = dict(empty=True); continue
        a0, b0 = max(segs, key=lambda t: t[1] - t[0])          # the longest contiguous crossing
        idx = np.arange(a0, b0 + 1)
        pts = np.array([world(rr, int(i), Y) for i in idx])
        arc = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
        fids = rr['fid'][Y, idx]
        ntri = 1 + int((np.diff(fids) != 0).sum())
        nb, nj = bands_and_jumps(im[Y], vis)
        # AT THE TRIANGLE BOUNDARIES THEMSELVES: the step a facet boundary makes in this mode, measured where the boundary
        # is, not counted over the whole row. This is the direct form of the question "are the bands facets or gradient".
        bd = np.nonzero(np.diff(fids) != 0)[0]
        g = np.array([float(im[Y, idx[k + 1]] - im[Y, idx[k]]) * 255.0 for k in bd]) if len(bd) else np.zeros(1)
        steps = np.abs(g)
        line.update(bands=int(nb), jumps_2_levels=int(nj), triangles_crossed=ntri, arc_mm=1000 * arc, arc_cells=arc / CELL,
                    px=int(len(idx)), segments=len(segs),
                    step_at_triangle_boundary_median=float(np.median(steps)),
                    step_at_triangle_boundary_p90=float(np.percentile(steps, 90)),
                    boundaries_over_2_levels=int((steps > 2).sum()), boundaries=int(len(steps)))
        res['%s row %d' % (mode, row)] = line
        print('%-5s row %3d px: bands %3d  jumps>=2 levels %3d  triangles crossed %3d  arc %6.1f mm = %5.2f cells  (%d segments)'
              % (mode, row, nb, nj, ntri, line['arc_mm'], line['arc_cells'], len(segs)))
        print('%-5s row %3d px: bands %3d  triangles crossed %3d  arc %6.1f mm = %5.2f cells' % (
            mode, row, line['bands'], ntri, line['arc_mm'], line['arc_cells']))
print()
for row in rows:
    f = res.get('flat row %d' % row, {}); s = res.get('split row %d' % row, {})
    if f.get('empty') or s.get('empty'): continue
    print('row %3d: arc %.1f cells, %d triangles | flat: %d of %d boundaries step >2 levels, median step %.1f, p90 %.1f | split: %d of %d, median %.1f, p90 %.1f'
          % (row, f['arc_cells'], f['triangles_crossed'], f['boundaries_over_2_levels'], f['boundaries'],
             f['step_at_triangle_boundary_median'], f['step_at_triangle_boundary_p90'],
             s['boundaries_over_2_levels'], s['boundaries'], s['step_at_triangle_boundary_median'], s['step_at_triangle_boundary_p90']))
out = os.path.join(ROOT, 'renders', 'chair', 'arcbands_%gdeg.json' % SPLIT)
json.dump(dict(mesh=NPZ, split_deg=SPLIT, cell_mm=1000 * CELL, window=dict(centre=COVE.tolist(), scale_px_per_m=SCALE, px=SIZE),
               rows=res), open(out, 'w'), indent=1)
print('wrote', os.path.relpath(out, ROOT))
