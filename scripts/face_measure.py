#!/usr/bin/env python3
"""scripts/face_measure.py: the same landmarks measured on OUR head and on the real head scan, in one table.

Both are in our frame: z up, face at -y, nose tips on the same point and nose-tip-to-crown equal (see scenes/face_vs_scan.py).
Every number is MESH (a measurement of the thing), millimetres, and the station is printed beside it so a number is never
quoted away from where it was taken. Positive y is BACK: a smaller y is further forward.
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import head_masses as HM
import face_vs_scan as FVS

def ours():
    V, F = HM.head(); return V

def section(V, F, x0=0.0005):
    """The mesh's own section on the plane x = x0: every triangle that crosses it gives a segment; the FRONT boundary
    (smallest y) per 0.4 mm z bin is the sagittal profile. Exact, and it does not care about vertex density."""
    P = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        A, B = V[F[:, a]], V[F[:, b]]
        m = (A[:, 0] - x0) * (B[:, 0] - x0) < 0
        if m.any():
            t = (x0 - A[m, 0]) / (B[m, 0] - A[m, 0])
            P.append(np.stack([A[m, 1] + t * (B[m, 1] - A[m, 1]), A[m, 2] + t * (B[m, 2] - A[m, 2])], 1))
    P = np.vstack(P)
    bins = np.arange(-0.12, 0.13, 0.0004)
    idx = np.digitize(P[:, 1], bins)
    prof = {}
    for i in range(1, len(bins)):
        m = idx == i
        if m.any():
            prof[0.5 * (bins[i - 1] + bins[i])] = float(P[m, 0].min())
    return prof

def front_y(prof, z):
    v = [prof[k] for k in prof if abs(k - z) < 0.0015]
    return min(v) * 1e3 if v else float('nan')

def widest_x(V, z, dz=0.0015):
    m = np.abs(V[:, 2] - z) < dz
    return float(V[m, 0].max() - V[m, 0].min()) * 1e3 if m.any() else float('nan')

def cheek_y(V, x, z, dx=0.004, dz=0.004):
    m = (np.abs(np.abs(V[:, 0]) - x) < dx) & (np.abs(V[:, 2] - z) < dz)
    return float(V[m, 1].min()) * 1e3 if m.any() else float('nan')

OV = ours(); OF = HM.head()[1]
SV, SF, SN = FVS.scan()
OP, SP = section(OV, OF), section(SV, SF)

print('%8s %10s %10s %8s' % ('z mm', 'ours y', 'scan y', 'delta'))
for z in (40, 34, 30, 26, 22, 18, 14, 10, 4, -2, -8, -14, -20, -26, -32, -40, -46, -52, -58, -64, -70, -80, -90):
    a, b = front_y(OP, z / 1e3), front_y(SP, z / 1e3)
    print('%8.0f %10.1f %10.1f %8.1f' % (z, a, b, a - b))

print('\nfeature                          ours      scan     delta (ours - scan)')
def row(name, a, b, unit='mm'):
    print('%-30s %8.1f %9.1f %10.1f' % (name, a, b, a - b))
# brow: frontmost point of the brow ridge
def min_y(P, z0, z1):
    v = [P[k] for k in P if z0 - 0.001 < k < z1 + 0.001]
    return min(v) * 1e3 if v else float('nan')
row('brow front y (z 28-33)', min_y(OP, .028, .033), min_y(SP, .028, .033))
row('nasion y (z 16-21)', min_y(OP, .016, .021), min_y(SP, .016, .021))
row('nasion dip vs brow', min_y(OP, .016, .021) - min_y(OP, .028, .033), min_y(SP, .016, .021) - min_y(SP, .028, .033))
row('nose tip y', min_y(OP, -.030, -.022), min_y(SP, -.030, -.022))
row('upper lip front y (z -50..-46)', min_y(OP, -.050, -.046), min_y(SP, -.050, -.046))
row('lower lip front y (z -66..-60)', min_y(OP, -.066, -.060), min_y(SP, -.066, -.060))
row('chin front y (z -92..-84)', min_y(OP, -.092, -.084), min_y(SP, -.092, -.084))
row('cheek front y (x 44-48, z -12..-6)', cheek_y(OV, .046, -.009), cheek_y(SV, .046, -.009))
row('head width at ears z -20', widest_x(OV, -.020), widest_x(SV, -.020))
row('head width at brow z 30', widest_x(OV, .030), widest_x(SV, .030))
row('head width at jaw z -60', widest_x(OV, -.060), widest_x(SV, -.060))
