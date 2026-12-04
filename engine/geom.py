"""Geometry adapters. The graph becomes geometry only here, and only by calling the toolbox kernels:
core41.rods / sweep_field / fuse, surf1.sweep / loft / superellipse / catmull_clark, layout1.box / Instances,
bool1.subtract / union. mode='struct' realises the skeleton layer only, as bare lines and boxes (no detail layer, no instances).
Items returned: {'kind':'tris'|'lines'|'inst', 'tag', ...}. Instances stay one mesh + a stack of matrices."""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import core41, surf1, layout1, bool1
from .ops import unit


def _mat(n):
    M = np.eye(4); M[:3, 0] = n.U; M[:3, 1] = n.V; M[:3, 2] = n.W; M[:3, 3] = n.o
    return M


def _tri(F): return surf1.tri(np.asarray(F))


def proto_parts(g, name, cache):
    """A proto as a list of (V, F, M_local (K,4,4), tag). Built once and cached: one stored geometry."""
    if name in cache: return cache[name]
    spec = g.protos[name]; k = spec.get('kind', 'program'); parts = []
    if k == 'box':
        V, F = layout1.box(*spec.get('size', (1, 1, 1)), center=spec.get('center', False)); parts = [(V, _tri(F), np.eye(4)[None], name)]
    elif k == 'cylinder':
        V, F = layout1.cylinder(spec.get('r', 1), spec.get('h', 1), spec.get('n', 8), r2=spec.get('r2')); parts = [(V, F, np.eye(4)[None], name)]
    elif k == 'sphere':
        V, F = bool1.sphere((0, 0, 0), spec.get('r', 1), spec.get('nu', 8), spec.get('nv', 5)); parts = [(V, _tri(F), np.eye(4)[None], name)]
    elif k == 'loft_rings':        # rings stacked along +z: each {z, a (half width), b (half thickness), x, y, power}
        rings = []
        for r in spec['rings']:
            se = surf1.superellipse(spec.get('n', 8), r['a'], r.get('b', 0.003), r.get('power', 2.0))
            rings.append(np.stack([se[:, 0] + r.get('x', 0.0), se[:, 1] + r.get('y', 0.0), np.full(len(se), r['z'])], 1))
        V, F = surf1.loft(rings, samples=spec.get('samples', 1), caps='both'); parts = [(V, _tri(F), np.eye(4)[None], name)]
    elif k == 'sweep':
        path = np.asarray(spec['path'], float); rad = np.asarray(spec.get('radii', [0.1] * len(path)), float)
        V, F = surf1.sweep(path, surf1.circle(spec.get('n', 8)), scale=lambda s: np.interp(s, np.linspace(0, 1, len(rad)), rad), stations=len(path), samples=1)
        parts = [(V, _tri(F), np.eye(4)[None], name)]
    elif k == 'program':          # a nested construction: its own elements plus instance sets of other protos
        from .interp import run_program
        sub = run_program(dict(spec, fields=spec.get('fields', {})), graph=_SubGraph(g), quiet=True)
        items = realize(sub, 'full', _cache=cache)
        for it in items:
            if it['kind'] == 'tris': parts.append((it['V'], it['F'], np.eye(4)[None], it['tag']))
            elif it['kind'] == 'inst': parts.append((it['V'], it['F'], it['M'], it['tag']))
    else: raise ValueError(k)
    cache[name] = parts
    return parts


def _SubGraph(parent):
    from .graph import Graph
    s = Graph(); s.protos = parent.protos; return s


def _bake_rods(segs, sides=5):
    if not segs: return None
    A = np.array([n.o for n in segs]); B = np.array([n.end for n in segs])
    ra = np.array([max(n.r0, 1e-4) for n in segs]); rb = np.array([max(n.r1, 1e-4) for n in segs])
    return core41.rods(A, B, ra, rb, ds=1e9, sides=sides)


def _sweep_mesh(n, sides):
    P = n.props['_path']; r = n.props['_radii']
    if len(P) < 2: return None
    return surf1.sweep(P, surf1.circle(sides), scale=lambda s: float(np.interp(s, np.linspace(0, 1, len(r)), np.maximum(r, 1e-4))), stations=len(P), samples=1)


def realize(g, mode='full', rules=None, _cache=None, tags=None, plane=None):
    """plane: {'z': height} declares a ground plane: triangle meshes are clipped to z>=plane (open clip, no cap), line segments are cut
    at it, everything below is dropped. Generic: any element can be buried by it."""
    items = _realize(g, mode, rules, _cache, tags)
    return clip_plane(items, plane['z']) if plane else items


def clip_plane(items, z0):
    out = []
    for it in items:
        if it['kind'] == 'tris':
            R = bool1.cut_plane((it['V'], it['F']), (0, 0, z0), (0, 0, 1), keep='above', cap=False)
            V, F = R[0], R[1]
            if len(F): it = dict(it, V=V, F=_tri(F)); out.append(it)
        elif it['kind'] == 'lines':
            A = it['A'].copy(); B = it['B'].copy(); za, zb = A[:, 2] - z0, B[:, 2] - z0
            keep = (za > 0) | (zb > 0); t = np.where(np.abs(zb - za) > 1e-12, za / (za - zb + 1e-30), 0.0)[:, None]
            P = A + (B - A) * t; A = np.where((za < 0)[:, None] & keep[:, None], P, A); B = np.where((zb < 0)[:, None] & keep[:, None], P, B)
            nit = dict(it, A=A[keep], B=B[keep])
            for k in ('w', 'order'):
                if k in it: nit[k] = np.asarray(it[k])[keep]
            if 'tags' in it: nit['tags'] = [x for x, kk in zip(it['tags'], keep) if kk]
            if keep.any(): out.append(nit)
        else: out.append(it)
    return out


FACET = 0.0; MAX_SIDES = 24


def _realize(g, mode='full', rules=None, _cache=None, tags=None):
    """rules: list of {select, adapter, ...} overriding the default adapter for a tag selection. adapters: rods, sweep, box,
    panel, fuse (smooth union of swept volumes), rounded (Catmull-Clark rounded boxes), subtract (boolean openings)."""
    cache = _cache if _cache is not None else {}
    items = []; struct = (mode == 'struct')
    live = [n for n in g.nodes if n.layer in (('skeleton',) if struct else ('skeleton', 'detail'))]
    rules = rules or []
    ruled = set()
    for rl in rules:
        sel = [n for n in live if n.tag in rl['tags'] and n.id not in ruled and (not struct or rl.get('struct', True))]
        if not sel: continue
        for n in sel: ruled.add(n.id)
        ad = rl['adapter']
        if struct: continue                 # structural test draws every element by its bare skeleton below
        if ad == 'fuse':
            fl = []
            for n in sel:
                if n.shape == 'sweep': P = n.props['_path']; r = n.props['_radii']
                else: P = np.array([n.o, n.end]); r = np.array([n.r0, n.r1])
                if len(P) < 2: continue
                rr = np.maximum(r, 1e-3)
                fl.append(core41.sweep_field(P, (lambda u, rr=rr: (np.interp(u, np.linspace(0, 1, len(rr)), rr), np.interp(u, np.linspace(0, 1, len(rr)), rr), np.full_like(u, 2.0), 0 * u, 0 * u)), ds=rl.get('ds', 0.05)))
            if fl:
                V, F = core41.fuse(fl, k=rl.get('k', 0.05), h=rl.get('h', 0.04)); items.append(dict(kind='tris', V=V, F=_tri(F), tag=sel[0].tag))
        elif ad == 'rounded':
            for n in sel:
                V, F = layout1.box(1, 1, 1, center=False); cr = {}
                for f in F:
                    for i in range(len(f)): cr[tuple(sorted((int(f[i]), int(f[(i + 1) % len(f)]))))] = rl.get('sharp', 1.0)   # semi-sharp box edges = rounded box, not a blob
                V2, F2 = surf1.catmull_clark(V, F, creases=cr, levels=rl.get('levels', 3))
                items.append(dict(kind='tris', V=layout1.apply(_mat(n), V2), F=_tri(F2), tag=n.tag))
        elif ad == 'subtract':       # boxes minus cutter boxes (tags in rl['cutters']) with bool1; returns closed, checked meshes
            cut = [x for x in live if x.tag in rl['cutters']]
            if rl.get('hide_cutters', True): ruled.update(x.id for x in cut)     # cutters are not drawn as solids
            for n in sel:
                M = bool1.box(n.centre, [np.linalg.norm(n.U), np.linalg.norm(n.V), np.linalg.norm(n.W)])
                cs = [bool1.box(x.centre, [np.linalg.norm(x.U), np.linalg.norm(x.V), np.linalg.norm(x.W)]) for x in cut if np.linalg.norm(x.centre - n.centre) < np.linalg.norm(n.U + n.V + n.W)]
                R = bool1.subtract(M, cs) if cs else M
                items.append(dict(kind='tris', V=R[0], F=R[1], tag=n.tag, check=bool1.check(R)))
        else: raise ValueError(ad)
    segs = [n for n in live if n.id not in ruled and n.shape == 'seg']
    if struct:
        if segs:
            items.append(dict(kind='lines', A=np.array([n.o for n in segs]), B=np.array([n.end for n in segs]), w=np.array([0.5 * (n.r0 + n.r1) for n in segs]),
                              tag='seg', order=np.array([n.props.get('axis_order', n.props.get('order', 0.0)) for n in segs]), tags=[n.tag for n in segs]))
        sw = [n for n in live if n.shape == 'sweep']
        for n in sw:
            P = n.props['_path']; items.append(dict(kind='lines', A=P[:-1], B=P[1:], w=np.full(len(P) - 1, 0.5 * (n.r0 + n.r1)), tag='sweep', order=np.full(len(P) - 1, n.props.get('axis_order', 0.0)), tags=[n.tag] * (len(P) - 1)))
        for n in live:
            if n.shape == 'box':
                V_, F_ = layout1.box(1, 1, 1, center=False); items.append(dict(kind='tris', V=layout1.apply(_mat(n), V_), F=_tri(F_), tag=n.tag))
            if n.shape in ('panel',):
                o, U, V, W = n.o, n.U, n.V, n.W
                if n.shape == 'box': pass
                else: E = [(o, o + U), (o + V, o + U + V), (o, o + V), (o + U, o + U + V)]
                items.append(dict(kind='lines', A=np.array([a for a, b in E]), B=np.array([b for a, b in E]), w=np.zeros(len(E)), tag=n.shape, order=np.zeros(len(E)), tags=[n.tag] * len(E), thin=True))
        return items
    # full mode default adapters
    by = {}
    for n in segs: by.setdefault(n.tag, []).append(n)
    for tag, ns in by.items():
        if FACET:   # sides derived from radius: sides = ceil(2 pi r / facet), bucketed so a batch shares one count
            bk = {}
            for n in ns: bk.setdefault(int(min(MAX_SIDES, max(5, np.ceil(2 * np.pi * max(n.r0, n.r1) / FACET)))), []).append(n)
        else: bk = {5: ns}
        for sd, nn in bk.items():
            for lo in range(0, len(nn), 4000):
                m = _bake_rods(nn[lo:lo + 4000], sides=sd); items.append(dict(kind='tris', V=m[0], F=_tri(m[1]), tag=tag))
    for n in live:
        if n.id in ruled: continue
        if n.shape == 'sweep':
            sd = int(n.props.get('sides', 6))
            if n.props.get('facet'):
                rmax = float(np.max(n.props['_radii']))
                sd = int(min(n.props.get('max_sides', 96), max(sd, np.ceil(2 * np.pi * rmax / float(n.props['facet'])))))
            m = _sweep_mesh(n, sd)
            if m: items.append(dict(kind='tris', V=m[0], F=_tri(m[1]), tag=n.tag))
        elif n.shape == 'box':
            V, F = layout1.box(1, 1, 1, center=False); items.append(dict(kind='tris', V=layout1.apply(_mat(n), V), F=_tri(F), tag=n.tag))
        elif n.shape == 'panel':
            V = np.array([n.o, n.o + n.U, n.o + n.U + n.V, n.o + n.V]); items.append(dict(kind='tris', V=V, F=_tri([[0, 1, 2, 3]]), tag=n.tag))
        elif n.shape == 'loft':
            rings = []
            for sid in n.props['_sections']:
                s = g.nodes[sid]; se = surf1.superellipse(int(n.props['n']), 0.5 * np.linalg.norm(s.U), 0.5 * np.linalg.norm(s.V), n.props['power'])
                eu, ev = unit(s.U), unit(s.V); rings.append(s.centre + se[:, 0:1] * eu + se[:, 1:2] * ev)
            V, F = surf1.loft(rings, samples=2, caps='both'); items.append(dict(kind='tris', V=V, F=_tri(F), tag=n.tag))
    for name, I in g.instances.items():
        if I.layer not in ('skeleton', 'detail'): continue
        for (V, F, Ml, tag) in proto_parts(g, I.proto, cache):
            M = I.matrices()
            Mall = (M[:, None] @ Ml[None]).reshape(-1, 4, 4) if len(Ml) > 1 or not np.allclose(Ml[0], np.eye(4)) else M
            cols = {k: (np.repeat(v, len(Ml)) if len(Ml) > 1 else v) for k, v in I.cols.items()}
            items.append(dict(kind='inst', V=V, F=F, M=Mall, tag=I.tag, proto=I.proto, cols=cols))
    return items
