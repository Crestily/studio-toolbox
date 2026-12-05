"""RUN ONE PIN FILE WITH ITS CHECKS COUNTED AS THEY EXECUTE.

    python3 core/pinrun.py core/test_foo.py

Each `assert` statement and each `chk(...)` call in the file is rewritten to bump core/pin_count.py first, so the number the file
prints as its last line can only exist if the check ran. The rewritten file executes as __main__ with the same argv, cwd and exit
code, so a pin behaves exactly as it does when run directly.

A SITE is a position in the source, not a run. A check inside a loop runs once per iteration from one site, so the executed TOTAL
can exceed the site count; scripts/pins.py compares the SET of sites that ran against the set the source contains, and reports the
total separately. That catches a pin defined but never called, and an assert inside a branch that never runs, without failing a
file that legitimately loops.

Nothing in this file decides whether a pin is correct. It only makes the count unquotable unless it happened.
"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import pin_count

_COUNTED_CALL = 'chk'          # the house name for a pin's own check; both it and bare `assert` are counted


def _chk_calls_in(stmt):
    """The chk(...) calls written in this statement's OWN expressions, never inside a nested def, class or lambda body."""
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return []
    out, stack = [], list(ast.iter_child_nodes(stmt))
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == _COUNTED_CALL:
            out.append(n)
        stack.extend(ast.iter_child_nodes(n))
    return out


def _blocks(tree):
    """Every statement list in the tree, ONCE: module body, function bodies, if/for/while/with bodies, try bodies and handlers.

    THE `seen` SET IS LOAD-BEARING. ast.walk visits an ExceptHandler node as well as the Try that owns it, and a handler has a
    .body attribute, so its block was yielded twice and instrumented twice: two site ids on one line, one of which could never run.
    A TRAVERSAL THAT BOTH DESCENDS EXPLICITLY AND USES A GENERIC WALK WILL VISIT SOME NODES TWICE, AND THE SECOND SITE IT CREATES IS
    DEAD BY CONSTRUCTION. The symptom is a count that looks like a dead check in the test, so it sends the reader looking at the
    wrong object - it was found in test_sheet1 as "5 of 64 sites never ran", two of them on line 185, and the test was fine.
    """
    seen = set()
    for node in ast.walk(tree):
        for attr in ('body', 'orelse', 'finalbody'):
            v = getattr(node, attr, None)
            if isinstance(v, list) and v and isinstance(v[0], ast.stmt) and id(v) not in seen:
                seen.add(id(v))
                yield v
        for h in (getattr(node, 'handlers', None) or []):
            if id(h.body) not in seen:
                seen.add(id(h.body))
                yield h.body


def _is_guard(call):
    """A GUARD, not a check: `chk('... refused', False)` sitting in a try whose call is SUPPOSED to raise.

    It runs only when the thing it guards fails, so "it never ran" is the normal, correct state of every guard in the suite - and
    counting guards as must-run sites turns 28 correct guards into 28 apparent dead checks (measured across 7 pin files, every one
    of them this shape). A guard is reported separately and never counts as a check that did not run.
    """
    return len(call.args) >= 2 and isinstance(call.args[1], ast.Constant) and call.args[1].value is False


def _instrument(tree, sites):
    def bump(node, kind='check'):
        i = len(sites)
        sites.append((i, getattr(node, 'lineno', 0), kind))
        call = ast.Call(func=ast.Name(id='_pin_bump', ctx=ast.Load()), args=[ast.Constant(i)], keywords=[])
        return ast.Expr(value=call)

    class Asserts(ast.NodeTransformer):
        def visit_Assert(self, node):
            self.generic_visit(node)
            return [bump(node), node]

    tree = Asserts().visit(tree)
    ast.fix_missing_locations(tree)
    for body in list(_blocks(tree)):                      # one bump per chk(...) call, before the statement that carries it
        new = []
        for stmt in body:
            # ONLY THE INNERMOST STATEMENT GETS THE BUMP. A COMPOUND statement (try/if/for/while/with/def) CONTAINS a block that
            # _blocks() yields and instruments on its own, so bumping the compound statement too counts the same chk() call twice:
            # one bump before the try and one before the call inside it. Both execute, so the reported assertion count is inflated
            # and every guard inside a try reads as two - measured on core/test_precond1.py: 20 guards reported against 10
            # constant-False chk() calls in the file, with lines 15/16, 20/21, 46/48 each bumped twice. Same fault as the handler
            # double visit above: a traversal that descends explicitly and also reaches the node by a generic route counts it twice.
            # THE COUNT IS THE INSTRUMENT'S, NOT THE SUITE'S - check the instrument first.
            _compound = hasattr(stmt, 'body') or hasattr(stmt, 'handlers')
            if not isinstance(stmt, ast.Assert) and not _compound:
                for _c in _chk_calls_in(stmt):
                    new.append(bump(stmt, 'guard' if _is_guard(_c) else 'check'))
            new.append(stmt)
        body[:] = new
    ast.fix_missing_locations(tree)
    return tree


def parse_sites(path):
    """The check sites the SOURCE contains, with the same ids _instrument hands out. Read-only; the file is not run.

    Each site is (id, line, kind) with kind 'check' (a must-run check) or 'guard' (a chk(..., False) that runs only when the thing
    it guards fails)."""
    sites = []
    _instrument(ast.parse(open(path).read(), path), sites)
    return sites


def run(path):
    """Instrument, run as __main__, return the exit code. Writes the site set to $PIN_SITE_OUT when the gate asks for it."""
    src = open(path).read()
    sites = []
    tree = _instrument(ast.parse(src, path), sites)
    code = compile(tree, path, 'exec')
    pin_count.ARMED = True
    _reads = os.environ.get('PIN_READS_OUT')
    if _reads:                                             # the observed half of scripts/pin_cache.py's key
        _sd = os.path.join(os.path.dirname(HERE), 'scripts')
        if _sd not in sys.path:
            sys.path.insert(0, _sd)
        import pin_cache
        pin_cache.install_observer(_reads, os.path.dirname(HERE))
    g = {'__name__': '__main__', '__file__': os.path.abspath(path), '__builtins__': __builtins__, '_pin_bump': pin_count.bump}
    argv, sys.argv = sys.argv, [path]
    rc = 0
    try:
        exec(code, g)
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        sys.argv = argv
        if _reads:
            pin_cache.finish_observer()
    if not pin_count.REPORTED:
        pin_count.report()
    out = os.environ.get('PIN_SITE_OUT')
    if out:
        json.dump(dict(n=pin_count.N, sites=sorted(pin_count.SITES), parsed=len(sites),
                       guards=sorted(i for i, _, k in sites if k == 'guard')), open(out, 'w'))
    return rc


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: python3 core/pinrun.py core/test_foo.py')
    sys.exit(run(sys.argv[1]))
