"""Pin for the four studio_inspect defects the desk chair run found (LOG_inspect.md, 2026-12-05). No render, no GLB: it asserts
the AFTER state of each, and each assertion was seen to FAIL on the tool as it stood at 9a2b07e (the failing output is in the log).

  1. a null build.spec_table is refused BY NAME as required, before anything reads it (it used to be an AttributeError in the stamp)
  2. gate_refusal: a bare string is ONE entry; the object form prints every value it carries, extras included
  3. panel 12 follows the gate state, is never hidden on an open gate, and its rows carry the values
  4. sheets imports with no playwright on the box, and says what to install when a render is attempted
"""
import os, sys, json, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.modules['playwright'] = None            # a clean box: any import of playwright raises ImportError
sys.modules['playwright.sync_api'] = None
from prov import required_errors, refusal_list, norm_refusal, normalise
import sheets, run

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

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
