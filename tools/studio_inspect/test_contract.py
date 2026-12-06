"""Pin for the four studio_inspect defects the desk chair run found (LOG_inspect.md, 2026-12-05). No render, no GLB: it asserts
the AFTER state of each, and each assertion was seen to FAIL on the tool as it stood at 9a2b07e (the failing output is in the log).

  1. a null build.spec_table is refused BY NAME as required, before anything reads it (it used to be an AttributeError in the stamp)
  2. gate_refusal: a bare string is ONE entry; the object form prints every value it carries, extras included
  3. panel 12 follows the gate state, is never hidden on an open gate, and its rows carry the values
  4. sheets imports with no playwright on the box, and says what to install when a render is attempted
  5. write_glb writes parent chains: a two-link body round-trips to the same world vertices, the node tree is base/j1/j2 in the
     right order, the chain composed the way the viewer composes it equals independent forward kinematics, a body whose second
     joint is NOT parented to the first is caught by the same comparison (the control), and bad chains are refused by name.
     The viewer itself is driven by test_articulation.py (a browser, about 20 s a body), which is not a pin.
  6. an unreadable spec table is refused, an absent one is read as empty WITH a note that reaches every artifact
  7. the joint-contact check refuses by name when it cannot run (a missing scipy), instead of reporting "no joint contacts"
     on a clean-looking sheet; and run.py refuses before it writes anything
  8. a joint has a KIND (revolute or prismatic) and an ARBITRARY AXIS vector, not a world-axis letter: the writer carries
     both only when declared, refuses a prismatic joint with no axis, and a slide differs from the same value driven as a
     rotation by the whole travel (so a viewer without a kind field is caught by a vertex comparison). The page-level
     proof is test_jointkind.py (a browser, about 66 s for four bodies), which is not a pin.
"""
import os, sys, json, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
_PW = {k: sys.modules.get(k) for k in ('playwright', 'playwright.sync_api')}
sys.modules['playwright'] = None            # a clean box: any import of playwright raises ImportError
sys.modules['playwright.sync_api'] = None
from prov import required_errors, refusal_list, norm_refusal, normalise
import sheets, run
# IS THIS BOX ABLE TO RENDER AT ALL? Asked once, here, before playwright is hidden from group 4: run.py refuses at the RENDERER
# preflight before it ever reaches the joint-contact check, so on a box without playwright or Chrome the contact refusal cannot be
# reached and asserting it there reports the wrong module. Asked honestly rather than assumed, and the answer decides whether that
# one assertion RUNS or says it did not.
for _k, _v in _PW.items():
    if _v is None: sys.modules.pop(_k, None)
    else: sys.modules[_k] = _v
_RENDERER = sheets.renderer_missing()


def _simulated_missing():
    """The message a box WITHOUT playwright would get, produced by the real renderer_missing() with only find_spec lying -
    so the no-renderer branch can be OBSERVED on a box that can render, instead of being a branch nobody has ever run."""
    import importlib.util as _iu
    _real = _iu.find_spec
    _iu.find_spec = lambda n, *a: None if n == 'playwright' else _real(n, *a)
    try:
        return sheets.renderer_missing()
    finally:
        _iu.find_spec = _real


# STUDIO_PIN_FORCE_NORENDER=1 forces the no-renderer branch. It exists for one reason: the branch has to be observable on a
# box that renders, or the honest skip is itself a sentence.
if _RENDERER is None and os.environ.get('STUDIO_PIN_FORCE_NORENDER'):
    _RENDERER = _simulated_missing()
sys.modules['playwright'] = None
sys.modules['playwright.sync_api'] = None

ok = True
def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % (extra,)) if extra else ''))

BUILD = {'commit': 'abc', 'tree_clean': True, 'mesh': 'm.glb', 'mesh_sha256': '00', 'spec_table': 's.json', 'gate': 'open'}
P0 = {'build': BUILD}
chk('1 a complete build block has no required-field errors', required_errors(P0) == [])
for k in ('spec_table', 'mesh', 'commit', 'mesh_sha256', 'gate'):
    for bad in (None, ''):
        Q = copy.deepcopy(P0); Q['build'][k] = bad
        e = required_errors(Q)
        chk('1 build.%s = %r is refused, names the field and says required' % (k, bad), len(e) == 1 and ('build.' + k) in e[0] and 'required' in e[0], e)
Q = copy.deepcopy(P0); del Q['build']['spec_table']
chk('1 a missing spec_table says required too', 'build.spec_table is required' in ' '.join(required_errors(Q)))
Q = copy.deepcopy(P0); Q['build']['tree_clean'] = None
chk('1 tree_clean null is refused', any('tree_clean' in x for x in required_errors(Q)))
chk('1 build null is refused, not a crash', required_errors({'build': None}) != [])

s = 'COLUMN BORE NOT MODELLED: travel opens 61 mm'
chk('2 a bare string is one entry, not one character per entry', refusal_list(s) == [s] and len(refusal_list(s)) == 1)
chk('2 a bare string prints as one line', norm_refusal(refusal_list(s)[0])['text'] == s)
obj = {'cell': 'seat.rim_start', 'state': 'assumed', 'pending': True, 'value': 0.6, 'would_change': 'rim drop 38 to 14', 'settle': 'user decision', 'owner': 'chair lane'}
chk('2 a single object is one entry, not its field names', refusal_list(obj) == [obj])
t = norm_refusal(obj)['text']
for v in ('seat.rim_start', 'assumed', 'pending', '0.6', 'rim drop 38 to 14', 'user decision', 'chair lane'):
    chk('2 the object form prints %r' % v, v in t, t)
chk('2 a list of strings is unchanged', refusal_list(['a b', 'c d']) == ['a b', 'c d'])
chk('2 nothing carried is an empty list', refusal_list(None) == [] and refusal_list([]) == [] and refusal_list('') == [])
Pb = lambda gate, ref: {'build': dict(BUILD, gate=gate, gate_refusal=ref), '_refusals': [norm_refusal(e) for e in refusal_list(ref)]}
lines = sheets.refusal_lines(Pb('closed', obj), 2200)
chk('2 the header carries the object values on one wrapped line group', 'user decision' in ' '.join(lines) and 'rim drop 38 to 14' in ' '.join(lines) and len(lines) <= 2, lines)
chk('2 the header prints a bare string as one line', sheets.refusal_lines(Pb('closed', s), 2200) == ['refusal: ' + s])
chk('2 a long refusal wraps inside a narrow sheet rather than running off it', len(sheets.refusal_lines(Pb('closed', s * 6), 700)) > 1)

for gate, want, notwant in (('closed', 'WHY THE GATE IS CLOSED', 'GATE OPEN'), ('open', 'GATE OPEN', 'WHY THE GATE IS CLOSED')):
    for ref in (obj, s, None):
        title, cols, rows = sheets.refusal_panel(Pb(gate, ref))
        chk('3 gate %s, refusal %s: title says %r and not %r' % (gate, type(ref).__name__, want, notwant), want in title and notwant not in title, title)
        chk('3 gate %s, refusal %s: the panel is present with at least one row' % (gate, type(ref).__name__), len(rows) >= 1)
title, cols, rows = sheets.refusal_panel(Pb('open', obj))
chk('3 an open gate keeps the refusal evidence, every value in its row', all(v in ' | '.join(rows[0]) for v in ('seat.rim_start', 'assumed', 'yes', '0.6', 'rim drop 38 to 14', 'user decision')), rows[0])
title, cols, rows = sheets.refusal_panel(Pb('open', s))
chk('3 an open gate with a sentence refusal carries the sentence whole', rows[0][-1] == s, rows[0])
title, cols, rows = sheets.refusal_panel(Pb('closed', None))
chk('3 a closed gate with no refusal says the reason is not carried', 'not carried' in rows[0][-1], rows[0])

miss = sheets.renderer_missing()
chk('4 sheets and run import with playwright unavailable', True)
chk('4 renderer_missing names the package and how to install it', miss is not None and 'playwright' in miss and 'pip install playwright' in miss, miss)
try:
    sheets.Renderer('/nonexistent.html'); raised = None
except RuntimeError as e: raised = str(e)
chk('4 Renderer refuses with the same clear message, not a bare ImportError', raised is not None and 'playwright' in raised, raised)
import tempfile
d = tempfile.mkdtemp(); pj = os.path.join(d, 'provenance.json')
json.dump({'build': dict(BUILD, spec_table=None)}, open(pj, 'w'))
chk('4 a manifest contract error still reports (rc 2) on a box with no renderer', run.main(pj, os.path.join(d, 'out')) == 2 and not os.path.exists(os.path.join(d, 'out')))

# ---- 5: parent chains
import tempfile, numpy as np
from glbio import write_glb, read_glb, read_scene
from run import _rmat_v
from pack import world_matrices
from run import _rmat, spec_table
def boxv(lo, hi):
    X = np.array([[x, y, z] for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])], float)
    return X, np.array([[0,2,1],[1,2,3],[4,5,6],[5,7,6],[0,1,4],[1,5,4],[2,6,3],[3,6,7],[0,4,2],[2,4,6],[1,3,5],[3,7,5]])
BODY = {'base': boxv((-.1, -.1, 0), (.1, .1, .1)), 'link1': boxv((0, -.05, .1), (.3, .05, .2)), 'link2': boxv((.3, -.05, .1), (.5, .05, .2))}
p1 = np.array([0, 0, .15]); p2 = np.array([.3, 0, .15])
def joints(parent2): return [{'name': 'j1', 'parent': None, 'pivot': p1.tolist()}, {'name': 'j2', 'parent': parent2, 'pivot': p2.tolist()}]
g = os.path.join(tempfile.mkdtemp(), 't.glb')
write_glb(g, BODY, joints=joints('j1'), attach={'link1': 'j1', 'link2': 'j2'})
regs, names, tn, js = read_glb(g)
chk('5 the chain round-trips every vertex to its built world position', max(np.abs(regs[k][0] - BODY[k][0]).max() for k in BODY) < 1e-6)
chk('5 faces are unchanged', all((regs[k][1] == BODY[k][1]).all() for k in BODY))
chk('5 the joints are transform nodes, not regions', sorted(tn) == ['j1', 'j2'] and sorted(names) == ['base', 'link1', 'link2'], (tn, names))
sc = read_scene(g); nd = sc['nodes']; byn = {n['name']: i for i, n in enumerate(nd)}
def chain(n):
    out = []; i = byn[n]
    while i >= 0: out.append(nd[i]['name']); i = nd[i]['parent']
    return out[::-1]
chk('5 link2 hangs under j2 under j1 (parent chain per rigid link)', chain('link2') == ['j1', 'j2', 'link2'], chain('link2'))
chk('5 link1 hangs under j1 only, base is a root', chain('link1') == ['j1', 'link1'] and chain('base') == ['base'])
Wm = world_matrices(nd); piv = lambda n: np.array([Wm[byn[n]][0][3], -Wm[byn[n]][2][3], Wm[byn[n]][1][3]])
chk('5 node world positions are the pivots (the viewer turns a node about exactly this point)', np.abs(piv('j1') - p1).max() < 1e-6 and np.abs(piv('j2') - p2).max() < 1e-6, (piv('j1'), piv('j2')))
def Rp(a, p):
    A = np.eye(4); A[:3, :3] = _rmat(1, a); T = np.eye(4); T[:3, 3] = p; U = np.eye(4); U[:3, 3] = -p; return T @ A @ U
def viewer_pose(sc_nodes, vals):
    """the viewer's composition: WORLD[i] = WORLD[parent] @ (T(p) R T(-p)) for a joint, identity for the rest"""
    W = {}
    def get(i):
        if i in W: return W[i]
        n = sc_nodes[i]; base = get(n['parent']) if n['parent'] >= 0 else np.eye(4)
        W[i] = base @ (Rp(vals[n['name']], piv(n['name'])) if n['name'] in vals else np.eye(4)); return W[i]
    return {n['name']: get(i) for i, n in enumerate(sc_nodes)}
def fk(a1, a2):
    M1 = Rp(a1, p1); M2 = M1 @ Rp(a2, p2); ap = lambda M, V: V @ M[:3, :3].T + M[:3, 3]
    return {'link1': ap(M1, BODY['link1'][0]), 'link2': ap(M2, BODY['link2'][0])}
def worst(sc_nodes, a1, a2):
    Wp = viewer_pose(sc_nodes, {'j1': a1, 'j2': a2}); want = fk(a1, a2)
    return max(np.abs(BODY[k][0] @ Wp[k][:3, :3].T + Wp[k][:3, 3] - want[k]).max() for k in ('link1', 'link2'))
e = max(worst(nd, a, b) for a, b in ((40, 0), (40, 30), (-25, 50), (60, -60)))
chk('5 the chain, composed as the viewer composes it, equals independent forward kinematics at four poses', e < 1e-6, e)
write_glb(g, BODY, joints=joints(None), attach={'link1': 'j1', 'link2': 'j2'})
nd2 = read_scene(g)['nodes']; byn = {n['name']: i for i, n in enumerate(nd2)}
e2 = max(worst(nd2, a, b) for a, b in ((40, 0), (40, 30)))
chk('5 CONTROL: j2 not parented to j1 (a disarticulated body) is caught by the same comparison', e2 > 0.05, e2)
def refused(**kw):
    try: write_glb(g, BODY, **kw); return None
    except ValueError as ex: return str(ex)
chk('5 an unknown parent is refused by name', 'parent' in (refused(joints=[{'name': 'j1', 'parent': 'zz', 'pivot': [0, 0, 0]}], attach={}) or ''))
chk('5 a parent cycle is refused', 'cycle' in (refused(joints=[{'name': 'a', 'parent': 'b', 'pivot': [0, 0, 0]}, {'name': 'b', 'parent': 'a', 'pivot': [0, 0, 0]}], attach={}) or ''))
chk('5 a non-finite pivot is refused', 'pivot' in (refused(joints=[{'name': 'j1', 'parent': None, 'pivot': [0, float('nan'), 0]}], attach={}) or ''))
chk('5 a joint named like a region is refused', 'region' in (refused(joints=[{'name': 'link1', 'parent': None, 'pivot': [0, 0, 0]}], attach={}) or ''))
chk('5 attaching a region to an unknown joint is refused', 'attached' in (refused(joints=joints('j1'), attach={'link1': 'nope'}) or ''))
chk('5 attaching an unknown region is refused', 'attach' in (refused(joints=joints('j1'), attach={'ghost': 'j1'}) or ''))
write_glb(g, BODY)
chk('5 a flat body is written exactly as before: three root nodes, no transform nodes', [n['name'] for n in read_scene(g)['nodes']] == ['base', 'link1', 'link2'] and read_glb(g)[2] == [])

# ---- 6: spec table
d6 = tempfile.mkdtemp(); open(os.path.join(d6, 'bad.json'), 'w').write('{not json'); open(os.path.join(d6, 'list.json'), 'w').write('[1]'); open(os.path.join(d6, 'ok.json'), 'w').write('{"a.joint_range": 1}')
T, note, err = spec_table({'build': {'spec_table': 'bad.json'}}, d6)
chk('6 a spec table that exists and is not JSON is refused, naming the file', err is not None and 'bad.json' in err and 'refusing' in err, err)
chk('6 a spec table that is not an object is refused', spec_table({'build': {'spec_table': 'list.json'}}, d6)[2] is not None)
T, note, err = spec_table({'build': {'spec_table': 'nope.json'}}, d6)
chk('6 an absent spec table is read as empty WITH a note that says so', T == {} and err is None and note and 'EMPTY' in note and 'nope.json' in note, note)
T, note, err = spec_table({'build': {'spec_table': 'ok.json'}}, d6)
chk('6 a good spec table reads with no note and no error', T == {'a.joint_range': 1} and note is None and err is None)

# ---- 7: the joint-contact check refuses when it cannot run (pack.py used to swallow it and report no contacts)
import pack, io, contextlib
chk('7 contacts_missing is None when scipy is importable', pack.contacts_missing() is None)
FACES = np.array([[0,2,1],[1,2,3],[4,5,6],[5,7,6],[0,1,4],[1,5,4],[2,6,3],[3,6,7],[0,4,2],[2,4,6],[1,3,5],[3,7,5]])
def cube_at(x0, x1):
    return np.array([[x, y, z] for z in (0.0, 0.1) for y in (0.0, 0.1) for x in (x0, x1)], float)
Va, Vb = cube_at(0.0, 0.2), cube_at(0.2, 0.4)
A7 = {'ids': ['a', 'b'], 'V': np.vstack([Va, Vb]), 'F': np.vstack([FACES, FACES + 8]), 'rof': np.array([0] * 12 + [1] * 12)}
def nodes_at(tx, ty, tz):
    return [{'name': 'j1', 'parent': -1, 'local': [1, 0, 0, tx, 0, 1, 0, ty, 0, 0, 1, tz, 0, 0, 0, 1]}]
N7 = nodes_at(0.2, 0.0, 0.0); W7 = pack.world_matrices(N7)
c7 = pack.joint_contacts(A7, N7, W7, {'j1': 0})
chk('7 a coincident vertex pair on the joint axis is found (the check really runs)', len(c7) == 1 and c7[0]['joint'] == 'j1' and c7[0]['a'] == 'a' and c7[0]['b'] == 'b', c7)
Vb2 = Vb.copy(); Vb2[:, 0] += 0.05
A7b = dict(A7, V=np.vstack([Va, Vb2]))
chk('7 a body with no coincident pair has no contacts - an empty result the check made', pack.joint_contacts(A7b, N7, W7, {'j1': 0}) == [])
# the case that is actually reachable on a box that has scipy: it imports, and the KD-tree fails at run time
import scipy.spatial
_real_kd = scipy.spatial.cKDTree
def _boom(*a, **k): raise RuntimeError('KD-tree build failed (simulated)')
scipy.spatial.cKDTree = _boom
try:
    r8 = None
    try: pack.joint_contacts(A7, N7, W7, {'j1': 0})
    except pack.ContactCheckError as e: r8 = str(e)
finally:
    scipy.spatial.cKDTree = _real_kd
chk('7 a contact check that FAILS at run time refuses too, instead of reporting no contacts', r8 is not None and 'KD-tree' in r8 and 'refusing' in r8, r8)

_SAVED = {k: sys.modules.get(k, 'ABSENT') for k in ('scipy', 'scipy.spatial')}
sys.modules['scipy'] = None; sys.modules['scipy.spatial'] = None
try:
    m7 = pack.contacts_missing()
    chk('7 with scipy unimportable, contacts_missing names scipy and how to install it', m7 is not None and 'scipy' in m7 and 'pip install scipy' in m7, m7)
    r7 = None
    try: pack.joint_contacts(A7, N7, W7, {'j1': 0})
    except pack.ContactCheckError as e: r7 = str(e)
    chk('7 with scipy unimportable, the check REFUSES instead of returning no contacts', r7 is not None and 'scipy' in r7, r7)
    d7 = tempfile.mkdtemp(); out7 = os.path.join(d7, 'out'); pj7 = os.path.join(d7, 'provenance.json')
    json.dump({'build': dict(BUILD, mesh='m.glb')}, open(pj7, 'w'))
    # ONE SITE, TWO BRANCHES INSIDE THE COMPUTATION. Check 7 is a single chk call whose condition is built per box: with a
    # renderer it drives run.py and asserts rc 3 with the named joint-contact refusal; without one run.py stops at the renderer
    # preflight, so the condition becomes "the SKIP line names what is missing and blames no environment". Two chk calls in two
    # branches can never both execute on one box - that is the same fault as a check that never ran, just written differently.
    # As one site it executes on every box, and the file's site count is identical with and without a renderer.
    if _RENDERER is not None:
        # NO RENDERER HERE: run.py refuses at the renderer preflight, EARLIER than the contact check, so the refusal itself
        # cannot run. The assertion that CAN run is the honest skip: it must name playwright, must name Chrome by path, and
        # must blame no vague "environment". The old line did str(_RENDERER).split('.')[0], cutting its own reason at the first
        # period and dropping the Chrome clause on exactly the box that needed it.
        _msg7 = ('SKIP 7 run.py refusal NOT RUN: this box cannot render (%s), so run.py refuses at the renderer preflight '
                 'before it reaches the joint-contact check. The pack-level refusal above ran and passed; this assertion is '
                 'untested here.' % str(_RENDERER))
        print(_msg7)
        _low7 = _msg7.lower()
        _ok7 = ('playwright' in _low7 and 'chrome' in _low7 and 'environment' not in _low7)
        _why7 = _msg7[:170]
    else:
        _rg, _vd = run.read_glb, run.validate
        run.read_glb = lambda p: ([], [], [], []); run.validate = lambda P, g, n: ([], [])
        for k, v in _PW.items():                 # a box that HAS a renderer, so only the contacts preflight can refuse here
            if v is None: sys.modules.pop(k, None)
            else: sys.modules[k] = v
        try:
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf): rc7 = run.main(pj7, out7)
            except Exception as ex:                # a crash here is a FAIL, not a traceback out of the pin
                rc7 = 'raised %s: %s' % (type(ex).__name__, ex)
            o7 = buf.getvalue()
        finally:
            run.read_glb, run.validate = _rg, _vd
            sys.modules['playwright'] = None; sys.modules['playwright.sync_api'] = None
        left = os.listdir(out7) if os.path.exists(out7) else []
        _ok7 = (rc7 == 3 and 'joint contacts' in o7 and 'pip install scipy' in o7 and left == [])
        _why7 = (rc7, o7.strip().splitlines()[-2:], left)
    chk('7 the run.py refusal site holds on every box: with a renderer, rc 3 naming the joint-contact check and how to install '
        'scipy and no artifact; without one, the SKIP NAMES playwright and Chrome by path and blames no "environment"', _ok7, _why7)
finally:
    for k, v in _SAVED.items():
        if v == 'ABSENT': sys.modules.pop(k, None)
        else: sys.modules[k] = v

# ---- 8: joint kind and an arbitrary axis
g8 = os.path.join(tempfile.mkdtemp(), 'k.glb')
JA = [{'name': 'j1', 'parent': None, 'pivot': p1.tolist(), 'kind': 'prismatic', 'axis': 'z'},
      {'name': 'j2', 'parent': 'j1', 'pivot': p2.tolist(), 'kind': 'revolute', 'axis': [-0.309017, -0.951057, 0.0]}]
write_glb(g8, BODY, joints=JA, attach={'link1': 'j1', 'link2': 'j2'})
ex8 = read_glb(g8)[3]['asset']['extras']['articulated']['joints']
byn8 = {j['name']: j for j in ex8}
chk('8 a prismatic joint is written with its kind', byn8['j1'].get('kind') == 'prismatic', byn8['j1'])
chk('8 a letter axis is written as a unit triple in the body frame', np.allclose(byn8['j1'].get('axis'), [0, 0, 1], atol=1e-12), byn8['j1'].get('axis'))
chk('8 an axis 72 degrees off x is written as itself, not snapped to a letter', np.allclose(byn8['j2'].get('axis'), [-0.309017, -0.951057, 0], atol=1e-6), byn8['j2'].get('axis'))
write_glb(g8, BODY, joints=[{'name': 'j1', 'parent': None, 'pivot': p1.tolist()}, {'name': 'j2', 'parent': 'j1', 'pivot': p2.tolist()}], attach={'link1': 'j1', 'link2': 'j2'})
ex8b = read_glb(g8)[3]['asset']['extras']['articulated']['joints']
chk('8 a joint that declares nothing writes NO kind and NO axis - the file asserts nothing it was not told',
    all('kind' not in j and 'axis' not in j for j in ex8b), ex8b)
def refused8(**kw):
    try: write_glb(g8, BODY, **kw); return None
    except ValueError as ex: return str(ex)
chk('8 a prismatic joint with no axis is refused by name', 'prismatic' in (refused8(joints=[{'name': 'j1', 'parent': None, 'pivot': [0, 0, 0], 'kind': 'prismatic'}], attach={}) or ''))
chk('8 an unknown kind is refused', 'kind' in (refused8(joints=[{'name': 'j1', 'parent': None, 'pivot': [0, 0, 0], 'kind': 'screw'}], attach={}) or ''))
chk('8 a zero-length axis is refused', 'zero length' in (refused8(joints=[{'name': 'j1', 'parent': None, 'pivot': [0, 0, 0], 'axis': [0, 0, 0]}], attach={}) or ''))
chk('8 an axis that is neither a letter nor three numbers is refused', 'axis' in (refused8(joints=[{'name': 'j1', 'parent': None, 'pivot': [0, 0, 0], 'axis': 'w'}], attach={}) or ''))
for i, nm8 in enumerate('xyz'):
    chk('8 Rodrigues about %s equals the old letter rotation exactly' % nm8,
        np.abs(_rmat_v([1.0 if k == i else 0.0 for k in range(3)], 37.0) - run._rmat(i, 37.0)).max() < 1e-12)
SL8 = [-0.309017, -0.951057, 0.0]
Rv8 = _rmat_v(SL8, 90.0)
chk('8 Rodrigues about the 72-degree axis is a rotation (orthonormal, det 1)', np.abs(Rv8 @ Rv8.T - np.eye(3)).max() < 1e-12 and abs(np.linalg.det(Rv8) - 1) < 1e-12)
Pv8 = np.array([0.0, 0.0, 0.15]); Pt8 = np.array([0.05, 0.02, 0.25])          # a point off the axis
slide8 = Pt8 + np.array([0.0, 0.0, 0.100])
rot8 = Pv8 + _rmat_v([0, 0, 1], 0.1) @ (Pt8 - Pv8)
chk('8 a slide of 100 mm and the same value driven as a rotation differ by the whole travel (the plant)',
    np.linalg.norm(slide8 - rot8) > 0.099, np.linalg.norm(slide8 - rot8) * 1000)
def scene8(names):
    return {'nodes': [{'name': n, 'parent': -1, 'local': [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]} for n in names]}
T8 = {'col.joint_range': {'state': 'rule', 'value': [0.0, 0.1], 'unit': 'm', 'motion': 'prismatic'},
      'col.joint_axis': {'state': 'rule', 'value': 'z'},
      'roll.joint_range': {'state': 'assumed', 'value': [0.0, 360.0], 'unit': 'deg', 'motion': 'rotation'},
      'roll.joint_axis': {'state': 'unresolved', 'value': SL8}}
J8 = {j['node']: j for j in run.joints_for({'build': {}}, scene8(['col', 'roll']), T8)}
chk('8 joints_for reads a slide as prismatic, in metres', J8['col']['kind'] == 'prismatic' and J8['col']['unit'] == 'm' and J8['col']['max'] == 0.1, J8.get('col'))
chk('8 joints_for reads a rotation as revolute, in degrees', J8['roll']['kind'] == 'revolute' and J8['roll']['unit'] == 'deg', J8.get('roll'))
chk('8 joints_for carries the 72-degree axis vector and no world-axis letter', np.allclose(J8['roll']['axis_vec'], SL8, atol=1e-9) and J8['roll']['axis_world_letter'] is None, J8['roll'].get('axis_vec'))
chk('8 joints_for keeps a world axis as a letter AND a vector', J8['col']['axis_world_letter'] == 'z' and np.allclose(J8['col']['axis_vec'], [0, 0, 1]), J8['col'].get('axis_vec'))
T8b = dict(T8); T8b['col.joint_range'] = {'state': 'rule', 'value': [0.0, 0.1], 'unit': 'm', 'motion': 'rotation'}
try:
    run.joints_for({'build': {}}, scene8(['col']), T8b); r8 = None
except ValueError as ex: r8 = str(ex)
chk('8 a range in metres marked "rotation" is refused as a contradiction', r8 is not None and 'contradict' in r8, r8)

# ---- 9: DECLARED AGAINST MEASURED (the eighteenth case: a geometry cell nothing ever compared) -------------------------
# A bore 0.50 m across, its wall area exactly 2 pi r h for r 0.25 and h 1.0, so both instruments land on 0.50.
A9 = {'regions': {'hole': {'bbox': [[-0.25, -0.25, -0.5], [0.25, 0.25, 0.5]], 'area': 2 * 3.141592653589793 * 0.25 * 1.0}}}
T9 = {'hole': {'state': 'rule', 'value': {'diameter_m': 0.5, 'height_m': 1.0}, 'unit': 'm', 'what': 'through-hole'}}
T9bad = {'hole': {'state': 'rule', 'value': {'diameter_m': 0.55, 'height_m': 1.0}, 'unit': 'm', 'what': 'through-hole'}}
r9, r9bad = run.cell_checks({}, A9, T9), run.cell_checks({}, A9, T9bad)
w9, w9bad = run.cell_check_warnings(r9), run.cell_check_warnings(r9bad)
chk('9 a true cell agrees on every instrument and prints no warning',
    r9 and all(x['verdict'] == 'agree' for x in r9) and w9 == [], [x['verdict'] for x in r9] + w9)
chk('9 a diameter 10 per cent off is a DISAGREES row on BOTH instruments',
    len([x for x in r9bad if x['verdict'] == 'DISAGREES']) == 2 and
    all(8.0 < x['delta_pct'] < 10.5 for x in r9bad if x['verdict'] == 'DISAGREES'),
    [(x['declared'], x['measured'], x['delta_pct']) for x in r9bad])
chk('9 the disagreement reaches the run as a WARN naming both numbers',
    len(w9bad) == 2 and all('declares diameter 0.5500 m' in l and 'measures 0.50' in l for l in w9bad), w9bad[:1])
chk('9 a cell stated in millimetres is NOT COMPARED, not a disagreement (a false alarm on a proxy is worse than a skip)',
    [x['verdict'] for x in run.cell_checks({}, A9, {'hole': {'state': 'rule', 'value': 24.0, 'unit': 'mm'}})] == ['not compared'] and
    run.cell_check_warnings(run.cell_checks({}, A9, {'hole': {'state': 'rule', 'value': 24.0, 'unit': 'mm'}})) == [],
    [x['instrument'][:60] for x in run.cell_checks({}, A9, {'hole': {'state': 'rule', 'value': 24.0, 'unit': 'mm'}})])
chk('9 a cell no region owns is named as not compared, never skipped in silence',
    [x['verdict'] for x in run.cell_checks({}, A9, {'nobody.bore': T9['hole']})] == ['not compared'] and
    'no region' in run.cell_checks({}, A9, {'nobody.bore': T9['hole']})[0]['instrument'],
    run.cell_checks({}, A9, {'nobody.bore': T9['hole']})[0]['instrument'])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
