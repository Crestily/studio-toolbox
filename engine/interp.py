"""The rule interpreter. A program is data (JSON): fields, protos, rules and a list of steps. Each step is {"op": Name, ...}.
Control steps: Call (run a named rule on a selection), Loop (repeat steps), Rewrite (shape-grammar rewriting: rules keyed by
element tag are applied to every not-yet-expanded element carrying that tag, generation by generation, until nothing matches)."""
import json, time
import numpy as np
from . import ops
from .graph import Graph
from .fields import Fields

OPS = {k[3:]: v for k, v in vars(ops).items() if k.startswith('op_')}


def load_program(path):
    with open(path) as f: return json.load(f)


def _run_steps(c, steps, trace, depth=0):
    for st in steps:
        name = st['op']; t0 = time.time()
        if name == 'Call':
            old = c.scope; c.scope = c.select(st['on']) if 'on' in st else old
            _run_steps(c, c.rules[st['rule']], trace, depth + 1); c.scope = old; res = 'rule ' + st['rule']
        elif name == 'Loop':
            for _ in range(int(st['n'])): _run_steps(c, st['do'], trace, depth + 1)
            res = '%d x' % st['n']
        elif name == 'Rewrite':
            old = c.scope; total = 0
            for gen in range(int(st.get('max_iter', 8))):
                fired = 0
                for tag, body in st['rules'].items():
                    ids = [n.id for n in c.g.nodes if n.tag == tag and n.layer != 'removed' and not n.props.get('done')]
                    if not ids: continue
                    for i in ids: c.g.nodes[i].props['done'] = 1.0
                    c.scope = ids; fired += len(ids)
                    _run_steps(c, body, trace, depth + 1)
                total += fired
                if not fired: break
            c.scope = old; res = '%d rewrites in %d generations' % (total, gen + 1)
        else:
            if name not in OPS: raise ValueError('unknown operation ' + name)
            res = OPS[name](c, st)
            if isinstance(res, list): res = '%d elements' % len(res)
        trace.append(dict(depth=depth, op=name, label=st.get('label', st.get('tag', st.get('into', st.get('name', '')))), result=str(res), sec=round(time.time() - t0, 2)))


def run_program(prog, seed=None, graph=None, quiet=False):
    """Run a program dict. Returns the Graph. prog = {fields:{}, protos:{}, rules:{}, steps:[...], seed}"""
    g = graph or Graph()
    F = Fields(prog.get('fields', {}), {})
    g.fields = F
    c = ops.Ctx(g, F, prog.get('rules', {}), prog.get('protos', {}), seed if seed is not None else prog.get('seed', 0), prog.get('params', {}))
    trace = []
    _run_steps(c, prog['steps'], trace)
    g.log = trace
    if not quiet:
        for t in trace: print('%s%-10s %-14s %-28s %5.1fs' % ('  ' * t['depth'], t['op'], t['label'], t['result'], t['sec']))
    return g
