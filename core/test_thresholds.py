"""Pin for engine/thresholds: the margin instrument must tell DEAD BY MARGIN from DEAD BY PATHWAY, and it must be shown doing it
with a controller and an inert parameter that are known in advance.

The case: TIP_VMIN looked inert because the run was building a different tree. Once the right tree was built the comparison sat
at 0.2x of its threshold - crossed constantly - and the parameter was in charge all along. A single "inert" verdict would have
retired a parameter that was doing the work.
"""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
from engine.thresholds import ThresholdRecorder

ok = True
def chk(name, cond, extra=''):
    global ok
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    ok = ok and bool(cond)

# ---- a KNOWN CONTROLLER: a comparison that straddles its threshold on every evaluation
r = ThresholdRecorder()
r.declare('grow_tips/vigour_min')
for v in (0.4, 0.6, 0.45, 0.55):
    r.check('grow_tips/vigour_min', v, 0.5)
t = r.taxonomy('grow_tips/vigour_min')
chk('a comparison that straddles its line is IN CHARGE', t['state'] == 'in_charge', t)
chk('its smallest margin is 0.05, a tenth of the threshold',
    abs(r._d['grow_tips/vigour_min']['min_ratio'] - 0.1) < 1e-12, r._d['grow_tips/vigour_min']['min_ratio'])
chk('it crossed three times in four evaluations', r._d['grow_tips/vigour_min']['crossed'] == 3,
    r._d['grow_tips/vigour_min']['crossed'])
chk('and it is not flagged always-past', t['always_past'] is False, t)

# ---- a KNOWN INERT PARAMETER: evaluated every time, never within 100x of its threshold
r.check('fade_width', 100.0, 1.0)
t = r.taxonomy('fade_width')
chk('a comparison 100x from its line is DEAD BY MARGIN, not dead by pathway', t['state'] == 'dead_by_margin', t)
chk('dead by margin has evaluations to its name', r._d['fade_width']['n'] == 1, r._d['fade_width']['n'])

# ---- DEAD BY PATHWAY: declared, never evaluated. Nothing reached it, and no threshold change can help
r.declare('tip_angle_max')
t = r.taxonomy('tip_angle_max')
chk('a declared comparison that was never evaluated is DEAD BY PATHWAY', t['state'] == 'never_evaluated', t)
chk('the two faults are never merged', r.taxonomy('fade_width')['state'] != r.taxonomy('tip_angle_max')['state'])
chk('an undeclared, unevaluated name is unknown rather than dead', r.taxonomy('never mentioned') is None)

# ---- a comparison that is always on the far side is flagged, and the report does not decide which fault that is
r.check('wall', 0.9, 1.0)
chk('always past is flagged on its own', r.taxonomy('wall')['always_past'] is True, r.taxonomy('wall'))

# ---- coverage: the counts name every state, and a row exists for the never-evaluated one
c = r.counts()
chk('coverage counts the never-evaluated comparison', c['declared'] == 2 and c['evaluated'] == 3 and c['never_evaluated'] == 1, c)
chk('coverage counts one of each state it claims', c['in_charge'] == 2 and c['dead_by_margin'] == 1, c)
rep = r.report()
chk('the report prints a row for the never-evaluated comparison',
    'tip_angle_max' in rep and 'DEAD BY PATHWAY' in rep, [l for l in rep.splitlines() if 'tip_angle' in l])
chk('the report prints the coverage line', 'coverage:' in rep, rep.splitlines()[-1])
chk('the controller is ranked first, the inert one below it',
    rep.index('grow_tips/vigour_min') < rep.index('fade_width'), rep.splitlines()[1:4])

# ---- a nan is refused: nan > t is False and min(inf, nan) is inf, so a nan would file as a 100x inert margin
for bad in (float('nan'), float('inf'), -float('inf')):
    try:
        r.check('nan probe', bad, 1.0); chk('refuses a non-finite value %r' % bad, False)
    except ValueError as e:
        chk('refuses a non-finite value %r' % bad, 'not finite' in str(e), str(e)[:60])
try:
    r.check('nan threshold', 1.0, float('nan')); chk('refuses a non-finite threshold', False)
except ValueError:
    chk('refuses a non-finite threshold', True)
chk('the refused comparisons left no row behind', 'nan probe' not in r.report() and 'nan threshold' not in r.report())

# ---- an empty recorder says so instead of printing a clean bill
e = ThresholdRecorder()
chk('an empty report says nothing was checked', 'NOTHING WAS CHECKED' not in e.report() and
    'nothing was checked' in e.report(), e.report())
e.reset()
r.reset()
chk('reset clears both the rows and the declarations', r.counts()['declared'] == 0 and r.counts()['evaluated'] == 0, r.counts())

# THE MARGINAL BAND: within one order of magnitude but not reaching the line. Found by mutation - collapsing the band into
# dead_by_margin survived every other case here, which left a whole state unpinned.
m = ThresholdRecorder()
m.check('nearly_there', 3.0, 1.0)                 # min ratio 2.0: connected, close, never reached
chk('a comparison at twice its threshold is MARGINAL, not dead', m.taxonomy('nearly_there')['state'] == 'marginal',
    m.taxonomy('nearly_there'))
chk('and the report says so', 'marginal' in m.report().splitlines()[-1], m.report().splitlines()[-1])
m.check('far_off', 50.0, 1.0)
chk('marginal and dead by margin are different rows in one report',
    m.taxonomy('nearly_there')['state'] != m.taxonomy('far_off')['state'], (m.taxonomy('nearly_there'), m.taxonomy('far_off')))
chk('coverage counts the marginal one separately', m.counts()['marginal'] == 1 and m.counts()['dead_by_margin'] == 1, m.counts())

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
