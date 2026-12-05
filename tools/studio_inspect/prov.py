"""Load and validate provenance.json against the GLB. Contract: studio.provenance/0."""
import json, hashlib
STATES = ('user', 'rule', 'assumed', 'unresolved')
def sha256(path):
    h = hashlib.sha256(); h.update(open(path, 'rb').read()); return h.hexdigest()

def load(path): return json.load(open(path))

def validate(P, glb_path, node_names, node_regions=None):
    err = []; warn = []
    if P.get('schema') != 'studio.provenance/0': err.append('schema is %r, expected studio.provenance/0' % P.get('schema'))
    B = P.get('build') or {}
    for k in ('commit', 'tree_clean', 'mesh', 'mesh_sha256', 'spec_table', 'gate'):
        if k not in B: err.append('build.%s missing' % k)
    if B.get('gate') not in ('open', 'closed'): err.append('build.gate must be open|closed, got %r' % B.get('gate'))
    if B.get('gate') == 'closed' and not B.get('gate_refusal'): warn.append('gate is closed but gate_refusal is empty: the reason is not stated')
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
