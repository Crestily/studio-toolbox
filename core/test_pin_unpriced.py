"""Pinned: a pin that has never been measured has NO price, and the plan cannot be read as if it had one.

A price that was never measured must not be a number a reader could mistake for a measurement (parent, 17:55). The removed
mechanism priced an unpriced pin at min(largest cost this clone has measured, measure bound) - 28 s on one clone, 30 s here - and
that number MOVED with whatever else was expensive that day. The rule now: no number at all, sorted last, never packed into a unit
with a priced pin, and the MEASURE unit that runs it is the measurement that ends the unknown.

Control, planted in-process: the cost table is asked to price an unpriced pin, and the assertion that the plan carries no number for
it is the same assertion the old code fails.
"""
import json, os, re, subprocess, sys, tempfile
sys.path.insert(0, 'scripts')
import pins

ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

def plan(env_extra, of=4):
    e = dict(os.environ); e.update(env_extra)
    r = subprocess.run([sys.executable, 'scripts/pins.py', '--plan', '--of', str(of)],
                       capture_output=True, text=True, env=e, timeout=120)
    return r.stdout + r.stderr

def costs_file(obj):
    f = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
    json.dump(obj, f); f.close(); return f.name

# --- route 3: only an explicit marker may price a pin, prose is a note ------------------------------------------------
d = tempfile.mkdtemp()
open(os.path.join(d, 'pins.txt'), 'w').write(
    'a.py  # checked 11 cases in 2.1 s and the 0.4 s path\n'
    'b.py  # @cost 2.1s: measured on this box\n')
_rr, _rs = pins.ROOT, pins.SET_FILE
pins.ROOT, pins.SET_FILE = d, 'pins.txt'
chk('prose in pins.txt prices NOTHING ("checked 11 cases in 2.1 s" is not a cost)', pins._annotation_cost('a.py') is None)
chk('the prose number is still shown as a note, so growth stays visible', pins._annotation_note('a.py') == 2.1)
chk('an explicit @cost marker DOES price the pin', pins._annotation_cost('b.py') == 2.1)
pins.ROOT, pins.SET_FILE = _rr, _rs

# --- an unpriced pin has no price, and the plan cannot be read as if it had one ---------------------------------------
# A pin may also be priced by an explicit "@cost" marker in pins.txt (route 3). That is a legitimate price, so the assertions are
# about the INVARIANT: no unit ever holds both a priced pin and an unpriced one, and a unit with no price carries no number.
CLAIMS = {os.path.basename(q) for q in pins.gate_set() if pins._annotation_cost(q) is not None}
def items(line):
    return [x.strip() for x in re.sub(r'^group \d+/\d+\s+\S+\s*s?\s+', '', line).split(',') if x.strip()]
def numeric(out):
    return [l for l in out.splitlines() if re.match(r'^group \d+/\d+\s+[0-9.]+\s+s?\s', l) or re.match(r'^group \d+/\d+\s+[0-9.]+ s\s', l)]

empty = costs_file({})
out = plan({'STUDIO_PIN_COSTS_PLAN': empty})
groups = [l for l in out.splitlines() if l.startswith('group ')]
chk('every unit is a MEASURE unit when nothing in the clone is priced', out.count('MEASURE unit ') >= 2,
    '%d MEASURE lines' % out.count('MEASURE unit '))
chk('NO unit line carries a number for an unpriced pin', not any(
    set(items(l)) - CLAIMS for l in numeric(out)), str([l[:60] for l in numeric(out)][:1]))
chk('the plan names them UNPRICED and says there is no price', 'UNPRICED (' in out and 'NO price' in out)
chk('the ceiling counts them unpriced, never as priced at a bound', 'unpriced (NO price at all' in out)

# --- a priced pin never shares a unit with an unpriced one ------------------------------------------------------------
one = costs_file({'core/test_precond1.py': dict(seconds=1.0, min=1.0, max=1.0, n=5, load=0.1)})
out = plan({'STUDIO_PIN_COSTS_PLAN': one})
priced_names = CLAIMS | {'test_precond1.py'}
mixed = []
for l in [l for l in out.splitlines() if l.startswith('group ')]:
    it = items(l); np_ = sum(1 for x in it if x in priced_names)
    if 0 < np_ < len(it):
        mixed.append(l[:80])
chk('NO unit holds both a priced pin and an unpriced one', not mixed, str(mixed[:1]))
chk('the priced pins are in one unit, with an estimate', len(numeric(out)) == 1 and 'test_precond1.py' in items(numeric(out)[0]),
    str(numeric(out)[:1]))
rows = [l for l in out.splitlines() if re.match(r'^\s+(\?|[0-9]+\.[0-9]{2})\s{2}\S', l)]
chk('the cost table sorts the unpriced pins LAST', bool(rows) and rows[-1].strip().startswith('?'),
    rows[-1].strip()[:50] if rows else 'no rows')

# --- the re-measure grant: once, and only while the row carries no fresh sample ---------------------------------------
pins._cost_entries = lambda: {
    'a.py': dict(seconds=73.0, floor=False, load=1.0, kills=0, at=None, lo=37.0, hi=73.0, n=8, remeasure_used=None),
    'b.py': dict(seconds=73.0, floor=False, load=1.0, kills=0, at=None, lo=37.0, hi=73.0, n=9, remeasure_used=9),
}
chk('a lone pin whose row has no fresh sample gets ONE re-measure', pins._remeasure_ok(['a.py']) == 'a.py')
chk('a lone pin whose row already carries the fresh sample is NOT re-measured again', pins._remeasure_ok(['b.py']) is None)
chk('a unit of two pins is not a re-measure', pins._remeasure_ok(['a.py', 'b.py']) is None)

for f in (empty, one): os.unlink(f)
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
