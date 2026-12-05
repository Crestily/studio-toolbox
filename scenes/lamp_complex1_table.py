"""Complex lamp (docs/LAMP_complex1_SPEC.md): the Completeness Gate run on the agreed spec, before any geometry.
Run: python3 scenes/lamp_complex1_table.py
The Gate's own inventory knows parts, joints and cavities only. The four junction features of this lamp (bore, stops, collar, blend)
are listed by this script as EXTRA required features and are NOT derived or checked by the Gate. The report says so."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import complete1 as C
import complete1_lamp as L

SPEC = L.LAMP   # same parts and joints as the lamp the Gate was written on: base, arm1, arm2, head(shade); j_base, j_elbow, j_head
REACH = 0.250 + 0.200   # arm1 + arm2, m (SPEC DESIGN: 250, 200 mm)
EXTRA = ['base.bore', 'base.stops', 'elbow_hub.bore', 'elbow_hub.stops', 'head.collar', 'head.collar_shade_blend', 'head.shade_collar_ssi']

def answers():
    s = L.complete_answers(SPEC, REACH)
    u = dict(s['user'])
    u[('base', 'form')] = 'flat disc with shoulder boss'
    u[('head', 'form')] = 'cone shade with collar'
    u[('j_base', 'joint_range')] = [0.0, 2.0071]    # 115 deg, SPEC
    s['user'] = u
    return s

def spec_answers():
    """Everything the SPEC gives (main's record of the frozen lamp, plus the agreed DESIGN dims), as User Supplied cells."""
    s = answers(); u = dict(s['user'])
    u[('j_elbow', 'joint_range')] = [0.0, 2.3562]            # 0..135 deg (SPEC)
    u[('j_head', 'joint_range')] = [-0.5236, 1.5708]         # -30..90 deg (SPEC)
    u[('j_base', 'joint_axis')] = 'z'                        # base swings about the vertical: ASSUMPTION of this lane, not in the SPEC
    for j in ('j_elbow', 'j_head'): u[(j, 'joint_axis')] = 'y'
    u[('arm1', 'target_dims')] = {'length': 0.250, 'section': 0.015}   # DESIGN length, SPEC 15 mm outside diameter
    u[('arm2', 'target_dims')] = {'length': 0.200, 'section': 0.015}
    u[('base', 'target_dims')] = {'diameter': 0.160, 'height': 0.012}  # DESIGN
    u[('head', 'target_dims')] = {'diameter': 0.110, 'length': 0.070}  # DESIGN: rim R55, height 70
    u[('head', 'smallest_feature')] = 0.003                            # DESIGN: shade wall 3.0 mm
    s['user'] = u
    return s

if __name__ == '__main__':
    try:
        C.build(SPEC)
        print('CONTROL FAILED: the unanswered spec was accepted'); sys.exit(1)
    except C.Incomplete as e:
        print('CONTROL (must refuse, and does):', e)
    T0 = C.table_for(SPEC)
    s = answers()
    T = C.build(s)
    asked = len(C.questions(T0))
    c = C.counts(T)
    print('asked (necessary and unresolved before answers): %d' % asked)
    print('counts after answers:', c)
    print('overridden: 0 (no answer differs from a rule-derived value: no Ledger record exists for this object)')
    fired = sorted({r['rule'] for r in T.values() if r['rule']})
    print('rules that fired:', ', '.join(fired))
    print('inventory (Gate):', C.required_features(T, s))
    print('inventory (EXTRA, script-level, unchecked by the Gate):', EXTRA)
    TS = C.build(spec_answers())
    print('\nWITH EVERY SPEC/DESIGN VALUE SUPPLIED: counts', {k: v for k, v in C.counts(TS).items() if k != 'policy'})
    led = C.Ledger()
    n_over = 0
    for k, r in TS.items():
        b = T[k]
        if r['state'] == 'User Supplied' and b['state'] == 'Assumed' and b.get('candidate'):
            d = led.override(b['candidate'], b['value'], r['value'], None)
            n_over += d
            if d: print('  OVERRIDE %-22s rule %-14s derived %s -> user %s' % (r['cell'], b['candidate'], b['value'], r['value']))
    print('overridden (user value differs from the Assumed candidate, beyond the rule tolerance): %d (reason None, in-memory ledger only)' % n_over)
    print()
    print(L.phone_table(SPEC, T0, {'base.form': {('base', 'form'): 'flat disc'}, 'head.form': {('head', 'form'): 'cone shade'}, 'overall_reach': {('scope', 'overall_reach'): REACH}, 'open_closed': {('head', 'open_closed'): 'open shell'}, 'joint_range': {('j_base', 'joint_range'): [0.0, 2.0071]}}).split('\n', 12)[0])
    print(C.render(T, s) if hasattr(C, 'render') else '')
