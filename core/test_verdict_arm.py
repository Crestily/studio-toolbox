"""Pinned: a self-intersection verdict prints its own ARM and its code commit, and a verdict with no arm is malformed LOUDLY.

WHY THIS EXISTS: tonight the exact self-intersection arm existed for eight minutes (15:09 to 15:17) WITHOUT its pierce
filter, and a number measured inside that window and written down later is invisible to any commit-time check. The only
durable defence is that the line itself says which arm produced it, so a verdict without an arm cannot be quoted by
accident - it is a malformed line rather than a clean one.

THE TEST CAN FAIL in both directions: a mesh where the two arms genuinely disagree is used, so a label that was hard-coded
or a line that printed the verdict without the arm would go red. And the no-arm case must print ARM UNSTATED - if a
verdict could ever print without its arm, this file goes red.

Run: python3 core/test_verdict_arm.py
"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formcheck1 as FC

ok = True


def chk(name, cond, note=''):
    global ok
    ok &= bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + (('  ' + note) if note else ''))


# a pair that straddles both planes and does NOT pierce: the exact arm passes it, the plane-only arm fails it, so the two
# arms are distinguishable by VERDICT as well as by label. A mesh the arms agreed on could not test the label.
A = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
B = np.array([[0.5, 0.8, -1.0], [0.9, 0.8, -1.0], [0.7, 0.8, 1.0]], float)
M = FC.Mesh(np.vstack([A, B]), np.array([[0, 1, 2], [3, 4, 5]]))

r_ex = FC.self_intersections(M, exact=True)
r_pl = FC.self_intersections(M, exact=False)
chk('the exact arm labels itself', r_ex['arm'] == 'exact+pierce', r_ex['arm'])
chk('the plane-only arm labels itself', r_pl['arm'] == 'plane-only', r_pl['arm'])
chk('the label carries the code commit', FC.arm_label(r_ex).endswith('@' + FC.code_commit()), FC.arm_label(r_ex))
chk('the two arms disagree on this mesh, so the label is not the only difference',
    r_ex['verdict'] != r_pl['verdict'], '%s against %s' % (r_ex['verdict'], r_pl['verdict']))

line_ex = FC.verdict_line(dict(fold_backs='PASS', resolution_floor='PASS', self_intersection=r_ex['verdict'],
                               self_intersection_arm=FC.arm_label(r_ex), creases='scored'))
line_pl = FC.verdict_line(dict(fold_backs='PASS', resolution_floor='PASS', self_intersection=r_pl['verdict'],
                               self_intersection_arm=FC.arm_label(r_pl), creases='scored'))
chk('the printed line names the exact arm', 'exact+pierce@' in line_ex, line_ex)
chk('the printed line names the plane-only arm', 'plane-only@' in line_pl, line_pl)

# THE CONTROL THAT CAN FAIL: a verdict dict with no arm must not print a clean line
line_no = FC.verdict_line(dict(fold_backs='PASS', resolution_floor='PASS', self_intersection='PASS', creases='scored'))
chk('a verdict with no arm prints ARM UNSTATED', 'ARM UNSTATED' in line_no, line_no)
chk('and the unstated line cannot be mistaken for either arm',
    'exact' not in line_no and 'plane-only' not in line_no, line_no)
chk('arm_label on a dict with no arm is UNSTATED, not a default', FC.arm_label({'verdict': 'PASS'}) == 'ARM UNSTATED')

# and check() must carry it through to the report it returns
# a cube for the analyse() leg: the two-triangle pair is too degenerate for the sections and proportions steps
CV = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
CF = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
               [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
try:
    rep, _ = FC.analyse(CV, CF)
    arm = rep['verdict'].get('self_intersection_arm')
    chk('check() carries the arm on its verdict dict', bool(arm) and '@' in str(arm), str(arm))
except Exception as e:                                    # the tiny mesh may be refused before the verdict
    chk('check() carries the arm on its verdict dict', False, 'check() raised: %r' % (e,))

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
