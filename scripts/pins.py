#!/usr/bin/env python3
"""PIN GATE: refuse a push when a pin that was GREEN at the previous push is RED now.

A pin that is not run is documentation. Two pins sat RED on main tonight from a core edit nobody announced
(test_formcheck_selfx, test_cellalign - component_roles left V unbound on the positional path), and the boolean agent was
about to build on the broken function. This is the same shape as scripts/gate.py blocking an OPEN array, applied to the pins.

The rule is: A RED TEST REFUSES THE PUSH. It used to be the regression rule only (refuse a green -> red, warn on a never-green
red), and that let a deliberately red test sit in the tree unnamed and unread. A red test that is meant to be red is registered in
expected_red.txt with the commit that made it red, the reason and an owner, which is one line in a file the author is already
editing; anything else red refuses.

A GATE SO SLOW THAT PEOPLE WORK AROUND IT IS NOT A GATE. If this gate grows past a couple of minutes the answer is to make the
expensive test cheaper - a coarser cell in its fast path, a cached mesh, a fixture - and NEVER to exempt it, because exempting the
evidence is exactly how core/test_slab1_seam.py became invisible to this gate in the first place.

    python3 scripts/pins.py --check      # gate: exit 1 on a green -> red regression, names the pin
    python3 scripts/pins.py --record     # run the gate set and store the result as the new baseline
    python3 scripts/pins.py --all        # run every core/test_*.py (slow; not the gate)
    python3 scripts/pins.py --list

The gate set is scripts/pins.txt, so a slow or environment-dependent test does not have to hold up every push; it is still
run by --all and can be added to the set once it is fast and green.
"""
import math
import ast
import json
import os, re
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import pin_cache                # per-pin verdict cache: skip only when every input is byte-identical
import pinrun                     # instruments a pin file and counts its checks AS THEY EXECUTE
SET_FILE = os.path.join(ROOT, 'scripts', 'pins.txt')
RED_FILE = os.path.join(ROOT, 'expected_red.txt')
NR_FILE = os.path.join(ROOT, 'never_ran_ok.txt')
STATE_FILE = os.path.join(ROOT, 'scripts', 'pin_state.json')
# PER FILE, and it must stay under the 120 s call window: a bound longer than the window it is measured in can never fire. This is
# the bound that catches a SEAM regression - test_slab1_seam is 86 per cent of the gate's total and its cost varies 78 s to over
# 180 s across clones, so bounding the TOTAL bounds which clone you are on rather than whether the code regressed.
PER_PIN_TIMEOUT = int(os.environ.get('STUDIO_PIN_TIMEOUT', '100'))

# ZERO SITES IS A REFUSAL OR A NAMED EXCEPTION, NEVER A PASS (docs/AUTHORING.md). A file whose checks are neither `assert` nor
# `chk(...)` reports 0 of 0, which reads exactly like a file where everything ran and nothing failed. It is the opposite: it is a
# file the counter cannot see. Each entry here names the file AND the style that puts it out of reach.
ZERO_SITE_OK = {
    # EMPTY ON PURPOSE, 2026-12-05. core/test_cellalign.py was the last entry: its comparisons existed only as `ok &= good`, so the
    # counter could see nothing and the file sat here as a named exception. It now calls chk() for each comparison (bacd875), and the
    # gate reported 3/3 sites executed and 8 assertions on the unit that holds it BEFORE this entry was removed - so the removal is
    # covered by a green that measured it. The dict stays because the rule in docs/AUTHORING.md needs somewhere to put the next one.
}


def gate_set():
    if not os.path.exists(SET_FILE):
        return []
    out = []
    for ln in open(SET_FILE):
        ln = ln.split('#')[0].strip()
        if ln:
            out.append(ln)
    return out


def _module_index():
    """name -> repo-relative path for every importable module in the tree."""
    idx = {}
    for d in ('core', 'scripts', 'engine', 'scenes'):
        p = os.path.join(ROOT, d)
        if not os.path.isdir(p):
            continue
        for f in sorted(os.listdir(p)):
            if f.endswith('.py'):
                idx.setdefault(f[:-3], d + '/' + f)
    return idx


def _imports(path):
    """The repo-local module names a file imports. '?' means an import this cannot resolve (relative, or not a module here), and
    a file with '?' in its closure is always IN scope: a scope that cannot be computed is a full run, never a skip."""
    try:
        tree = ast.parse(open(os.path.join(ROOT, path)).read(), path)
    except Exception:
        return {'?'}
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split('.')[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            out.add('?' if (n.level or not n.module) else n.module.split('.')[0])
    return out


def changed_files(base):
    """Every file this tree has changed against `base`, plus anything uncommitted. None when git cannot say."""
    out = set()
    try:
        r = subprocess.run(['git', '-C', ROOT, 'diff', '--name-only', base, 'HEAD'], capture_output=True, text=True)
        if r.returncode != 0:
            return None
        out |= {l.strip() for l in r.stdout.splitlines() if l.strip()}
        r = subprocess.run(['git', '-C', ROOT, 'status', '--porcelain'], capture_output=True, text=True)
        out |= {l[3:].strip() for l in r.stdout.splitlines() if len(l) > 3}
    except Exception:
        return None
    return out


def _added_pin_lines(base):
    """The tests named on the lines a diff ADDS to pins.txt. Adding a pin is a one-line act and must cost one pin."""
    try:
        d = subprocess.run(['git', '-C', ROOT, 'diff', '--unified=0', base, '--', SET_FILE],
                           capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return set()
    out = set()
    for ln in d.splitlines():
        if ln.startswith('+') and not ln.startswith('+++'):
            body = ln[1:].split('#', 1)[0].strip()
            if body:
                out.add(body)
    return out


def scope_pins(pins, base):
    """The pins whose subject could have changed: a pin is in scope when it, or anything in its import closure, is in the diff.

    WHY SCOPING IS NOT WEAKENING THE GATE: the pin set is 90 s and 80 s of it is one file, so every agent pays a capital's worth of
    waiting for a test that has nothing to do with a capital. A gate whose cost is unrelated to the change being gated teaches agents
    to route around it. The selection is conservative in every direction it can be: the gate's own files force a full run, an
    import this cannot resolve forces a full run, and an empty selection forces a full run rather than a pass over nothing.
    """
    ch = changed_files(base)
    if ch is None:
        return pins, [], 'git could not report the change', {q: 'git could not report the change' for q in pins}
    if not ch:
        # THE DIFF AGAINST THE TIP IS EMPTY THE MOMENT A COMMIT LANDS, which made the gate unable to examine a landed commit at all:
        # every pin went out of scope and the run said "GATES COMPLETE (SCOPE EMPTY)" - an honest sentence about an empty diff, and
        # useless for the one question anyone asks of a trunk ("is main green?"). So the base falls back to the commit's own parent,
        # and the SCOPE line SAYS which base it used: a diff against a parent is not a diff against the tip and a reader must be able
        # to tell them apart. If the parent diff is empty too, the honest empty answer stands.
        _parent = base + '^'
        _pch = changed_files(_parent)
        if _pch:
            ch = _pch
            base = _parent
            globals()['_SCOPE_BASE_NOTE'] = ('HEAD^ (the diff against the tip was empty because this commit has landed, so the scope is '
                                             'what the commit itself changed)')
        else:
            return [], pins, 'nothing changed against %s (and nothing against %s)' % (base, _parent), {}
    # scripts/pins.txt IS DATA, NOT GATE CODE, and it used to be in this set. That made adding ONE pin line put all 32 pins in scope, so
    # the honest act of adding a pin was the most expensive thing an agent could do and the self-serve rule was unusable in practice.
    # It diffs by LINE now: the tests named on the lines this diff ADDS come into scope, and the file's mere presence drags nothing.
    gate_files = {'scripts/pins.py', 'scripts/pin_cache.py', 'expected_red.txt', 'never_ran_ok.txt', 'core/pinrun.py',
                  'core/pin_count.py', 'scripts/commit.sh', 'scripts/gate.py'}
    if ch & gate_files:
        return pins, [], 'the gate itself changed (%s)' % ', '.join(sorted(ch & gate_files)), \
            {q: 'gate file %s' % ', '.join(sorted(ch & gate_files)) for q in pins}
    ch = set(ch) | _added_pin_lines(base)
    idx = _module_index()
    # names, not paths: a file is 'core/precond1.py' and the module it defines is 'precond1', which is what an import names
    changed_mods = {os.path.basename(f)[:-3] for f in ch if f.endswith('.py') and os.path.basename(f)[:-3] in idx}
    seen, todo = set(changed_mods), list(changed_mods)
    while todo:                                  # transitive closure: what the changed modules import, and what those import
        for name in _imports(idx[todo.pop()]):
            if name in idx and name not in seen:
                seen.add(name)
                todo.append(name)
    out, skipped, reasons = [], [], {}
    for pin in pins:
        closure, todo = set(), [pin]
        while todo:
            for name in _imports(todo.pop()):
                if name == '?':
                    closure.add('?')
                elif name in idx and name not in closure:
                    closure.add(name)
                    todo.append(idx[name])
        if '?' in closure:
            out.append(pin)
            reasons[pin] = 'unresolved import in its closure, so the scope cannot be computed'
        elif closure & seen:
            out.append(pin)
            reasons[pin] = 'closure: %s' % ', '.join(sorted(closure & seen))
        elif pin in ch:
            out.append(pin)
            reasons[pin] = 'the pin file itself'
        else:
            skipped.append(pin)
    # THE COVERAGE CHECK IS ALWAYS IN SCOPE. Its subject is which test files EXIST, not what changed, and its imports (glob, os, re)
    # never meet a diff, so scope selection skipped it on exactly the diffs it exists to catch: a lane added a test file nothing
    # registered, saw every unit green, and pushed a red trunk (found by the kernel lane at 09:12; origin d68b086 had to register
    # two files). It costs 0.1 s. Forced in here rather than special-cased in the gate so the SCOPE line names it and its reason.
    _cov = 'scripts/check_pins_coverage.py'
    for _q in list(skipped):
        if _q.endswith(_cov):
            skipped.remove(_q)
            out.append(_q)
            reasons[_q] = 'ALWAYS IN SCOPE: it checks which test files exist, not what changed'
    # NOTHING IN THE DIFF TOUCHES A PIN. Running all 20 anyway would make a docs commit pay 90 s for a test that cannot see it; running
    # nothing silently would be a pass over nothing. So it runs nothing and SAYS SO, on the same line as the pass.
    if not out:
        return [], pins, 'the diff touches no pin', {}
    _note = globals().pop('_SCOPE_BASE_NOTE', None) or ('against %s' % base)
    return out, skipped, 'changed %s: %s' % (_note, ', '.join(sorted(ch))[:160]), reasons


def expected_red():
    """Tests that are RED ON PURPOSE: path -> dict(commit, reason, owner), from expected_red.txt at the repo root.

    A registered test is RUN by this gate even when it is not in the pin set, so that its rot can be detected: a registered test
    that passes fails the gate. Without that, an exemption outlives its reason and the red test becomes a permanent permission.
    """
    if not os.path.exists(RED_FILE):
        return {}
    out = {}
    for ln in open(RED_FILE):
        ln = ln.split('#')[0].strip()
        if not ln:
            continue
        f = [x.strip() for x in ln.split('|')]
        if len(f) < 5:
            raise SystemExit('expected_red.txt: needs path | commit | reason | owner | expires(YYYY-MM-DD) [| renewed=0/1], got %r' % ln)
        out[f[0]] = dict(commit=f[1], reason=f[2], owner=f[3], expires=f[4],
                         renewed=(f[5] if len(f) > 5 else '0'))
    return out


def _entry_age_days(commit):
    """How old the entry is, from the date of the commit that made the thing red. An age is a fact the register can print; a
    registration date typed into the file is a claim its owner makes."""
    try:
        d = subprocess.run(['git', '-C', ROOT, 'log', '-1', '--format=%ad', '--date=short', commit],
                           capture_output=True, text=True).stdout.strip()
        _t = time.mktime(time.strptime(d, '%Y-%m-%d'))
        return int((time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1)) - _t) // 86400)
    except Exception:
        return None


def never_ran_ok():
    """NAMED NEVER-RAN EXCEPTIONS: a file whose unexecuted check sites are a known, counted, expiring debt.

    expected_red.txt is the wrong home for this. A file registered there is expected to FAIL, and its rot check fails the gate the
    moment it passes - which is what happened to core/test_sheet1.py, which PASSES (31 assertions execute) and is counted broken only
    by the never-ran rule. This register is for that case, and it PINS THE COUNT as well as the file: eleven unexecuted sites is the
    debt this repo has decided to carry, and twelve is a new debt taken without anyone deciding it. A hole that grows past its entry
    fails as loudly as an expired one.
    """
    if not os.path.exists(NR_FILE):
        return {}
    out = {}
    for ln in open(NR_FILE):
        ln = ln.split('#')[0].strip()
        if not ln:
            continue
        f = [x.strip() for x in ln.split('|')]
        if len(f) < 6:
            raise SystemExit('never_ran_ok.txt: needs path | count | commit | reason | owner | expires(YYYY-MM-DD) [| renewed=0/1], '
                             'got %r' % ln)
        try:
            _n = int(f[1])
        except Exception:
            raise SystemExit('never_ran_ok.txt: the second field must be the COUNT of unexecuted sites, got %r' % f[1])
        out[f[0]] = dict(count=_n, commit=f[2], reason=f[3], owner=f[4], expires=f[5],
                         renewed=(f[6] if len(f) > 6 else '0'))
    return out


def print_register(reg, title='EXPECTED RED'):
    """THE REGISTER IS PUBLIC DEBT, SO EVERY RUN PRINTS IT, green or red, with each entry's age and the days it has left.

    A hole behind a green light is only hidden when nobody sees the light being green. An entry that is not printed on a passing run
    is a private arrangement; printed on every run, it is a debt with an owner and a date. It EXPIRES: one renewal with a reason,
    and after the second expiry the gate refuses the line, because an exemption with no end date is a permanent hole with a date on it.
    """
    if not reg:
        return
    _mid = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
    print('%s REGISTER (%d): every entry below is a hole behind a green light.' % (title, len(reg)), flush=True)
    _bad = []
    for _p, _e in sorted(reg.items()):
        _age = _entry_age_days(_e['commit'])
        try:
            _left = int((time.mktime(time.strptime(_e['expires'], '%Y-%m-%d')) - _mid) // 86400)
        except Exception:
            _left = None
        print('  %-34s %-13s %-22s owner %-10s %s' % (
            _p, ('%d days old' % _age) if _age is not None else 'age unknown',
            ('expires in %d d' % _left) if (_left is not None and _left >= 0)
            else (('EXPIRED %d d ago' % abs(_left)) if _left is not None else 'NO EXPIRY DATE'),
            _e['owner'], 'RENEWED - REFUSED, see below' if _e['renewed'] not in ('', '0') else ''))
        print('      %s' % _e['reason'])
        # AN EXPIRY THAT CAN BE RE-DATED IS NOT AN EXPIRY. The way a stopgap becomes permanent is that the date arrives, the count is
        # unchanged, and somebody moves the date, because that is a one-line change while fixing the pin is a day. So the refusal offers
        # exactly TWO ways out and no third - the sites run, or the pin shrinks to what it can execute - and it does not mention renewal.
        # The 'renewed' field still exists for history, and setting it now REFUSES rather than permitting: a renewal needs a commit that
        # argues why the pin cannot shrink, which is a person reading an argument, not a field a script can grant itself.
        if _left is None:
            _bad.append('%s has no valid expiry date (%r); an exemption with no end date is a permanent hole' % (_p, _e['expires']))
        elif _left < 0:
            _bad.append('%s EXPIRED %d day(s) ago. TWO WAYS OUT AND NO THIRD: make the site(s) run, or shrink the pin to what it can '
                        'execute. Re-dating this entry is not one of them - an expiry that can be re-dated is a permanent hole with a '
                        'fresh date.' % (_p, abs(_left)))
        elif _e['renewed'] not in ('', '0'):
            _bad.append('%s is marked renewed, and this register does not renew. TWO WAYS OUT AND NO THIRD: make the site(s) run, or '
                        'shrink the pin to what it can execute. If the pin genuinely cannot shrink, that is an argument for a commit '
                        'message and a reviewer, not a field the register can set for itself.' % _p)
    if _bad:
        for _b in _bad:
            print('EXPECTED-RED REFUSED: %s' % _b, file=sys.stderr)
        raise SystemExit(1)


def all_pins():
    """EVERY test file in the tree, UNION the enforced set - the inventory must never be narrower than what blocks a push.

    It used to list core/test_*.py only, so scripts/check_face_csr.py could be in scripts/pins.txt (enforced, blocking) and absent from
    --all (the listing a developer reads to see what the gates cover). A gate whose own inventory disagrees with its enforcement is the
    same disease as a bound longer than the window that measures it: the number and the thing it describes live in different places.
    """
    got = set(gate_set())
    for d in ('core', 'scripts'):
        dd = os.path.join(ROOT, d)
        if os.path.isdir(dd):
            got |= set(d + '/' + f for f in os.listdir(dd) if f.endswith('.py') and (f.startswith('test_') or f.startswith('check_')))
    return sorted(got)


# ONE HOME FOR A COST, and the home is the clone's git dir. scripts/pin_costs.json was the old home and it was left in the tree after
# the move, so it read as the cost store while nothing updated it: it said 17.16 s for core/test_sheet1.py, which measures 5.98 s in
# scripts/pin_state.json and 6.34 s in the live store. A file that looks like the answer and is stale is worse than no file, so it is
# DELETED in the same commit as this comment. scripts/pin_state.json is not a second cost home: it records the last run's status and
# seconds per pin and, from this commit, the load that run was measured at.
COSTS_FILE = 'pin_costs.json'


def _gitdir():
    """The clone's own git dir. THE COST TABLE LIVES HERE AND IS NEVER COMMITTED.

    It was scripts/pin_costs.json, generated, committed, and rewritten by every run - with nineteen agents pushing to one repo, any
    two who ran the pins gate and committed collided on it, and a stopped agent paid for a stopwatch cache. The measurements are also
    per box (nproc 1 shared, the same binary swings 2.1x), so sharing them across clones bought nothing and cost a conflict each time.
    In the git dir it is per clone, it never enters a commit, and it rebuilds itself: every run records what it measured.
    """
    try:
        out = subprocess.run(['git', '-C', ROOT, 'rev-parse', '--absolute-git-dir'],
                             capture_output=True, text=True).stdout.strip()
        if out:
            return out
    except Exception:
        pass
    return os.path.join(ROOT, '.git')


def _costs_path():
    return os.path.join(_gitdir(), COSTS_FILE)


def _load_avg():
    try:
        return float(open('/proc/loadavg').read().split()[0])
    except Exception:
        return None


def _measure_bound():
    """THE BOUND A MEASURE-FIRST RUN IS PRICED AT, and the reason an unmeasured pin can no longer make the gate unpassable."""
    try:
        return float(os.environ.get('STUDIO_MEASURE_BOUND', '30'))
    except Exception:
        return 30.0


def _ceiling():
    """THE GATE'S STATED CEILING: a wall-clock budget for the whole set, so the gate stays runnable as the project grows.

    A gate with no ceiling grows until it cannot finish inside the window that runs it, and then it is bypassed by whoever is in a
    hurry - which is what happened tonight, when a fictional estimate made the gate unpassable for two agents. The ceiling is the
    admission rule: a pin is admitted only if the set still fits inside it with margin, so ADDING A PIN MEANS SHRINKING OR REMOVING
    ANOTHER.

    260 s, RAISED FROM 240 s ON 2026-12-05, AND IT IS THE LAST RAISE. 240 was chosen when the gate was smaller than 42 pins. The
    raise came after a night that removed 39 s of real waste (env_audit 12.6 -> 3.5 s, scene_refs 15.4 -> 1.9 s, slab1_seam
    78.7 -> 62.3 s), measured every placeholder in the set, and explained every GROWN flag above the box's own swing: the set that
    needs 196 s is honest work, not a set that grew because nobody was watching. THE RULE, IN THE PARENT'S WORDS: 260 s is the last
    raise. If the set passes 208 s again, the answer is to cut work or to split the gate, not to raise the ceiling.
    """
    try:
        return float(os.environ.get('STUDIO_GATE_CEILING', '260'))
    except Exception:
        return 260.0


def _cost_entries():
    """EVERY COST HAS A SHAPE, AND A FLOOR IS NOT A COST.

    A NUMBER is a measurement of that pin on this box. An OBJECT is a FLOOR: the bound a run was KILLED at, which is a lower bound on
    the cost and nothing more. Storing the two in the same shape is how a killed 100 s bound became "this pin costs 100 s", which then
    refused the very unit the number came from (test_formcheck1.py: 100.00 recorded from a kill, 41.5 s measured when it was finally
    run alone). A number that describes a bound and is read as a measurement is the instrument talking about itself.
    """
    try:
        # PLANNING READS A FROZEN SNAPSHOT WHEN THE GATE GIVES ONE (STUDIO_PIN_COSTS_PLAN). Every unit rewrites the live cost file, and
        # a planner that rebalances groups on the rewritten costs hands unit N a different file set than the one the plan named, so
        # a name-keyed done-record skipped files that never ran. Writes still go to the live file (_costs_path).
        raw = json.load(open(os.environ.get('STUDIO_PIN_COSTS_PLAN') or _costs_path()))
    except Exception:
        return {}
    out = {}
    for k, v in raw.items():
        if isinstance(v, dict):
            out[k] = dict(seconds=float(v.get('seconds') or 0.0), floor=bool(v.get('floor')), load=v.get('load'),
                          kills=int(v.get('kills') or 1), at=v.get('at'), lo=v.get('min'), hi=v.get('max'),
                          n=int(v.get('n') or 0), remeasure_used=v.get('remeasure_used'))
        else:
            try:
                out[k] = dict(seconds=float(v), floor=False, load=None, kills=0, at=None)
            except Exception:
                pass
    return out


def _measured():
    """Measured costs only. A floor is excluded here, which is what makes a floored pin fall through to the unmeasured path in
    split_plan and get a unit of its own - the run of that unit is the re-measure.

    A SINGLE MEASUREMENT IS NOT A COST EITHER (parent, 07:49). It is a sample of unknown bias: one run of a 30 s pin on a box at 1.9x
    is a 69 s number, and a table that cannot tell a sample from a cost prices its worst sample as its estimate - which is how another
    lane's plan read "core/test_formcheck1.py 69.00 s" for a pin whose measured cost is 30.0 s at n=3. A row needs two measurements to
    be a cost. Below that it falls through to the unmeasured path and is priced at the measure bound, in the same words as a pin that
    has never run, and the print says which one it is: ASSUMED, one sample times the box swing, never admitted to the ceiling.
    A pin with NO row at all is not priced at all (see _unpriced)."""
    return {k: e['seconds'] for k, e in _cost_entries().items() if not e['floor'] and int(e.get('n') or 0) >= 2}


def _floor_of(path):
    e = _cost_entries().get(path)
    return e if (e and e['floor']) else None


def _swing():
    """THE BOX'S SWING, RE-DERIVED FROM THIS CLONE'S OWN RECORDS ON EVERY RUN, never a constant.

    A pin's cost is a property of the pin and load is a property of the moment, so the ratio between the slowest and the fastest
    measurement of the SAME pin is the box's swing and nothing else. It is recomputed here because nineteen agents on one core tonight
    is not a law: if that becomes thirty, the swing grows and a target written down as "47 s" silently becomes wrong. With no pin
    measured twice there is no evidence, and the number says so instead of passing a default off as a measurement.
    """
    rs = []
    for _k, e in _cost_entries().items():
        if e['floor']:
            continue
        _lo, _hi = e.get('lo'), e.get('hi')
        if _lo and _hi and float(_hi) > float(_lo) * 1.02:
            rs.append(float(_hi) / float(_lo))
    if not rs:
        return 2.1, 0
    rs.sort()
    return rs[len(rs) // 2], len(rs)


def _bound():
    """The bound a unit is actually run under. PIN_BOUND lives in commit.sh (default 100 s under a 118 s window); the env name is
    the same one, so the plan and the guard cannot disagree about the number they are both talking about."""
    try:
        return float(os.environ.get('STUDIO_PIN_BOUND', '100'))
    except Exception:
        return 100.0


def _pin_spread(q):
    """A PIN'S OWN OBSERVED SPREAD, or None when it has no range of its own. max/min over every measurement kept for it."""
    e = _cost_entries().get(q)
    if not isinstance(e, dict) or e.get('floor'):
        return None
    # A RANGE NEEDS MORE THAN ONE SAMPLE. max/min from a single measurement is 1.00x, which would read as a pin that never varies and
    # admit it past the box swing on no evidence at all. Three recorded measurements is the threshold, and a pin below it falls back
    # to the box swing until the gate has run it enough times to say something.
    if int(e.get('n') or 0) < 3:
        return None
    try:
        lo, hi = float(e.get('min')), float(e.get('max'))
    except (TypeError, ValueError):
        return None
    if lo <= 0 or hi <= 0:
        return None
    return max(1.0, hi / lo)


def _unit_worst(pins, est, sw):
    """A UNIT'S OWN OBSERVED WORST CASE, from the spread of the pins inside it rather than the box's swing.

    THE RULE (parent, 06:01). The bound exists to catch a single pin that has gone slow, not to force every pin under an arbitrary
    number of seconds. A unit whose pins have each measured within a few per cent of themselves has an observed worst case, and
    multiplying the box-wide swing on top of that punishes it for other people's variance. A pin that has gone slow still shows up,
    because its own measurement is what moves. So each pin contributes its own max/min where it has one, and the box swing only
    where it does not. THE HARD CAP IS UNCHANGED AND SITS ON TOP OF THIS: whatever the spread says, a unit whose estimate does not
    fit the inner window is refused on that ground alone, with the window named as the reason. A unit with a suspiciously tight
    history must not be admitted past the thing that actually enforces it.
    """
    worst = 0.0
    tot = 0.0
    own = box = unk = 0
    for q in pins:
        c = _cost(q)
        if c is None:
            unk += 1                          # NO PRICE TO MULTIPLY. Counted and named; never a fallback number (see _unpriced).
            continue
        tot += c
        sp = _pin_spread(q)
        if sp is None:
            worst += c * sw
            box += 1
        else:
            worst += c * sp
            own += 1
    if tot > 0 and est > 0:                  # keep the total the rest of the run talks about
        worst *= est / tot
    return worst, own, box, unk


def _worst_firm(pins, est, sw):
    """The unit's worst case from ONLY the pins that have two or more measurements (single-sample rows are assumed, not costs)."""
    firm = [q for q in pins if int((_cost_entries().get(q) or {}).get('n') or 0) >= 2 and q in _measured()]
    t = sum(_cost(q) for q in firm)
    w = 0.0
    for q in firm:
        sp = _pin_spread(q)
        w += _cost(q) * (sp if sp is not None else sw)
    return w


def _unpriced(pins):
    """THE PINS THIS CLONE HAS NO PRICE FOR: no measurement, no floor, and no explicit '@cost' claim in pins.txt.

    A PRICE THAT HAS NEVER BEEN MEASURED MUST NOT BE A NUMBER (parent, 17:55). These were priced at
    min(_fallback_cost(), _measure_bound()) - "the largest cost this clone has measured, capped at the measure bound" - and that is
    worse than a constant because it MOVES: a unit's price depended on whatever else happened to be expensive that day, which is why
    "28 s" on one clone and the 30 s bound read as two numbers when they were one mechanism. Nothing in the number was about the pin.

    So it has NO price. It contributes to no sum, it is sorted last, and it never shares a unit with a priced pin. The MEASURE unit
    that runs it IS the measurement, and the cost row that run writes is what the next plan reads - which is what makes a fresh clone
    get cheaper instead of paying the same guess on every run.
    """
    return [q for q in pins if _cost(q) is None and _floor_of(q) is None]


def _measure_units(groups):
    """THE UNITS THAT HOLD A PIN WITH NO PRICE. A MEASURE unit is priced by nothing, so nothing may refuse it on its estimate."""
    return [k for k, g in enumerate(groups) if any(_cost(q) is None and _floor_of(q) is None for q in g)]


def set_cost(pins):
    """The cost of the pins that HAVE a cost. Unmeasured pins and floors are excluded and counted separately: a floor is not a cost
    and an unmeasured pin has none yet, so neither may be added into the number the ceiling is compared against."""
    return sum(_cost(q) for q in pins if _cost(q) is not None)


def _admission_cost(q):
    """THE COST AN ADMISSION DECISION IS MADE ON: the MINIMUM this clone has observed, from a row with at least three
    measurements - never the measurement this run just took.

    THE RULE (parent, 07:49). An admission limit must never be compared against a measurement taken on the machine that is being
    admitted, because then the machine decides its own verdict. Tonight's instance: the same 43-pin set measured 199 s at 07:16 and
    223 s at 07:48 with nothing changed between them but a docs commit, and the mesh gate went 35 s to 68 s on the same binary. The
    set did not grow; the box did. A busy box should make a run SLOW and SAY SO, not refuse a gate that is not too big.

    Why the minimum and not the last: a pin's cost is a property of the pin, and load only ever adds to it, so the fastest observed
    run of a pin is the closest thing to its cost. Why n >= 3: one measurement has no range, so it would enter the sum as an
    unqualified number wearing a measurement's clothes - that is exactly how a stale single-measurement row (test_formcheck1.py at
    47.01 s, n=None) came out as another lane's "76 s pin" once the box swing was applied to it. A row below three measurements is
    still priced, at its last measurement, and the print says how many rows were eligible.
    """
    e = _cost_entries().get(q)
    if not isinstance(e, dict) or e.get('floor'):
        return _cost(q)
    if int(e.get('n') or 0) >= 3 and e.get('lo'):
        try:
            return float(e['lo'])
        except (TypeError, ValueError):
            return e['seconds']
    return e['seconds']


def ceiling_check(pins):
    """REPORT THE SET'S COST AGAINST ITS CEILING, AND NAME WHAT TO SHRINK. Returns 0 always, on purpose.

    HISTORY, because the return value used to lie. This was written when the whole gate ran as one unit, and its docstring said
    "both the plan and the run consume this". Then the set grew past a command window and the gate was SPLIT into units - and the
    check that enforced the budget was never updated to the split architecture. It is called from ONE place, the whole-set plan
    path, so a grouped run never consults it: measured on main, `STUDIO_GATE_CEILING=100 pins.py --plan` exits 8 and prints
    REFUSED BY THE CEILING while `STUDIO_GATE_CEILING=100 pins.py --check --group 1 --of 8` exits 0 with that string appearing zero
    times. A refusal printed by a path whose exit code nobody consumes is the same class of fault as a counter that reports zero of
    zero, so this is no longer a refusal. The set-wide budget was met by splitting the gate; the binding constraint is the PER-UNIT
    window (_bound(), the inner 118 s with the box swing), which does refuse - `STUDIO_WINDOW=40 --check --group 1 --of 8` exits 8.
    This line stays, loud, on every run: a budget you can see and cannot silently exceed is worth more than a refusal nobody
    consumes. The answer to a set that is over is still to shrink or remove a pin, not to raise the ceiling.
    """
    _ceil = _ceiling()
    _admit = 0.8 * _ceil
    _un = _unpriced(pins)
    _fl = [q for q in pins if _floor_of(q) is not None]
    _meas = _measured()
    _known = [q for q in pins if q in _meas and _floor_of(q) is None]
    _assumed = [q for q in pins if q not in _meas and _floor_of(q) is None and _cost(q) is not None]
    _sum = set_cost(_known)
    _adm = sum(_admission_cost(q) for q in _known)
    _elig = sum(1 for q in _known if int((_cost_entries().get(q) or {}).get('n') or 0) >= 3 and (_cost_entries().get(q) or {}).get('lo'))
    print('CEILING: the measured set is %.0f s of a %.0f s ceiling (admission limit %.0f s, 20 per cent margin); %d pin(s) priced, %d '
          'unpriced (NO price at all: no measurement, no floor, no "@cost" claim - not counted), %d floor(s) (not counted)'
          % (_sum, _ceil, _admit, len(_known), len(_un), len(_fl)), flush=True)
    if _assumed:
        print('ASSUMED, NOT COUNTED: %d pin(s) have exactly one measurement, which is a sample of unknown bias and not a cost - they are '
              'priced for planning from that sample times the box swing and excluded from the admission sum: %s'
              % (len(_assumed), ', '.join('%s %.2f s' % (os.path.basename(q), _cost(q)) for q in _assumed[:8])), flush=True)
    print('ADMISSION: %.0f s, summed from the MINIMUM each pin has been observed at (%d of %d priced pins have 3 or more measurements; the '
          'rest are priced at their last measurement). The fresh measurements in this clone total %.0f s - that is what the box just did, '
          'and it is printed so the report can say so, but it is not the number this decision is made on: an admission limit compared '
          'against a measurement taken on the machine being admitted lets the machine decide its own verdict.'
          % (_adm, _elig, len(_known), _sum), flush=True)
    if _adm > _admit:
        _rows = sorted(((_admission_cost(q), q) for q in _known), reverse=True)
        print('OVER THE SET BUDGET: %.0f s of pins at their minimum observed cost against an admission limit of %.0f s (%.0f s ceiling, '
              '20 per cent margin). THIS IS A BUDGET REPORT, NOT A REFUSAL: the set is SPLIT across units, so it does not have to fit '
              'one window - the split is how it fits - and the binding constraint is the PER-UNIT window, which does refuse. The answer '
              'to a set that is over is still to SHRINK OR REMOVE A PIN, not to raise the ceiling. Heaviest first (min observed, then '
              'last measured, then n): %s'
              % (_adm, _admit, _ceil, ', '.join('%s %.1f s (min %.1f, n %s)'
                                                % (os.path.basename(q), c, c,
                                                   (_cost_entries().get(q) or {}).get('n') or '?') for c, q in _rows[:8])),
              file=sys.stderr, flush=True)
    if _adm > 0.9 * _admit:
        print('NEAR THE CEILING: %.0f s of an admission limit of %.0f s - the next pin added has to buy its room from an existing one'
              % (_adm, _admit), file=sys.stderr, flush=True)
    return 0


def print_costs(pins, top=8):
    """THE PER-PIN COST TABLE, ON EVERY PLAN: measured seconds, the load it was measured at, its range, and the number written
    beside it in pins.txt when it was added. A pin that has grown is a finding, so it is marked GROWN rather than left to be noticed."""
    rows = []
    for q in pins:
        _e = _floor_of(q)
        if _e:
            rows.append((float(_e['seconds']), q, 'FLOOR at_least %.0f s load %s kills %d' % (_e['seconds'], _e['load'], _e['kills'])))
            continue
        c = _cost(q)
        if c is None:
            rows.append((None, q, 'UNPRICED: never measured in this clone, no floor, and no "@cost" claim in %s - NO PRICE AT ALL '
                                  '(not the %.0f s measure bound and not somebody else\'s largest cost). A MEASURE unit runs it and the '
                                  'row that run writes is the price' % (SET_FILE, _measure_bound())))
            continue
        _e0 = _cost_entries().get(q) or {}
        if not _e0.get('floor') and int(_e0.get('n') or 0) < 2 and q not in _measured():
            rows.append((c, q, 'ASSUMED, one measurement of %.1f s at load %s - a sample of unknown bias, not a cost (priced for '
                               'planning at %.1f s, excluded from the admission sum)'
                         % (float(_e0.get('seconds') or 0.0), _e0.get('load'), c)))
            continue
        _m = _measured().get(q)
        _rng = ''
        if _m is not None:
            _ent = _cost_entries().get(q) or {}
            _rng = ' (range %s-%s s, load %s)' % (_ent.get('lo'), _ent.get('hi'), _ent.get('load'))
        _note = _annotation_note(q)          # DISPLAY ONLY. The price path is _annotation_cost (an explicit '@cost' marker).
        # THE FLAG'S FLOOR IS THE BOX'S OWN SWING, not a round 1.5x. It compares a measurement against a number written beside
        # the pin at an unknown load, so a ratio below the swing is the instrument's own noise: "GROWN 2.0x" between 1x and a
        # 2.2-2.4x swing is a number that cannot mean anything, and it cost a chase tonight (check_face_csr, which had not grown
        # at all - the same pin at the note's own commit took the same seconds on the same box). Above the swing it is a finding.
        _sw_flag = _swing()[0]
        _flag = (' GROWN %.1fx its note (the box swings %.2fx, so this is above the noise)' % (c / _note, _sw_flag)
                 if (_note and c > max(1.5, _sw_flag) * _note) else '')
        rows.append((c, q, '%.2f s%s, note %s%s' % (c, _rng, ('%.2f s' % _note) if _note else 'none', _flag)))
    # UNKNOWNS SORT LAST: a price that was never measured must not sit above a measurement (parent, 17:55).
    rows.sort(key=lambda r: (r[0] is None, -(r[0] if r[0] is not None else 0.0)))
    print('COSTS, heaviest first (%d pins, %.0f s of measured cost):' % (len(rows), set_cost(pins)), flush=True)
    for c, q, d in rows[:top]:
        print('  %8s  %-40s %s' % (('%.2f' % c) if c is not None else '?', q, d), flush=True)
    if len(rows) > top:
        _restn = sum(1 for r in rows[top:] if r[0] is None)
        print('  ... %d more, %.1f s%s' % (len(rows) - top, sum(r[0] or 0.0 for r in rows[top:]),
                                           (' (%d with no price)' % _restn) if _restn else ''), flush=True)


def _pin_comment(path):
    """The comment written beside a pin in pins.txt, or None."""
    try:
        for line in open(os.path.join(ROOT, SET_FILE), encoding='utf-8'):
            body = line.split('#', 1)
            if body[0].strip() == path and len(body) > 1:
                return body[1]
    except Exception:
        pass
    return None


def _annotation_cost(path):
    """THE ONLY ANNOTATION THAT MAY PRICE A PIN: an explicit '@cost 2.1s' marker beside it in pins.txt.

    A HUMAN CLAIM IS ALLOWED TO BE A CLAIM; IT IS NOT ALLOWED TO BE INDISTINGUISHABLE FROM PROSE (parent, 17:56). This read the
    FIRST '<n> s' anywhere in the comment, so a sentence about anything - "checked 11 cases in 2.1 s", "the 0.4 s path", a note that
    3 s of setup were removed - became that pin's price, and nothing in the file told a claim about cost from prose that happened to
    contain an s-number. The marker cannot be written by accident. Prose still reaches the table as a note (_annotation_note), so
    growth stays visible; it just cannot price anything.
    """
    _c = _pin_comment(path)
    if not _c:
        return None
    m = re.search(r'@cost\s+(\d+(?:\.\d+)?)\s*s\b', _c)
    return float(m.group(1)) if m else None


def _annotation_note(path):
    """The number written in prose beside a pin in pins.txt when it was added, e.g. '# 0.06 s: ...'. DISPLAY ONLY: it never prices
    anything (see _annotation_cost). It is what makes growth visible instead of remembered."""
    _c = _pin_comment(path)
    if not _c:
        return None
    m = re.search(r'(\d+(?:\.\d+)?)\s*s\b', _c)
    return float(m.group(1)) if m else None


def _remeasure_ok(pins):
    """A LONE PIN WHOSE ESTIMATE ALONE EXCEEDS THE BOUND RUNS ONCE AS A RE-MEASURE, AND ONLY ONCE (parent, 17:59).

    A single pin cannot be split by --of, and the refusal fires BEFORE the run that would replace the number - so a stale high
    measurement taken on a loaded box froze the only number that could clear it (core/test_kinem1.py::a: 72.72 s at load 0.94, own
    range 37.16-72.72, against a 100 s bound and a 1.45x swing). That is the placeholder-refuses-its-own-replacement shape: the gate
    cannot measure what it refuses to run.

    So it runs once, and the row that run writes carries remeasure_used = its new n. The next plan reads a fresh measurement, and if
    that still exceeds the bound it REFUSES and names the pin over-bound: it does not re-measure a pin that will never clear, forever,
    at 73 s a time. A kill is a fine outcome - exit 7 UNOBSERVED, a floor recorded, and the next plan refuses on a measurement.
    """
    if len(pins) != 1:
        return None
    q = pins[0]
    e = _cost_entries().get(q) or {}
    if not e or e.get('floor'):
        return None
    _n = int(e.get('n') or 0)
    if e.get('remeasure_used') is not None and int(e['remeasure_used']) == _n:
        return None
    return q


def _cost(path):
    """MEASURED cost first (pin_costs.json, written by every run), then the annotation in pins.txt, then None.

    An unmeasured pin was assumed to cost 10 s, which inflated a unit estimate to 89 s for files that run in under a second and made
    the window guard refuse a healthy unit. A default assumption standing in for a measurement is the same fault as a bound set from
    taste.
    """
    j = _measured()
    if path in j:
        return j[path]
    # A ONE-SAMPLE ROW MUST NOT FALL THROUGH TO ITS NOTE. The note is older than the sample and would resurrect a number the sample
    # already replaced, which is the same mistake in the other direction.
    _e = _cost_entries().get(path)
    if isinstance(_e, dict) and not _e.get('floor') and int(_e.get('n') or 0) < 2:
        # PRICED FOR PLANNING, NOT ADMITTED AS A COST. The one sample times the box swing is an upper estimate of what the pin costs,
        # and it is the only thing here that has ever been near this pin, so it packs units far better than the measure bound would
        # (eight pins measured once at 0.1 s each would otherwise be priced at 30 s each and make a 94 s unit out of 0.8 s of work).
        # It is NOT a cost: ceiling_check admits only rows with two or more measurements, and the table prints this one as ASSUMED.
        try:
            return min(_measure_bound(), float(_e.get('seconds') or 0.0) * _swing()[0])
        except (TypeError, ValueError):
            return None
    # ROUTE 3, AND IT MUST NAME ITSELF: only an explicit '@cost <n>s' marker beside the pin. Prose in pins.txt is a note, not a price.
    return _annotation_cost(path)


_CAP_INFO = None      # what the MEASURE-unit cap decided this plan; printed by the plan, never inferred by the reader


def split_plan(pins, of):
    """Assign pins to `of` groups so each fits a command window: heaviest first into the lightest group.

    WHY THIS EXISTS: the full set is ~215 s and no single call can run it. A bound over the total can then only be either longer than
    the window (so it can never fire) or so close to the real cost that a healthy run trips it - both are the same failure, arrived at
    from opposite sides. So the set is split into units that each fit a window and the bound applies per unit.
    """
    # A FLOOR GETS A UNIT OF ITS OWN, FIRST AND UNCONDITIONALLY. Running that unit alone inside its bound IS the re-measure, and a
    # floor that shares a unit with anything else can never be re-measured: the unit's sum is refused or killed again and the pin keeps
    # its invented number forever. (Unmeasured pins get the same treatment only until every group has one, because there can be twenty
    # of them; a floor is rare and it is the one that cannot be planned around at all.)
    # A REGISTERED (EXPECTED-RED) TEST ALSO GETS A UNIT OF ITS OWN. It is a parked exam whose cost nobody has measured under load
    # (core/test_fanbowtie1_body.py: 22 s in its note, over 100 s alone on a loaded box tonight), and sharing a unit with healthy pins
    # is how a unit planned at ~40 s was killed at its 100 s bound. Alone, its own run is the measurement, like a floor.
    try:
        _regs = set(expected_red())
    except Exception:
        _regs = set()
    _floored = [q for q in pins if _floor_of(q) is not None or q in _regs]
    _rest = [q for q in pins if _floor_of(q) is None and q not in _regs]

    def _res_price(q):
        _f = _floor_of(q)
        if _f is not None:
            return float(_f['seconds'])
        _c = _cost(q)
        return float(_c) if _c is not None else 0.0    # floors only: an unpriced pin never reaches this price
    unmeasured = _unpriced(_rest)
    heavy = sorted((q for q in _rest if _cost(q) is not None), key=lambda q: -_cost(q))
    groups = [[] for _ in range(max(1, of))]
    load = [0.0] * len(groups)
    _reserved = set()          # a unit that holds a floor takes nothing else: that unit is the re-measure
    for _i, _q in enumerate(_floored[:len(groups)]):
        groups[_i].append(_q); load[_i] += _res_price(_q); _reserved.add(_i)
    for _q in _floored[len(groups):]:      # more floors than units: they queue and the plan says so
        _i = load.index(min(load)); groups[_i].append(_q); load[_i] += _res_price(_q)

    def _free(cands):
        _f = [k for k in cands if k not in _reserved]
        return _f or list(cands)

    # AN UNPRICED PIN CANNOT BE PACKED INTO A PRICED UNIT, AND CANNOT BE GIVEN A PRICE TO PACK WITH. Each one gets a MEASURE unit of
    # its own while units remain - its run IS the measurement - and the priced pins keep at least one unit, so a fresh clone with
    # twenty unknowns still packs its measured work. Overflow unknowns share the MEASURE units (the only units that may hold one): a
    # kill there records a floor for each, the next plan gives each floor its own unit, and the run of that unit is the re-measure.
    # What this costs is paid ONCE per clone: the row the run writes is what the next plan reads, so a fresh clone gets cheaper.
    # THE PRICED SET'S UNITS COME FIRST. A MEASURE unit is a unit the priced pins cannot use, so the number of them is capped by
    # what is left once the priced pins have enough units to fit a window (sum of their costs against the admission limit). Without
    # this an unknown takes a unit ahead of work that already has a price, and a clone with more unknowns than spare units plans
    # priced units that are refused by the window and can never run: the gate stops without measuring anything.
    # THE CAP IS THE SMALLEST NUMBER THE GUARDS WILL ENFORCE, NOT THE ADMISSION LIMIT ALONE. A unit's estimate is multiplied by the
    # box swing before the bound guard sees it, so a plan that fits its ESTIMATES to the window still refuses on the bound (unit at
    # 69 s, worst 104 s, bound 100 s). Reserve units against min(0.7 x window, bound / swing): the largest estimate that can still
    # report its own verdict.
    try:
        _sw = float(_swing() or 1.0)
    except Exception:
        _sw = 1.5
    _cap_est = min(0.7 * float(os.environ.get('STUDIO_WINDOW', '118')), _bound() / max(1.0, _sw))
    _heavy_tot = sum(_cost(q) for q in heavy)
    _need = max(1, int(math.ceil(_heavy_tot / _cap_est))) if heavy else 0
    _keep = _need
    _take = min(len(unmeasured), max(0, len(groups) - len(_reserved) - _keep))
    # THE CAP IS PRINTED, NOT SILENT. A unit the cap takes away from the unpriced pins is a pin that may not have run, and a run that
    # does not say so claims coverage it does not have. What the plan does with each unpriced pin under the cap is reported by name.
    global _CAP_INFO
    _CAP_INFO = dict(cap=_cap_est, reserved=_keep, spare=max(0, len(groups) - len(_reserved) - _keep), units=len(groups),
                     total=_heavy_tot, swing=_sw)
    _measure_idx = set()
    for _q in unmeasured[:_take]:
        _i = next(k for k in range(len(groups)) if k not in _reserved)
        groups[_i].append(_q); _reserved.add(_i); _measure_idx.add(_i)
    for _q in unmeasured[_take:]:
        # OVERFLOW GOES TO THE MEASURE UNITS, spread evenly by item count, and NEVER to the unit the priced pins need: a fresh clone
        # has more unknowns than units, and one unit holding sixty of them is a unit that dies at its bound and records sixty floors.
        _cand = sorted(_measure_idx) or [k for k in range(len(groups)) if k not in _reserved] or list(range(len(groups)))
        _i = min(_cand, key=lambda k: (len(groups[k]), k))
        groups[_i].append(_q); _measure_idx.add(_i)
    for q in heavy:
        i = min(_free(range(len(groups))), key=lambda k: load[k])
        groups[i].append(q); load[i] += _cost(q)
    return groups, load, unmeasured


def _run_once(rel, extra_env=None):
    """Run one pin through core/pinrun.py: its exit code, the number of checks that EXECUTED, and the sites that ran.

    The count is not parsed out of the source. pinrun rewrites each `assert` and each `chk(...)` to bump a counter before it runs, so
    a number exists only if the check ran - which is what core/test_sheet1.py did not do for a night while it printed ALL OK with two
    of its pins unexecuted. The site SET is compared with the source's own sites and the difference is REPORTED, not refused: the
    baseline has never been read, and a gate that goes red for everyone over an unread finding is the same fault as one that never
    fires. ZERO SITES is reported too - a file the counter cannot see is not a clean file.
    """
    path = os.path.join(ROOT, rel)
    _l0 = _load_avg()
    if not os.path.exists(path):
        return dict(status='missing', last='file not found', seconds=0.0, n=None, parsed=0, sites=0, problems=['file not found'],
                    load=_l0)
    parsed = pinrun.parse_sites(path)
    fd, tmp = tempfile.mkstemp(suffix='.json')
    os.close(fd)
    fd2, tmp_reads = tempfile.mkstemp(suffix='.json')
    os.close(fd2)
    env = dict(os.environ, PIN_SITE_OUT=tmp, PIN_READS_OUT=tmp_reads)
    if extra_env:
        env.update(extra_env)
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, os.path.join(ROOT, 'core', 'pinrun.py'), path], cwd=ROOT, capture_output=True,
                           text=True, timeout=PER_PIN_TIMEOUT, env=env)
        rc, out = p.returncode, (p.stdout or '') + (p.stderr or '')
    except subprocess.TimeoutExpired:
        return dict(status='timeout', last='no result in %ds' % PER_PIN_TIMEOUT, seconds=float(PER_PIN_TIMEOUT), n=None,
                    parsed=len(parsed), sites=0, problems=[], load=_l0)
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    last = lines[-1] if lines else '(no output)'
    # A VERDICT THAT DOES NOT NAME ITS ARM CANNOT BE QUOTED, so it cannot reach a commit. A line whose stripped text STARTS
    # with VERDICT and carries ARM UNSTATED came off a code path that could not say what produced it - that is a malformed
    # artefact, not a formatting choice, and printing it loudly is not the same as refusing it (a reader can quote the
    # number and skip the bracket). Keyed on the line STARTING with VERDICT so a test that PRINTS such a line to prove it is
    # malformed is not itself flagged.
    unstated = unstated_in(out)
    n = None
    for ln in lines:
        m = re.match(r'ASSERTIONS EXECUTED: (\d+)$', ln)
        if m:
            n = int(m.group(1))
    got, problems, reads = set(), [], None
    try:
        d = json.load(open(tmp))
        got = set(d.get('sites') or [])
    except Exception:
        pass
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    try:
        reads = json.load(open(tmp_reads))
    except Exception:
        reads = None                                       # no record came back: the pin is stored UNCACHEABLE, never keyed on a guess
    finally:
        try:
            os.remove(tmp_reads)
        except OSError:
            pass
    if rc == 0:
        ids = {i for i, _, k in parsed if k == 'check'}
        guards = {i for i, _, k in parsed if k == 'guard'}
        if n is None:
            problems.append('no "ASSERTIONS EXECUTED: N" line - the file did not report what it checked')
        elif n == 0 and not ids:
            if rel in ZERO_SITE_OK:
                problems.append('not counted, NAMED EXCEPTION: %s' % ZERO_SITE_OK[rel])
            else:
                problems.append('ZERO check sites and no named exception: the counter cannot see this file, which is not the same as '
                                'a clean one (add it to ZERO_SITE_OK with its style, or give it assert/chk checks)')
        missing = sorted(ids - got)
        if missing:
            where = ', '.join(str(ln) for i, ln, _k in parsed if i in missing)
            problems.append('%d of %d check site(s) NEVER RAN (line %s)' % (len(missing), len(ids), where[:110]))
        if guards:
            if len(parsed) > 0 and not problems and 'ASSERTIONS EXECUTED: 0' in out:
                problems.append('ZERO ASSERTIONS EXECUTED: the file ran and reported 0 assertions over %d parsed site(s) - a run that '
                                'executed nothing is not a green run, whatever it printed' % len(parsed))
            problems.append('%d guard site(s) (chk(..., False): they run only when the thing they guard fails) - not counted as '
                            'unexecuted checks' % len(guards))
    if unstated:
        problems.append('ARM UNSTATED in a verdict line: %s' % unstated[0][:140])
    return dict(status=status_for(rc, unstated), notrun=notrun_reason(out),
                last=(('ARM UNSTATED: ' + unstated[0][:120]) if unstated else last[:160]),
                seconds=round(time.time() - t0, 2), got=sorted(got),
                n=n, parsed=sum(1 for _i, _l, k in parsed if k == 'check'), sites=len(got & {i for i, _l, k in parsed if k == 'check'}),
                guards=len([1 for _i, _l, k in parsed if k == 'guard']), problems=problems, load=_l0, reads=reads)


PHASED = {
    # A PIN THAT COSTS MORE THAN A WINDOW IS SPLIT BY WHAT IT EXAMINES, NOT BY A TIMEOUT GUESS. Each phase is the same file run with
    # a phase selector, so the ASSERTION SITES are unchanged and only the configurations that reach them differ. The pin is green
    # ONLY when every phase ran green on this tree: a phase that timed out or never ran is not a pass, and the problem line names it.
    'core/test_slab1_seam.py': ('STUDIO_SEAM_PHASE', ('a', 'b', 'c')),
    # formcheck1 is 47 s and a SINGLE pin, so --of cannot split it and 47 x the box swing cannot pass the bound. Split by what it
    # examines: a = the meshes and the three analyse calls, b = the resolution floor, the capsule and self-intersection. Same file,
    # same one assertion site; the all-mode run and the union of the phases make exactly the same 32 verdicts.
    'core/test_formcheck1.py': ('STUDIO_FC1_PHASE', ('a', 'b')),
    # kinem1: a = sections A-E, G, H, I (46 checks), b = F chair joints on proxies (17), c = F8 combined clear run (1), d = F8 negative control (1). The union
    # of the four phases makes exactly the first single run's 54 check names plus F8 x 2, G1b and I1-I8 (65), none in two phases (comm on the sorted names).
    'core/test_kinem1.py': ('STUDIO_KINEM_PHASE', ('a', 'b', 'c', 'd')),
}


def expand_items(pins):
    """One ITEM per phase for a phased pin: 'core/test_slab1_seam.py::a'. THE SUM IS NOT THE COST - the phases measure 38 + 44 + 27 =
    109 s against the file's 105 s, and the 4 s is setup paid three times - so each item carries its OWN measurement and the plan never
    charges one phase for another's seconds. A phase with no entry is costed at the median and NAMED, like any unmeasured pin.
    """
    out = []
    for p in pins:
        spec = PHASED.get(p)
        if spec:
            out.extend('%s::%s' % (p, ph) for ph in spec[1])
        else:
            out.append(p)
    return out


def _phase_note(rel, ph, got_sites):
    """THE EVERY-SITE RULE, SCOPED TO THE PHASE - and this is the fix for a gate that could not go green.

    A single phase executes only its own sites, so measuring it against the FILE's site list makes every phase permanently broken:
    "1 file(s) whose checks did not all execute: core/test_slab1_seam.py::c". Correct rule, wrong subject. The rule now means what it
    should: the UNION of the phases' executed sites must equal the file's site list, with nothing added and nothing dropped, and the
    union is accumulated per file CONTENT HASH so a phase that ran against older code cannot complete the union for newer code.
    """
    import hashlib
    path = os.path.join(ROOT, rel)
    try:
        h = hashlib.sha1(open(path, 'rb').read()).hexdigest()[:12]
    except Exception:
        h = 'unknown'
    p = os.path.join(_gitdir(), 'pin_phase_sites.json')
    try:
        d = json.load(open(p))
    except Exception:
        d = {}
    e = d.get(rel) or {}
    if e.get('hash') != h:
        e = {'hash': h, 'sites': {}}
    e['sites'][ph] = sorted(got_sites)
    d[rel] = e
    try:
        json.dump(d, open(p, 'w'), indent=1, sort_keys=True)
    except Exception:
        pass
    parsed = pinrun.parse_sites(path)
    ids = {i for i, _l, k in parsed if k == 'check'}
    union = set()
    for _ph, ss in e['sites'].items():
        union |= set(ss)
    if union == ids:
        return ('PHASE UNION COMPLETE: %d of %d sites executed across phases %s - nothing added, nothing dropped'
                % (len(union), len(ids), ','.join(sorted(e['sites']))))
    return ('PHASE PARTIAL: %d of %d sites executed across phases so far (this phase %s ran %d). The rest belong to other phases; '
            'the pin is green only when the union covers the file, and the union is counted per file content hash'
            % (len(union), len(ids), ph, len(got_sites)))


def unstated_in(out):
    """VERDICT lines that do not name the arm that produced them.

    A VERDICT line whose text carries ARM UNSTATED came off a code path that could not say what measured it. That is a
    malformed artefact, not a formatting choice, and printing it loudly is not the same as refusing it: a reader can quote
    the number and skip the bracket. Keyed on the line STARTING with VERDICT, so a test that PRINTS such a line to prove it
    is malformed is not itself flagged.
    """
    return [ln.strip() for ln in (out or '').splitlines()
            if ln.strip().startswith('VERDICT') and 'ARM UNSTATED' in ln]


def status_for(rc, unstated):
    """Green only when the file passed AND every verdict line it printed named its arm.

    EXIT 6 IS 'NOT RUN', AND IT IS NOT GREEN. A pin that cannot run on this box - no renderer, no scipy, no browser - is a pin whose
    evidence does not exist. It is a third status, not a shade of the other two: reading it as green lets uninstalling a package
    pass a gate, and reading it as red makes a full-scope run impossible on any box that is short one thing, which is how a red
    that everybody expects becomes a gate everybody pushes through. 6 and not 7: 7 is the harness's killed bound, which is
    recorded as a FLOOR and would poison the plan with a price the box invented.
    """
    if rc == 6:
        return 'not_run'
    return 'green' if (rc == 0 and not unstated) else 'red'


def notrun_reason(out):
    """The reason a pin gave for not running, taken from its own output verbatim. The pin prints a line starting 'NOT RUN:'; the
    gate carries that text to the verdict rather than inventing one, because the reason is the only thing that tells a reader
    tomorrow whether the box was short a renderer or short a decision."""
    for ln in (out or '').splitlines():
        t = ln.strip()
        if t.startswith('NOT RUN:'):
            return t[len('NOT RUN:'):].strip()[:300]
    return ''


def box_id():
    """WHICH MACHINE PRODUCED THIS VERDICT. A verdict is a property of the box as well as of the tree - the same pin is green on a
    box with a renderer and NOT RUN on one without - and a number whose machine is unrecorded gets read later as a property of the
    code. hostname, core count and the CPU model are the three that actually differ between the boxes this gate runs on."""
    import socket, platform
    try:
        n = len(os.sched_getaffinity(0))
    except Exception:
        n = os.cpu_count() or 0
    model = ''
    try:
        for ln in open('/proc/cpuinfo'):
            if ln.lower().startswith('model name'):
                model = ln.split(':', 1)[1].strip()[:40]
                break
    except Exception:
        pass
    return '%s nproc %d %s %s py%s' % (socket.gethostname(), n, platform.machine(), model, platform.python_version())


def run(item):
    """Run one pin or one phase of a phased pin."""
    if '::' in item:
        rel, ph = item.split('::', 1)
        spec = PHASED.get(rel)
        if spec:
            r = _run_once(rel, {spec[0]: ph})
            # THE FILE'S SITE LIST IS THE WRONG SUBJECT FOR A PHASE. Its own never-ran line is dropped and replaced by the union
            # note, which is the fact that is true of the phase and of the pin.
            r['problems'] = [q for q in (r.get('problems') or []) if 'NEVER RAN' not in q]
            r['problems'].append(_phase_note(rel, ph, r.get('got') or []))
            r['phase'] = ph
            r['pin'] = rel
            return r
    return run_pin(item)


def _merge_reads(rs):
    if any(r is None for r in rs):
        return None
    return dict(files=sorted(set().union(*[set(r['files']) for r in rs])), dirs=sorted(set().union(*[set(r['dirs']) for r in rs])),
                spawned=[x for r in rs for x in r['spawned']])


def run_pin(rel):
    """Run a pin, phase by phase when it is in PHASED, and combine into one verdict for the pin.

    WHY THE UNION AND NOT EACH PHASE'S OWN VERDICT: _run_once reports "N of M check site(s) NEVER RAN" against the WHOLE file, so each
    phase on its own looks like it skipped the other phases' assertions. That is true of the phase and false of the pin, so the
    per-phase line is dropped and the union of executed sites is compared with the file's own sites once. A site that ran in no phase
    is still named, which is the fact that matters.
    """
    spec = PHASED.get(rel)
    if not spec:
        return _run_once(rel)
    var, phases = spec
    got = [(ph, _run_once(rel, {var: ph})) for ph in phases]
    problems, union = [], set()
    for ph, r in got:
        union |= set(r.get('got') or [])
        for q in (r.get('problems') or []):
            if 'NEVER RAN' in q or 'guard site(s)' in q:
                continue
            problems.append('phase %s: %s' % (ph, q))
    parsed = pinrun.parse_sites(os.path.join(ROOT, rel))
    ids = {i for i, _l, k in parsed if k == 'check'}
    never = sorted(ids - union)
    if never:
        where = ', '.join(str(ln) for i, ln, _k in parsed if i in never)
        problems.append('%d of %d check site(s) NEVER RAN IN ANY PHASE (line %s)' % (len(never), len(ids), where[:110]))
    statuses = [r['status'] for _ph, r in got]
    if 'timeout' in statuses:
        status = 'timeout'
        problems.append('phases: %s - a phase that did not finish is UNOBSERVED, not green'
                        % ', '.join('%s=%s' % (ph, r['status']) for ph, r in got))
    elif 'missing' in statuses:
        status = 'missing'
    elif all(x == 'green' for x in statuses):
        status = 'green'
    else:
        status = 'red'
        problems.append('phases: %s' % ', '.join('%s=%s' % (ph, r['status']) for ph, r in got))
    return dict(status=status, last=got[-1][1]['last'], seconds=round(sum(r['seconds'] for _ph, r in got), 2),
                n=sum((r.get('n') or 0) for _ph, r in got), parsed=len(ids), sites=len(union & ids), problems=problems,
                phases=dict((ph, r['status']) for ph, r in got),
                guards=sum((r.get('guards') or 0) for _ph, r in got[:1]),
                reads=_merge_reads([r.get('reads') for _ph, r in got]),
                load=max([r.get('load') or 0.0 for _ph, r in got] or [0.0]) or None)


_FORCE_MEASURE = False


def _run_cached(rel, expected_red):
    """run(rel), or the cached green record when scripts/pin_cache.py finds every input byte-identical. STUDIO_PIN_CACHE=off runs all.

    Never consulted for a pin named in expected_red.txt (a pin that is red on purpose must run, so ROT can still be seen), and a
    phase item is never cached (its verdict is a union over phases that this record cannot reproduce). Everything else that ran is
    stored only if pin_cache.store() accepts it; a refusal is printed with its reason and the pin keeps running every time."""
    if _FORCE_MEASURE or os.environ.get('STUDIO_PIN_CACHE', 'on') == 'off' or expected_red or '::' in rel:
        # A MEASURE OR RE-MEASURE UNIT MUST RUN, NOT READ A CACHED VERDICT. A cached pin returns 0.0 s and writes no cost row, so a
        # MEASURE unit served from cache would leave the pin unpriced forever - the treadmill the parent refused - and a re-measure
        # would re-verify the old number instead of taking a fresh sample.
        if _FORCE_MEASURE:
            print('%-34s RE-MEASURE: run, not read from cache, so the row it writes is a fresh sample' % rel, flush=True)
        return run(rel)
    e, why = pin_cache.lookup(rel)
    if e is not None:
        print('%-34s CACHED  green, %d assertions from the green run; %s' % (rel, e['n'], why), flush=True)
        return dict(status='green', last='(cached green, not re-run)', seconds=0.0, n=e['n'], parsed=e.get('parsed') or 0,
                    sites=e.get('parsed') or 0, guards=e.get('guards') or 0, problems=list(e.get('problems') or []), load=None,
                    cached=True)
    r = run(rel)
    if r['status'] == 'green':
        try:
            ent = pin_cache.store(rel, r, r.get('reads'))
            if ent.get('uncacheable'):
                print('%-34s UNCACHEABLE: %s' % (rel, ent['uncacheable']), flush=True)
            elif ent.get('extra_over_static'):
                print('%-34s observed reads beyond the static closure (parser missed these): %s' % (rel, ', '.join(ent['extra_over_static'][:4]) + (' ... (%d in all)' % len(ent['extra_over_static']) if len(ent['extra_over_static']) > 4 else '')), flush=True)
        except ValueError as ex:
            print('%-34s not cached: %s' % (rel, str(ex)[:150]), flush=True)
        except Exception as ex:
            # A CACHE THAT CANNOT BE WRITTEN MUST NOT TAKE THE RUN, OR ITS COST, WITH IT. The store raised NotADirectoryError in a linked
            # worktree, which killed --check before the cost record was written: no cost for any pin, so every pin stayed priced at
            # the measure bound. The verdict is the run's; the cache is an optimisation, and it says so when it fails.
            print('%-34s CACHE STORE FAILED (%s: %s); the pin ran and its verdict and cost still count' % (rel, type(ex).__name__, str(ex)[:120]), flush=True)
    return r


def load_state():
    try:
        return json.load(open(STATE_FILE))
    except Exception:
        return dict(pins={})


def save_state(results, rev):
    json.dump(dict(rev=rev, ts=time.strftime('%Y-%m-%dT%H:%M:%S'), pins=results), open(STATE_FILE, 'w'), indent=1,
              sort_keys=True)


def rev():
    try:
        return subprocess.run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD'], capture_output=True,
                              text=True).stdout.strip()
    except Exception:
        return ''


def main(argv):
    mode = 'check'
    base = None
    grp, of = 1, 1
    explicit_of = '--of' in list(argv)
    args = list(argv)
    for i, a in enumerate(args):
        if a in ('--check', '--record', '--all', '--list', '--note-timeout'):
            mode = a[2:]
        if a == '--group':
            grp = int(args[i + 1]) if i + 1 < len(args) else 1
        if a == '--of':
            of = int(args[i + 1]) if i + 1 < len(args) else 1
        if a == '--plan':
            mode = 'plan'
        if a == '--scope':
            base = args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith('--') else 'origin/main'
    reg = expected_red()
    _nrok = never_ran_ok()
    pins = all_pins() if mode == 'all' else gate_set()
    # SCOPE FIRST, THEN THE PLAN. The plan described the FULL set while --check ran the SCOPED one: commit.sh printed "pin1~73s"
    # for a unit that then executed zero files in zero seconds, because the diff touched no pin. An estimate that describes a
    # different set from the one that runs is the same fault as a bound set from an assumption - the number and the thing it
    # describes live in different places. Scope is applied once, here, before any split, so plan and check see one set.
    print_register(expected_red())
    print_register(never_ran_ok(), title='NEVER-RAN EXCEPTION')
    scope_note = ''
    scope_skipped = 0
    if base and mode != 'all':
        pins, _skipped, _why, _reasons = scope_pins(pins, base)
        scope_skipped = len(_skipped)
        scope_note = '  (scope: %d pins in scope, %d skipped by scope - %s)' % (len(pins), len(_skipped), _why)
        print('SCOPE %d of %d pins in scope, %d skipped - %s' % (len(pins), len(pins) + len(_skipped), len(_skipped), _why), flush=True)
        # NAME THEM. A count whose members a reader has to reconstruct by hand cannot be argued with: a gate printed "3 pins in scope"
        # where a hand read of the same diff gave 5, and there was nothing in the output to disagree with. Each in-scope pin prints with
        # the reason it is in, so a disagreement is a sentence about a named file rather than a number nobody can check.
        for _p in pins:
            print('  IN SCOPE  %-34s %s' % (_p, _reasons.get(_p, '')), flush=True)
        if _skipped:
            print('  OUT OF SCOPE (%d): %s' % (len(_skipped), ', '.join(_skipped)), flush=True)
    if mode == 'note-timeout':
        # A KILLED UNIT TEACHES THE PLANNER, OR IT TEACHES NOTHING. This unit was killed at its bound, so every pin in it costs AT
        # LEAST that bound - a lower bound, not a measurement of the whole run. Recording it is what makes the next plan REFUSE the
        # unit instead of killing it again: the cost that the planner reads has to be the one the box delivered, and the recorded
        # 73 s was from a quieter minute on a box that swings 2.1x on the same binary.
        # PLAN OVER ITEMS, AS THE RUN DOES: the run expands a phased pin into its ::phase items before planning (expand_items), so this
        # plan must too. Planning bare files here cut a different unit than the one that was killed and wrote a whole-file FLOOR over
        # test_slab1_seam.py whose three phases were measured (32+35+20 s); the floor then pushed the pin out of its unit twice.
        _groups, _load, _un = split_plan(expand_items(gate_set() + [r for r in sorted(reg) if r not in gate_set()]), of)
        _g = _groups[max(0, min(len(_groups) - 1, grp - 1))]
        _secs = float(args[args.index('--seconds') + 1]) if '--seconds' in args else 0.0
        _cf = _costs_path()
        try:
            _c = json.load(open(_cf))
        except Exception:
            _c = {}
        _old = _cost_entries()
        _marked = []
        for _q in _g:
            _e = _old.get(_q)
            # A PIN THAT HAS A MEASUREMENT KEEPS IT. The kill is a fact about the UNIT's sum, not about any one member, and pricing an
            # individual pin from the bound would be the same fault in the other direction. Only a pin with no measurement (or with a
            # floor already) is marked: that is the one the unit could not vouch for.
            if _e and not _e['floor']:
                continue
            _c[_q] = dict(seconds=_secs, floor=True, load=_load_avg(),
                          kills=((int(_e['kills']) + 1) if (_e and _e['floor']) else 1),
                          at=time.strftime('%Y-%m-%dT%H:%M:%S'))
            _marked.append(_q)
        json.dump(_c, open(_cf, 'w'), indent=1, sort_keys=True)
        print('RECORDED FLOOR: unit %d of %d was killed at %.0f s (load %s). %d pin(s) had no measurement and are now FLOORS, not '
              'costs, at "at least %.0f s": %s'
              % (grp, of, _secs, _load_avg(), len(_marked), _secs,
                 ', '.join(os.path.basename(q) for q in _marked) or 'none'), file=sys.stderr)
        print('a floor is UNPLANNABLE: the next plan gives each of them a unit of its own, and running that unit is the re-measure - '
              'what it measures replaces the floor. After two kills at the bound the pin itself has to be split.', file=sys.stderr)
        if len(_marked) < len(_g):
            print('the other %d pin(s) in that unit keep their MEASURED cost: %s'
                  % (len(_g) - len(_marked), ', '.join(os.path.basename(q) for q in _g if q not in _marked)), file=sys.stderr)
        return 0
    if mode != 'list':
        pins = expand_items(pins)
    _grouped = (mode == 'plan' or of > 1 or explicit_of)
    if _grouped:
        # A REGISTERED (EXPECTED-RED) TEST IS PLANNED LIKE ANY OTHER PIN. It used to be appended to EVERY group after the plan was cut,
        # so each of the --of N units ran it too, unpriced: core/test_fanbowtie1_body.py builds the eagle body (22 s) and every unit paid
        # for it again, which is how a unit planned at ~40 s ran past a 100 s bound under load (found 08:54: all eight pins of pin1
        # reported green, then the run sat in the registered test until killed). Now it enters the set BEFORE the split, is priced,
        # lands in exactly one group, and runs once.
        pins = pins + [r for r in sorted(reg) if r not in pins]
        groups, load, unmeasured = split_plan(pins, of)
        if mode == 'plan':
            _mu = set(_measure_units(groups))
            for k, g in enumerate(groups):
                if k in _mu:
                    print('group %d/%d  ? s  %s' % (k + 1, len(groups), ', '.join(os.path.basename(q) for q in g)))
                    print('MEASURE unit %d  no price: %s - nothing here has ever been measured in this clone, so the unit is priced by '
                          'nothing and cannot be packed with a priced pin. Its run IS the measurement: each pin that returns writes its '
                          'cost row, and the next plan reads a number instead of an unknown.'
                          % (k + 1, ', '.join(os.path.basename(q) for q in g)))
                else:
                    print('group %d/%d  %.0f s  %s' % (k + 1, len(groups), load[k], ', '.join(os.path.basename(q) for q in g)))
            if unmeasured:
                print('UNPRICED (%d): %s - no measurement, no floor and no explicit "@cost" claim in %s, so they have NO price: not the '
                      '%.0f s measure bound, and not the largest cost this clone has measured (that number was somebody else\'s pin and it '
                      'moved with whatever else was expensive that day). Each one is in a MEASURE unit whose run writes its row.'
                      % (len(unmeasured), ', '.join(os.path.basename(q) for q in unmeasured), SET_FILE, _measure_bound()))
            if unmeasured and _CAP_INFO:
                _alone, _shared, _packed = [], [], []
                for _q in unmeasured:
                    _g = next((k for k, _gg in enumerate(groups) if _q in _gg), None)
                    if _g is None or _g not in _mu:
                        _packed.append(_q)          # no unit at all, or packed with priced pins: its run is not a clean measurement
                    elif sum(1 for _r in groups[_g] if _r in unmeasured) > 1:
                        _shared.append(_q)
                    else:
                        _alone.append(_q)
                print('CAP ON MEASURE UNITS: %d of %d units reserved for the priced pins (%.0f s of priced cost at a %.0f s cap: the '
                      'smaller of %.0f s (0.7 x window) and %.0f s (bound / the box swing %.2fx)), leaving %d for %d unpriced pin(s). '
                      'Own unit: %s. Sharing a MEASURE unit, so it runs but a kill there records a floor for each: %s. NOT RUN, named '
                      'rather than counted as covered: %s.'
                      % (_CAP_INFO['reserved'], _CAP_INFO['units'], _CAP_INFO['total'], _CAP_INFO['cap'],
                         0.7 * float(os.environ.get('STUDIO_WINDOW', '118')), _bound() / max(1.0, _CAP_INFO['swing']),
                         _CAP_INFO['swing'], _CAP_INFO['spare'], len(unmeasured),
                         ', '.join(os.path.basename(q) for q in _alone) or 'none',
                         ', '.join(os.path.basename(q) for q in _shared) or 'none',
                         ', '.join(os.path.basename(q) for q in _packed) or 'none'))
            _fl = [(k + 1, q, _floor_of(q)) for k, g in enumerate(groups) for q in g if _floor_of(q)]
            for _k, _q, _e in _fl:
                print('FLOOR unit %d pin %s at_least %.0f load %s kills %d'
                      % (_k, _q, _e['seconds'], _e['load'], _e['kills']))
            if _fl:
                print('A FLOOR IS NOT A COST (%d): %s. Each was recorded when a run was KILLED at its bound, so it is a lower bound and '
                      'nothing more. A floor is unplannable: the unit that holds it runs that pin ALONE as its own re-measure, and the '
                      'number it measures replaces the floor. Two kills at the bound and the PIN has to be split.'
                      % (len(_fl), ', '.join(os.path.basename(q) for _k, q, _e in _fl)))
            _sw, _sn = _swing()
            _bd = _bound()
            print('SWING %.2fx %s; load now %s; with a %.0f s bound a unit is safe only under %.0f s'
                  % (_sw, ('from %d pin(s) measured more than once in this clone' % _sn) if _sn else
                     'is the DEFAULT - no pin in this clone has been measured twice, so nothing here derived it',
                     _load_avg(), _bd, _bd / _sw))
            # THE PLAN MUST PRINT THE VERDICT --check WILL REACH. It used to print "only just inside" for a worst case that was
            # OUTSIDE the bound, and --check then refused the same unit - a planner disagreeing with its own checker is the same
            # fault as a refusal keyed to prose. Same arithmetic, same words, one place.
            _cap = 0.8 * float(os.environ.get('STUDIO_WINDOW', '118'))
            for _k, _g in enumerate(groups):
                if _k in _mu:
                    print('MEASURE unit %d cannot be refused on an estimate: there is no estimate. It runs inside the %.0f s pin bound '
                          'and the pins that return are priced by that run.' % (_k + 1, _bd))
                    continue
                _w, _own, _boxn, _unk = _unit_worst(_g, load[_k], _sw)
                _fe = _floor_of(_g[0]) if len(_g) == 1 else None
                if _fe is not None and int(_fe['kills']) < 2:
                    # --check RUNS a lone floored pin (the re-measure), so the plan must say that and not "refused": a plan that
                    # printed REFUSED for a unit --check would run read as a deadlock that did not exist (11:54 misdiagnosis).
                    print('RE-MEASURE: unit %d is the floored pin %s alone (floor %.0f s, %d kill(s)); --check RUNS it and what it '
                          'measures replaces the floor' % (_k + 1, os.path.basename(_g[0]), _fe['seconds'], int(_fe['kills'])))
                elif load[_k] > _cap:
                    print('REFUSED BY THE WINDOW: unit %d is estimated at ~%.0f s against the %.0f s inner window - --check refuses it '
                          'whatever its spread says' % (_k + 1, load[_k], _cap))
                elif _w > _bd and _remeasure_ok(_g):
                    print('RE-MEASURE: unit %d is the single pin %s, estimated at ~%.0f s with a worst case of %.0f s against a %.0f s '
                          'bound. --check RUNS it once (cache bypassed, so the row it writes is a fresh sample with n incremented) and '
                          'the next plan prices it from that measurement. If the fresh number still refuses, the next plan refuses for '
                          'good and names it over-bound.'
                          % (_k + 1, os.path.basename(_g[0]), load[_k], _w, _bd))
                elif _w > _bd:
                    print('OVER THE BOUND: unit %d worst case %.0f s (%.0f s, %d pin(s) at their own measured spread, %d at the box '
                          'swing %.2fx) against a %.0f s bound - --check REFUSES this unit'
                          % (_k + 1, _w, load[_k], _own, _boxn, _sw, _bd))
                elif _w > 0.9 * _bd:
                    print('NEAR THE BOUND: unit %d worst case %.0f s (%.0f s, %d pin(s) at their own measured spread, %d at the box '
                          'swing %.2fx) against a %.0f s bound - inside it, so a bad night kills it'
                          % (_k + 1, _w, load[_k], _own, _boxn, _sw, _bd))
            _rc = ceiling_check(pins)
            print_costs(pins)
            print('the set is %.0f s over %d pins%s; no single command window runs it, so the bound applies PER GROUP'
                  % (sum(load), len(pins),
                     (' (%d pin(s) have no price at all and are not in that sum)' % len(unmeasured)) if unmeasured else ''))
            if _rc:
                return _rc
            return 0
        pins = groups[max(0, min(len(groups) - 1, grp - 1))]
        # A UNIT WHOSE COST IS NEAR THE WINDOW CANNOT REPORT ITS OWN VERDICT. Refusing here is worth more than any bound: it catches the
        # fault before it costs a run, on the tool's own arithmetic, instead of after a kill that looks like a red. 30 per cent headroom
        # because the box swings 2.1x on the same binary (nproc 1, nineteen agents).
        _window = float(os.environ.get('STUDIO_WINDOW', '118'))
        _is_measure = (grp - 1) in set(_measure_units(groups))
        if _is_measure:
            globals()['_FORCE_MEASURE'] = True
        _est = None if _is_measure else load[grp - 1]
        _guard = 0.0 if _is_measure else _est
        if _is_measure:
            print('MEASURE UNIT %d of %d: %d pin(s), NO PRICE. Nothing in this unit has been measured in this clone, so there is no '
                  'estimate to compare against the %.0f s window and no number for the bound guard to multiply. It RUNS, bounded by the '
                  '%.0f s pin bound: each pin that returns writes its cost row, and the next plan prices it from that measurement.'
                  % (grp, of, len(pins), _window, _bound()), file=sys.stderr, flush=True)
        _fl_here = [(q, _floor_of(q)) for q in pins if _floor_of(q)]
        if _fl_here:
            _q, _e = _fl_here[0]
            if len(pins) == 1 and _e['kills'] < 2:
                print('RE-MEASURE (not a refusal): this unit is one pin priced by a FLOOR, not a measurement - it was killed at %.0f s '
                      'on load %s, %d time(s). Running it alone inside the full %.0f s window IS the re-measure; the number it measures '
                      'replaces the floor.' % (_e['seconds'], _e['load'], _e['kills'], _window), file=sys.stderr, flush=True)
                _guard = 0.0          # a floor is not an estimate, so there is nothing for the 30 per cent rule to compare
            else:
                print('REFUSED BY THE FLOOR RULE: unit %d of %d holds a pin whose only record is a FLOOR (killed at %.0f s on load %s, %d time(s)): %s. '
                      'A floor is not a cost and cannot be planned around. If the unit holds more than that pin, re-plan with more '
                      'units; if it IS that pin, two runs at the bound have both died and the PIN has to be split. '
                      'READ THE ROW AS A UNIT, NOT A PIN: a floor is written when a UNIT is killed, so it names every pin that was in the '
                      'killed unit and says nothing about which of them was slow. Check this pin\'s own measured cost (python3 scripts/pins.py '
                      '--plan, the COSTS table) before splitting it: a 0.4 s pin can carry a 100 s floor for a unit it merely sat in.'
                      % (grp, of, _e['seconds'], _e['load'], _e['kills'], os.path.basename(_q)), file=sys.stderr)
                return 8
        _sw, _sn = _swing()
        _bd = _bound()
        # THE HARD CAP IS THE WINDOW, NOT THE BOUND. Whatever a unit's own spread says, it must still report its verdict inside the
        # inner window; a unit that does not is refused on that ground alone and the window is named as the reason.
        _cap = 0.8 * _window
        if _guard and _est > _cap:
            print('REFUSED BY THE WINDOW: unit %d of %d is estimated at ~%.0f s against the %.0f s inner window (%.0f s outer, 20 per '
                  'cent held back), so it cannot report its own verdict inside the window that runs it whatever its spread says. '
                  'Split it.' % (grp, of, _est, _cap, _window), file=sys.stderr, flush=True)
            return 8
        _worst, _own, _boxn, _unk = _unit_worst(pins, _est or 0.0, _sw)
        if _guard and _own:
            print('SPREAD: unit %d of %d worst case %.0f s - %d pin(s) at their OWN measured spread, %d at the box swing %.2fx'
                  % (grp, of, _worst, _own, _boxn, _sw), file=sys.stderr, flush=True)
        # NEVER REFUSE ON A DEFAULTED QUANTITY. The swing is re-derived from this clone's own measurements, and when there are none it is
        # a DEFAULT (2.10x) - and a default is exactly the kind of number that refuses a run it would have replaced. Measured: a unit
        # estimated at ~70 s was refused at "worst case 147 s" where 147 = 70 x 2.10 and the 2.10 was a placeholder, so the refusal was
        # produced entirely by the placeholder. A unit whose refusal depends on a default RUNS and is measured; if the bound kills it,
        # the kill is recorded as a FLOOR and the next run refuses for splitting - which is a refusal on a measurement.
        if _guard and _worst > _bd and _sn == 0:
            print('MEASURING, NOT REFUSING: unit %d of %d is estimated at ~%.0f s and its worst case of %.0f s is that estimate times '
                  '%.2fx - and %.2fx is a DEFAULT, because no pin in this clone has been measured twice. A refusal produced by a '
                  'placeholder would refuse the run that replaces it, so this unit RUNS. If the %.0f s bound kills it, that is exit 7 '
                  'UNOBSERVED and the bound is recorded as a FLOOR, not a cost; the next run refuses on that measurement instead.'
                  % (grp, of, _est, _worst, _sw, _sw, _bd), file=sys.stderr, flush=True)
        elif _guard and _worst > _bd and _worst_firm(pins, _est, _sw) <= _bd:
            # NEVER REFUSE ON AN ASSUMED QUANTITY (the n=1 rule, applied to the guard). The pins in this unit that have two or more
            # measurements fit the bound; only a single-sample row, priced at that one sample times the box swing, pushes the worst
            # case over. One sample is not a cost, so it cannot refuse a unit. The unit RUNS and measures it; the bound still kills a
            # unit that really is slow (exit 7, UNOBSERVED, recorded as a floor).
            print('MEASURING, NOT REFUSING: unit %d of %d worst case is %.0f s against a %.0f s bound only because of pin(s) with ONE '
                  'measurement (assumed, not a cost); the pins with two or more measurements fit (%.0f s). The unit runs and measures them.'
                  % (grp, of, _worst, _bd, _worst_firm(pins, _est, _sw)), file=sys.stderr, flush=True)
        elif _guard and _worst > _bd and _remeasure_ok(pins):
            # THE REFUSAL CANNOT PRECEDE THE ONLY RUN THAT COULD CLEAR IT (parent, 17:59). One pin, over the bound, with no fresh
            # measurement on its row since the last grant: it RUNS once. The run is a fresh sample (the cache is bypassed), the row
            # carries remeasure_used = its new n, and if the fresh number still refuses, the next plan refuses for good and says so.
            globals()['_FORCE_MEASURE'] = True
            print('RE-MEASURE (not a refusal): unit %d of %d is the single pin %s, estimated at ~%.0f s with a worst case of %.0f s '
                  'against a %.0f s bound. A single pin cannot be split by --of and a refusal here would fire before the run that '
                  'replaces the number, so it RUNS once, bounded by %.0f s: the row it writes is a fresh sample with n incremented, and '
                  'the next plan prices it from that. If the fresh measurement still exceeds the bound the next plan REFUSES and names '
                  'it over-bound - it does not re-measure twice. A kill here is exit 7 UNOBSERVED with a floor recorded, not a red.'
                  % (grp, of, os.path.basename(pins[0]), _est, _worst, _bd, _bd), file=sys.stderr, flush=True)
        elif _guard and _worst > _bd:
            _solo = '  This unit is a SINGLE pin: --of cannot split it any further, so the pin itself has to be split (or run in a ' \
                    'window it fits) - it can never report a verdict inside one window at this cost.' if len(pins) == 1 else ''
            # A REFUSAL MUST NAME ITS POPULATION (parent, 07:49). This message named the unit and the numbers but not the pins that
            # composed it, so another lane read "one unit at ~76 s" and concluded a single pin file was at fault: the only reading
            # the message permitted. It was not a pin - it was a stale single-measurement row multiplied by the box swing, and the
            # turn it cost was spent on a conflict the message should have prevented. Every pin in the refused unit is named here with
            # the number it was priced at, its n, the multiplier applied to it and the resulting worst case, so the next reader
            # inherits the arithmetic instead of a guess.
            _pop = []
            for _q in sorted(pins, key=lambda _x: -(_cost(_x) or 0.0)):
                _c = _cost(_q)
                if _c is None:
                    _pop.append('%s NO PRICE (unpriced)' % os.path.basename(_q))
                    continue
                _sp = _pin_spread(_q)
                _n = (_cost_entries().get(_q) or {}).get('n')
                _pop.append('%s %.1f s (n %s, %s -> %.1f s)'
                            % (os.path.basename(_q), _c, _n if _n else 'unmeasured',
                               ('own spread %.2fx' % _sp) if _sp else ('box swing %.2fx' % _sw), _c * (_sp or _sw)))
            print('REFUSED BY THE BOUND GUARD (STUDIO_PIN_BOUND=%.0f s): unit %d of %d is estimated at ~%.0f s and its worst case is %.0f s '
                  '(%d pin(s) at their own measured spread, %d at the box swing %.2fx, %s), against a %.0f s bound - it cannot report its own '
                  'verdict inside the window that runs it. Split it rather than raising the bound.%s'
                  % (_bd, grp, of, _est, _worst, _own, _boxn, _sw,
                     ('from %d pin(s) measured more than once' % _sn) if _sn else 'a default, no pin here has been measured twice',
                     _bd, _solo), file=sys.stderr)
            print('POPULATION OF THE REFUSED UNIT, heaviest first: %s'
                  % '; '.join(_pop), file=sys.stderr)
            return 8
        if _guard and _worst > 0.9 * _bd:
            print('NEAR THE BOUND: unit %d of %d worst case %.0f s (%.0f s x %.2fx) against a %.0f s bound - only just inside, so a bad '
                  'night kills it' % (grp, of, _worst, _est, _sw, _bd), file=sys.stderr, flush=True)
        if _is_measure:
            print('GROUP %d of %d: MEASURE unit, %d pins, no price of any kind - it runs to be measured, inside the %.0f s pin bound'
                  % (grp, of, len(pins), _bound()), flush=True)
        else:
            print('GROUP %d of %d: %d pins, ~%.0f s of a %.0f s window' % (grp, of, len(pins), _est, _window), flush=True)
    for p in sorted(reg):                       # a registered test is gated even when it is not in the pin set
        if p not in pins and not _grouped:      # (grouped runs already planned it into exactly one unit)
            pins.append(p)
    if mode == 'list':
        print('\n'.join(pins))
        return 0
    if not pins:
        # TWO DIFFERENT EMPTIES: an empty gate set is a configuration fault, an empty SCOPE is a fact about the diff. Saying
        # "no pins in pins.txt" for the second one would be a false alarm about a file nobody touched.
        if base:
            print('ALL OK, 0 FILES IN SCOPE, 0 SKIPPED BY SCOPE, 0 EXPECTED RED  (%s)' % scope_note.strip())
        else:
            print('pins.py: no pins in %s - nothing to gate' % SET_FILE)
        return 0
    state = load_state()
    results = {}
    regressions = []
    not_runs = []
    expected_hits, rot, broken, timeouts = [], [], [], []
    for rel in pins:
        _base = rel.split('::', 1)[0]
        r = _run_cached(rel, _base in reg)
        results[rel] = r
        if _base in reg:
            if r['status'] == 'green':
                rot.append(rel)
                print('%-34s %-7s %6.2fs  <-- ROT: named EXPECTED RED and it PASSES. Delete the line from expected_red.txt and add '
                      'the path to scripts/pins.txt' % (rel, r['status'], r['seconds']))
            else:
                expected_hits.append(rel)
                print('%-34s %-7s %6.2fs  EXPECTED RED: %s - %s' % (rel, r['status'], r['seconds'], reg[rel]['commit'],
                                                                    reg[rel]['reason']))
            continue
        # ZERO CHECK SITES AND NO NAMED EXCEPTION IS A REFUSAL, not a pass with a note: measured on a probe that executed nothing and
        # printed 0 assertions, the gate said "ALL OK, 1 FILES, 0 ASSERTIONS EXECUTED ... 1 not counted" and exited 0. A pass line over
        # a file the counter cannot see is the gate reporting its own silence. A NAMED exception (ZERO_SITE_OK) still passes.
        _broken_now = any(('NEVER RAN' in q) or ('ZERO ASSERTIONS' in q) or ('no "ASSERTIONS EXECUTED' in q) or ('ZERO check sites' in q)
                          for q in (r.get('problems') or []))
        if _broken_now:
            _nr = None
            for _q in (r.get('problems') or []):
                _m = re.match(r'^(\d+) of (\d+) check site\(s\) NEVER RAN', _q)
                if _m:
                    _nr = (int(_m.group(1)), int(_m.group(2)))
            if _nr and rel in _nrok:
                _want = int(_nrok[rel]['count'])
                if _nr[0] <= _want:
                    print('%-34s %-7s %6.2fs  NEVER-RAN EXCEPTION: %d of %d site(s) unexecuted, registered at %d - owner %s, expires %s'
                          % (rel, r['status'], r['seconds'], _nr[0], _nr[1], _want, _nrok[rel]['owner'], _nrok[rel]['expires']))
                    _broken_now = False
                else:
                    print('%-34s %-7s %6.2fs  <-- NEVER-RAN EXCEPTION EXCEEDED: %d of %d site(s) unexecuted against %d registered. '
                          'The hole GREW: a new unexecuted site is a debt nobody decided to take' % (rel, r['status'], r['seconds'], _nr[0], _nr[1], _want))
        if _broken_now:
            broken.append(rel)
        was = state.get('pins', {}).get(rel, {}).get('status')
        flag = ''
        # TIMEOUT IS NOT FAIL. A red pin has been observed and disagrees; a timed-out pin was never observed at all. Reporting the
        # second as the first trains people to push through the gate, because "red" is what they are told to expect from a loaded box.
        if r['status'] == 'timeout':
            try:
                _la = os.getloadavg()[0]
            except Exception:
                _la = -1.0
            timeouts.append(rel)
            print('%-34s %-7s %6.2fs  TIMEOUT - UNOBSERVED, NOT WRONG (no result in %ds, load %.2f). Re-run this file alone.'
                  % (rel, r['status'], r['seconds'], PER_PIN_TIMEOUT, _la), flush=True)
            continue
        if r['status'] == 'not_run':
            not_runs.append(rel)
            print('%-34s %-7s %6.2fs  NOT RUN: %s' % (rel, 'not_run', r['seconds'],
                                                      (r.get('notrun') or 'the pin printed no NOT RUN: reason')[:200]), flush=True)
            continue
        if r['status'] != 'green':
            regressions.append(rel)
            flag = ('  <-- REGRESSION (green at %s)' % state.get('rev', '?')) if was == 'green' else \
                '  <-- RED AND UNREGISTERED (not named in expected_red.txt; it was not green at the baseline either)'
        _count = ('  [%d checks, %d/%d sites%s]' % (r['n'], r['sites'], r['parsed'],
                                                     (', %d guards' % r['guards']) if r.get('guards') else '')) \
            if r.get('n') is not None else ''
        print('%-34s %-7s %6.2fs  %s%s%s' % (rel, r['status'], r['seconds'], r['last'], _count, flag), flush=True)
        for _p in r.get('problems') or []:
            print('    CHECK %s: %s' % (rel, _p), flush=True)
    if mode == 'record':
        save_state(results, rev())
        print('pins: baseline recorded at %s (%d green, %d red)' % (rev(), sum(1 for r in results.values() if r['status'] == 'green'),
                                                                   sum(1 for r in results.values() if r['status'] != 'green')))
        return 0
    if timeouts:
        print('\nPIN GATE: %d pin(s) TIMED OUT and were never observed: %s' % (len(timeouts), ', '.join(timeouts)), file=sys.stderr)
        print('A timeout is not a wrong number: nothing about those files was measured. They are NOT counted as red. Re-run each one '
              'alone (python3 scripts/pins.py --check --group K --of N selects a unit), and if it is green the box was loaded, not the '
              'code. This exits 7 so the caller can say "timeout" instead of "failed".', file=sys.stderr)
        return 7
    if broken:
        print('\nPIN GATE: %d file(s) whose checks did not all execute: %s' % (len(broken), ', '.join(broken)), file=sys.stderr)
        print('A pin whose checks did not all execute is not a pin. The count exists only because the check ran; see the CHECK lines '
              'above. A guard (chk(..., False) in a try whose call should raise) is not counted as unexecuted.', file=sys.stderr)
        return 1
    if rot:
        print('\nPIN GATE: %d EXPECTED-RED test(s) now PASS: %s' % (len(rot), ', '.join(rot)), file=sys.stderr)
        print('An exemption that outlives its reason is a permanent permission. Delete the line from expected_red.txt and add the '
              'path to scripts/pins.txt in the same commit.', file=sys.stderr)
        return 1
    if regressions:
        print('\nPIN GATE: %d red test(s): %s' % (len(regressions), ', '.join(regressions)), file=sys.stderr)
        print('A red test refuses the push. Fix it; or, if it is RED ON PURPOSE, register it in expected_red.txt with the commit '
              'that made it red, the reason and an owner - one line, in the same commit. If the change is intended and the pin '
              'itself is out of date, update the pin in the same commit and run: python3 scripts/pins.py --record', file=sys.stderr)
        return 1
    try:                                     # record what each pin MEASURED, so the next plan is arithmetic, not an assumption
        _cf = _costs_path()
        _c = json.load(open(_cf)) if os.path.exists(_cf) else {}
        for _k, _r in results.items():
            # A CACHED PIN WAS NOT MEASURED: its 0.0 s is the lookup, not the pin. Recording it would store a zero-second cost (and a
            # zero minimum, which makes the swing max/min unbounded) for a pin that took a minute - a placeholder written as a measurement.
            if _r.get('status') in ('green', 'red') and not _r.get('cached'):
                _s = round(float(_r.get('seconds') or 0), 2)
                # EVERY MEASUREMENT IS KEPT AS A RANGE, because the swing is the ratio between the fastest and the slowest measurement
                # of the same pin and it cannot be recovered from the latest one alone.
                _p = _c.get(_k)
                _lo = _hi = _s
                if isinstance(_p, dict) and not _p.get('floor'):
                    _lo = min(_s, float(_p.get('min', _s))); _hi = max(_s, float(_p.get('max', _s)))
                elif isinstance(_p, (int, float)):
                    _lo = min(_s, float(_p)); _hi = max(_s, float(_p))
                _n = int(_p.get('n') or 0) + 1 if isinstance(_p, dict) and not _p.get('floor') else 1
                # remeasure_used IS WRITTEN WITH EVERY SAMPLE: it is how the next plan knows this row carries a measurement taken
                # AFTER the last re-measure grant, so a pin that will never clear cannot be re-measured on every run forever.
                _c[_k] = dict(seconds=_s, load=_load_avg(), min=_lo, max=_hi, n=_n, remeasure_used=_n)
        json.dump(_c, open(_cf, 'w'), indent=1, sort_keys=True)
    except Exception:
        pass
    # A CHECK THAT IS SILENT ON SUCCESS AND SILENT ON NOT-RUNNING CANNOT BE TOLD APART, and only one of those is a pass. So every file
    # that was checked prints its own line, including the zero: "CHECK <file>: 0 of 124 check site(s) NEVER RAN; 124 assertion(s)".
    # Until now the never-ran fact appeared only as a PROBLEM on the failing file, so a clean run and a file that executed nothing
    # looked the same from the outside. The count comes from the same 'n' and problems the verdict uses, not from a second reading.
    for _k, _r in sorted(results.items()):
        _pr = _r.get('problems') or []
        _nrv = 0
        for _q in _pr:
            _m = re.match(r'^(\d+) of (\d+) check site\(s\) NEVER RAN', _q)
            if _m:
                _nrv = max(_nrv, int(_m.group(1)))
        # A NOT RUN PIN DID NOT EXECUTE ZERO ASSERTIONS, IT EXECUTED NOTHING ON PURPOSE. The zero-site wording is a refusal about a
        # file the counter cannot see; saying it about a pin that declared itself not run turns "this box cannot run it" into "this
        # file is broken", which is the confusion the third status exists to remove.
        _verdict = 'NOT RUN' if _r['status'] == 'not_run' else (_r['status'] if (_r.get('n') or 0) else 'NO ASSERTIONS EXECUTED')
        print('CHECK %s: %d of %s check site(s) NEVER RAN; %s assertion(s) executed; %s'
              % (_k, _nrv, (_m.group(2) if _nrv and _m else (_r.get('n') or 0)), (_r.get('n') or 0), _verdict))
    warned = [k for k, r in results.items() if r['status'] != 'green' and k not in reg]
    _cached = [k for k, r in results.items() if r.get('cached')]
    _cached_n = sum((results[k].get('n') or 0) for k in _cached)
    _total = sum((r.get('n') or 0) for r in results.values() if not r.get('cached'))
    _never = sum(1 for r in results.values() if any('NEVER RAN' in q for q in (r.get('problems') or [])))
    # NAME THEM INLINE. Two agents in one evening read "1 not counted" and could not tell which file it was, because the name lived
    # only inside the exemption list. A count whose subject you have to go and look up is a count that gets reported as a mystery.
    _zero_files = [k for k, r in results.items() if any(('ZERO check sites' in q or 'NAMED EXCEPTION' in q) for q in (r.get('problems') or []))]
    _zero = len(_zero_files)
    _tail = ', %d ASSERTIONS EXECUTED, %d file(s) with unexecuted sites, %d not counted%s' % (
        _total, _never, _zero, (' (%s)' % ', '.join(_zero_files)) if _zero_files else '')
    if _cached:
        _tail += '; %d pin(s) SERVED FROM CACHE, NOT RUN NOW (%d assertions from their green runs, every input byte-identical: %s)' % (
            len(_cached), _cached_n, ', '.join(_cached))
    if not_runs:
        print('BOX %s' % box_id())
        print('PASS ON WHAT RAN, %d NOT RUN: %s' % (len(not_runs), ', '.join(not_runs)))
        for _k in not_runs:
            print('  NOT RUN %s: %s' % (_k, results[_k].get('notrun') or 'the pin printed no NOT RUN: reason'))
        print('NOT RUN is neither green nor red: nothing about those pins was measured on this box, so nothing about them is proven '
              'and nothing about them is broken. They are named here and counted above; the gate does not pass them.')
        if base:
            print('SCOPE: %d FILES IN SCOPE, %d SKIPPED BY SCOPE, %d EXPECTED RED%s' % (len(pins), scope_skipped, len(expected_hits), _tail))
        else:
            print('SET: %d FILES, %d EXPECTED RED%s' % (len(pins), len(expected_hits), _tail))
        return 0
    print('BOX %s' % box_id())
    if base:
        print('ALL OK, %d FILES IN SCOPE, %d SKIPPED BY SCOPE, %d EXPECTED RED%s'
              % (len(pins), scope_skipped, len(expected_hits), _tail))
        return 0
    print('ALL OK, %d FILES, %d EXPECTED RED%s%s' % (len(pins), len(expected_hits), _tail,
                                                   (' (%d red, never green)' % len(warned)) if warned else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
