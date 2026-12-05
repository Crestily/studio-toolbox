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

# THE THREE CONSUMERS ARE WHERE THE FIX LANDS. A verdict line is only useful if the lines people actually read and paste
# carry the arm, and two of them carried PROSE that ASSERTED the arm instead - "exact triangle test" as fixed text, which a
# plane-only run would have printed as a lie. Checked on the SOURCE with ast: an arm expression in the line's own format
# args, and no hard-coded arm claim anywhere in the file. A revert to `si['verdict']` with prose fails this.
import ast
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONSUMERS = {'scripts/chair_measure.py': 'chair_measure PASS line',
             'scripts/form1_panels.py': 'form1_panels four-verdict line',
             'scripts/chair_report.py': 'chair_report verdict line'}
CLAIMS = ['exact triangle test', 'exact test', '(exact)']
for rel, what in CONSUMERS.items():
    src = open(os.path.join(ROOT, rel)).read()
    tree = ast.parse(src)
    chk('%s builds its line from an arm, not a bare verdict' % what,
        'arm_label' in src or 'self_intersection_arm' in src)
    # ONLY STRING CONSTANTS COUNT. A comment that explains which prose was removed is not a claim to a reader; a string the
    # program can print is. Grepping the raw source would fail on the note saying the claim is gone.
    strs = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    hits = sorted({c for c in CLAIMS for v in strs if c in v})
    chk('%s no longer asserts the arm in prose' % what, not hits, str(hits))
    # the arm must be in the format ARGS of a VERDICT-shaped line, not merely imported somewhere in the file
    found = False
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            fmt = node.left
            if isinstance(fmt, ast.Constant) and isinstance(fmt.value, str) and fmt.value.strip().startswith('VERDICT'):
                if 'arm' in ast.dump(node.right):
                    found = True
    chk('%s puts the arm in the VERDICT line\'s own format args' % what, found)

# A VERDICT THAT DOES NOT NAME ITS ARM CANNOT REACH A PUSH. Printing ARM UNSTATED loudly is not refusing it. The gate treats
# such a line as a refusal whatever the file's exit code, and this exercises the gate's OWN functions rather than a copy of
# the rule - if the refusal is removed, this goes red.
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import pins as PINS
CLEAN = ('pin output\n'
         'VERDICT  fold-backs PASS | resolution floor PASS | self-intersection PASS [exact+pierce@b62c1c2] | creases scored\n'
         'ASSERTIONS EXECUTED: 4\n')
UNSTATED = ('pin output\n'
            'VERDICT  fold-backs PASS | resolution floor PASS | self-intersection PASS [ARM UNSTATED] | creases scored\n'
            'ASSERTIONS EXECUTED: 4\n')
MENTION = ('PASS a verdict with no arm prints ARM UNSTATED\n'
           'VERDICT  fold-backs PASS | resolution floor PASS | self-intersection PASS [exact+pierce@b62c1c2] | creases scored\n')
_u = PINS.unstated_in(UNSTATED)
chk('the gate catches an ARM UNSTATED verdict line', len(_u) == 1 and 'ARM UNSTATED' in _u[0], str(_u))
chk('the gate leaves a line that names its arm alone', PINS.unstated_in(CLEAN) == [], str(PINS.unstated_in(CLEAN)))
chk('a non-VERDICT line mentioning the phrase is not a verdict', PINS.unstated_in(MENTION) == [], str(PINS.unstated_in(MENTION)))
chk('a run whose only fault is the unstated line is RED', PINS.status_for(0, _u) == 'red', PINS.status_for(0, _u))
chk('the same exit code with a clean line is green', PINS.status_for(0, []) == 'green')
chk('a failing file stays red with a clean line', PINS.status_for(1, []) == 'red')

# A VERDICT FILE CANNOT BE WRITTEN WITHOUT AN ARM. The artefact is what gets quoted, so the artefact is where the refusal
# belongs: a print can be read past, a file that never appears cannot. Same form as the gate - not a print, a refusal.
import tempfile
_td = tempfile.mkdtemp(prefix='verdict_arm_')
_good = os.path.join(_td, 'good.txt')
_bad = os.path.join(_td, 'bad.txt')
_noarm = os.path.join(_td, 'noarm.txt')
_clean_line = FC.verdict_line(dict(fold_backs='PASS', resolution_floor='PASS', self_intersection=r_ex['verdict'],
                                   self_intersection_arm=FC.arm_label(r_ex), creases='scored'))
chk('a verdict file with an arm is written', FC.write_verdict_file(_good, _clean_line) == _good
    and open(_good).read().strip() == _clean_line.strip())
try:
    FC.write_verdict_file(_bad, FC.verdict_line(dict(fold_backs='PASS', resolution_floor='PASS',
                                                     self_intersection='PASS', creases='scored')))
    chk('a verdict file with ARM UNSTATED is REFUSED', False, 'it was written')
except ValueError as e:
    chk('a verdict file with ARM UNSTATED is REFUSED', True, str(e)[:90])
chk('and the refused file does not exist', not os.path.exists(_bad))
try:
    FC.write_verdict_file(_noarm, 'VERDICT  fold-backs PASS | resolution floor PASS | self-intersection PASS | creases scored')
    chk('a verdict line with no [arm@commit] at all is REFUSED', False, 'it was written')
except ValueError as e:
    chk('a verdict line with no [arm@commit] at all is REFUSED', True, str(e)[:90])
chk('and that file does not exist either', not os.path.exists(_noarm))
try:
    FC.write_verdict_file(os.path.join(_td, 'empty.txt'), '')
    chk('an empty verdict line is REFUSED', False, 'it was written')
except ValueError:
    chk('an empty verdict line is REFUSED', True)
chk('the consumers write their verdict files through the refusing writer',
    all('write_verdict_file' in open(os.path.join(ROOT, r)).read()
        for r in ('scripts/chair_measure.py', 'scripts/chair_report.py')))
# form1_panels draws its verdict onto a PNG instead of a text file; a PNG gets quoted the same way, so it refuses too.
_panels = open(os.path.join(ROOT, 'scripts/form1_panels.py')).read()
chk('the panel sheet refuses to draw a verdict line with no arm',
    'REFUSED to draw a verdict sheet' in _panels and 'ARM_RE' in _panels)
import shutil as _sh
_sh.rmtree(_td, ignore_errors=True)

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
