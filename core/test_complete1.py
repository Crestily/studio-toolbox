"""The Completeness Gate's own gate. Both directions, on cases it was not written from, one of them outside the lamp.
Run: python3 core/pinrun.py core/test_complete1.py     (or python3 core/test_complete1.py)
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scenes')]
import complete1 as C
import complete1_lamp as L


class NoRefusal(Exception):
    """The call that must refuse returned. Not an AssertionError, so no except clause here can swallow it."""


def main():
    for spec in (L.LAMP, L.DOOR):
        T = C.table_for(spec)
        for k, r in T.items():
            assert r['state'] in C.STATES
            if r['state'] == 'Assumed':
                assert r['who'] and r['when'] and r['settle'], k          # assumed fields required
            if r['state'] == 'Unresolved':
                assert r['value'] is None
        c = C.counts(T)
        assert sum(c[s] for s in C.STATES) == c['cells'] == len(T)
    # refuses: incomplete lamp and incomplete door
    for spec in (L.LAMP, L.DOOR):
        try:
            C.build(spec); raise NoRefusal('should refuse')
        except C.Incomplete as e:
            assert any(q['dof'] == 'overall_reach' for q in e.questions)
    # passes: complete lamp and complete door (answers given)
    for spec, R in ((L.LAMP, 0.6), (L.DOOR, 2.0)):
        T = C.build(L.complete_answers(spec, R))
        assert C.counts(T)['Unresolved'] == 0 and C.counts(T)['questions'] == 0
        assert set(C.required_features(T, spec)) >= set(spec['parts']) | set(spec['joints'])
    # control A: take one necessary answer out and the gate refuses again
    s = L.complete_answers(L.LAMP, 0.6); del s['user'][('scope', 'overall_reach')]
    try:
        C.build(s); raise NoRefusal('should refuse')
    except C.Incomplete as e:
        assert [q['dof'] for q in e.questions] == ['overall_reach']
    s = L.complete_answers(L.LAMP, 0.6); del s['user'][('head', 'open_closed')]
    try:
        C.build(s); raise NoRefusal('should refuse')
    except C.Incomplete as e:
        assert [q['cell'] for q in e.questions] == ['head.open_closed']
    # propagation: dims derived from overall_reach (User) are Assumed; a dim derived from an Assumed input stays Assumed
    T = C.table_for(L.complete_answers(L.LAMP, 0.6))
    assert T[('arm1', 'target_dims')]['state'] == 'Assumed'
    assert T[('arm1', 'smallest_feature')]['state'] == 'Assumed'
    assert T[('arm1', 'plane_of_extent')]['state'] == 'Assumed'
    assert T[('base', 'layer_count')]['state'] == 'Assumed' and T[('base', 'layer_count')]['candidate'] == 'R-layers'   # its input is a guess
    assert T[('base', 'plane_of_extent')]['state'] == 'Rule Derived' and T[('arm1', 'form')]['state'] == 'Assumed' and T[('arm1', 'form')]['candidate'] == 'R-form-link'
    # a user value wins over a rule
    s = L.complete_answers(L.LAMP, 0.6); s['user'][('arm1', 'layer_count')] = 2
    T = C.table_for(s); assert T[('arm1', 'layer_count')]['state'] == 'User Supplied' and T[('arm1', 'layer_count')]['value'] == 2
    # every rule has a counterexample that registers as an override; and a match does not
    ex = {'R-units': ({'units': 'm', 'up': 'z', 'forward': 'x', 'origin': 'floor point under the first support part'}, {'units': 'in'}),
          'R-layers': (1, 3), 'R-form-link': ('straight bar between its joints', 'curved arm'), 'R-closed': ('closed solid', 'hollow'), 'R-plane-ground': ({'normal': 'z'}, {'normal': 'x'}),
          'R-plane-link': ({'normal': 'y'}, {'normal': 'z'}), 'R-joint-type': ('revolute', 'ball'),
          'R-joint-axis': ('y', 'z'), 'R-joint-range': ([0, 1], [0, 3]), 'R-dims': ({'length': 1.0}, {'length': 2.0}),
          'R-feature': (0.015, 0.002)}
    for r in C.RULES:
        led = C.Ledger()
        assert r.id in ex and r.falsifier and r.source and r.settle
        assert led.override(r.id, ex[r.id][0], ex[r.id][1], 'derivation_wrong') is True
        assert led.override(r.id, ex[r.id][0], ex[r.id][0]) is False
    # numbers inside the tolerance are not overrides
    assert C.Ledger().override('x', 1.0, 1.2) is False and C.Ledger().override('x', 1.0, 1.4) is True
    # ledger verdict: no data, under min n, kept, clustered, scattered, reasoned. Nothing is deleted on a rate.
    led = C.Ledger(); assert 'UNDER REVIEW' in led.verdict('R-dims')['verdict']
    led.fire('a', 10); [led.override('a', 1.0, 5.0) for _ in range(2)]; assert led.verdict('a')['verdict'] == 'KEEP'
    led.fire('b', 10); [led.override('b', 1.0, v) for v in (5.0, 5.1, 4.9, 5.0, 5.05, 5.0)]
    assert led.verdict('b')['verdict'].startswith('MISSING INPUT')
    led.fire('c', 10); [led.override('c', 1.0, v) for v in (3.0, 9.0, 20.0, 5.0, 14.0, 40.0)]
    assert led.verdict('c')['verdict'].startswith('INTENTIONAL')
    led.fire('d', 2); [led.override('d', 1.0, 9.0) for _ in range(2)]; assert 'UNDER REVIEW' in led.verdict('d')['verdict']
    led.fire('e', 10); [led.override('e', 1.0, 9.0, 'intentional_variation') for _ in range(8)]       # many overrides, none counted
    v = led.verdict('e'); assert v['counted_against'] == 0 and v['verdict'] == 'KEEP'
    led.fire('f', 10); [led.override('f', 1.0, 9.0, 'derivation_wrong') for _ in range(6)]
    assert led.verdict('f')['verdict'].startswith('DEPRECATE')
    led.deprecate('f', '2026-12-05', 'rerun the lamp rule check with the new input')
    assert led.deprecated['f']['overrides'] and 'f' in led.deprecated and led.verdict('f')['verdict'].startswith('DEPRECATED')
    assert all(r.id not in led.deprecated for r in led.live_rules(C.RULES)) and len(C.RULES) == 11
    led.deprecated['R-dims'] = {}; assert 'R-dims' not in [r.id for r in led.live_rules(C.RULES)]
    try:
        led.override('x', 1, 2, 'because'); raise NoRefusal('override accepted a bad reason')
    except AssertionError:
        pass
    # sensitivity: seven measures; an interior-only DOF is necessary though the silhouette does not move
    assert len(C.MEASURES) == 7
    T = C.table_for(L.complete_answers(L.LAMP, 0.6)); r = T[('head', 'open_closed')]
    assert 'silhouette' not in r['predicted'] and C.is_necessary(r)
    C.set_measured(T, 'head.open_closed', {m: (m == 'feature_existence') for m in C.MEASURES}); assert C.is_necessary(r)
    C.set_measured(T, 'head.open_closed', {m: False for m in C.MEASURES}); assert not C.is_necessary(r)
    # cavity is a required feature when the part is open
    assert 'head.cavity' in C.required_features(C.build(L.complete_answers(L.LAMP, 0.6)), L.LAMP)
    # a rule that never fires cannot hide: a spec with a part kind no rule reaches leaves target_dims Unresolved
    odd = dict(parts={'p': {'kind': 'sheet'}}, joints=[], joint_ends={}, user={('scope', 'overall_reach'): 1.0})
    T = C.table_for(odd); assert T[('p', 'target_dims')]['state'] == 'Unresolved'
    # declared reads match what each rule's fn really reads (the graph cannot disagree with the rules)
    class Rec(dict):
        def __init__(self, d): dict.__init__(self, d); self.seen = set()
        def get(self, k, default=None): self.seen.add(k[1]); return dict.get(self, k, default)
    full = C.table_for(L.complete_answers(L.LAMP, 0.6)); sp = dict(L.complete_answers(L.LAMP, 0.6))
    sp['joints_of'] = lambda p: [j for j, (a, b) in sp['joint_ends'].items() if p in (a, b)]
    for r in C.RULES:
        seen = set()
        for (who, dof) in full:
            if dof == r.dof and r.applies(sp, full, who):
                rec = Rec(full); r.fn(sp, rec, who); seen |= rec.seen
        assert seen - {r.dof} == set(r.reads), (r.id, seen, r.reads)
    assert C.downstream_of('overall_reach') == {'target_dims', 'smallest_feature'}
    # a rule fires, the user overrides it WITH a reason; only derivation_wrong counts; the per-rule tolerance applies
    led = C.Ledger(); T = C.table_for(L.complete_answers(L.LAMP, 0.6)); d = T[('arm1', 'target_dims')]['value']
    led.fire('R-dims', 3)
    assert led.override('R-dims', d, {'length': d['length'] * 1.1, 'section': d['section']}) is False        # inside 25 percent
    assert led.override('R-dims', d, {'length': d['length'] * 2, 'section': d['section']}, 'intentional_variation') is True
    assert led.override('R-dims', d, {'length': d['length'] * 3, 'section': d['section']}, 'derivation_wrong') is True
    v = led.verdict('R-dims'); assert v['overridden'] == 2 and v['counted_against'] == 1 and v['by_reason']['intentional_variation'] == 1
    assert C.Ledger().override('R-feature', 0.015, 0.0125) is True and C.Ledger().override('R-dims', 0.015, 0.0125) is False   # tol per rule
    # an assumption propagated, then overridden AT ITS SOURCE: everything hanging off it moves together
    a, b = C.table_for(L.complete_answers(L.LAMP, 0.6)), C.table_for(L.complete_answers(L.LAMP, 0.9))
    cl = C.clusters(a); below = set(cl['scope.overall_reach'])
    assert below == {'%s.%s' % (p, d) for p in L.LAMP['parts'] for d in ('target_dims', 'smallest_feature')}, below
    moved = {r['cell'] for k, r in a.items() if r['value'] != b[k]['value']}
    assert moved == below | {'scope.overall_reach'}, moved ^ below       # exactly the cluster moved, nothing else did
    for c in below: assert a[tuple(c.split('.'))]['state'] == 'Assumed'
    # a mid-chain override: the user states arm1's dims; its feature follows, the other parts do not
    s = L.complete_answers(L.LAMP, 0.6); s['user'][('arm1', 'target_dims')] = {'length': 0.5, 'section': 0.02}
    c2 = C.table_for(s); assert c2[('arm1', 'smallest_feature')]['value'] == 0.02 and c2[('arm1', 'smallest_feature')]['state'] == 'Rule Derived'
    assert c2[('arm2', 'smallest_feature')]['value'] == a[('arm2', 'smallest_feature')]['value']
    # the policy: a cell is never both ruled and guessed
    assert (C.MIN_CASES, C.MIN_OBJECTS) == (3, 2) and '3 clean cases on 2 objects' in C.POLICY
    for spec in (L.LAMP, L.DOOR):
        for k, r in C.table_for(L.complete_answers(spec, 0.6)).items():
            if r['state'] == 'Rule Derived':
                assert r['rule'] and r['evidence'] in ('convention', 'deduction') and not r.get('candidate'), k
            if r['state'] == 'Assumed':
                assert r['rule'] is None, k
    lamp = C.table_for(L.complete_answers(L.LAMP, 0.6))
    assert {r['candidate'] for r in lamp.values() if r['state'] == 'Assumed' and r.get('candidate')} >= {'R-plane-link', 'R-joint-type', 'R-joint-axis'}
    assert sum(1 for r in lamp.values() if r['state'] == 'Rule Derived') == C.counts(lamp)['Rule Derived']
    # the head's FORM is a necessary cell no rule reaches: a description with no shade in it is refused
    T0 = C.table_for(L.LAMP); assert T0[('head', 'form')]['state'] == 'Unresolved' and T0[('base', 'form')]['state'] == 'Unresolved'
    assert T0[('arm1', 'form')]['state'] == 'Assumed' and T0[('arm1', 'form')]['evidence'].startswith('0 confirmed: none')
    s = L.complete_answers(L.LAMP, 0.6); del s['user'][('head', 'form')]
    try:
        C.build(s); raise NoRefusal('should refuse')
    except C.Incomplete as e:
        assert [q['cell'] for q in e.questions] == ['head.form']
    # a rule never fires on an input that does not exist: head.layer_count waits for head.open_closed
    T0 = C.table_for(L.LAMP)
    assert T0[('head', 'layer_count')]['state'] == 'Unresolved' and T0[('head', 'layer_count')]['value'] is None
    assert T0[('head', 'layer_count')]['blocked_by'] == ['head.open_closed'] and T0[('head', 'layer_count')]['blocked_rules'] == ['R-layers']
    s = dict(L.LAMP); s['user'] = {('head', 'open_closed'): 'open shell'}
    T1 = C.table_for(s)     # answered, but a shell is not derived: it is no longer blocked, it is a question of its own
    assert T1[('head', 'layer_count')]['state'] == 'Unresolved' and not T1[('head', 'layer_count')].get('blocked_by')
    assert 'layer_count' in [q['dof'] for q in C.questions(T1)]
    # for EVERY rule that reads something: leave a read unresolved and the rule's cell stays empty and names its blocker
    base_user = L.complete_answers(L.LAMP, 0.6)['user']
    cut = {'R-plane-link': ([r for r in C.RULES if r.id != 'R-joint-axis'], {}, ('arm1', 'plane_of_extent')),
           'R-dims': (C.RULES, {k: v for k, v in base_user.items() if k != ('scope', 'overall_reach')}, ('arm1', 'target_dims')),
           'R-feature': (C.RULES, {k: v for k, v in base_user.items() if k != ('scope', 'overall_reach')}, ('arm1', 'smallest_feature')),
           'R-layers': (C.RULES, {k: v for k, v in base_user.items() if k != ('head', 'open_closed')}, ('head', 'layer_count'))}
    cut['R-layers'][1].pop(('head', 'layer_count'), None)
    for r in C.RULES:
        if not r.reads:
            continue
        rules_, user, cell = cut[r.id]
        s = dict(L.LAMP); s['user'] = {k: v for k, v in user.items() if k != cell}
        row = C.table_for(s, rules_)[cell]
        assert row['state'] == 'Unresolved' and row['value'] is None and r.id in row['blocked_rules'], (r.id, row)
    # convention vs prediction. A convention claims nothing about the object: it reads nothing. A prediction has a track record or no confidence.
    for r in C.RULES:
        assert r.basis in ('convention', 'logic', 'prediction')
        if r.basis == 'convention':
            assert r.reads == () and C.rule_status(r)['ok']
        if r.basis == 'prediction':
            assert not C.rule_status(r)['ok']          # zero cases: cannot derive
    assert sorted(r.id for r in C.RULES if r.basis == 'convention') == ['R-plane-ground', 'R-units']
    base = C.table_for(L.complete_answers(L.LAMP, 0.6))
    assert C.counts(base)['Rule Derived'] == 2 and sorted(r['rule'] for r in base.values() if r['state'] == 'Rule Derived') == ['R-plane-ground', 'R-units']
    # a prediction derives only on the POLICY: 3 clean cases on 2 objects, no miss. Cases on ONE object never count.
    form = lambda led: C.table_for(L.complete_answers(L.LAMP, 0.6), ledger=led)[('arm1', 'form')]
    led = C.Ledger(); assert form(led)['state'] == 'Assumed'
    for _ in range(5): led.case('R-form-link', 'lamp', True)
    assert form(led)['state'] == 'Assumed' and '5 confirmed: lamp 5' in form(led)['evidence']          # a rule about lamps
    led.case('R-form-link', 'door', True)
    assert form(led)['state'] == 'Rule Derived' and form(led)['evidence'] == '6 confirmed: door 1, lamp 5; 0 contradicted; needs 3 on 2 objects'
    led2 = C.Ledger(); led2.case('R-form-link', 'lamp', True); led2.case('R-form-link', 'door', True)
    assert form(led2)['state'] == 'Assumed'                                                                  # 2 cases on 2 objects: too few
    led.case('R-form-link', 'chair', False); assert form(led)['state'] == 'Assumed'                          # a miss blocks it
    for _ in range(9): led.case('R-form-link', 'lamp', True)
    assert form(led)['state'] == 'Assumed' and '1 contradicted' in form(led)['evidence']                    # no silent re-derivation
    assert led.cases['R-form-link']['chair'] == [0, 1]                                                      # the miss stays
    led.narrow('R-form-link', '2026-12-05', 'a chair leg is a bar but a chair back is not: arms and legs only', ['link'])
    assert form(led)['state'] == 'Assumed' and '0 confirmed since narrowing' in form(led)['evidence']           # fresh evidence needed
    led.case('R-form-link', 'lamp', True); led.case('R-form-link', 'lamp', True); assert form(led)['state'] == 'Assumed'
    led.case('R-form-link', 'door', True)
    assert form(led)['state'] == 'Rule Derived' and 'since narrowing: door 1, lamp 2' in form(led)['evidence']
    assert led.cases['R-form-link']['chair'] == [0, 1] and led.resolutions['R-form-link'][0]['misses_covered'] == 1   # the miss is still there
    led.narrow('R-form-link', '2026-12-06', 'housings excluded', ['support'])                                  # a narrower scope: links are out
    assert form(led)['state'] == 'Unresolved' and form(led).get('needs_rule') == 'P-form-link'               # arm is outside the narrowed scope
    led3 = C.Ledger()
    for o in ('lamp', 'door'): [led3.case('R-form-link', o, True) for _ in range(2)]
    assert form(led3)['state'] == 'Rule Derived'
    led3.deprecate('R-form-link', '2026-12-05', 'rewrite with the chair'); T3 = C.table_for(L.complete_answers(L.LAMP, 0.6), ledger=led3)
    assert T3[('arm1', 'form')]['state'] == 'Unresolved' and T3[('arm1', 'form')].get('needs_rule') == 'P-form-link'   # deprecated: not used
    # logic rules inherit: R-layers derives only when R-closed does
    s = L.complete_answers(L.LAMP, 0.6)
    ledc = C.Ledger()
    for o in ('lamp', 'door'):
        for _ in range(2): ledc.case('R-closed', o, True)
    Tc = C.table_for(s, ledger=ledc)
    assert Tc[('base', 'open_closed')]['state'] == 'Rule Derived' and Tc[('base', 'layer_count')]['state'] == 'Rule Derived'
    assert Tc[('arm1', 'plane_of_extent')]['state'] == 'Assumed'
    # every open cell names the rule that would resolve it; the roadmap lists them by cells closed
    T0 = C.table_for(L.LAMP)
    for c in ('base.form', 'head.form', 'scope.overall_reach', 'head.open_closed', 'j_base.joint_range'):
        assert [r for r in T0.values() if r['cell'] == c][0].get('needs_rule'), c
    assert T0[('head', 'layer_count')]['blocked_rules'] == ['R-layers']
    rm = C.roadmap(T0); w, nc = rm['to write'], rm['needs cases']
    n_open = sum(1 for r in T0.values() if r['state'] == 'Unresolved' and (r.get('needs_rule') or r.get('blocked_by')))
    n_asm = sum(1 for r in T0.values() if r['state'] == 'Assumed' and r.get('candidate'))
    assert sum(e['n'] for e in w) == n_open == 16 and sum(e['n'] for e in nc) == n_asm == 17      # marginal: sums to the cells, no more
    assert w[0]['rule'] == 'P-reach-class' and w[0]['n'] == 5                                      # same quantity as the question card
    ids = [e['rule'] for e in nc]; assert ids.index('R-closed') < ids.index('R-layers') and ids.index('R-joint-axis') < ids.index('R-plane-link')
    covered = [c for e in w for c in e['cells']]; assert len(covered) == len(set(covered))        # no cell credited twice
    # a build can only take green away. Mechanical agreement is never a confirmation; a mechanical contradiction is a permanent miss.
    led = C.Ledger()
    for o in ('lamp', 'door', 'chair', 'desk'): [led.record_mechanical('R-form-link', o, True) for _ in range(10)]
    assert form(led)['state'] == 'Assumed' and form(led)['evidence'].startswith('0 confirmed: none') and led.agreements['R-form-link'] == 40
    led.case('R-form-link', 'lamp', True); led.case('R-form-link', 'door', True); led.case('R-form-link', 'door', True)
    assert form(led)['state'] == 'Rule Derived'                         # three PERSON confirmations on two objects, and the 40 agreements added nothing
    led.record_mechanical('R-form-link', 'chair', False, 'arm bowed: straightness 0.6')
    assert form(led)['state'] == 'Assumed' and '1 contradicted' in form(led)['evidence']
    assert led.contradictions[0]['source'] == 'mechanical' and led.cases['R-form-link']['chair'] == [0, 1]
    led.case('R-form-link', 'chair', True); led.case('R-form-link', 'desk', True); led.case('R-form-link', 'lamp', True)
    assert form(led)['state'] == 'Assumed'                              # confirmations never cancel a contradiction
    # the ceiling on the lamp, from each cell's inputs: a rule that reads a guess cannot be contradicted
    T0 = C.table_for(L.LAMP); ce = C.ceiling(T0)
    assert (len(ce['clean']), len(ce['ambiguous']), len(ce['none']), ce['total']) == (5, 6, 6, 17)
    assert sorted(c.split('.')[1] for c in ce['clean']) == ['form', 'form', 'open_closed', 'open_closed', 'open_closed']
    assert sorted(c.split('.')[1] for c in ce['ambiguous']) == ['layer_count'] * 3 + ['plane_of_extent'] * 3
    assert sorted(c.split('.')[1] for c in ce['none']) == ['joint_axis'] * 3 + ['joint_type'] * 3
    assert all(any(u.endswith('open_closed') for u in ce['upstream'][c]) for c in ce['ambiguous'] if c.endswith('layer_count'))
    assert all(any(u.endswith('joint_axis') for u in ce['upstream'][c]) for c in ce['ambiguous'] if c.endswith('plane_of_extent'))
    # attribution: a failure of a cell that read a guess is ambiguous and charges NO rule; a clean one is a contradiction; no check, no record
    led = C.Ledger()
    assert led.mechanical_failure(T0, 'arm1.plane_of_extent', 'lamp', 'extent_plane', 'arm lies in x-y not x-z') == 'ambiguous'
    assert led.cases == {} and led.contradictions == [] and led.ambiguous[0]['would_be'] == 'R-plane-link' and 'j_base.joint_axis' in led.ambiguous[0]['upstream']
    assert led.mechanical_failure(T0, 'arm1.layer_count', 'lamp', 'layers') == 'ambiguous' and led.cases == {}
    assert led.mechanical_failure(T0, 'j_base.joint_axis', 'lamp', 'extent_plane') == 'no channel' and led.cases == {} and len(led.ambiguous) == 2
    assert led.mechanical_failure(T0, 'arm1.form', 'lamp', 'straightness', 'bowed') == 'contradiction' and led.cases['R-form-link']['lamp'] == [0, 1]
    assert led.contradictions[0]['rule'] == 'R-form-link'
    # a failure of a measurement the cell does not own records nothing, even though the cell's rule reads nothing
    led5 = C.Ledger()
    assert led5.mechanical_failure(T0, 'arm1.form', 'lamp', 'closure', 'body would not close') == 'not owned'
    assert led5.mechanical_failure(T0, 'arm1.form', 'lamp', 'extent_plane') == 'not owned'
    assert led5.mechanical_failure(T0, 'arm1.open_closed', 'lamp', 'straightness') == 'not owned'
    assert led5.cases == {} and led5.contradictions == [] and led5.ambiguous == []
    assert led5.mechanical_failure(T0, 'arm1.open_closed', 'lamp', 'closure', 'boundary edges 14') == 'contradiction' and led5.cases['R-closed']['lamp'] == [0, 1]
    assert set(C.MEASURE_OF) <= set(C.CONTRADICTED_BY) and all(C.CONTRADICTED_BY[r] for r in C.MEASURE_OF)
    # once the upstream guess is fixed (a person confirms the axis rule, 3 on 2 objects), the plane failure becomes a real contradiction
    for o in ('lamp', 'door'):
        for _ in range(2): led.case('R-joint-axis', o, True)
    Tn = C.table_for(L.complete_answers(L.LAMP, 0.6), ledger=led)
    assert Tn[('j_base', 'joint_axis')]['state'] == 'Rule Derived' and Tn[('arm1', 'plane_of_extent')]['state'] == 'Assumed'
    assert 'arm1.plane_of_extent' in C.ceiling(Tn)['clean'] and 'arm1.plane_of_extent' not in C.ceiling(Tn)['ambiguous']
    assert led.mechanical_failure(Tn, 'arm1.plane_of_extent', 'lamp', 'extent_plane', 'arm lies in x-y') == 'contradiction' and led.cases['R-plane-link']['lamp'] == [0, 1]
    assert set(C.CONTRADICTED_BY) >= {r.id for r in C.RULES} | {r['needs_rule'] for r in T0.values() if r.get('needs_rule')}
    assert all(C.CONTRADICTED_BY[r.id] is None for r in C.RULES if r.id in ('R-joint-type', 'R-joint-axis', 'R-joint-range'))
    # a table where every rule is Assumed is the gate saying nothing has been earned: an empty ledger derives nothing from a prediction
    Te = C.table_for(L.complete_answers(L.LAMP, 0.6), ledger=C.Ledger())
    assert not any(r['state'] == 'Rule Derived' and r['rule'] not in ('R-units', 'R-plane-ground') for r in Te.values())
    # a question never covers two unrelated cells: base.form and head.form are two questions
    qs = C.questions(C.table_for(L.LAMP)); assert len(qs) == 5
    assert sorted(q['cell'] for q in qs if q['dof'] == 'form') == ['base.form', 'head.form']
    assert all(len(q['cells']) == 1 for q in qs if q['dof'] != 'joint_range')
    print('ALL OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
