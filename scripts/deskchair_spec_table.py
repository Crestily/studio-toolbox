"""deskchair_spec_table: writes data/desk_chair/spec_table.json from data/desk_chair/spec.json.
Two kinds of cell. DECISION cells are the lane's own design choices, written here by hand with the line that made them.
JOINT cells are computed from the certified joint spec: one .joint_axis and one .joint_range per joint.
A joint gets a RANGE cell only when its axis is exactly a world axis, because the viewer turns a joint about one letter
(x, y or z) - a range cell on an axis it cannot express would produce a slider that turns the part about the wrong line,
which is worse than no slider. Those joints carry an UNRESOLVED axis cell naming the true vector and what would settle it.
The column is prismatic: its range cell is metres, marked motion 'prismatic', and it is inert until the viewer can slide.
usage: deskchair_spec_table.py [--print]"""
import os, sys, json
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'desk_chair')

DECISION = {
 'seat.rim_start': dict(state='rule', value=0.60, unit='rho', source='decision 10:52, rim B: roll-off starts at rho 0.60, drop 38 (deskchair_build.py zseat)'),
 'back.rim_start': dict(state='rule', value=0.75, unit='rho', source='decision, rim B on the back: roll-off starts at rho 0.75, drop 14 (deskchair_build.py wback)'),
 'seat.wall_mm': dict(state='rule', value=24.0, unit='mm', source='SEAT_T, cushion wall (deskchair_build.py:27)'),
 'back.wall_mm': dict(state='rule', value=24.0, unit='mm', source='BACK_T, cushion wall (deskchair_build.py:60)'),
 'seat.grid_nu': dict(state='rule', value=72, unit='samples', source='freeform_patch nu=72; a floor on the sampling, not the design (onset 58.47 at this grid vs 33.09 on the 288-576 ladder)'),
 'back.grid_nu': dict(state='rule', value=72, unit='samples', source='freeform_patch nu=72; floor on the sampling (onset 59.78 at this grid vs 31.34 on the ladder)'),
 'seat.corner_collapse': dict(state='rule', value='one triangle per corner, corner vertex folded into its neighbour along one parameter edge', source='deskchair_parts.collapse_corners, accepted on four criteria'),
 'back.corner_collapse': dict(state='rule', value='one triangle per corner, corner vertex folded into its neighbour along one parameter edge', source='deskchair_parts.collapse_corners, accepted on four criteria'),
 'sleeve.bore': dict(state='unresolved', value='none - the sleeve is a solid', source='column_inner starts at z 0.307 above the sleeve top at 0.306, so travel opens 61.0 mm at +0.060 m and 101.0 mm at +0.100 m; no bore was cut'),
 'fork0.pieces': dict(state='rule', value=5, unit='solids', source='bool1.union of housing + bridge + 2 plates + axle (deskchair_export.py:33)'),
 'wheel0.bore_mm': dict(state='rule', value=6.0, unit='mm', source='bool1.subtract cylinder r24 minus bore r6 (deskchair_export.py:40)'),
}
LETTER = {0: 'x', 1: 'y', 2: 'z'}


def axis_letter(ax):
    """the single letter the viewer can turn about, or None when the axis is not a world axis."""
    a = np.asarray(ax, float); n = np.linalg.norm(a)
    if n == 0: return None
    a = a / n
    for i in range(3):
        if abs(abs(a[i]) - 1.0) < 1e-9: return LETTER[i]
    return None


def cells(spec):
    T = dict(DECISION)
    for j in spec['joints']:
        n = j['name']; ax = j['axis']; letter = axis_letter(ax)
        prism = (j['type'] == 'prismatic')
        axv = [round(float(x), 6) for x in ax]
        if letter:
            T[n + '.joint_axis'] = dict(state='rule', value=letter, unit='direction', source='spec.json joint %s axis %s' % (n, axv), motion='prismatic' if prism else 'rotation')
        else:
            T[n + '.joint_axis'] = dict(state='unresolved', value=axv, unit='direction', source='spec.json joint %s axis %s' % (n, axv),
                                        settle='the viewer turns a joint about one letter (x, y or z); this axis is not a world axis, so it needs an arbitrary-axis slider before it can be driven', motion='rotation')
        if not letter:
            continue
        if prism:
            lo, hi = j['range_m']
            T[n + '.joint_range'] = dict(state='rule', value=[float(lo), float(hi)], unit='m', motion='prismatic',
                                         source='certified travel, spec.json joint %s range_m' % n,
                                         note='a TRANSLATION. The viewer turns joints, so this cell is inert until a prismatic slider exists; a rotation slider on it would be wrong.')
        else:
            T[n + '.joint_range'] = dict(state='assumed', value=[0.0, 360.0], unit='deg', motion='rotation',
                                         source='continuous joint: the lane never set a limit, so this is the full turn as a slider range, chosen here and marked assumed rather than rule')
    return T


if __name__ == '__main__':
    spec = json.load(open(os.path.join(D, 'spec.json')))
    T = cells(spec)
    if '--print' in sys.argv:
        for k in sorted(T): print('%-28s %-11s %s' % (k, T[k]['state'], str(T[k]['value'])[:64]))
    else:
        json.dump(T, open(os.path.join(D, 'spec_table.json'), 'w'), indent=1)
        print('wrote data/desk_chair/spec_table.json  cells %d' % len(T))
