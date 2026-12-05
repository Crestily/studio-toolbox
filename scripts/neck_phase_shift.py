#!/usr/bin/env python3
"""THE HALF-CELL SHIFT, on the head: do the neck band's stripes move with the sampling origin, or stay with the body?

THE TEST, in one run. Mesh the SAME body twice, with the sampling grid's origin at z = bmin and at bmin + half a cell, and compare
the rows down the front of the neck. The body does not move between the runs, so a comparison in world z is a comparison in the
body's own frame.
  - stripes that MOVE BY HALF A CELL with the origin are the sampling: the author is the mesher's faceting on this surface, which is
    a resolution question.
  - stripes that STAY where they were are in the geometry, and the facet rings are excluded as the author.

HOW THE GRID IS MOVED WITHOUT TOUCHING THE BODY. mass1.fillet_fuse builds the fused field and meshes it over a box taken from the
fields' own bmin/bmax. Shifting every field's bmin by half a cell moves the grid nodes and nothing else - the field functions do
not read bmin. The masses themselves are CAPTURED from scenes/head_masses.py through a wrapper around mass1.fillet_fuse, so this
file does not copy the scene and cannot drift from it.

AND A NULL RESULT THAT MATTERS, kept from the first version of this test: on the ideal straight cylinder the band is on, there is
NOTHING to move - the side wall's normal has no z component (row identically zero) and the front depth is constant to double
precision. A perfect cylinder's faceting cannot author these stripes, so whatever does is in the blended surface or in the sampler,
and only the head can tell which.

usage: python3 scripts/neck_phase_shift.py [--cell 1.6] [--out renders/neck/phase_shift.json]
"""
import argparse, json, os, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import mass1
import head_masses as H

LO, HI = -170.0, -110.0            # mm: the band, clear of the mandible body (its lowest point is -107 mm)
BW = 0.4


def capture_masses(cell):
    """Build the head once and keep the mass list scenes/head_masses.py handed to fillet_fuse."""
    cap = {}
    orig = mass1.fillet_fuse
    def wrapper(fields, radii, **kw):
        cap['fields'] = list(fields); cap['radii'] = list(radii); cap['kw'] = dict(kw)
        return orig(fields, radii, **kw)
    mass1.fillet_fuse = wrapper
    try:
        H._head(cell * 1e-3, True)
    finally:
        mass1.fillet_fuse = orig
    return cap


def mesh_shifted(cap, shift_mm):
    fields = []
    for f in cap['fields']:
        g = f
        if hasattr(f, 'bmin'):
            bmin = np.array(f.bmin, float); bmax = np.array(f.bmax, float)
            def g(Q, _f=f, _bmin=bmin, _bmax=bmax, _s=shift_mm * 1e-3):
                return _f(Q)
            g.bmin = bmin + np.array([0, 0, shift_mm * 1e-3]); g.bmax = bmax
        fields.append(g)
    V, F = mass1.fillet_fuse(fields, cap['radii'], **cap['kw'])
    return V * 1e3, F


def rows(V, F):
    c = V[F].mean(1)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-30)[:, None]
    m = (c[:, 2] >= LO) & (c[:, 2] <= HI) & (np.abs(c[:, 0]) < 25) & (c[:, 1] < -10) & (fn[:, 1] < 0)
    b = np.arange(LO, HI + BW, BW)
    nz = np.zeros(len(b) - 1); dep = np.zeros(len(b) - 1); cnt = np.zeros(len(b) - 1)
    i = np.digitize(c[m, 2], b) - 1
    np.add.at(nz, i, fn[m, 2]); np.add.at(dep, i, V[F[m]][:, :, 1].min(1)); np.add.at(cnt, i, 1)
    g = cnt >= 2
    zn = nz[g] / cnt[g]; yn = dep[g] / cnt[g]
    def detr(a):
        k = min(41, (len(a) // 4) * 2 + 1)
        d = a - np.convolve(a, np.ones(k) / k, mode='same')
        h = k // 2
        return d[h:-h]
    print('   bins: %d of %d hold 2 or more faces (%.0f per cent)' % (g.sum(), len(g), 100 * g.mean()))
    return detr(zn), detr(yn), int(m.sum())


def ring_phase(V, cell):
    """Where the surface vertices sit modulo the cell: a ring structure shows as a peak, and its PHASE is the thing the half-cell
    shift moves. The circular mean is the phase, R is how concentrated the ring is (R near 1 = all in one ring, near 0 = uniform)."""
    sel = (V[:, 2] >= LO) & (V[:, 2] <= HI) & (np.abs(V[:, 0]) < 25) & (V[:, 1] < 0)
    z = V[sel, 2]
    r = np.mod(z, cell)
    ang = 2 * np.pi * r / cell
    R = float(np.abs(np.exp(1j * ang).mean()))
    cm = float((np.angle(np.exp(1j * ang).mean()) / (2 * np.pi) * cell) % cell)
    h, e = np.histogram(r, bins=16, range=(0, cell))
    return cm, R, h, int(len(z))


def period(a, bw=BW):
    if np.abs(a).max() < 1e-12:
        return None, 0.0
    n = len(a); ac = np.correlate(a, a, 'full')[n - 1:]; ac /= ac[0]
    lag = np.arange(len(ac)) * bw
    sel = (lag > 0.4) & (lag < 6.0)
    j = np.argmax(ac * sel)
    return float(lag[j]), float(ac[j])


def lag_between(a, b, bw=BW):
    n = len(a); a = a - a.mean(); b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    if den <= 0:
        return float('nan'), float('nan')
    c = np.correlate(a, b, 'full')
    lag = (np.arange(len(c)) - (n - 1)) * bw
    sel = np.abs(lag) <= 3.0
    k = np.argmax(c * sel)
    return float(lag[k]), float(c[k] / den)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=1.6)
    ap.add_argument('--out', default='renders/neck/phase_shift.json')
    a = ap.parse_args()
    cap = capture_masses(a.cell)
    print('captured %d masses from scenes/head_masses.py (radii %s)' % (len(cap['fields']), cap['radii'][:4]))
    res = {}
    for name, sh in (('phase 0', 0.0), ('half cell', a.cell / 2)):
        V, F = mesh_shifted(cap, sh)
        dn, dy, nf = rows(V, F)
        pn, an = period(dn); pd, ad = period(dy)
        print('%-9s shift %+.2f mm: %d verts, %d faces in the band' % (name, sh, len(V), nf))
        print('   facet-normal row: std %.5f, autocorrelation period %s mm (value %.3f)'
              % (dn.std(), 'none' if pn is None else '%.2f' % pn, an))
        print('   front-depth row : std %.4f mm, autocorrelation period %s mm (value %.3f)'
              % (dy.std(), 'none' if pd is None else '%.2f' % pd, ad))
        cm, R, h, nz = ring_phase(V, a.cell)
        print('   VERTEX RINGS mod the cell: %d verts, phase %.3f mm, concentration R %.3f; 16 bins of %.2f mm: %s'
              % (nz, cm, R, a.cell / 16, h.tolist()))
        res[name] = dict(shift_mm=sh, ring_phase_mm=cm, ring_R=R, ring_hist=h.tolist(), ring_n=nz, n_verts=int(len(V)), faces_in_band=nf, norm_std=float(dn.std()), norm_period_mm=pn,
                         norm_ac=an, depth_std_mm=float(dy.std()), depth_period_mm=pd, depth_ac=ad, _dn=dn, _dy=dy)
    ln, cn = lag_between(res['phase 0']['_dn'], res['half cell']['_dn'])
    ld, cd = lag_between(res['phase 0']['_dy'], res['half cell']['_dy'])
    half = a.cell / 2
    # THE RING PHASE IS THE TEST. A binned row cross-correlation cannot resolve half a cell when its bins are a quarter of one -
    # measured here: at 0.4 mm bins the lag comes back as +-0.40 mm, one bin, which is the bin and not the band.
    # The phase is measured MODULO the cell, so a shift of +0.804 mm and one of -0.796 mm are the same measurement. Both are
    # reported, and the test is on the magnitude: the cell is 1.600 mm, so half of it can be reached from either side.
    dpos = (res['half cell']['ring_phase_mm'] - res['phase 0']['ring_phase_mm']) % a.cell
    dphi = dpos if dpos <= half else dpos - a.cell
    print('\nTHE SHIFT BETWEEN THE TWO RUNS (half a cell is %.2f mm):' % half)
    print('   RING PHASE moves %+.3f mm, or %+.3f mm the other way round the cell (asked for %+.3f) - the test'
          % (dpos, dpos - a.cell, half))
    print('   ring concentration R: %.3f at phase 0 against %.3f shifted (same rings, moved)'
          % (res['phase 0']['ring_R'], res['half cell']['ring_R']))
    print('   for the record, the 0.4 mm-binned rows move %+.2f mm (normal) and %+.2f mm (depth): one bin, so they cannot resolve this'
          % (ln, ld))
    moved = abs(abs(dphi) - half) < 0.05
    verdict = ('THE STRIPES MOVE WITH THE ORIGIN by %.3f mm for a %.3f mm shift (residual %.3f mm): they are the SAMPLING GRID - '
               'the author is the mesher\'s ring structure on this surface, one ring per cell'
               % (abs(dphi), half, abs(abs(dphi) - half))
               if moved else
               'THE STRIPES STAY WHERE THEY WERE (ring phase moved %.3f mm against a %.3f mm shift): the grid is excluded and the '
               'band is in the geometry or in something the grid does not touch' % (abs(dphi), half))
    print('   VERDICT: %s' % verdict)
    for k in res:
        res[k].pop('_dn'); res[k].pop('_dy')
    res['shift'] = dict(cell_mm=a.cell, half_cell_mm=half, ring_phase_shift_mm=dphi, ring_R_p0=res['phase 0']['ring_R'],
                        ring_R_shift=res['half cell']['ring_R'], ring_phase_shift_pos_mm=dpos, norm_lag_mm=ln, norm_corr=cn, depth_lag_mm=ld, depth_corr=cd, verdict=verdict)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(res, open(a.out, 'w'), indent=1)
    print('wrote %s' % a.out)


if __name__ == '__main__':
    main()
