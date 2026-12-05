"""Load and validate provenance.json against the GLB. Contract: studio.provenance/0.

Lenient reads are explicit: a manifest that is missing a field the contract requires is read
anyway ONLY where the missing field can be recovered from something the manifest itself says,
and every such read produces a line that is printed on every artifact. A lenient read that
leaves no trace is how a real check becomes a pass by construction.
"""
import json, hashlib
STATES = ('user', 'rule', 'assumed', 'unresolved')


def sha256(path):
    h = hashlib.sha256(); h.update(open(path, 'rb').read()); return h.hexdigest()


def load(path): return json.load(open(path))


def _txt(v):
    return v if isinstance(v, str) else json.dumps(v, sort_keys=True)


def refusal_list(x):
    """gate_refusal as a list of entries. The contract documents a list, but a bare string and a single
    object are both written by hand: a string must be ONE entry (iterating it gives one character per
    line) and an object must be ONE entry (iterating it gives its field names)."""
    if x is None or x == '' or x == []: return []
    if isinstance(x, (str, dict)): return [x]
    if isinstance(x, (list, tuple)): return list(x)
    return [str(x)]


def norm_refusal(e):
    """a refusal entry: a string, or the object form {cell, state, pending, value, would_change, settle}.
    The one-line text carries EVERY value the entry has, including keys the six-field form does not name:
    an entry that prints its field names and not its values reads as a check that printed nothing."""
    if not isinstance(e, dict):
        return {'cell': None, 'state': None, 'pending': None, 'value': None, 'would_change': None, 'settle': None, 'text': str(e), 'extra': {}}
    d = dict(e); v = d.get('value')
    known = ('cell', 'state', 'pending', 'value', 'would_change', 'settle')
    txt = '%s: %s' % (d.get('cell'), d.get('state'))
    if d.get('pending'): txt += ' (pending)'
    if v is not None: txt += ' = ' + _txt(v)
    if d.get('would_change') is not None: txt += '; would change: ' + _txt(d['would_change'])
    if d.get('settle') is not None: txt += '; settled by: ' + _txt(d['settle'])
    extra = {k: d[k] for k in d if k not in known}
    for k in sorted(extra): txt += '; %s: %s' % (k, _txt(extra[k]))
    return {'cell': d.get('cell'), 'state': d.get('state'), 'pending': d.get('pending'), 'value': v,
            'would_change': d.get('would_change'), 'settle': d.get('settle'), 'text': txt, 'extra': extra}


REQUIRED_BUILD = ('commit', 'tree_clean', 'mesh', 'mesh_sha256', 'spec_table', 'gate')


def required_errors(P):
    """build.<field> present but null or empty is the same defect as missing, and must be refused by name
    before anything reads the field (a null spec_table used to crash deep inside the sheet stamp)."""
    err = []; B = P.get('build')
    if not isinstance(B, dict): return ['build is required and must be an object, got %r' % (B,)]
    for k in REQUIRED_BUILD:
        if k not in B: err.append('build.%s is required and is missing' % k)
        elif B[k] is None: err.append('build.%s is required and must not be null' % k)
        elif k == 'tree_clean':
            if not isinstance(B[k], bool): err.append('build.tree_clean is required and must be true or false, got %r' % (B[k],))
        elif not isinstance(B[k], str) or not B[k].strip(): err.append('build.%s is required and must be a non-empty string, got %r' % (k, B[k]))
    return err


def normalise(P):
    """recover what the contract requires from what the manifest says, and record every such read"""
    notes = []
    if 'schema' not in P or not P.get('schema'):
        P['schema'] = 'studio.provenance/0'
        notes.append('SCHEMA: manifest carried no schema field; read as studio.provenance/0')
    B = P.setdefault('build', {})
    if isinstance(B.get('gate'), str):
        g = B['gate'].strip().lower()
        if g in ('open', 'closed') and B['gate'] != g:
            notes.append('GATE: manifest said %r; read as %r' % (B['gate'], g))
            B['gate'] = g
    if not P.get('parts'):
        by = {}
        for r in P.get('regions') or []:
            by.setdefault(r.get('part') or r.get('id'), []).append(r.get('id'))
        P['parts'] = [{'name': k, 'region_ids': v} for k, v in by.items()]
        notes.append('PARTS DERIVED: one part per region, manifest carried no parts[]; taken from each region\'s own '
                     'part field (' + '; '.join('%s: %s' % (k, ', '.join(v)) for k, v in by.items()) + ')')
    return P, notes


def validate(P, glb_path, node_names, node_regions=None):
    err = []; warn = []
    if P.get('schema') != 'studio.provenance/0': err.append('schema is %r, expected studio.provenance/0' % P.get('schema'))
    B = P.get('build') or {}
    err += required_errors(P)
    if 'gate' in B and B.get('gate') is not None and B.get('gate') not in ('open', 'closed'): err.append('build.gate must be open|closed, got %r' % B.get('gate'))
    if B.get('gate') == 'closed' and not refusal_list(B.get('gate_refusal')): warn.append('gate is closed but gate_refusal is empty: the reason is not stated')
    if B.get('gate') == 'closed' and B.get('tree_clean') is False: warn.append('gate closed on a dirty tree (tree_clean false)')
    if B.get('gate') == 'open' and B.get('tree_clean') is False: warn.append('gate open on a dirty tree (tree_clean false)')
    real = sha256(glb_path)
    if B.get('mesh_sha256') != real: err.append('build.mesh_sha256 %s does not match the GLB file %s' % (B.get('mesh_sha256'), real))
    regs = P.get('regions') or []; ids = [r.get('id') for r in regs]
    if len(set(ids)) != len(ids): err.append('duplicate region ids: %s' % sorted({i for i in ids if ids.count(i) > 1}))
    unres = []
    for r in regs:
        rid = r.get('id'); st = r.get('state')
        if st not in STATES: err.append('region %s: state %r not in %s' % (rid, st, STATES))
        if st == 'rule' and not r.get('rule'): err.append('region %s: state rule needs a rule id' % rid)
        c = r.get('confidence')
        if c is not None and not (isinstance(c, (int, float)) and 0 <= c <= 1): err.append('region %s: confidence %r outside 0..1' % (rid, c))
        loc = r.get('location')
        if loc is not None:
            ok = (isinstance(loc, list) and len(loc) == 3 and all(isinstance(x, (int, float)) for x in loc)) or \
                 (isinstance(loc, list) and len(loc) == 2 and all(isinstance(p, list) and len(p) == 3 for p in loc))
            if not ok: err.append('region %s: location must be null, [x,y,z] or [[x,y,z],[x,y,z]]' % rid)
            elif len(loc) == 2 and any(loc[0][i] > loc[1][i] for i in range(3)): err.append('region %s: location min exceeds max' % rid)
        has = rid in node_names
        if st == 'unresolved':
            unres.append(rid)
            if has: err.append('region %s is unresolved but has a GLB node: an unresolved region may not render as geometry' % rid)
        elif not has: err.append('region %s (%s) has no GLB node' % (rid, st))
    for n in node_names:
        if n not in ids: err.append('GLB node %r is not in the manifest' % n)
    if len(set(node_names)) != len(node_names): err.append('duplicate GLB node names')
    seen = {}
    for p in P.get('parts') or []:
        for rid in p.get('region_ids', []):
            if rid not in ids: err.append('part %s lists unknown region %s' % (p.get('name'), rid))
            if rid in seen: err.append('region %s is in two parts (%s, %s)' % (rid, seen[rid], p.get('name')))
            seen[rid] = p.get('name')
    for r in regs:
        if r.get('id') not in seen: err.append('region %s is in no part' % r.get('id'))
        elif r.get('part') != seen[r['id']]: err.append('region %s: part field %r disagrees with parts[] (%s)' % (r['id'], r.get('part'), seen[r['id']]))
    if unres and B.get('gate') == 'open': err.append('gate is open but %d region(s) are unresolved: %s' % (len(unres), unres))
    return err, warn
