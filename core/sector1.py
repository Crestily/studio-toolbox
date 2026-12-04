"""sector1: angular-sector check for any radial stack of sheets around an axis. numpy only. Knows no object.
Question it answers: where do two sheets occupy the SAME place at the same radius and height, side by side in azimuth, with their angular
extents overlapping? That is the lateral crossing that tilt spacing and radial offsets (nest1.stack_offsets) cannot fix.
  sector_check(points, axis_origin, axis, dr, dz, u=None, u_min=0.0, nbins=10)
    points: list of (n_i,3) world sample points of each sheet's mid surface (dense enough that every dr x dz cell it passes through holds points)
    axis_origin, axis: the stack axis. dr, dz: cell size in radius and height (use thickness + clearance).
    For each sheet and each (radius band, height band) cell it passes through: its angular half-width hw (half the azimuth span of its points in the cell)
    and the azimuth of its centre. For each cell holding several sheets, every pair gets ratio = (hw_i + hw_j) / azimuth gap between centres.
    ratio > 1 means the two angular extents overlap in the same cell, i.e. the sheets sit in the same place.
  Returns SectorResult: .pairs  list of dict(i, j, r, z, ratio, hw_i, hw_j, gap)   every overlapping pair-cell (ratio > 1)
                         .per_sheet (n,) worst ratio per sheet, .bad_sheets, .by_u (nbins,) overlapping pair-cells per length band if u given,
                         .need   per sheet: how much narrower (as a fraction of its half-width in the worst cell) it must be so no cell exceeds 1
                         .cells  number of multi-sheet cells examined.
  Necessary condition for a crossing, not a proof: sheets in one cell that overlap in azimuth could still be separated by less than the cell size.
"""
import numpy as np


def _wrap(a): return (a + np.pi) % (2 * np.pi) - np.pi


class SectorResult:
    def __init__(self, pairs, per_sheet, need, by_u, cells):
        self.pairs, self.per_sheet, self.need, self.by_u, self.cells = pairs, per_sheet, need, by_u, cells
        self.bad_sheets = [int(i) for i in np.where(per_sheet > 1.0)[0]]
    def message(self):
        return '%d overlapping pair-cells over %d multi-sheet cells; %d of %d sheets involved; worst ratio %.2f; by length band %s' % (
            len(self.pairs), self.cells, len(self.bad_sheets), len(self.per_sheet), float(self.per_sheet.max() if len(self.per_sheet) else 0), None if self.by_u is None else self.by_u.tolist())


def sector_check(points, axis_origin=(0, 0, 0), axis=(0, 0, 1), dr=0.016, dz=0.016, u=None, u_min=0.0, nbins=10, min_pts=2):
    o = np.asarray(axis_origin, float); a = np.asarray(axis, float); a = a / np.linalg.norm(a)
    e1 = np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0]); e1 /= np.linalg.norm(e1); e2 = np.cross(a, e1)
    cells = {}
    ucell = {}
    for si, P in enumerate(points):
        P = np.asarray(P, float) - o; z = P @ a; x = P @ e1; y = P @ e2; r = np.hypot(x, y); az = np.arctan2(y, x)
        keep = np.ones(len(P), bool) if u is None else (np.asarray(u[si]) >= u_min)
        ir = np.floor(r / dr).astype(int); iz = np.floor(z / dz).astype(int)
        key = ir * 100003 + iz
        for k in np.unique(key[keep]):
            m = keep & (key == k)
            if m.sum() < min_pts: continue
            c = np.arctan2(np.sin(az[m]).mean(), np.cos(az[m]).mean()); dev = _wrap(az[m] - c)
            cells.setdefault(k, []).append((si, c, float(dev.min()), float(dev.max()), float(r[m].mean()), float(z[m].mean()), None if u is None else float(np.asarray(u[si])[m].mean())))
    pairs = []; n = len(points); worst = np.zeros(n); need = np.zeros(n); multi = 0
    for k, lst in cells.items():
        if len(lst) < 2: continue
        multi += 1
        for ia in range(len(lst)):
            for ib in range(ia + 1, len(lst)):
                A, B = lst[ia], lst[ib]
                if A[0] == B[0]: continue
                hwa, hwb = (A[3] - A[2]) / 2, (B[3] - B[2]) / 2
                gap = abs(_wrap(A[1] - B[1]))
                # azimuth intervals as [c+lo, c+hi]; overlap if the gap between centres is below the sum of the signed extents toward each other
                d = _wrap(B[1] - A[1]); ea = A[3] if d > 0 else -A[2]; eb = -B[2] if d > 0 else B[3]
                ratio = (ea + eb) / max(gap, 1e-9)
                if ratio > 1.0:
                    pairs.append(dict(i=A[0], j=B[0], r=A[4], z=A[5], ratio=float(ratio), hw_i=hwa, hw_j=hwb, gap=gap, u=A[6]))
                    for s_, e_ in ((A[0], ea), (B[0], eb)):
                        worst[s_] = max(worst[s_], ratio); need[s_] = max(need[s_], max(0.0, 1.0 - 1.0 / ratio))
    by_u = None
    if u is not None and pairs:
        by_u = np.histogram([p['u'] for p in pairs], bins=nbins, range=(0, 1))[0]
    elif u is not None:
        by_u = np.zeros(nbins, int)
    return SectorResult(pairs, worst, need, by_u, multi)
