"""First deliverable of the Completeness Gate: the lamp's table, filled from its text description.
Text (translated): "a movable desk lamp containing two arms, joints, a base and a lamp".
The PARSE of that sentence into a spec below is by one author (an agent), not an independent reader. It is a hypothesis.
Run: python3 scenes/complete1_lamp.py
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import complete1 as C

LAMP = dict(
    parts={'base': {'kind': 'support'}, 'arm1': {'kind': 'link'}, 'arm2': {'kind': 'link'}, 'head': {'kind': 'housing'}},
    joints=['j_base', 'j_elbow', 'j_head'],
    joint_ends={'j_base': ('base', 'arm1'), 'j_elbow': ('arm1', 'arm2'), 'j_head': ('arm2', 'head')},
    user={})   # the text states parts and joints, nothing else

# a description from outside the lamp: a swing door in a frame. Same gate, different object, nothing edited.
DOOR = dict(
    parts={'frame': {'kind': 'support'}, 'leaf': {'kind': 'link'}},
    joints=['hinge'], joint_ends={'hinge': ('frame', 'leaf')}, user={})

def complete_answers(spec, reach):
    u = {('scope', 'overall_reach'): reach}
    for p, d in spec['parts'].items():
        if d['kind'] == 'support':
            u[(p, 'form')] = 'flat disc'
        if d['kind'] == 'housing':
            u[(p, 'form')] = 'cone shade'
            u[(p, 'open_closed')] = 'open shell, one end'
            u[(p, 'layer_count')] = 1          # a derived-by-nobody cell the open answer exposes: a shell's layer count is its own question
    u[(spec['joints'][0], 'joint_range')] = [0.0, 1.5]      # ONE range answer; the rule shares it
    s = dict(spec); s['user'] = u
    return s

def _short(v):
    if isinstance(v, dict):
        v = {k: x for k, x in v.items() if k != 'note'}
        return ' '.join('%s=%s' % (k, _short(x)) for k, x in v.items())
    if isinstance(v, float):
        return '%.3g' % v
    return str(v)


def phone_table(spec, T0, answers):
    """One row per cell, grouped by part, short. ~ marks an Assumed cell. The questions come first with how many cells each resolves."""
    out = ['QUESTIONS (%d), answer these and the gate opens' % len(C.questions(T0))]
    for q in C.questions(T0):
        base = {k: r['state'] for k, r in T0.items()}
        s = dict(spec); s['user'] = dict(answers[q['cell'] if q['dof'] == 'form' else q['dof']])
        T1 = C.table_for(s)
        n = sum(1 for k, r in T1.items() if base[k] == 'Unresolved' and r['state'] != 'Unresolved')
        out.append('? %-13s answering resolves %2d cells (%s)' % (q['cell'] if q['dof'] == 'form' else q['dof'], n, 'by itself' if n else 'none alone'))
    c = C.counts(T0)
    out.append('')
    out.append('%d cells: %d guessed (~), %d rule, %d user, %d open' % (c['cells'], c['Assumed'], c['Rule Derived'], c['User Supplied'], c['Unresolved']))
    out.append('POLICY (a choice, not a measurement): ' + C.POLICY)
    out.append('cell | state | rule | value | evidence or what would resolve it')
    groups = ['scope'] + list(spec['parts']) + list(spec['joints'])
    mark = {'Assumed': '~ guess', 'Rule Derived': 'rule', 'User Supplied': 'user', 'Unresolved': '? OPEN'}
    for g in groups:
        out.append('-- %s' % g)
        for dof in C.PART_DOFS + C.JOINT_DOFS + C.SCOPE_DOFS:
            r = T0.get((g, dof))
            if r is None: continue
            cf = r.get('needs_rule') or ('waits: ' + ','.join(r['blocked_by']) if r.get('blocked_by') else '') or (r['evidence'] or '')
            out.append('%s | %s | %s | %s | %s' % (dof.replace('open_closed', 'open / closed'), mark[r['state']], (r['rule'] or '').replace('R-', ''), _short(r['value']) if r['state'] != 'Unresolved' else '', cf))
    return '\n'.join(out)


if __name__ == '__main__':
    T = C.table_for(LAMP)
    ans = {'base.form': {('base', 'form'): 'flat disc'}, 'head.form': {('head', 'form'): 'cone shade'}, 'overall_reach': {('scope', 'overall_reach'): 0.6}, 'open_closed': {('head', 'open_closed'): 'open shell'},
           'joint_range': {('j_base', 'joint_range'): [0.0, 1.5]}}
    print(phone_table(LAMP, T, ans))
    print()
    print('CLUSTERS (cells that share one cause, after the answers):')
    T2 = C.build(complete_answers(LAMP, 0.6))
    for root, below in sorted(C.clusters(T2).items()):
        print('%s -> %d cells' % (root, len(below)))
    rm = C.roadmap(T)
    for sec, lab in (('to write', 'RULES TO WRITE: cells that become derivable, marginal, in order'), ('needs cases', 'RULES NEEDING CASES: cells that become Rule Derived, marginal, in order')):
        print('\n%s (sums to %d)' % (lab, sum(e['n'] for e in rm[sec])))
        for e in rm[sec]: print('%2d  %s' % (e['n'], e['rule']))
    ce = C.ceiling(T)
    print('\nThe %d to write is what remains if no question is answered; answering fills cells directly (User Supplied) and removes them from the rules\' work.' % sum(e['n'] for e in rm['to write']))
    print('A GUESS TURNS GREEN ONLY WHEN HE SAYS THE VALUE WAS RIGHT. THE BUILD CAN ONLY TAKE GREEN AWAY.')
    print('Of %d guesses a build can: contradict cleanly %d, fail ambiguously %d (rule reads a guess), do nothing %d (no check)' % (ce['total'], len(ce['clean']), len(ce['ambiguous']), len(ce['none'])))
    print('no channel either way: ' + ', '.join(ce['none']))
    try:
        C.build(LAMP)
    except C.Incomplete as e:
        print('\nREFUSED:', e)
    print('after the answers (reach, joint range, open/closed, two forms, head layer count):', C.counts(T2)); print('inventory:', C.required_features(T2, LAMP))
