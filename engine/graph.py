"""The construction graph: elements (nodes), relations (edges), point sets and instance sets. A description, not a mesh.
Every element is a frame plus extents: origin o and three edge vectors U, V, W, with a shape hint
('seg' axis U with end radii r0,r1; 'box'; 'panel' spanned by U,V; 'point'). Relations: connect, attach, branch, contain,
support, align. Serialises to JSON (+ npz for the columnar sets); geometry is made only by geom.realize()."""
import json
import numpy as np

RELATIONS = ('connect', 'attach', 'branch', 'contain', 'support', 'align')


class Node:
    __slots__ = ('id', 'tag', 'layer', 'shape', 'o', 'U', 'V', 'W', 'r0', 'r1', 'props', 'parent')

    def __init__(self, id, tag, shape, o, U, V, W, r0=0.0, r1=0.0, layer='skeleton', props=None, parent=-1):
        self.id = id; self.tag = tag; self.layer = layer; self.shape = shape
        self.o = np.asarray(o, float); self.U = np.asarray(U, float); self.V = np.asarray(V, float); self.W = np.asarray(W, float)
        self.r0 = float(r0); self.r1 = float(r1); self.props = props or {}; self.parent = parent

    @property
    def centre(self): return self.o + 0.5 * (self.U + self.V + self.W)
    @property
    def end(self): return self.o + self.U

    def to_json(self):
        d = dict(id=self.id, tag=self.tag, layer=self.layer, shape=self.shape, o=self.o.round(5).tolist(), U=self.U.round(5).tolist())
        if self.shape != 'seg': d.update(V=self.V.round(5).tolist(), W=self.W.round(5).tolist())
        else: d.update(r0=round(self.r0, 5), r1=round(self.r1, 5))
        if self.parent >= 0: d['parent'] = self.parent
        pr = {k: (round(v, 5) if isinstance(v, float) else v) for k, v in self.props.items() if not k.startswith('_') and isinstance(v, (int, float, str, bool))}
        if pr: d['props'] = pr
        return d


class PointSet:
    """Columnar points: pos (N,3), dir (N,3) and named per-point columns. host = index of the element each point is bound to."""
    def __init__(self, tag, pos, dirs=None, host=None, cols=None, layer='detail'):
        self.tag = tag; self.layer = layer
        self.pos = np.asarray(pos, float).reshape(-1, 3)
        self.dir = np.tile((0, 0, 1.0), (len(self.pos), 1)) if dirs is None else np.asarray(dirs, float).reshape(-1, 3)
        self.host = np.full(len(self.pos), -1) if host is None else np.asarray(host, int)
        self.cols = {k: np.asarray(v, float) for k, v in (cols or {}).items()}

    def __len__(self): return len(self.pos)


class InstanceSet:
    """One stored geometry (proto name) at many transforms; every instance carries its own properties."""
    def __init__(self, tag, proto, pos, rot, scale, host=None, cols=None, layer='detail'):
        self.tag = tag; self.proto = proto; self.layer = layer
        self.pos = np.asarray(pos, float); self.rot = np.asarray(rot, float)      # rot: (N,3,3) columns x,y,z
        self.scale = np.asarray(scale, float).reshape(len(self.pos), 3)
        self.host = np.full(len(self.pos), -1) if host is None else np.asarray(host, int)
        self.cols = {k: np.asarray(v, float) for k, v in (cols or {}).items()}

    def __len__(self): return len(self.pos)

    def matrices(self):
        M = np.tile(np.eye(4), (len(self.pos), 1, 1))
        M[:, :3, :3] = self.rot * self.scale[:, None, :]
        M[:, :3, 3] = self.pos
        return M


class Graph:
    def __init__(self):
        self.nodes = []; self.edges = []; self.points = {}; self.instances = {}; self.protos = {}; self.fields = None; self.log = []; self.reports = []

    # -- building
    def add(self, tag, shape, o, U, V=(0, 0, 0), W=(0, 0, 0), r0=0.0, r1=0.0, layer='skeleton', props=None, parent=-1, rel=None):
        n = Node(len(self.nodes), tag, shape, o, U, V, W, r0, r1, layer, props, parent)
        self.nodes.append(n)
        if parent >= 0 and rel: self.edges.append((parent, n.id, rel))
        return n

    def relate(self, a, b, rel):
        assert rel in RELATIONS, rel
        self.edges.append((int(a), int(b), rel))

    def ids(self, tag=None, layer=None):
        return [n.id for n in self.nodes if (tag is None or n.tag == tag) and (layer is None or n.layer == layer)]

    # -- columns for expressions
    def cols(self, ids):
        ns = [self.nodes[i] for i in ids]
        n = len(ns)
        c = np.array([x.centre for x in ns]).reshape(n, 3); o = np.array([x.o for x in ns]).reshape(n, 3)
        e = np.array([x.end for x in ns]).reshape(n, 3)
        env = dict(cx=c[:, 0], cy=c[:, 1], cz=c[:, 2], ox=o[:, 0], oy=o[:, 1], oz=o[:, 2], ex=e[:, 0], ey=e[:, 1], ez=e[:, 2],
                   lu=np.array([np.linalg.norm(x.U) for x in ns]), lv=np.array([np.linalg.norm(x.V) for x in ns]),
                   lw=np.array([np.linalg.norm(x.W) for x in ns]), r0=np.array([x.r0 for x in ns]), r1=np.array([x.r1 for x in ns]),
                   id=np.array(ids, float), n=float(n))
        env['zmax'] = np.array([max(x.o[2], x.o[2] + x.U[2], x.o[2] + x.W[2], x.o[2] + x.V[2]) for x in ns])
        keys = set()
        for x in ns: keys.update(k for k, v in x.props.items() if isinstance(v, (int, float, np.floating)))
        for k in keys: env[k] = np.array([float(x.props.get(k, 0.0)) for x in ns])
        if any(x.parent >= 0 for x in ns):
            pn = [self.nodes[x.parent] if x.parent >= 0 else x for x in ns]
            for k, f in (('lu', lambda q: np.linalg.norm(q.U)), ('lv', lambda q: np.linalg.norm(q.V)), ('lw', lambda q: np.linalg.norm(q.W)),
                         ('cx', lambda q: q.centre[0]), ('cy', lambda q: q.centre[1]), ('cz', lambda q: q.centre[2]), ('oz', lambda q: q.o[2]),
                         ('r1', lambda q: q.r1)):
                env['p_' + k] = np.array([f(q) for q in pn])
            for k in keys: env['p_' + k] = np.array([float(q.props.get(k, 0.0)) for q in pn])
        return env

    # -- structure
    def parents(self):
        return np.array([n.parent for n in self.nodes], int)

    def summary(self):
        tags = {}
        for n in self.nodes: tags.setdefault((n.tag, n.layer, n.shape), 0); tags[(n.tag, n.layer, n.shape)] += 1
        rel = {}
        for a, b, r in self.edges: rel[(self.nodes[a].tag, r, self.nodes[b].tag)] = rel.get((self.nodes[a].tag, r, self.nodes[b].tag), 0) + 1
        return tags, rel

    def describe(self, max_rel=40):
        tags, rel = self.summary()
        out = ['GRAPH  %d elements, %d relations, %d point sets, %d instance sets (%d instances)' % (
            len(self.nodes), len(self.edges), len(self.points), len(self.instances), sum(len(i) for i in self.instances.values()))]
        out.append('elements (tag, layer, shape: count)')
        for (t, l, s), k in sorted(tags.items(), key=lambda kv: -kv[1]): out.append('  %-16s %-9s %-6s %6d' % (t, l, s, k))
        out.append('instance sets (tag <- proto: count, bound to)')
        for t, i in self.instances.items():
            hosts = sorted(set(self.nodes[h].tag for h in np.unique(i.host) if h >= 0))
            out.append('  %-16s <- %-10s %6d  hosts=%s columns=%s' % (t, i.proto, len(i), hosts[:4], sorted(i.cols)[:5]))
        out.append('relations (src --rel--> dst: count)')
        for (a, r, b), k in sorted(rel.items(), key=lambda kv: -kv[1])[:max_rel]: out.append('  %-14s --%-7s--> %-14s %6d' % (a, r, b, k))
        return '\n'.join(out)

    # -- serialisation
    def to_json(self, include_nodes=True):
        d = dict(summary=self.describe(), reports=self.reports, edges=[list(map(int, e[:2])) + [e[2]] for e in self.edges],
                 point_sets={k: dict(n=len(v), tag=v.tag, columns=sorted(v.cols)) for k, v in self.points.items()},
                 instance_sets={k: dict(n=len(v), proto=v.proto, tag=v.tag, columns=sorted(v.cols)) for k, v in self.instances.items()})
        if include_nodes: d['nodes'] = [n.to_json() for n in self.nodes]
        return d

    def save(self, path):
        with open(path + '.json', 'w') as f: json.dump(self.to_json(), f)
        arrs = {}
        for k, v in self.instances.items():
            arrs[k + '.pos'] = v.pos; arrs[k + '.rot'] = v.rot; arrs[k + '.scale'] = v.scale; arrs[k + '.host'] = v.host
            for c, a in v.cols.items(): arrs[k + '.col.' + c] = a
        np.savez_compressed(path + '_sets.npz', **arrs)


# ---------------------------------------------------------------- terminal radius
def terminal_radius(graph, frac=0.6, abs_max=None, rels=('connect', 'attach', 'branch', 'support'), tag=None):
    """Every terminal leaf must end BELOW a declared fraction of its parent's radius, or below an absolute threshold.

    The case that produced it: the tree agent's blunt stub was a single leaf at 0.329 m on a trunk of 0.454 m - a chain that
    stopped where it should not have. It was invisible in every parameter sweep and obvious the moment this check existed; the
    blunt ends went from 1 to 0 when the axis walk was fixed. The general form catches the class "a walk or a growth chain
    terminated early", which is otherwise only visible as a shape that looks wrong: branches, ribs, veins, roof members, stair
    flights, fillets along an edge chain.

    A leaf is a node with no child through `rels`. Its radius is r0 (where the segment starts, i.e. where it meets its parent) and
    the parent's is r1 (where the parent ends). Pass abs_max to accept a thin leaf regardless of ratio.

    Returns dict(leaves, offenders, worst, verdict). Every offender carries its own numbers and its coordinate: a number with its
    threshold and its location, or nobody can act on it.
    """
    nodes = graph.nodes if hasattr(graph, 'nodes') else list(graph)
    child = {}
    for a, b, rel in getattr(graph, 'edges', []):
        if rel in rels:
            child.setdefault(a, []).append(b)
    leaves = [n for n in nodes if n.id not in child and n.parent >= 0 and n.shape == 'seg'
              and (tag is None or n.tag == tag)]
    if not leaves:
        return dict(leaves=0, offenders=[], worst=None,
                    verdict='NO LEAVES FOUND - nothing was checked, which is not a pass')
    off, worst = [], None
    for n in leaves:
        p = nodes[n.parent]
        pr = float(p.r1) or float(p.r0)
        lr = float(n.r0)
        ratio = (lr / pr) if pr > 0 else float('inf')
        ok = (lr <= frac * pr) or (abs_max is not None and lr <= abs_max)
        rec = dict(id=n.id, tag=n.tag, radius=lr, parent_radius=pr, ratio=ratio,
                   at=[round(float(x), 4) for x in n.o], ok=bool(ok))
        if not ok:
            off.append(rec)
        if worst is None or ratio > worst['ratio']:
            worst = rec
    verdict = ('PASS: every terminal leaf tapers below %.2f of its parent' % frac) if not off else (
        'FAIL: %d of %d terminal leaves do not taper below %.2f of the parent (worst %.2f at %s) - a chain that stopped early'
        % (len(off), len(leaves), frac, worst['ratio'], worst['at']))
    return dict(leaves=len(leaves), offenders=off, worst=worst, verdict=verdict)


def report_terminal(r):
    """One line per offender: the leaf's radius, its parent's, the ratio and the coordinate."""
    if not r['offenders']:
        return r['verdict']
    return '\n'.join(['leaf %s (%s): radius %.4g m, parent %.4g m, ratio %.3f at %s'
                       % (o['id'], o['tag'], o['radius'], o['parent_radius'], o['ratio'], o['at']) for o in r['offenders']]) + '\n' + r['verdict']
