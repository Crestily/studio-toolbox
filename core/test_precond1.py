"""Pinned: precond1 refuses or warns on the three declared-number-against-the-grid faults measured tonight,
and every message carries both numbers (the declared value and the cell)."""
import sys, warnings
sys.path.insert(0, '.')
import precond1 as P
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

# 1. feature under two cells: the 1.2 mm vane at a 6 mm cell extracted an EMPTY mesh.
#    Each case measures first: feature_cells now refuses a name with no measurement in this run.
P.reset_measured()
for _n, _d in (('vane', 0.0012), ('post', 0.024), ('ok', 0.012)):
    P.declared_vs_measured(_n, _d, _d, 1e-6, h_m=0.0015)
try:
    P.feature_cells('vane', 0.0012, 0.006, 0.006); chk('1.2 mm vane at 6 mm cell refused', False)
except P.PreconditionError as e:
    msg = str(e)
    chk('1.2 mm vane at 6 mm cell refused', '1.2 mm' in msg and 'cell = 6' in msg and '0.20 cells' in msg and 'h = 6' in msg, msg[:90])
try:
    P.feature_cells('post', 0.024, 0.0437, 0.0437); chk('24 mm post at h 0.0437 refused', False)
except P.PreconditionError as e:
    chk('24 mm post at h 0.0437 refused', '0.55 cells' in str(e) and 'h = 43.7' in str(e), str(e)[:90])
chk('12 mm feature at 6 mm cell passes (2.00 cells)', P.feature_cells('ok', 0.012, 0.006, 0.006) == 2.0)

# 2. wall an exact multiple of the cell: 12 mm at h 0.0015 gave 2712 degenerate faces; h 0.0014 is clean
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter('always')
    r = P.wall_on_grid('cavity', 0.012, 0.0015)
    chk('12 mm wall at h 0.0015 warns', len(w) == 1 and r['ratio'] == 8.0 and '2712' in str(w[0].message), 'ratio 8.0')
    r = P.wall_on_grid('cavity', 0.012, 0.0014)
    chk('12 mm wall at h 0.0014 silent', len(w) == 1 and abs(r['ratio'] - 8.571) < 0.01, 'ratio 8.57')

# 3. faces coincident within a cell
chk('AABB gap positive', abs(P.solid_gap([0, 0, 0], [1, 1, 1], [1.0024, 0, 0], [2, 1, 1]) - 0.0024) < 1e-9)
chk('AABB overlap negative', abs(P.solid_gap([0, 0, 0], [1, 1, 1], [0.9, 0, 0], [2, 1, 1]) + 0.1) < 1e-9)
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter('always')
    P.coincident('rail', 'post', 0.0024, 0.006)
    chk('faces within one cell warn', len(w) == 1 and '0.40 cells' in str(w[0].message), str(w[0].message)[:70])
    P.coincident('rail', 'post', 0.012, 0.006)
    chk('faces two cells apart silent', len(w) == 1)
# 4. outline normalisation: an outline spanning +/-1 passes; one spanning 0.15 refuses with the factor printed
import numpy as _np
chk('outline spanning +/-1 passes', P.outline_normalisation('ok section', lambda u: _np.stack([_np.cos(2*_np.pi*u), _np.sin(2*_np.pi*u)], 1), 0.034, 0.034)['u'] > 0.99)
try:
    P.outline_normalisation('wing section', lambda u: _np.stack([_np.cos(2*_np.pi*u), 0.15*_np.sin(2*_np.pi*u)], 1), 0.034, 0.034)
    chk('6.7x-thin outline refused', False)
except P.PreconditionError as e:
    m = str(e)
    chk('6.7x-thin outline refused', '0.150' in m and '1.000' in m and '6.67x too thin' in m, m[:100])
# declared_vs_measured: a declared dimension is a claim about the build. Fires on the hollow's real shortfall, reads zero when
# the build matches. Worked example: 10.00 mm declared, 6.532 mm achieved on the hollow envelope.
try:
    P.declared_vs_measured('wall thickness', 0.010, 0.006532, tol_m=0.001, h_m=0.004)
    chk('declared_vs_measured refuses a shortfall', False, 'it did not fire on 6.532 vs 10.000 mm')
except P.PreconditionError as e:
    chk('declared_vs_measured refuses a shortfall', 'DECLARED 10.000 mm' in str(e) and 'MEASURED 6.532 mm' in str(e), str(e)[:100])
chk('declared_vs_measured silent when it matches', abs(P.declared_vs_measured('wall thickness', 0.010, 0.0101, tol_m=0.001, h_m=0.004) - 0.0001) < 1e-9, '')

# --- a precondition is not satisfied by the ABSENCE of a measurement (authoring agent: nan printed PASS)
import math
P.reset_measured()
try:
    P.declared_vs_measured('wall', 0.010, float('nan'), 0.0005, h_m=0.0015); chk('nan measured value is refused', False)
except Exception as e:
    chk('nan measured value is refused, and says no measurement was taken', 'not finite' in str(e) and 'no measurement was taken' in str(e), str(e)[:70])
chk('a refused nan leaves no measurement on record', P.measured_names() == [], P.measured_names())

try:
    P.feature_cells('wall thickness', 0.010, 0.006, 0.006); chk('feature_cells refuses a name that was never measured', False)
except Exception as e:
    chk('feature_cells refuses a name that was never measured, and names the configuration',
        'not been called' in str(e) and 'wall thickness' in str(e), str(e)[:80])

P.declared_vs_measured('wall thickness', 0.010, 0.0098, 0.0005, h_m=0.0015, cell_m=0.006)
chk('a passing measurement is recorded', P.measured_names() == ['wall thickness'], P.measured_names())
chk('feature_cells then works for that name', P.feature_cells('wall thickness', 0.010, 0.005, 0.005) == 2.0)
try:
    P.feature_cells('a different wall', 0.010, 0.005, 0.005); chk('the record is per name, not global', False)
except Exception:
    chk('the record is per name, not global', True)
P.reset_measured()

# FLATNESS HAS A FLOOR, and the floor is 0.14 cells: a perfectly flat plane measures 0.14 cells through surface nets and can
# never measure zero at any cell size. A zero tolerance is a zero no build can reach, so every flatness measurement would fail
# against it and the honest answer would read as a defect.
chk('the floor is declared once, at 0.14 cells', P.EXTRACTOR_FLATNESS_FLOOR == 0.14, P.EXTRACTOR_FLATNESS_FLOOR)
chk('a tolerance below the floor is raised to it', abs(P.flatness_tol(0.002) - 0.00028) < 1e-12, P.flatness_tol(0.002))
chk('a caller tolerance above the floor is kept', abs(P.flatness_tol(0.002, 0.001) - 0.001) < 1e-12, P.flatness_tol(0.002, 0.001))
chk('a plane measuring 0.14 cells passes against the floor',
    abs(P.declared_vs_measured('flat plane', 0.0, 0.00028, 1e-6, cell_m=0.002, flatness=True) - 0.00028) < 1e-12)
chk('the floored tolerance is on the record, next to the caller tolerance',
    abs(P._MEASURED['flat plane']['tol_m'] - 0.00028) < 1e-12 and P._MEASURED['flat plane']['flatness'] is True,
    P._MEASURED['flat plane'])
try:
    P.declared_vs_measured('bad plane', 0.0, 0.0003, 1e-6, cell_m=0.002, flatness=True)
    chk('a plane worse than the floor still refuses, and says the floor is what it measured against', False)
except P.PreconditionError as e:
    chk('a plane worse than the floor still refuses, and says the floor is what it measured against',
        'EXTRACTOR_FLATNESS_FLOOR = 0.14 cells' in str(e) and '0.15 cells' in str(e), str(e)[-120:])
try:
    P.declared_vs_measured('no cell', 0.0, 0.0001, 1e-6, flatness=True)
    chk('a flatness measurement with no cell refuses rather than guessing the floor', False)
except P.PreconditionError as e:
    chk('a flatness measurement with no cell refuses rather than guessing the floor', 'needs the cell' in str(e), str(e)[:60])
# and the floor does not leak into ordinary measurements: a wall with a zero tolerance still refuses a 0.1 mm error
try:
    P.declared_vs_measured('wall', 0.010, 0.0101, 1e-6, cell_m=0.002)
    chk('the floor does not soften an ordinary dimension', False)
except P.PreconditionError:
    chk('the floor does not soften an ordinary dimension', True)
P.reset_measured()

print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)