"""complete1: the Completeness Gate. A table of every degree of freedom (DOF) of an object, the rules that derive what can be
derived, and a refusal that stops the build while a NECESSARY DOF is Unresolved. numpy-free, no imports from other cores.

THE RULES ARE THE PRODUCT. The refusal is a loop over the table. A rule derives a value from the object's class (a part's kind)
and its neighbours, states from what, and carries its own falsification: an override is a user value that differs from what the
rule derived, and the ledger keeps the overrides WITH THEIR VARIANCE (see Ledger.verdict).

Four states, per cell:
  User Supplied   the description or the user gave it
  Rule Derived    follows from stated facts or a repo convention (basis 'logic' or 'convention')
  Assumed         a prior about the class with no defensible rule (basis 'prior'), or anything derived FROM an Assumed value.
                  Carries who assumed it, when, and what would settle it.
  Unresolved      nothing derives it. If the DOF is necessary, build() refuses.

NECESSARY is the table below, taken from docs (pre-registration, document 3): a PREDICTION from the perturbation rule, not yet a
measurement. A cell that would move the shape when perturbed and that no rule derives is a question.

No object is named in this file. A spec is data: parts with a kind, joints between parts, scope facts, and what the user stated.
Kinds are functional: 'support' (rests on the ground), 'link' (rigid bar between two joints), 'housing' (encloses something).
"""
import json
import time

STATES = ('User Supplied', 'Rule Derived', 'Assumed', 'Unresolved')
PART_DOFS = ('form', 'plane_of_extent', 'open_closed', 'layer_count', 'target_dims', 'smallest_feature')   # form: the shape itself
JOINT_DOFS = ('joint_type', 'joint_axis', 'joint_range')          # relation_to_neighbours, one cell per joint and aspect
SCOPE_DOFS = ('units_origin', 'overall_reach')
# SENSITIVITY: seven measurements per row. A DOF is necessary if ANY ONE moves when the DOF is perturbed. Silhouette is one of the
# seven and never the test: closing an eye from behind leaves the outline alone and removes the exposed face.
# a question that covers two cells of unrelated subject is two questions: these DOFs are asked once per cell.
PER_CELL_QUESTION = ('form',)
MEASURES = ('silhouette', 'dimensions', 'topology', 'connectivity', 'volume', 'feature_existence', 'surface_geometry')
# PREDICTED, not measured: which measurements each DOF is expected to move. replace with Row['measured'] when the sweep is run.
PREDICTED = {
    'form': ('silhouette', 'topology', 'volume', 'feature_existence', 'surface_geometry'),
    'plane_of_extent': ('silhouette', 'dimensions', 'connectivity'),
    'open_closed': ('topology', 'volume', 'feature_existence', 'surface_geometry'),   # invisible from outside: not silhouette
    'layer_count': ('topology', 'volume'),
    'target_dims': ('silhouette', 'dimensions', 'volume'),
    'smallest_feature': ('feature_existence', 'surface_geometry'),
    'joint_type': ('connectivity', 'silhouette'),
    'joint_axis': ('connectivity', 'silhouette'),
    'joint_range': ('silhouette',),
    'units_origin': ('dimensions',),
    'overall_reach': ('silhouette', 'dimensions', 'volume'),
}
NECESSARY = {d: bool(m) for d, m in PREDICTED.items()}


def is_necessary(row):
    """Measured sensitivity wins over the prediction. Necessary = any of the seven moved."""
    m = row.get('measured')
    if m is not None:
        return any(m.get(k) for k in MEASURES)
    return bool(row.get('predicted'))


def set_measured(T, cell, moved):
    """Record a measurement for one cell: moved = {measure: bool}, every one of the seven must be named."""
    assert set(moved) == set(MEASURES), 'name all seven measurements'
    for (w, d), r in T.items():
        if r['cell'] == cell:
            r['measured'] = dict(moved)
            return r
    raise KeyError(cell)


REASONS = ('derivation_wrong', 'intentional_variation', 'different_configuration', 'missing_context')   # only the first counts against a rule
# POLICY, not a measurement, and chosen before any count was reported. A prediction rule may derive only after MIN_CASES clean cases
# on MIN_OBJECTS different objects, with no recorded miss. A probability from three cases is a fiction, so none is computed.
MIN_CASES = 3
MIN_OBJECTS = 2
POLICY = 'a prediction derives after %d clean cases on %d objects' % (MIN_CASES, MIN_OBJECTS)
# WHERE A RULE'S RIGHT TO DERIVE COMES FROM. Three bases:
#   convention  claims nothing about the object (metres, z up, a base rests on the ground). A declared default: derives.
#   logic       a deduction from its inputs (a closed solid has one layer). Adds no doubt: derives if every input is itself derived.
#   prediction  claims something about THIS object (the arm is a bar, the joint is revolute). Derives only on the POLICY above, from the
#               Ledger's per-object record. Zero cases: it cannot derive, however sensible it sounds.
def rule_status(rule, ledger=None):
    """-> dict(ok, text). A prediction's record is per object: ledger.cases[rule][object] = [hits, misses], kept for good.
    CONFIRMATIONS come only from a person (Ledger.case). CONTRADICTIONS come from a person or a mechanical check (Ledger.record_mechanical).
    A mechanical agreement is never a confirmation: the builder followed the rule, so agreement is engineered, not observed.
    A miss blocks the rule until it is RESOLVED, and the only resolutions are Ledger.narrow (fresh evidence needed, counted from the
    narrowing on) and Ledger.deprecate. Nothing re-derives silently after a miss, and nothing is deleted."""
    if rule.basis == 'convention':
        return dict(ok=True, text='convention')
    if rule.basis == 'logic':
        return dict(ok=True, text='deduction')
    rec = (ledger.cases.get(rule.id, {}) if ledger else {})
    base = {}
    for res in (ledger.resolutions.get(rule.id, []) if ledger else []):
        base = res['baseline']                     # the latest narrowing: only cases after it count
    hits = {o: v[0] - base.get(o, [0, 0])[0] for o, v in rec.items()}
    miss = {o: v[1] - base.get(o, [0, 0])[1] for o, v in rec.items()}
    hits = {o: n for o, n in hits.items() if n > 0}
    misses = sum(n for n in miss.values() if n > 0)
    ok = sum(hits.values()) >= MIN_CASES and len(hits) >= MIN_OBJECTS and misses == 0
    who = ', '.join('%s %d' % (o, n) for o, n in sorted(hits.items())) or 'none'
    since = ' since narrowing' if base else ''
    return dict(ok=ok, clean=sum(hits.values()), objects=len(hits), misses=misses,
                text='%d confirmed%s: %s; %d contradicted; needs %d on %d objects' % (sum(hits.values()), since, who, misses, MIN_CASES, MIN_OBJECTS))
NUM_TOL = 0.25            # default only; each Rule carries its own tol (Rule.tol), a proportion and a length are not alike
MIN_N = 3                 # fewer fires than this and a rule is under review, never judged
CLUSTER_CV = 0.15         # STARTING VALUE, not tuned. It decides whether a rule is judged a missing input or a preference: revisit it with data.


class Incomplete(Exception):
    """The build is refused: a necessary DOF is Unresolved. .questions is the list of what must be answered."""
    def __init__(self, questions):
        self.questions = questions
        Exception.__init__(self, 'refused: %d necessary DOF(s) unresolved: %s' % (len(questions), '; '.join(q['cell'] for q in questions)))


def _tz(a):
    return a


class Rule:
    """id, the DOF it derives, basis ('convention', 'logic' or 'prediction'), a source sentence, a falsifier sentence, and
    fn(spec, table, part_or_joint) -> (value, [input cell keys]) or None. A rule that cannot return a value different from what a
    user might state is not a rule: test_complete1 checks every rule has a counterexample that registers as an override."""
    def __init__(self, rid, dof, basis, source, falsifier, settle, fn, applies, reads=(), tol=None):
        assert basis in ('convention', 'logic', 'prediction'), basis
        self.id, self.dof, self.basis = rid, dof, basis
        self.source, self.falsifier, self.settle, self.fn, self.applies = source, falsifier, settle, fn, applies
        self.reads = tuple(reads)      # DOFs this rule reads. The dependency graph is the union of these; nothing else declares one.
        self.tol = NUM_TOL if tol is None else tol   # fraction a number may differ before it counts as an override: PER RULE


def _cell(table, part, dof):
    return table.get((part, dof))


def _value(table, part, dof):
    c = table.get((part, dof))
    return None if c is None or c['state'] == 'Unresolved' else c['value']


# ---------------------------------------------------------------- the rule set. Each is general: kind and neighbour, no object name
def _r_units(spec, table, part):
    return ({'units': 'm', 'up': 'z', 'forward': 'x', 'origin': 'floor point under the first support part'}, [])


def _r_layers(spec, table, part):
    oc = _value(table, part, 'open_closed')
    if oc is None or 'closed' not in str(oc):
        return None        # a shell or hollow part: nothing derives its layer count, it becomes a question
    return (1, [(part, 'open_closed')])


def _r_form_link(spec, table, part):
    return ('straight bar between its joints', [])


def _r_closed(spec, table, part):
    return ('closed solid', [])


def _r_plane(spec, table, part):
    # a link in a chain whose hinges are parallel extends in the plane perpendicular to the hinge axis
    ax = [_value(table, j, 'joint_axis') for j in spec['joints_of'](part)]
    ax = [a for a in ax if a is not None]
    if not ax:
        return None
    return ({'normal': ax[0]}, [(j, 'joint_axis') for j in spec['joints_of'](part)])


def _r_support_plane(spec, table, part):
    return ({'normal': 'z', 'note': 'rests on the ground, extends in the ground plane'}, [])


def _r_joint_type(spec, table, joint):
    return ('revolute', [])


def _r_joint_axis(spec, table, joint):
    # all hinges of a chain share one axis, horizontal, unless stated. Sibling joints inherit the first stated one.
    for j in spec['joints']:
        c = _cell(table, j, 'joint_axis')
        if c and c['state'] == 'User Supplied':
            return (c['value'], [(j, 'joint_axis')])
    return ('y', [])


def _r_joint_range(spec, table, joint):
    for j in spec['joints']:
        c = _cell(table, j, 'joint_range')
        if j != joint and c and c['state'] == 'User Supplied':
            return (c['value'], [(j, 'joint_range')])
    return None


def _prop(frac_of_reach, key):
    def fn(spec, table, part):
        R = _value(table, 'scope', 'overall_reach')
        if R is None:
            return None
        return ({key: round(frac_of_reach * R, 6)}, [('scope', 'overall_reach')])
    return fn


def _r_dims(spec, table, part):
    R = _value(table, 'scope', 'overall_reach')
    f = _value(table, part, 'form')
    if R is None or f is None:
        return None
    kind = spec['parts'][part]['kind']
    n_links = sum(1 for p in spec['parts'].values() if p['kind'] == 'link')
    if kind == 'link':
        return ({'length': round(0.8 * R / max(n_links, 1), 6), 'section': round(0.025 * R, 6)}, [('scope', 'overall_reach'), (part, 'form')])
    if kind == 'support':
        return ({'diameter': round(0.25 * R, 6), 'height': round(0.03 * R, 6)}, [('scope', 'overall_reach'), (part, 'form')])
    if kind == 'housing':
        return ({'length': round(0.2 * R, 6), 'diameter': round(0.18 * R, 6)}, [('scope', 'overall_reach'), (part, 'form')])
    return None


def _r_feature(spec, table, part):
    d = _cell(table, part, 'target_dims')
    if d is None or d['state'] == 'Unresolved':
        return None
    v = [x for x in d['value'].values() if isinstance(x, (int, float))]
    return (min(v), [(part, 'target_dims')]) if v else None


RULES = [
    Rule('R-units', 'units_origin', 'convention', 'repo convention: metres, z up, x forward (docs/PLAN.md, README)',
         'the user states other units or another up axis', 'one sentence from the user', _r_units, lambda s, t, p: p == 'scope'),
    Rule('R-layers', 'layer_count', 'logic', 'a closed solid has one layer; a shell or hollow part is not derived',
         'a part the user describes as stacked or layered', 'the user states the layer count',
         _r_layers, lambda s, t, p: s['parts'][p]['kind'] in ('support', 'link', 'housing')),
    Rule('R-form-link', 'form', 'prediction', 'a link is defined here as the rigid bar between two joints, so its form is a bar',
         'a curved, bent or tapered arm', 'the user describes the arm shape', _r_form_link, lambda s, t, p: s['parts'][p]['kind'] == 'link'),
    Rule('R-closed', 'open_closed', 'prediction', 'closed-world reading: no cavity stated means a solid',
         'the user says the part is hollow or open', 'the user states open or closed',
         _r_closed, lambda s, t, p: s['parts'][p]['kind'] in ('support', 'link')),
    Rule('R-plane-ground', 'plane_of_extent', 'convention', 'a support part rests on the ground, so it extends in the ground plane',
         'a support described as standing on its side', 'the user names the plane', _r_support_plane,
         lambda s, t, p: s['parts'][p]['kind'] == 'support'),
    Rule('R-plane-link', 'plane_of_extent', 'prediction', 'a link in a chain of parallel hinges extends in the plane normal to the hinge axis',
         'a chain with a swivel or a non-parallel hinge', 'the user names the plane', _r_plane,
         lambda s, t, p: s['parts'][p]['kind'] in ('link', 'housing')),
    Rule('R-joint-type', 'joint_type', 'prediction', 'a "joint" between rigid links is a revolute hinge unless said otherwise',
         'a ball joint or a slider', 'the user states the joint type', _r_joint_type, lambda s, t, j: True),
    Rule('R-joint-axis', 'joint_axis', 'prediction', 'hinges in one chain share a horizontal axis (a planar linkage)',
         'a swivel base or crossed hinges', 'the user states one joint axis', _r_joint_axis, lambda s, t, j: True),
    Rule('R-joint-range', 'joint_range', 'prediction', 'joints of one chain share a range once one is stated',
         'joints with different limits', 'the user states one joint range', _r_joint_range, lambda s, t, j: True),
    Rule('R-dims', 'target_dims', 'prediction', 'proportion prior from overall reach: links share 0.8 of it, section 0.025, support 0.25 wide, housing 0.2 long',
         'any stated dimension that differs', 'the user states the part dimensions', _r_dims,
         lambda s, t, p: s['parts'][p]['kind'] in ('support', 'link', 'housing')),
    Rule('R-feature', 'smallest_feature', 'logic', 'the smallest feature of a part is the smallest of its own stated dimensions',
         'a part with a smaller detail the user mentions', 'the user states the smallest detail', _r_feature,
         lambda s, t, p: s['parts'][p]['kind'] in ('support', 'link', 'housing')),
]

_DECL = {  # rule id -> (reads, tol). Declared beside the rule; test_complete1 checks each rule's reads against what its fn really reads.
    'R-units': ((), 0.0), 'R-layers': (('open_closed',), 0.0), 'R-form-link': ((), 0.0), 'R-closed': ((), 0.0), 'R-plane-ground': ((), 0.0),
    'R-plane-link': (('joint_axis',), 0.0), 'R-joint-type': ((), 0.0), 'R-joint-axis': ((), 0.0),
    'R-joint-range': ((), 0.25), 'R-dims': (('overall_reach', 'form'), 0.25), 'R-feature': (('target_dims',), 0.10)}
for _r in RULES:
    _r.reads, _r.tol = _DECL[_r.id]


def depends_on(dof, rules=None):
    """DOFs a DOF is derived from, taken only from the rules' own reads."""
    out = set()
    for r in (RULES if rules is None else rules):
        if r.dof == dof:
            out |= set(r.reads)
    return out


def downstream_of(dof, rules=None):
    """Every DOF that reads this one, directly or through others."""
    out, todo = set(), [dof]
    while todo:
        d = todo.pop()
        for r in (RULES if rules is None else rules):
            if d in r.reads and r.dof not in out:
                out.add(r.dof); todo.append(r.dof)
    return out


# ---------------------------------------------------------------- the table
def _row(cell, state, value, rule=None, inputs=(), who=None, when=None, settle=None):
    dof = cell.split('.', 1)[1]
    return dict(cell=cell, state=state, value=value, rule=rule, inputs=list(inputs), who=who, when=when, settle=settle,
                predicted=list(PREDICTED.get(dof, ())), measured=None,
                evidence='user' if state == 'User Supplied' else None)


# PROPOSED rules that do not exist: for an open cell no rule reaches, the rule that WOULD resolve it. (dof, kind) -> (id, what it would read).
# These are names for a roadmap, not rules: nothing here derives anything.
PROPOSED = {
    ('form', 'support'): ('P-form-support', 'a support part\'s shape from its function and the object class'),
    ('form', 'housing'): ('P-form-housing', 'a housing\'s shape from the object class (what it encloses)'),
    ('form', 'link'): ('P-form-link', 'a link\'s shape from the object class'),
    ('overall_reach', None): ('P-reach-class', 'the size of the object from its class and where it is used'),
    ('open_closed', 'housing'): ('P-housing-cavity', 'a housing encloses something, so it is hollow (needs cases)'),
    ('layer_count', 'housing'): ('P-shell-layers', 'a shell\'s wall layers from how its open/closed answer was given'),
    ('joint_range', None): ('P-range-class', 'joint limits from the object class'),
}


def _read_cells(spec, who, dof, cellset):
    """The cells a rule reads when it reads DOF `dof` for cell `who`: this owner's, else the scope's, else the owner's joints'."""
    if (who, dof) in cellset:
        return [(who, dof)]
    if ('scope', dof) in cellset:
        return [('scope', dof)]
    return [(j, dof) for j in spec['joints_of'](who) if (j, dof) in cellset]


def table_for(spec, rules=None, now=None, ledger=None):
    """Fill the table. User cells first, then rules to a fixed point. A rule does NOT fire while any cell it reads is unresolved:
    the cell is recorded as blocked_by those cells. A rule that has not met the policy does not derive: the cell is Assumed, rule kept as `candidate`."""
    rules = RULES if rules is None else rules
    if ledger:
        rules = ledger.live_rules(rules)
    now = now or time.strftime('%Y-%m-%dT%H:%M:%S')
    parts = list(spec['parts'])
    joints = list(spec['joints'])
    spec = dict(spec)
    spec['joints_of'] = lambda p: [j for j, (a, b) in spec['joint_ends'].items() if p in (a, b)]
    cells = [('scope', d) for d in SCOPE_DOFS] + [(p, d) for p in parts for d in PART_DOFS] + [(j, d) for j in joints for d in JOINT_DOFS]
    cellset = set(cells)
    T, blocked = {}, {}
    for (who, dof) in cells:
        user = spec.get('user', {}).get((who, dof))
        if user is not None:
            T[(who, dof)] = _row('%s.%s' % (who, dof), 'User Supplied', user, who='user', when=now)
    for _ in range(len(cells) + 2):
        changed = False
        for r in rules:
            for (who, dof) in cells:
                if dof != r.dof or (who, dof) in T:
                    continue
                if not r.applies(spec, T, who):
                    continue
                ka = ledger.kinds_allowed(r.id) if ledger else None
                if ka is not None and who in spec['parts'] and spec['parts'][who]['kind'] not in ka:
                    continue
                waiting = [c for d in r.reads for c in _read_cells(spec, who, d, cellset) if c not in T or T[c]['state'] == 'Unresolved']
                if waiting:
                    blocked.setdefault((who, dof), {})[r.id] = ['%s.%s' % c for c in waiting]
                    continue
                out = r.fn(spec, T, who)
                if out is None:
                    continue
                val, inputs = out
                st = rule_status(r, ledger)
                derived = st['ok'] and not any(T[i]['state'] == 'Assumed' for i in inputs if i in T)
                row = _row('%s.%s' % (who, dof), 'Rule Derived' if derived else 'Assumed', val, rule=r.id if derived else None,
                           inputs=['%s.%s' % i for i in inputs])
                row['evidence'] = st['text'] if not st['ok'] or derived else 'built on a guess'
                if not derived:
                    row.update(candidate=r.id, who='rule ' + r.id, when=now, settle=r.settle)
                T[(who, dof)] = row
                changed = True
        if not changed:
            break
    for c in cells:
        if c not in T:
            T[c] = _row('%s.%s' % c, 'Unresolved', None)
            b = blocked.get(c)
            if b:
                T[c]['blocked_by'] = sorted({x for v in b.values() for x in v}); T[c]['blocked_rules'] = sorted(b)
            else:
                kind = spec['parts'][c[0]]['kind'] if c[0] in spec['parts'] else None
                need = PROPOSED.get((c[1], kind)) or PROPOSED.get((c[1], None))
                if need:
                    T[c]['needs_rule'] = need[0]
    return T


def questions(T):
    """Necessary Unresolved cells, grouped by DOF. A cell that is blocked (a rule WOULD derive it once the cells it reads are
    answered) is not a question of its own: the cell it waits on is."""
    qs = {}
    for (who, dof), row in T.items():
        key = dof if dof not in PER_CELL_QUESTION else '%s:%s' % (dof, who)
        if row['state'] == 'Unresolved' and is_necessary(row) and not row.get('blocked_by'):
            qs.setdefault(key, []).append(row['cell'])
    return [dict(dof=k.split(':')[0], cell=', '.join(c), cells=c) for k, c in sorted(qs.items())]


def build(spec, rules=None, now=None):
    """The gate. Returns the table, or raises Incomplete naming what must be answered. Nothing is built here."""
    T = table_for(spec, rules, now)
    qs = questions(T)
    if qs:
        raise Incomplete(qs)
    return T


def counts(T):
    c = {s: 0 for s in STATES}
    for r in T.values():
        c[r['state']] += 1
    c['cells'] = len(T)
    c['policy'] = POLICY
    c['questions'] = len(questions(T))
    return c


def required_features(T, spec):
    """The Required Feature Inventory the repair safety policy consumes: every named part, and every joint, by identity."""
    feats = list(spec['parts']) + list(spec['joints'])
    for p in spec['parts']:        # an open or hollow part has a cavity: a feature that exists in no silhouette
        v = T[(p, 'open_closed')]['value']
        if isinstance(v, str) and ('open' in v or 'hollow' in v):
            feats.append(p + '.cavity')
    return sorted(feats)


# ---------------------------------------------------------------- the ledger: overrides, with variance
class Ledger:
    """fired[rule] = times a rule's value reached a row. overrides[rule] = user values that differed from it.
    verdict(rule) never deletes on the rate alone: it reports the rate AND whether the overrides cluster or scatter."""
    def __init__(self, path=None):
        self.path = path
        self.fired, self.overrides, self.deprecated = {}, {}, {}
        self.ambiguous = []     # failures of a rule that read a guess: attributed to nothing, naming the upstream guess
        self.agreements, self.contradictions = {}, []   # mechanical agreements (never counted) and every mechanical contradiction
        self.resolutions = {}   # rule -> list of narrowings: dict(when, scope, kinds, baseline, misses_covered)
        self.cases = {}      # per-object track record of a prediction: cases[rule][object] = [hits, misses]
        if path:
            try:
                d = json.load(open(path)); self.fired, self.overrides = d['fired'], d['overrides']
                self.deprecated = d.get('deprecated', {}); self.cases = d.get('cases', {}); self.resolutions = d.get('resolutions', {}); self.ambiguous = d.get('ambiguous', []); self.agreements = d.get('agreements', {}); self.contradictions = d.get('contradictions', [])
            except (IOError, ValueError, KeyError):
                pass

    def record_mechanical(self, rule_id, obj, agrees, detail=''):
        """A mechanical check of a built body against a rule's value. A CONTRADICTION is a permanent miss, counted at once. An AGREEMENT is
        stored for the record and NEVER counts as a confirmation. (A replay against a body the rule did not guide is the one route by
        which agreement could count; that is not built and the policy does not yet say how.)"""
        if agrees:
            self.agreements[rule_id] = self.agreements.get(rule_id, 0) + 1
            return
        self.cases.setdefault(rule_id, {}).setdefault(obj, [0, 0])[1] += 1
        self.contradictions.append(dict(rule=rule_id, object=obj, source='mechanical', detail=detail))

    def mechanical_failure(self, T, cell, obj, measurement, detail=''):
        """A built body failed a measurement on one CELL. Attribution is by the cell's inputs: the rule is contradicted only if everything it
        read is Rule Derived or User Supplied. If it read a guess, the failure is AMBIGUOUS: recorded, attributed to no rule, naming the upstream
        guess, and no rule is counted wrong. A cell whose rule has no mechanical check records nothing: only a person can judge it.
        `measurement` names what failed; it is charged only if the cell's rule owns it (MEASURE_OF), else 'not owned' and nothing is recorded.
        Returns 'contradiction', 'ambiguous', 'no channel' or 'not owned'."""
        byc = {r['cell']: r for r in T.values()}
        row = byc[cell]
        rule = row.get('rule') or row.get('candidate')
        if rule is None or not CONTRADICTED_BY.get(rule) or CONTRADICTED_BY[rule] in ('convention', 'follows R-dims'):
            return 'no channel'
        if MEASURE_OF.get(rule) != measurement:
            return 'not owned'      # the failed measurement is not this cell's: charge nothing, even if the rule reads nothing
        guesses = [i for i in row['inputs'] if byc[i]['state'] == 'Assumed']
        if guesses:
            self.ambiguous.append(dict(cell=cell, object=obj, detail=detail, upstream=guesses, would_be=rule))
            return 'ambiguous'
        self.record_mechanical(rule, obj, False, detail)
        return 'contradiction'

    def case(self, rule_id, obj, confirmed):
        """One judged case on one object: the rule derived a value and the user confirmed it (True) or replaced it, derivation_wrong (False)."""
        rec = self.cases.setdefault(rule_id, {}).setdefault(obj, [0, 0])
        rec[0 if confirmed else 1] += 1

    def fire(self, rule_id, n=1):
        self.fired[rule_id] = self.fired.get(rule_id, 0) + n

    def override(self, rule_id, derived, user, reason=None):
        """Record a user value that replaced a derived one. reason is one of REASONS or None (user gave none).
        Returns True if the value differed. Only reason 'derivation_wrong' counts against the rule; None is judged by variance."""
        assert reason is None or reason in REASONS, reason
        tol = next((r.tol for r in RULES if r.id == rule_id), NUM_TOL)
        if _same(derived, user, tol):
            return False
        self.overrides.setdefault(rule_id, []).append(dict(value=user, reason=reason))
        return True

    def deprecate(self, rule_id, when, reeval_path):
        """A weakened rule is never deleted. Its evidence stays: the date, the overrides that did it, the path to re-evaluate."""
        self.deprecated[rule_id] = dict(since=when, overrides=list(self.overrides.get(rule_id, [])), fired=self.fired.get(rule_id, 0),
                                        reevaluate=reeval_path)

    def narrow(self, rule_id, when, scope, kinds):
        """Resolve a miss by narrowing: the rule now applies only to part kinds in `kinds`, and must earn the policy again from fresh cases.
        The cases, misses included, stay in the ledger. `scope` says in words what the miss taught."""
        import copy
        self.resolutions.setdefault(rule_id, []).append(dict(when=when, scope=scope, kinds=list(kinds), baseline=copy.deepcopy(self.cases.get(rule_id, {})),
                                                            misses_covered=sum(v[1] for v in self.cases.get(rule_id, {}).values())))

    def kinds_allowed(self, rule_id):
        r = self.resolutions.get(rule_id)
        return r[-1]['kinds'] if r else None

    def live_rules(self, rules):
        return [r for r in rules if r.id not in self.deprecated]

    def save(self):
        if self.path:
            json.dump(dict(fired=self.fired, overrides=self.overrides, deprecated=self.deprecated, cases=self.cases, resolutions=self.resolutions, agreements=self.agreements, contradictions=self.contradictions, ambiguous=self.ambiguous), open(self.path, 'w'))

    def verdict(self, rule_id):
        """Rate counts only 'derivation_wrong'. Overrides with no stated reason are judged by variance: clustered = a missing input or a
        wrong derivation, scattered = intentional variation. Nothing is deleted: a weak rule is recommended for DEPRECATE."""
        n = self.fired.get(rule_id, 0); ov = self.overrides.get(rule_id, [])
        wrong = [o for o in ov if o['reason'] == 'derivation_wrong']
        none = [o['value'] for o in ov if o['reason'] is None]
        out = dict(rule=rule_id, fired=n, overridden=len(ov), counted_against=len(wrong),
                   by_reason={r: sum(1 for o in ov if o['reason'] == r) for r in REASONS}, no_reason=len(none))
        if rule_id in self.deprecated:
            out['verdict'] = 'DEPRECATED since %s (evidence kept)' % self.deprecated[rule_id]['since']
        elif n < MIN_N:
            out['verdict'] = 'UNDER REVIEW (fewer than %d fires)' % MIN_N
        elif (len(wrong) + len(none)) / n <= 0.5:
            out['verdict'] = 'KEEP'
        elif len(wrong) / n > 0.5:
            out['verdict'] = 'DEPRECATE: user says the derivation was wrong in %d of %d fires' % (len(wrong), n)
        else:
            nums = [v for v in none if isinstance(v, (int, float))]
            if len(nums) == len(none):
                m = sum(nums) / len(nums)
                sd = (sum((x - m) ** 2 for x in nums) / len(nums)) ** 0.5
                cv = (sd / abs(m)) if m else 0.0
                if cv <= CLUSTER_CV:
                    out['verdict'] = 'MISSING INPUT OR WRONG DERIVATION: unexplained overrides cluster at %.6g (cv %.3f)' % (m, cv)
                else:
                    out['verdict'] = 'INTENTIONAL VARIATION: unexplained overrides scatter (cv %.3f); default with range %.6g to %.6g' % (cv, min(nums), max(nums))
            else:
                vals = [json.dumps(v, sort_keys=True) for v in none]
                top = max(set(vals), key=vals.count)
                if vals.count(top) / len(vals) > 0.5:
                    out['verdict'] = 'MISSING INPUT OR WRONG DERIVATION: unexplained overrides cluster on %s' % top
                else:
                    out['verdict'] = 'INTENTIONAL VARIATION: unexplained overrides scatter over %d values' % len(set(vals))
        return out


def _same(a, b, tol=NUM_TOL):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol * max(abs(a), 1e-12)
    if isinstance(a, dict) and isinstance(b, dict) and set(a) == set(b):
        return all(_same(a[k], b[k], tol) for k in a)
    return a == b


def clusters(T):
    """Cells that share a cause. Root = a cell nobody derived from another cell (a User Supplied value, an inputless prior, or an
    Unresolved cell). Each root lists every cell derived, through any chain, from it. A wrong root makes them all wrong together."""
    kids = {}
    for r in T.values():
        for i in r['inputs']:
            kids.setdefault(i, []).append(r['cell'])
    def all_below(c, seen):
        for k in kids.get(c, []):
            if k not in seen:
                seen.add(k); all_below(k, seen)
        return seen
    return {c: sorted(all_below(c, set())) for c in kids}


def roadmap(T):
    """Two sections, each greedy and MARGINAL. A cell is complete when EVERY rule it depends on exists (to write) or has met the policy
    (needs cases). Each rule is credited only with the cells it completes that no rule above it completed, so a section sums to at
    most the cells it covers and the order is by what each rule buys after those above it. Returns {'to write': [...], 'needs cases': [...]}.
    'to write' counts cells that become derivable (a value can be produced); 'needs cases' counts cells that become Rule Derived."""
    byc = {r['cell']: r for r in T.values()}
    need = {}
    def need_of(c, stack=()):
        if c in need: return need[c]
        r = byc[c]; n = set()
        if r['state'] == 'Unresolved':
            if r.get('needs_rule'): n.add(r['needs_rule'])
            for b in r.get('blocked_by', []): n |= need_of(b, stack + (c,))
        elif r['state'] == 'Assumed' and r.get('candidate'):
            n.add(r['candidate'])
            for i in r['inputs']:
                if byc[i]['state'] == 'Assumed': n |= need_of(i, stack + (c,))
        need[c] = n
        return n
    secs = {'to write': {}, 'needs cases': {}}
    for c, r in byc.items():
        if r['state'] == 'Unresolved' and (r.get('needs_rule') or r.get('blocked_by')): secs['to write'][c] = need_of(c)
        elif r['state'] == 'Assumed' and r.get('candidate'): secs['needs cases'][c] = need_of(c)
    out = {}
    for name, cells in secs.items():
        rules = sorted(set().union(*cells.values())) if cells else []
        done, left, rows, covered = set(), list(rules), [], set()
        while left:
            best = max(left, key=lambda x: (len([c for c, n in cells.items() if c not in covered and n <= done | {x}]), [-ord(ch) for ch in x]))
            new = sorted(c for c, n in cells.items() if c not in covered and n <= done | {best})
            rows.append(dict(rule=best, n=len(new), cells=new)); covered |= set(new); done.add(best); left.remove(best)
        out[name] = rows
    return out


# WHO CAN DO WHAT TO A RULE. A build can only take green away: a measurement of the built part that contradicts a rule's value is a permanent
# miss. A build that agrees proves nothing, since the builder followed the rule. Only a person can confirm. CONTRADICTED_BY names the
# measurement that can contradict each rule TODAY; None means no such check exists yet (joint rules need a pose sweep, not built).
CONTRADICTED_BY = {
    'R-units': 'convention', 'R-plane-ground': 'convention', 'R-feature': 'follows R-dims',
    'R-closed': 'mesh audit: boundary edges, shell count, signed volume of the built part',
    'R-layers': 'shell and layer count of the built part',
    'R-form-link': 'straightness and aspect ratio of the built part',
    'R-plane-link': 'principal extent plane of the built part against the hinge axis',
    'R-dims': 'bounding box of the built part against target_dims',
    'R-joint-type': None, 'R-joint-axis': None, 'R-joint-range': None,
    'P-housing-cavity': 'mesh audit: shell count and enclosed volume of the built housing',
    'P-reach-class': None, 'P-form-support': None, 'P-form-housing': None, 'P-form-link': None, 'P-range-class': None, 'P-shell-layers': None,
}


# The measurement id each rule's cell OWNS. A failure is charged to a cell only if it is that measurement: a body that will not close is no
# evidence about whether an arm is a bar. The charge comes from the measurement, not from the address of the fault.
MEASURE_OF = {'R-closed': 'closure', 'R-layers': 'layers', 'R-form-link': 'straightness', 'R-plane-link': 'extent_plane',
              'R-dims': 'bbox', 'P-housing-cavity': 'closure'}


def ceiling(T):
    """What a build can do on its own to each guess: 'clean' (its rule has a check and everything it reads is derived or supplied: a
    failure is a contradiction), 'ambiguous' (the rule has a check but reads a guess: a failure is attributed to nothing), 'none' (no check
    exists). Computed from each cell's inputs. A guess can be CONFIRMED by a person only, for all of them."""
    byc = {r['cell']: r for r in T.values()}
    out = dict(clean=[], ambiguous=[], none=[], upstream={})
    for r in T.values():
        if r['state'] != 'Assumed' or not r.get('candidate'):
            continue
        if not CONTRADICTED_BY.get(r['candidate']):
            out['none'].append(r['cell']); continue
        g = [i for i in r['inputs'] if byc[i]['state'] == 'Assumed']
        if g:
            out['ambiguous'].append(r['cell']); out['upstream'][r['cell']] = g
        else:
            out['clean'].append(r['cell'])
    for k in ('clean', 'ambiguous', 'none'):
        out[k].sort()
    out['total'] = len(out['clean']) + len(out['ambiguous']) + len(out['none'])
    return out


def render(T, spec=None):
    lines = []
    for (who, dof), r in sorted(T.items(), key=lambda kv: (kv[0][0] != 'scope', kv[0][0], kv[0][1])):
        extra = ''
        if r['rule'] or r.get('candidate'):
            extra = ((' <- %s' % r['rule']) if r['rule'] else (' (candidate %s, below floor or from a guess)' % r['candidate'])) + (' from ' + ', '.join(r['inputs']) if r['inputs'] else '')
        if r.get('blocked_by'): extra += ' BLOCKED by ' + ', '.join(r['blocked_by'])
        if r.get('needs_rule'): extra += ' NEEDS ' + r['needs_rule']
        val = '' if r['state'] == 'Unresolved' else ' = ' + json.dumps(r['value'], sort_keys=True)
        lines.append('%-14s %-18s %-13s%s%s' % (who, dof, r['state'], val, extra))
    return '\n'.join(lines)
