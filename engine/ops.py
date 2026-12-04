"""Operations. Each takes (ctx, step) where step is a data dict. None of them knows what a subject is: they read element
frames, properties and fields, and write elements, relations, point sets and instance sets."""
import numpy as np
from .graph import PointSet, InstanceSet
from .expr import evaluate, is_expr

GOLDEN = 2.399963229728653


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def perp_basis(d):
    d = unit(d); a = np.where(np.abs(d[..., 0:1]) < 0.9, 1.0, 0.0) * np.array([1.0, 0, 0]) + np.where(np.abs(d[..., 0:1]) < 0.9, 0.0, 1.0) * np.array([0, 1.0, 0])
    u = unit(np.cross(d, a)); return u, np.cross(d, u)


def rotate(v, axis, ang):
    axis = unit(axis); c = np.cos(ang)[..., None]; s = np.sin(ang)[..., None]
    return v * c + np.cross(axis, v) * s + axis * (axis * v).sum(-1, keepdims=True) * (1 - c)


def frame_from_z(z, roll=None):
    z = unit(z); x, y = perp_basis(z)
    if roll is not None:
        c = np.cos(roll)[:, None]; s = np.sin(roll)[:, None]; x, y = x * c + y * s, -x * s + y * c
    return np.stack([x, y, z], -1)           # (N,3,3) columns


class Ctx:
    def __init__(self, graph, fields, rules=None, protos=None, seed=0, params=None):
        self.params = dict(params or {}); self.g = graph; self.F = fields; self.rules = rules or {}; self.scope = []; self.seed = seed; self.k = 0; self.names = {}
        if protos: self.g.protos = protos

    def rng(self, st):
        self.k += 1
        return np.random.RandomState(int(st.get('seed', self.seed * 1000 + self.k)) & 0x7FFFFFFF)

    def sync_points(self):
        self.F.points.update({k: v.pos for k, v in self.g.points.items()})

    def env(self, ids=None, pts=None, rs=None):
        if pts is not None:
            P = pts.pos
            env = dict(cx=P[:, 0], cy=P[:, 1], cz=P[:, 2], n=float(len(P)))
            env.update(pts.cols)
            for i, k in enumerate('xyz'): env['d' + k] = pts.dir[:, i]
        else:
            env = self.g.cols(ids); P = np.stack([env['cx'], env['cy'], env['cz']], 1)
        rs = rs or np.random.RandomState(0)
        env.update(self.params)
        env['field'] = lambda name: (lambda f: f if f.ndim == 1 else np.linalg.norm(f, axis=1))(self.F(name, P))
        env['rnd'] = lambda: rs.rand(len(P))
        return env

    def par(self, st, key, ids=None, default=0.0, pts=None, n=None, rs=None):
        v = st.get(key, default)
        if isinstance(v, (list, tuple)) and not is_expr(v): return np.asarray(v, float)
        N = n if n is not None else (len(pts) if pts is not None else len(ids))
        return evaluate(v, self.env(ids, pts, rs) if is_expr(v) else {}, N)

    def select(self, spec):
        g = self.g
        if spec is None: return []
        if isinstance(spec, dict) and 'ids' in spec: return list(spec['ids'])
        if spec == '$': return list(self.scope)
        if isinstance(spec, str): spec = dict(tag=spec)
        if isinstance(spec, list): return [i for s in spec for i in self.select(s)]
        tags = spec.get('tags') or ([spec['tag']] if 'tag' in spec else None)
        ids = [n.id for n in g.nodes if n.layer != 'removed' and (tags is None or n.tag in tags) and
               (('layer' not in spec) or n.layer == spec['layer']) and (('shape' not in spec) or n.shape == spec['shape'])
               and (('scope' not in spec) or n.id in set(self.scope))]
        if 'where' in spec and ids:
            m = evaluate(spec['where'], self.env(ids), len(ids)) > 0.5
            ids = [i for i, k in zip(ids, m) if k]
        if spec.get('tips') and ids:
            hc = set(n.parent for n in g.nodes if n.layer != 'removed' and n.parent >= 0); ids = [i for i in ids if i not in hc]
        if 'limit' in spec: ids = ids[:int(spec['limit'])]
        return ids


# ----------------------------------------------------------------------------------------------- Seed
def op_Seed(c, st):
    g = c.g; tag = st['tag']; layer = st.get('layer', 'skeleton'); shape = st.get('shape', 'box')
    out = []
    if 'from' in st:                                   # one child per parent, dimensions derived from the parent by expressions
        pids = c.select(st['from']); rs = c.rng(st); per = st.get('count', 1)
        if not pids: return []
        for rep in range(int(per)):
            env = c.env(pids, rs=rs); env['k'] = float(rep)
            ev = lambda key, d: evaluate(st.get(key, d), env, len(pids))
            size = [ev('sx', 1.0), ev('sy', 1.0), ev('sz', 1.0)]
            ctr = [ev('x', '=cx'), ev('y', '=cy'), ev('z', '=cz')]
            yaw = np.radians(ev('yaw', 0.0))
            if shape == 'seg':
                a_ = [ev(k_, 0.0) for k_ in ('ax', 'ay', 'az')]; b_ = [ev(k_, 0.0) for k_ in ('bx', 'by', 'bz')]
                for j, pid in enumerate(pids):
                    A_ = np.array([a_[0][j], a_[1][j], a_[2][j]]); B_ = np.array([b_[0][j], b_[1][j], b_[2][j]])
                    out.append(g.add(tag, 'seg', A_, B_ - A_, r0=st.get('r0', 0.1), r1=st.get('r1', st.get('r0', 0.1)), layer=layer, props={k: float(evaluate(v, env, len(pids))[j]) for k, v in st.get('props', {}).items()}, parent=pid, rel='contain'))
                continue
            for j, pid in enumerate(pids):
                pr = {k: float(evaluate(v, env, len(pids))[j]) for k, v in st.get('props', {}).items()}
                out.append(_box(g, tag, layer, shape, [ctr[0][j], ctr[1][j], ctr[2][j]], [size[0][j], size[1][j], size[2][j]], yaw[j], pr, pid, 'contain'))
    else:
        for it in st['items']:
            par = c.names.get(it['parent'], -1) if 'parent' in it else -1
            if shape == 'seg':
                n = g.add(tag, 'seg', it['a'], np.asarray(it['b'], float) - np.asarray(it['a'], float), r0=it.get('r0', 0.1), r1=it.get('r1', it.get('r0', 0.1)), layer=layer, props=dict(it.get('props', {})), parent=par, rel='contain' if par >= 0 else None)
            else:
                n = _box(g, tag, layer, shape, it['c'], it.get('size', [1, 1, 1]), np.radians(it.get('yaw', 0.0)), dict(it.get('props', {})), par, 'contain', corner=it.get('corner', False))
            if 'name' in it: c.names[it['name']] = n if isinstance(n, int) else n.id
            out.append(n)
    out = [o.id if hasattr(o, 'id') else o for o in out]
    if st.get('name_as'): c.names[st['name_as']] = out[0]
    return out


def _box(g, tag, layer, shape, ctr, size, yaw, props, parent, rel, corner=False):
    ctr = np.asarray(ctr, float); s = np.asarray(size, float)
    cy_, sy_ = np.cos(yaw), np.sin(yaw)
    U = np.array([cy_, sy_, 0.0]) * s[0]; V = np.array([-sy_, cy_, 0.0]) * s[1]; W = np.array([0, 0, s[2]])
    o = ctr if corner else ctr - 0.5 * (U + V + W)
    if shape == 'point': return g.add(tag, 'point', ctr, (0, 0, 0), layer=layer, props=props, parent=parent, rel=rel)
    return g.add(tag, shape, o, U, V, W, layer=layer, props=props, parent=parent, rel=rel)


# ----------------------------------------------------------------------------------------------- Split / Repeat
def _inh(n):
    return {k: v for k, v in n.props.items() if isinstance(v, (int, float)) and k not in ('expanded', 'done', 'swept', 'face', 'cell', 'cells', 'cell_u')}


def _faces(n):
    o, U, V, W = n.o, n.U, n.V, n.W
    return {'front': (o, U, W), 'right': (o + U, V, W), 'back': (o + U + V, -U, W), 'left': (o + V, -V, W),
            'top': (o + W, U, V), 'bottom': (o + V, U, -V)}


def _parts_sizes(parts, L, env_i):
    fixed = []; flo = 0
    for p in parts:
        s = p.get('size', '*')
        if s == '*': fixed.append(None); flo += 1
        elif isinstance(s, str) and s.startswith('~'): fixed.append(float(s[1:]) * L)
        else: fixed.append(float(s))
    used = sum(f for f in fixed if f is not None)
    free = max(L - used, 0.0) / max(flo, 1)
    return [free if f is None else f for f in fixed]


def op_Split(c, st):
    g = c.g; ids = c.select(st['on']); out = []; rel = st.get('rel', 'contain'); axis = st.get('axis', 'u')
    for i in ids:
        n = g.nodes[i]
        if axis == 'faces':
            F = _faces(n)
            for p in st['parts']:
                for fname in ([p['face']] if isinstance(p['face'], str) else p['face']):
                    if fname == 'sides': names = ['front', 'right', 'back', 'left']
                    else: names = [fname]
                    for fn in names:
                        o, U, V = F[fn]
                        m = g.add(p.get('tag', fn), 'panel', o, U, V, (0, 0, 0), layer=p.get('layer', n.layer), props=dict(_inh(n), **p.get('props', {}), face=['front', 'right', 'back', 'left', 'top', 'bottom'].index(fn)), parent=i, rel=rel)
                        out.append(m.id)
        else:
            vec = {'u': n.U, 'v': n.V, 'w': n.W}[axis]; L = np.linalg.norm(vec); d = vec / max(L, 1e-12)
            sizes = _parts_sizes(st['parts'], L, None); a = 0.0
            for p, sz in zip(st['parts'], sizes):
                if sz <= 1e-9: continue
                U, V, W = n.U.copy(), n.V.copy(), n.W.copy()
                if axis == 'u': U = d * sz
                elif axis == 'v': V = d * sz
                else: W = d * sz
                if n.shape == 'seg': m = g.add(p.get('tag', n.tag), 'seg', n.o + d * a, U, r0=n.r0 + (n.r1 - n.r0) * a / L, r1=n.r0 + (n.r1 - n.r0) * (a + sz) / L, layer=p.get('layer', n.layer), props=dict(_inh(n), **p.get('props', {})), parent=i, rel=rel)
                else: m = g.add(p.get('tag', n.tag), n.shape, n.o + d * a, U, V, W, layer=p.get('layer', n.layer), props=dict(_inh(n), **p.get('props', {}), cell_u=a / L), parent=i, rel=rel)
                out.append(m.id); a += sz
        g.nodes[i].props['expanded'] = 1.0
    return out


def op_Repeat(c, st):
    """Equal cells of about `size` along one or two axes (u, v, w). `size` may be an expression of the element; `vary`
    names a field whose value at each cell centre stretches that cell, so the rhythm drifts across the surface."""
    g = c.g; ids = c.select(st['on']); out = []; rs = c.rng(st)
    axes = st.get('axes', [st.get('axis', 'u')])
    for i in ids:
        n = g.nodes[i]; env = c.env([i], rs=rs)
        cells = [(n.o, n.U, n.V, n.W)]
        for ax in axes:
            szk = st['size'][ax] if isinstance(st.get('size'), dict) else st['size']
            nxt = []
            for (o, U, V, W) in cells:
                vec = {'u': U, 'v': V, 'w': W}[ax]; L = np.linalg.norm(vec); d = vec / max(L, 1e-12)
                base = float(evaluate(szk, env, 1)[0]) if is_expr(szk) else float(szk)
                if st.get('vary'):
                    amp = st.get('vary_amount', 0.3); a = 0.0; widths = []
                    while a < L - 1e-6 and len(widths) < 10000:
                        P = o + d * a
                        f = float(c.F(st['vary'], P[None])[0]); w = base * (1 + amp * f); widths.append(w); a += w
                    widths = np.array(widths) * L / np.sum(widths)
                else:
                    k = max(1, int(round(L / base))); widths = np.full(k, L / k)
                a = 0.0
                for w in widths:
                    off = d * a
                    if ax == 'u': nxt.append((o + off, d * w, V, W))
                    elif ax == 'v': nxt.append((o + off, U, d * w, W))
                    else: nxt.append((o + off, U, V, d * w))
                    a += w
            cells = nxt
        for k, (o, U, V, W) in enumerate(cells):
            m = g.add(st.get('tag', 'cell'), n.shape, o, U, V, W, layer=st.get('layer', n.layer), props=dict(_inh(n), **st.get('props', {}), cell=float(k), cells=float(len(cells))), parent=i, rel=st.get('rel', 'contain'))
            out.append(m.id)
        n.props['expanded'] = 1.0
    return out


# ----------------------------------------------------------------------------------------------- Branch
def _emit_chain(g, tag, layer, pts, rr, parent, rel0, props):
    ids = []; par = parent; rel = rel0
    for k in range(len(pts) - 1):
        n = g.add(tag, 'seg', pts[k], pts[k + 1] - pts[k], r0=rr[k], r1=rr[k + 1], layer=layer, props=dict(props), parent=par, rel=rel)
        par = n.id; rel = 'connect'; ids.append(n.id)
    return ids


def _sources(c, st):
    g = c.g
    if 'from_points' in st:
        P = g.points[st['from_points']]
        r = c.par(st, 'radius', pts=P, default=0.1)
        cols = dict(P.cols); cols['_scale'] = c.par(st, 'scale', pts=P, default=1.0)
        return P.pos.copy(), unit(P.dir), r, P.host.copy(), np.array(P.cols.get('axis_order', np.zeros(len(P)))), cols
    ids = c.select(st['from']); ns = [g.nodes[i] for i in ids]
    pos = np.array([n.end for n in ns]); d = unit(np.array([n.U for n in ns]))
    r = np.array([n.r1 for n in ns]); ao = np.array([n.props.get('axis_order', 0) for n in ns], float)
    if 'radius' in st: r = c.par(st, 'radius', ids)
    return pos, d, r, np.array(ids), ao, {'_scale': c.par(st, 'scale', ids, default=1.0)}


def op_Branch(c, st):
    mode = st.get('mode', 'recursive')
    return {'turtle': _turtle, 'recursive': _recursive, 'colonize': _colonize}[mode](c, st)


def _turtle(c, st):
    """Explicit chain: a list of steps (length, bend, bend_dir, radius, wobble) walked from each source. The sources may differ in
    direction and radius, so one list of steps yields a family. Used for trunks, ribs, any hand-specified skeleton."""
    g = c.g; rs = c.rng(st); pos, d, r, host, ao, cols = _sources(c, st)
    tag = st.get('tag', 'branch'); layer = st.get('layer', 'skeleton'); pieces = int(st.get('pieces', 6)); out = []
    for t in range(len(pos)):
        p = pos[t]; dd = d[t]; pts = [p.copy()]; rr = [r[t]]
        r_start = r[t]; seed_dir = np.array([0.0, 0.0, 1.0])
        sc_ = cols['_scale'][t]
        for s_ in st['steps']:
            u, v = perp_basis(dd)
            bdir = np.radians(s_.get('bend_dir', 0.0)) + st.get('phase', 0.0)
            axis = np.cos(bdir) * u + np.sin(bdir) * v
            ang_tot = np.radians(s_.get('bend', 0.0)); sink = s_.get('sink', 0.0)      # sink: downward pull per piece (roots)
            for k in range(pieces):
                if sink > 0: dd = unit(dd + np.array([0.0, 0.0, -sink]))
                elif sink < 0: dd = unit(np.array([dd[0], dd[1], min(0.0, dd[2] - sink)]) + 1e-9)     # negative sink = level out toward horizontal, never past it
                dd = unit(rotate(dd, np.cross(axis, dd) if False else np.cross(dd, axis), np.array(ang_tot / pieces)) + s_.get('wobble', 0.0) * rs.randn(3))
                p = p + dd * s_['length'] * sc_ / pieces
                if 'floor' in s_ and p[2] < s_['floor']:          # a step with a floor slides along it: the chain never goes lower and levels out
                    p = p.copy(); p[2] = s_['floor']; dd = unit(np.array([dd[0], dd[1], max(dd[2], 0.0)]))
                pts.append(p.copy())
            rr += list(np.linspace(rr[-1], (r_start * s_['radius_frac']) if 'radius_frac' in s_ else s_.get('radius', rr[-1]), pieces + 1)[1:])
        props = dict(axis_order=float(ao[t] + (1 if host[t] >= 0 and st.get('bump', True) else 0)), order=0.0)
        if 'from_points' in st:
            for k_, v_ in cols.items():
                if not k_.startswith('_'): props[k_] = float(v_[t])
        out += _emit_chain(g, tag, layer, np.array(pts), rr, int(host[t]), 'branch' if host[t] >= 0 else None, props)
    return out


def _recursive(c, st):
    g = c.g; rs = c.rng(st); pos, d, r, host, ao, cols = _sources(c, st)
    tag = st.get('tag', 'branch'); layer = st.get('layer', 'skeleton'); out = []
    gens = int(st.get('generations', 12)); pieces = int(st.get('pieces', 4)); forks = int(st.get('forks', 2)); lat = int(st.get('laterals', 1))
    fa = np.radians(st.get('fork_angle', 45.0)); la = np.radians(st.get('lateral_angle', 60.0)); share = st.get('share', 0.7)
    minr = st.get('min_radius', 0.01); cap = int(st.get('max_members', 5000)); curv = st.get('curvature', 0.1); grav = st.get('gravity', 0.0)
    seek = st.get('seek'); seek_w = st.get('seek_weight', 0.1); jit = st.get('jitter', 0.15); contain = st.get('contain')
    taper = st.get('taper', 0.8); order0 = float(st.get('order0', 0))
    Ls = st['length'] if isinstance(st['length'], list) else None
    tips = [dict(p=pos[i], d=d[i], r=r[i], par=int(host[i]), rel='branch' if host[i] >= 0 else None, g=0, ao=float(ao[i] + 1)) for i in range(len(pos))]
    start = len(g.nodes); gold = rs.rand() * 6.28
    for gen in range(gens):
        tips = [t for t in tips if t['r'] >= minr]
        if not tips or len(g.nodes) - start >= cap: break
        T = len(tips)
        P = np.array([t['p'] for t in tips]); D = np.array([t['d'] for t in tips]); R = np.array([t['r'] for t in tips])
        L = (Ls[min(gen, len(Ls) - 1)] if Ls else st['length'] * st.get('length_share', 0.75) ** gen) * (1 + 0.25 * (rs.rand(T) - 0.5))
        L = np.maximum(L, 1e-3); step = L / pieces
        paths = [P.copy()]; alive = np.ones(T, bool); stop_at = np.full(T, pieces)
        for k in range(pieces):
            nd = D + curv * rs.randn(T, 3) * (1 + 0.0) + np.array([0, 0, -grav])
            if seek: nd = nd + seek_w * unit(c.F(seek, P))
            D = unit(nd); P = P + D * step[:, None]
            if contain:
                out_ = c.F(contain, P) < 0; newly = alive & out_; stop_at[newly] = k + 1; alive &= ~out_
            paths.append(P.copy())
        paths = np.stack(paths, 1)          # T, pieces+1, 3
        radii = R[:, None] * np.linspace(1.0, taper, pieces + 1)[None]
        child = []
        for ti in range(T):
            n_use = stop_at[ti]
            if n_use < 1: continue
            if len(g.nodes) - start >= cap: break
            ids = _emit_chain(g, tag, layer, paths[ti, :n_use + 1], radii[ti, :n_use + 1], tips[ti]['par'], tips[ti]['rel'],
                              dict(order=float(gen + order0), axis_order=tips[ti]['ao']))
            if not ids or n_use < pieces: continue            # a chain that hit the boundary does not fork
            end = paths[ti, n_use]; dd = unit(end - paths[ti, n_use - 1]); re = radii[ti, n_use]
            u, v = perp_basis(dd)
            for k in range(forks):
                az = gold + GOLDEN * (k + gen) + jit * rs.randn() * 3
                ax = np.cos(az) * u + np.sin(az) * v
                ang = fa * (0.35 if k == 0 and st.get('continue', True) else 1.0) * (1 + jit * rs.randn())
                nd = rotate(dd, np.cross(dd, ax), np.array(ang))
                child.append(dict(p=end, d=nd, r=re * share, par=ids[-1], rel='connect' if (k == 0 and st.get('continue', True)) else 'branch', g=gen + 1,
                                  ao=tips[ti]['ao'] + (0 if (k == 0 and st.get('continue', True)) else 1)))
            for k in range(lat):
                j = rs.randint(1, max(2, n_use)); j = min(j, n_use) - 1
                pj = paths[ti, j + 1]; dj = unit(paths[ti, j + 1] - paths[ti, j]); u2, v2 = perp_basis(dj)
                az = gold + 1.7 * k + rs.rand() * 6.28; ax = np.cos(az) * u2 + np.sin(az) * v2
                nd = rotate(dj, np.cross(dj, ax), np.array(la * (1 + jit * rs.randn())))
                child.append(dict(p=pj, d=nd, r=radii[ti, j + 1] * share * 0.8, par=ids[j], rel='branch', g=gen + 1, ao=tips[ti]['ao'] + 1))
        tips = child
    out = list(range(start, len(g.nodes)))
    return out


def _colonize(c, st):
    """Space colonisation: attractor points pull the nearest growing node; nodes advance a step toward the mean pull. The tree
    is the shape the attractor cloud (a density field sampled by Distribute) asks for."""
    from scipy.spatial import cKDTree
    g = c.g; rs = c.rng(st); pos, d, r, host, ao, cols = _sources(c, st)
    A = g.points[st['attractors']].pos.copy(); alive = np.ones(len(A), bool)
    tag = st.get('tag', 'branch'); layer = st.get('layer', 'skeleton')
    step = st.get('step', 0.3); infl = st.get('influence', 3.0); kill = st.get('kill', 0.9); iters = int(st.get('iterations', 300)); bias = st.get('bias', 0.0)
    biasv = np.asarray(st.get('bias_dir', (0, 0, 1)), float); cap = int(st.get('max_members', 20000)); tr = st.get('tropism')
    N_pos = [p for p in pos]; N_id = [int(h) for h in host]; N_ao = list(ao); N_dir = list(d); N_kids = [0] * len(pos)
    first = len(g.nodes); start_n = len(pos)
    # roots are existing elements: new elements hang from them
    for it in range(iters):
        if not alive.any() or len(g.nodes) - first >= cap: break
        T = cKDTree(np.array(N_pos)); idx = np.where(alive)[0]
        dist, near = T.query(A[idx], distance_upper_bound=infl)
        ok = np.isfinite(dist)
        if not ok.any(): break
        acc = {}
        for a_i, nn in zip(idx[ok], near[ok]):
            v = A[a_i] - N_pos[nn]; acc.setdefault(nn, []).append(v / max(np.linalg.norm(v), 1e-9))
        for nn, vs in acc.items():
            dv = unit(np.mean(vs, 0) + bias * biasv)
            if tr: dv = unit(dv + 0.3 * unit(c.F(tr, N_pos[nn][None]))[0])
            dv = unit(dv * 0.8 + N_dir[nn] * 0.4 + 0.02 * rs.randn(3))
            p = N_pos[nn] + dv * step
            ci = N_id[nn]
            rel = 'connect' if N_kids[nn] == 0 else 'branch'
            parent_node = g.nodes[ci] if ci >= 0 else None
            n = g.add(tag, 'seg', N_pos[nn], p - N_pos[nn], r0=st.get('r_tip', 0.02), r1=st.get('r_tip', 0.02), layer=layer,
                      props=dict(axis_order=float(N_ao[nn] + (0 if rel == 'connect' else 1)), order=0.0), parent=ci, rel=rel if ci >= 0 else None)
            N_kids[nn] += 1; N_pos.append(p); N_id.append(n.id); N_ao.append(N_ao[nn] + (0 if rel == 'connect' else 1)); N_dir.append(dv); N_kids.append(0)
        Tn = cKDTree(np.array(N_pos)); dk, _ = Tn.query(A[alive]); k_ids = np.where(alive)[0]
        alive[k_ids[dk < kill]] = False
    return list(range(first, len(g.nodes)))


# ----------------------------------------------------------------------------------------------- Measure
def op_Measure(c, st):
    """Order and size properties from the topology: depth, tips, height, strahler, axis_order, and pipe-model radii
    (a stem carries the cross-section of the tips above it)."""
    g = c.g; ids = c.select(st['on']); S = set(ids); n = len(g.nodes)
    par = g.parents()
    children = [[] for _ in range(n)]
    for i in ids:
        if par[i] >= 0 and par[i] in S: children[par[i]].append(i)
    relmap = {b: r for a, b, r in g.edges if r in ('connect', 'branch') and b in S}
    order = sorted(ids)                                  # parents are created before children
    depth = {}; tips = {}; strahler = {}; height = {}; sub = {}
    for i in order: depth[i] = depth.get(par[i], -1) + 1 if par[i] in S else 0
    for i in reversed(order):
        ch = children[i]
        tips[i] = 1 if not ch else sum(tips[k] for k in ch)
        sub[i] = 1 + sum(sub[k] for k in ch)
        height[i] = 0 if not ch else 1 + max(height[k] for k in ch)
        if not ch: strahler[i] = 1
        else:
            ss = sorted((strahler[k] for k in ch), reverse=True)
            strahler[i] = ss[0] + 1 if len(ss) > 1 and ss[0] == ss[1] else ss[0]
    e = st.get('exponent', 2.2); rt = st.get('r_tip', 0.02); pipe = st.get('pipe', True)
    for i in ids:
        nd = g.nodes[i]
        nd.props.update(depth=float(depth[i]), tips=float(tips[i]), height=float(height[i]), strahler=float(strahler[i]), subtree=float(sub[i]),
                        tip_share=float(tips[i]) / max(1.0, max(tips.values())))
    if pipe:
        for i in ids:
            nd = g.nodes[i]; r_here = rt * (tips[i] ** (1.0 / e)) * st.get('scale', 1.0)
            cont = [k for k in children[i] if relmap.get(k) == 'connect']
            r_next = rt * (tips[cont[0]] ** (1.0 / e)) * st.get('scale', 1.0) if cont else rt * st.get('scale', 1.0)
            nd.r0 = max(r_here, rt); nd.r1 = max(r_next if cont else r_here * st.get('tip_taper', 0.7), rt)
    return ids


# ----------------------------------------------------------------------------------------------- Distribute
def op_Distribute(c, st):
    g = c.g; rs = c.rng(st); mode = st.get('mode', 'along'); name = st['into']
    pos = []; dirs = []; host = []; cols = {}
    def addcol(k, arr): cols.setdefault(k, []).append(np.asarray(arr, float))
    if mode == 'volume':
        lo = np.asarray(st['bounds'][0], float); hi = np.asarray(st['bounds'][1], float); want = int(st['count'])
        got = 0; chunks = []
        for _ in range(60):
            Q = lo + rs.rand(want * 3, 3) * (hi - lo)
            f = c.F(st['field'], Q); f = f if f.ndim == 1 else np.linalg.norm(f, axis=1)
            thr = st.get('threshold', 0.0)
            ok = f > thr
            if st.get('density_power') is not None: ok &= rs.rand(len(Q)) < np.clip((f - thr) / max(1 - thr, 1e-9), 0, 1) ** st['density_power']
            chunks.append(Q[ok]); got += ok.sum()
            if got >= want: break
        Q = np.vstack(chunks)[:want]
        P = PointSet(st.get('tag', name), Q, dirs=unit(rs.randn(len(Q), 3)) , host=None, layer=st.get('layer', 'detail'))
        g.points[name] = P; c.sync_points(); return len(Q)
    ids = c.select(st['on']); N = len(ids)
    if N == 0:
        g.points[name] = PointSet(st.get('tag', name), np.zeros((0, 3))); c.sync_points(); return 0
    env = c.env(ids, rs=rs)
    cnt = c.par(st, 'count', ids, default=0.0, rs=rs) if 'count' in st else None
    dens = c.par(st, 'density', ids, default=0.0, rs=rs) if 'density' in st else None
    tr = st.get('t_range', [0.0, 1.0]); inherit = st.get('inherit', []); sp = np.radians(st.get('spread', 0.0))
    for j, i in enumerate(ids):
        nd = g.nodes[i]
        if mode == 'along':
            if nd.shape == 'sweep':
                path = nd.props['_path']; rad = nd.props['_radii']; seglen = np.linalg.norm(np.diff(path, axis=0), axis=1); cum = np.r_[0, np.cumsum(seglen)]; L = cum[-1]
            else: L = np.linalg.norm(nd.U)
            k = int(round(cnt[j])) if cnt is not None else int(rs.poisson(max(dens[j] * L, 0)))
            if k <= 0: continue
            t = np.sort(tr[0] + (tr[1] - tr[0]) * ((np.arange(k) + rs.rand(k) * st.get('jitter', 1.0)) / k))
            if nd.shape == 'sweep':
                s_ = t * L; ii = np.clip(np.searchsorted(cum, s_, side='right') - 1, 0, len(seglen) - 1); f = ((s_ - cum[ii]) / np.maximum(seglen[ii], 1e-12))[:, None]
                base = path[ii] * (1 - f) + path[ii + 1] * f; ax_all = unit(path[ii + 1] - path[ii]); r = np.interp(t, np.linspace(0, 1, len(rad)), rad)
            else:
                base = nd.o + nd.U[None] * t[:, None]; ax_all = np.tile(unit(nd.U), (k, 1)); r = nd.r0 + (nd.r1 - nd.r0) * t
            if st.get('phyllotaxis'): az = GOLDEN * np.arange(k) + st.get('azimuth0', 0.0) + (i * 0.37)
            else: az = rs.rand(k) * 6.28318
            u, v = perp_basis(ax_all)
            radial = np.cos(az)[:, None] * u + np.sin(az)[:, None] * v
            lean = np.radians(st.get('lean', 60.0))
            dr = unit(radial * np.sin(lean) + ax_all * np.cos(lean)) if st.get('dir', 'radial') == 'radial' else ax_all.copy()
            if sp > 0: dr = unit(dr + sp * rs.randn(k, 3))
            P = base + radial * (r[:, None] * st.get('surface', 0.0))
            tt = t
        elif mode == 'surface':
            area = np.linalg.norm(np.cross(nd.U, nd.V)); k = int(round(cnt[j])) if cnt is not None else int(rs.poisson(max(dens[j] * area, 0)))
            if k <= 0: continue
            a, b = rs.rand(k), rs.rand(k); nrm = unit(np.cross(nd.U, nd.V))
            P = nd.o + a[:, None] * nd.U + b[:, None] * nd.V; dr = np.tile(nrm, (k, 1)); tt = a
            if sp > 0: dr = unit(dr + sp * rs.randn(k, 3))
        elif mode == 'edge':     # one point per element at (at_u, at_v) of its frame, facing its normal
            au = evaluate(st.get('at_u', 0.0), c.env([i]), 1)[0]; av = evaluate(st.get('at_v', 0.5), c.env([i]), 1)[0]
            P = (nd.o + au * nd.U + av * nd.V)[None]; nrm = unit(np.cross(nd.U, nd.V)) if nd.shape == 'panel' else unit(nd.W)
            dr = nrm[None]; tt = np.array([au]); k = 1
        elif mode == 'grid':     # regular points over a panel/box face: step_u, step_v (numbers or expressions), centred in cells
            su = float(evaluate(st.get('step_u', 1.0), c.env([i]), 1)[0]) if is_expr(st.get('step_u', 1.0)) else float(st.get('step_u', 1.0))
            sv = float(evaluate(st.get('step_v', 1.0), c.env([i]), 1)[0]) if is_expr(st.get('step_v', 1.0)) else float(st.get('step_v', 1.0))
            lu, lv = np.linalg.norm(nd.U), np.linalg.norm(nd.V)
            nu = max(1, int(round(lu / su))) if su > 0 else 1; nv = max(1, int(round(lv / sv))) if sv > 0 else 1
            off = st.get('align', 'centre'); ou = 0.5 if off == 'centre' else 0.0
            iu, iv = np.meshgrid(np.arange(nu + (1 if off == 'edge' else 0)), np.arange(nv + (1 if st.get('edge_v', False) else 0)), indexing='ij')
            a = ((iu.ravel() + ou) / nu); b = ((iv.ravel() + (0.5 if not st.get('edge_v', False) else 0.0)) / nv)
            k = len(a); nrm = unit(np.cross(nd.U, nd.V)) if nd.shape == 'panel' else unit(nd.W)
            P = nd.o + a[:, None] * nd.U + b[:, None] * nd.V; dr = np.tile(nrm, (k, 1)); tt = a
            if st.get('thin', 0.0): keep = rs.rand(k) > st['thin']; P, dr, a, b, tt = P[keep], dr[keep], a[keep], b[keep], tt[keep]; k = len(P)
        else: raise ValueError('Distribute mode ' + mode)
        k = len(P)
        pos.append(P); dirs.append(dr); host.append(np.full(k, i))
        addcol('t', tt)
        addcol('hu', np.full(k, np.linalg.norm(nd.U))); addcol('hv', np.full(k, np.linalg.norm(nd.V))); addcol('hw', np.full(k, np.linalg.norm(nd.W)))
        addcol('hr', np.full(k, nd.r1 if nd.shape == 'seg' else 0.0)); addcol('axis_order', np.full(k, nd.props.get('axis_order', 0.0)))
        for key in inherit: addcol(key, np.full(k, nd.props.get(key, 0.0)))
        addcol('k', np.arange(k)); addcol('rand', rs.rand(k))
        for a_, vec in zip('xyz', unit(nd.U)): addcol('u' + a_, np.full(k, vec))
        for a_, vec in zip('xyz', unit(nd.V) if np.linalg.norm(nd.V) > 0 else unit(nd.W)): addcol('v' + a_, np.full(k, vec))
    if not pos:
        g.points[name] = PointSet(st.get('tag', name), np.zeros((0, 3))); c.sync_points(); return 0
    cc = {k: np.concatenate(v) for k, v in cols.items()}
    P = PointSet(st.get('tag', name), np.vstack(pos), np.vstack(dirs), np.concatenate(host), cc, layer=st.get('layer', 'detail'))
    if 'dir_expr' in st:
        e_ = c.env(pts=P, rs=rs); P.dir = unit(np.stack([evaluate(x, e_, len(P)) for x in st['dir_expr']], 1))
    if 'where' in st:
        m = evaluate(st['where'], c.env(pts=P, rs=rs), len(P)) > 0.5
        P = PointSet(P.tag, P.pos[m], P.dir[m], P.host[m], {k: v[m] for k, v in P.cols.items()}, P.layer)
    if 'weight_field' in st:
        w = c.F(st['weight_field'], P.pos); w = np.clip(w, 0, 1); m = rs.rand(len(P)) < w
        P = PointSet(P.tag, P.pos[m], P.dir[m], P.host[m], {k: v[m] for k, v in P.cols.items()}, P.layer)
    g.points[name] = P
    for h in np.unique(P.host):
        if h >= 0 and st.get('relate', False): g.relate(h, h, 'attach')
    c.sync_points()
    return len(P)


# ----------------------------------------------------------------------------------------------- Instance
def op_Instance(c, st):
    g = c.g; rs = c.rng(st); P = g.points[st['points']]; N = len(P)
    if N == 0: return 0
    env = c.env(pts=P, rs=rs)
    sc = st.get('scale', 1.0)
    if isinstance(sc, list) and len(sc) == 3: S = np.stack([evaluate(s_, env, N) for s_ in sc], 1)
    else: S = np.tile(evaluate(sc, env, N)[:, None], (1, 3))
    S = S * (1 + st.get('scale_jitter', 0.0) * (rs.rand(N, 1) - 0.5) * 2)
    orient = st.get('orient', 'dir')
    if orient == 'dir': Z = P.dir
    elif orient == 'up': Z = np.tile((0, 0, 1.0), (N, 1))
    elif orient.startswith('field:'):
        f = c.F(orient[6:], P.pos); Z = f
    else: raise ValueError(orient)
    roll = rs.rand(N) * 6.28318 if st.get('spin', 'random') == 'random' else np.full(N, np.radians(float(st.get('spin', 0.0))))
    if st.get('tilt', 0.0):
        Z = unit(Z + st['tilt'] * rs.randn(N, 3))
    R = frame_from_z(Z, roll)
    if st.get('align_x') == 'host_u':           # x along the host's U, y completes the frame: a fin stays vertical, a band horizontal
        x = unit(np.stack([P.cols['ux'], P.cols['uy'], P.cols['uz']], 1)); z = unit(Z); x = unit(x - z * (x * z).sum(1, keepdims=True)); R = np.stack([x, np.cross(z, x), z], -1)
    pos = P.pos + evaluate(st.get('lift', 0.0), env, N)[:, None] * unit(Z)
    cols = dict(P.cols)
    lay = P.layer if 'layer' not in st else st['layer']
    if isinstance(st['proto'], list):        # one proto per variant; the variant index comes from core/vary1.assign_variants
        vs = st['variant']; K = len(st['proto'])
        by = evaluate(vs['by'], env, N) if 'by' in vs else None
        import importlib.util, os
        sp = importlib.util.spec_from_file_location('vary1_core', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core', 'vary1.py'))
        v1 = importlib.util.module_from_spec(sp); sp.loader.exec_module(v1)
        A = v1.assign_variants(P.pos, K, by=by, weights=vs.get('weights'), zone=vs.get('zone', 0.0), mix=vs.get('mix', 1.0), seed=vs.get('seed', 0))
        idx = np.asarray(A.index, int)
        g.reports.append(dict(constraint='variants', source='vary1.assign_variants', points=st['points'], checked=N, ok=bool(A.ok), message=A.message(), counts=np.bincount(idx, minlength=K).tolist()))
        for k in range(K):
            m = idx == k
            I = InstanceSet(st.get('tag', st['into']), st['proto'][k], pos[m], R[m], S[m], P.host[m], {a: b[m] for a, b in cols.items()}, layer=lay)
            I.cols['variant'] = np.full(int(m.sum()), float(k))
            if 'tint' in st: I.cols['tint'] = evaluate(st['tint'], env, N)[m]
            g.instances['%s_v%d' % (st['into'], k)] = I
        return N
    I = InstanceSet(st.get('tag', st['into']), st['proto'], pos, R, S, P.host, cols, layer=lay)
    if 'tint' in st: I.cols['tint'] = evaluate(st['tint'], env, N)
    g.instances[st['into']] = I
    return N


# ----------------------------------------------------------------------------------------------- Connect / Attach
def _anchor(n, how):
    if how == 'end': return n.end
    if how == 'start': return n.o
    if how == 'bottom': return n.o + 0.5 * (n.U + n.V)
    if how == 'top': return n.o + 0.5 * (n.U + n.V) + n.W
    return n.centre


def op_Connect(c, st):
    from scipy.spatial import cKDTree
    g = c.g; mode = st.get('mode', 'nearest'); A = c.select(st['a']); tag = st.get('tag', 'link'); layer = st.get('layer', 'skeleton')
    rel = st.get('rel', 'connect'); r0 = st.get('radius', 0.1); out = []; rs = c.rng(st)
    def link(p, q, a, b, **pr):
        if np.linalg.norm(q - p) < 1e-6: return
        if st.get('as') == 'box':
            Uv = q - p; hz = unit(np.array([0, 0, 1.0])); side = unit(np.cross(Uv, hz)) * st.get('width', 4.0)
            n = g.add(tag, 'box', p - side / 2 - hz[0] * 0 - np.array([0, 0, st.get('height', 4.0) / 2]), Uv, side, np.array([0, 0, st.get('height', 4.0)]), layer=layer, props=dict(st.get('props', {}), **pr), parent=a, rel=rel)
            if b is not None and b >= 0: g.relate(n.id, b, rel)
            out.append(n.id); return
        n = g.add(tag, 'seg', p, q - p, r0=r0, r1=st.get('radius_end', r0), layer=layer, props=dict(st.get('props', {}), **pr), parent=a, rel=rel)
        if b is not None and b >= 0: g.relate(n.id, b, rel)
        out.append(n.id)
    if mode == 'drop':       # a support from each element down to a datum plane z = `to`
        z0 = float(st.get('to', 0.0))
        for a in A:
            n = g.nodes[a]
            for corner in st.get('at', ['centre']):
                if corner == 'centre': p = n.o + 0.5 * (n.U + n.V)
                elif corner == 'o': p = n.o.copy()
                else:
                    fu, fv = {'sw': (0.08, 0.08), 'se': (0.92, 0.08), 'nw': (0.08, 0.92), 'ne': (0.92, 0.92)}[corner]; p = n.o + fu * n.U + fv * n.V
                link(np.array([p[0], p[1], z0]), p, a, None)
        return out
    if mode == 'diagonals':   # both diagonals of each cell, in its (U,V) plane; or edges
        for a in A:
            n = g.nodes[a]
            link(n.o, n.o + n.U + n.V, a, None); link(n.o + n.U, n.o + n.V, a, None)
        return out
    if mode == 'edges':
        for a in A:
            n = g.nodes[a]
            for p, q in ((n.o, n.o + n.U), (n.o + n.V, n.o + n.U + n.V), (n.o, n.o + n.V), (n.o + n.U, n.o + n.U + n.V)): link(p, q, a, None)
        return out
    B = c.select(st['b'])
    if not A or not B: return out
    pa = np.array([_anchor(g.nodes[a], st.get('a_at', 'centre')) for a in A]); pb = np.array([_anchor(g.nodes[b], st.get('b_at', 'centre')) for b in B])
    if mode == 'pair':
        for k in range(min(len(A), len(B))): link(pa[k], pb[k], A[k], B[k])
    else:
        T = cKDTree(pb); kk = int(st.get('k', 1)); d, ix = T.query(pa, k=kk, distance_upper_bound=st.get('max_dist', np.inf))
        d = np.atleast_2d(d.T).T if kk == 1 else d; ix = np.atleast_2d(ix.T).T if kk == 1 else ix
        for a_i in range(len(A)):
            for j in range(kk):
                if np.isfinite(d[a_i, j]): link(pa[a_i], pb[ix[a_i, j]], A[a_i], B[ix[a_i, j]])
    return out


def op_Attach(c, st):
    from scipy.spatial import cKDTree
    g = c.g; ch = c.select(st['child']); to = c.select(st['to'])
    if not ch or not to: return []
    pt = np.array([_anchor(g.nodes[t], 'centre') for t in to]); T = cKDTree(pt)
    for i in ch:
        n = g.nodes[i]; d, k = T.query(n.centre); h = g.nodes[to[k]]
        if st.get('snap') == 'axis' and h.shape == 'seg':
            L2 = h.U @ h.U; t = np.clip(((n.o - h.o) @ h.U) / max(L2, 1e-12), 0, 1); n.o = h.o + h.U * t
        elif st.get('snap') == 'face' and h.shape in ('box', 'panel'):
            nrm = unit(np.cross(h.U, h.V)) if h.shape == 'panel' else unit(h.W)
            n.o = n.o - nrm * ((n.o - h.o) @ nrm) + nrm * st.get('gap', 0.0)
        n.parent = h.id if n.parent < 0 else n.parent
        g.relate(h.id, i, 'attach')
    return ch


# ----------------------------------------------------------------------------------------------- Sweep / Loft
def op_Sweep(c, st):
    """Group connected elements into chains and replace their many pieces by one sweep element: a path, a section and a
    radius profile. Thousands of segments become hundreds of sweeps, each realised as one mesh."""
    g = c.g; ids = c.select(st['on']); S = set(ids); tag = st.get('tag', 'sweep'); out = []
    kids = {}
    relmap = {b: r for a, b, r in g.edges if r == 'connect'}
    for i in ids:
        p = g.nodes[i].parent
        if p in S and relmap.get(i) == 'connect': kids.setdefault(p, []).append(i)
    heads = [i for i in ids if not (g.nodes[i].parent in S and relmap.get(i) == 'connect')]
    for h in heads:
        chain = [h]
        while kids.get(chain[-1]): chain.append(kids[chain[-1]][0])
        if len(chain) < st.get('min_len', 1): continue
        pts = [g.nodes[chain[0]].o] + [g.nodes[k].end for k in chain]
        rr = [g.nodes[chain[0]].r0] + [g.nodes[k].r1 for k in chain]
        n = g.add(tag, 'sweep', pts[0], pts[-1] - pts[0], r0=rr[0], r1=rr[-1], layer=st.get('layer', g.nodes[h].layer), props=dict(g.nodes[h].props), parent=g.nodes[h].parent)
        n.props['_path'] = np.array(pts); n.props['_radii'] = np.array(rr); n.props['section'] = st.get('section', 'circle'); n.props['sides'] = float(st.get('sides', 6))
        if 'facet' in st: n.props['facet'] = float(st['facet']); n.props['max_sides'] = float(st.get('max_sides', 96))
        n.props['members'] = float(len(chain))
        for k in chain: g.nodes[k].props['swept'] = float(n.id); g.nodes[k].layer = 'swept'
        g.relate(g.nodes[h].parent if g.nodes[h].parent >= 0 else n.id, n.id, 'branch') if g.nodes[h].parent >= 0 else None
        out.append(n.id)
    return out


def op_Loft(c, st):
    """Skin a surface through section elements ordered along an axis: each section is the superellipse inscribed in its (U,V) frame."""
    g = c.g; ids = c.select(st['sections'])
    ids = sorted(ids, key=lambda i: float(c.env([i])[st.get('order_by', 'cz')][0]))
    if len(ids) < 2: return []
    n = g.add(st.get('tag', 'loft'), 'loft', g.nodes[ids[0]].centre, g.nodes[ids[-1]].centre - g.nodes[ids[0]].centre, layer=st.get('layer', 'skeleton'), props=dict(st.get('props', {})))
    n.props['_sections'] = ids; n.props['power'] = float(st.get('power', 2.0)); n.props['n'] = float(st.get('n', 24))
    for i in ids: g.relate(n.id, i, 'contain')
    return [n.id]


# ----------------------------------------------------------------------------------------------- Field / Set / Constraint / Optimize
def op_Field(c, st):
    c.F.define(st['name'], st['spec']); c.sync_points(); return st['name']


def op_Set(c, st):
    """Write properties or geometry derived from expressions: this is how a child's size comes from its parent."""
    g = c.g; ids = c.select(st['on']); rs = c.rng(st)
    if not ids: return []
    env = c.env(ids, rs=rs)
    for k, v in st.get('props', {}).items():
        val = evaluate(v, env, len(ids))
        for i, x in zip(ids, val): g.nodes[i].props[k] = float(x)
    if 'layer' in st:
        for i in ids: g.nodes[i].layer = st['layer']
    if 'tag' in st:
        for i in ids: g.nodes[i].tag = st['tag']
    for key in ('r0', 'r1'):
        if key in st:
            val = evaluate(st[key], env, len(ids))
            for i, x in zip(ids, val): setattr(g.nodes[i], key, float(x))
    return ids


def _c1():
    import os, sys
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core')
    if root not in sys.path: sys.path.insert(0, root)
    import importlib.util
    sp = importlib.util.spec_from_file_location('constrain1_core', os.path.join(root, 'constrain1.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def _constrain1_points(c, st):
    """Constraints on a point set, solved by core/constrain1.py; its report entries go into g.reports unchanged, with the
    ids of the points that failed (point-set index, host element id)."""
    g = c.g; ps = g.points[st['points']]; k1 = _c1(); P0 = ps.pos.copy(); kind = st['kind']
    if kind == 'spacing': res = k1.min_distance(P0, st['r'], iters=st.get('iters', 60), seed=st.get('seed', 0), origin=P0 if 'max_move' in st else None, max_move=st.get('max_move'))
    elif kind == 'inside_field':
        res = k1.inside(P0, lambda P: -c.F(st['field'], np.asarray(P, float)), margin=st.get('margin', 0.0), origin=P0 if 'max_move' in st else None, max_move=st.get('max_move'))
    else: raise ValueError('unknown point constraint ' + kind)
    newp = np.asarray(res.points, float)
    moved = np.linalg.norm(newp - P0, axis=1)
    if st.get('apply', True): ps.pos = newp      # apply:false = check only, the report still names every point it would move
    fails = [dict(r) for r in res.report if not r.get('ok', True)]
    g.reports.append(dict(constraint=kind, source='constrain1', points=st['points'], checked=len(P0), moved=int((moved > 1e-9).sum()),
                          max_move=float(moved.max()) if len(moved) else 0.0, ok=bool(res.ok), constrain1_report=[dict(r) for r in res.report],
                          message=res.message(), failed_points=[int(i) for i in np.where(moved > st.get('warn_move', 1e9))[0][:50]],
                          failed_hosts=[int(ps.host[i]) for i in np.where(moved > st.get('warn_move', 1e9))[0][:50]]))
    return list(range(len(P0)))


def op_Constraint(c, st):
    if 'points' in st: return _constrain1_points(c, st)
    g = c.g; kind = st['kind']; ids = c.select(st['on'])
    if kind == 'contain':          # every selected element lies inside a field's region; others are clamped back, tagged or removed
        P = np.array([g.nodes[i].end if g.nodes[i].shape == 'seg' else g.nodes[i].centre for i in ids]); f = c.F(st['field'], P)
        bad = [i for i, v in zip(ids, f) if v < 0]
        g.reports.append(dict(constraint='contain', field=st['field'], checked=len(ids), failed=len(bad), failed_ids=bad[:50], worst=float(f.min()) if len(f) else 0.0, action=st.get('action', 'remove')))
        act = st.get('action', 'remove')
        for i in bad:
            if act == 'remove': g.nodes[i].layer = 'removed'
            elif act == 'tag': g.nodes[i].tag = st['tag']
        return bad
    if kind == 'prune_tips':       # delete thin terminal elements that stick out of a region, repeatedly
        S = set(ids); removed = 0
        for _ in range(st.get('rounds', 4)):
            has_child = set(n.parent for n in g.nodes if n.layer != 'removed' and n.parent >= 0)
            cand = [i for i in ids if g.nodes[i].layer != 'removed' and i not in has_child and g.nodes[i].r1 <= st.get('max_radius', 0.09)]
            if not cand: break
            P = np.array([g.nodes[i].end for i in cand]); f = c.F(st['field'], P)
            for i, v in zip(cand, f):
                if v < 0: g.nodes[i].layer = 'removed'; removed += 1
        g.reports.append(dict(constraint='prune_tips', field=st['field'], checked=len(ids), failed=removed, failed_ids=[i for i in ids if g.nodes[i].layer == 'removed'][:200], action='removed thin tips outside region'))
        return removed
    if kind == 'connected':        # relation check: every element reaches a root through parents; raises when one floats
        roots = 0; bad = []
        live = set(ids)
        for i in ids:
            j = i; guard = 0
            while g.nodes[j].parent >= 0 and g.nodes[j].parent in live and guard < 100000: j = g.nodes[j].parent; guard += 1
            if g.nodes[j].parent >= 0 and g.nodes[j].layer != 'removed' and g.nodes[g.nodes[j].parent].layer == 'removed': bad.append(i)
            if g.nodes[j].parent < 0: roots += 1
        g.reports.append(dict(constraint='connected', checked=len(ids), roots=roots, failed=len(bad), failed_ids=bad[:50]))
        if bad: raise AssertionError('%d elements hang from removed parents' % len(bad))
        if roots > st.get('max_roots', 10 ** 9): raise AssertionError('%d roots > %d' % (roots, st['max_roots']))
        return roots
    if kind == 'align':            # turn each element's axis toward a direction field (or its parent's axis), record an align relation
        for i in ids:
            n = g.nodes[i]; d = c.F(st['field'], n.centre[None])[0]
            L = np.linalg.norm(n.U); k = st.get('strength', 1.0)
            n.U = unit((1 - k) * n.U / max(L, 1e-12) + k * unit(d)) * L
            if n.parent >= 0: g.relate(n.parent, i, 'align')
        return ids
    if kind == 'snap':             # datum: quantise element origins to a grid step on chosen axes
        step = st['step']
        for i in ids:
            n = g.nodes[i]
            for ax in st.get('axes', [0, 1, 2]): n.o[ax] = np.round(n.o[ax] / step) * step
        return ids
    if kind == 'support':          # every element above `ground` needs a support relation; report (or add) the missing ones
        sup = set(b for a, b, r in g.edges if r == 'support') | set(a for a, b, r in g.edges if r == 'support')
        miss = [i for i in ids if g.nodes[i].o[2] > st.get('ground', 0.5) + 1e-6 and i not in sup]
        g.reports.append(dict(constraint='support', checked=len(ids), failed=len(miss), failed_ids=miss[:50], fixed=bool(st.get('fix'))))
        if st.get('fix'):
            op_Connect(c, dict(mode='drop', a=dict(ids=miss), rel='support', tag=st.get('tag', 'column'), radius=st.get('radius', 0.5)))
        return miss
    raise ValueError(kind)


def op_Optimize(c, st):
    """Gradient-free relaxation of per-element offsets (dx dy dz) and stretches (su sv sw) against weighted cost terms.
    Terms are expressions of the element's columns, field(...), nn (distance to its nearest selected neighbour) and the offsets."""
    from scipy.spatial import cKDTree
    g = c.g; ids = c.select(st['on']); N = len(ids)
    if N == 0: return []
    rs = c.rng(st); env0 = c.env(ids, rs=rs); var = st.get('vars', {'dx': 1.0, 'dy': 1.0})
    X = {k: np.full(N, 1.0 if k.startswith('s') else 0.0) for k in ('dx', 'dy', 'dz', 'su', 'sv', 'sw')}
    C0 = np.stack([env0['cx'], env0['cy'], env0['cz']], 1)
    def cost(X):
        env = dict(env0); env.update(X)
        P = C0 + np.stack([X['dx'], X['dy'], X['dz']], 1)
        env['cx'] = P[:, 0]; env['cy'] = P[:, 1]; env['cz'] = P[:, 2]
        env['lu'] = env0['lu'] * X['su']; env['lv'] = env0['lv'] * X['sv']; env['lw'] = env0['lw'] * X['sw']
        if N > 1:
            dd, _ = cKDTree(P).query(P, k=2); env['nn'] = dd[:, 1]
        else: env['nn'] = np.full(N, 1e9)
        env['field'] = lambda name: (lambda f: f if f.ndim == 1 else np.linalg.norm(f, axis=1))(c.F(name, P))
        tot = np.zeros(N)
        for term in st['cost']: tot += term.get('weight', 1.0) * evaluate(term['expr'], env, N)
        return tot
    best = cost(X); cost0 = best.copy(); step = dict(var)
    for it in range(int(st.get('iterations', 60))):
        for k, amp in var.items():
            trial = {kk: v.copy() for kk, v in X.items()}
            trial[k] = trial[k] + rs.randn(N) * amp * (0.97 ** it) * (0.2 if k.startswith('s') else 1.0)
            if k.startswith('s'): trial[k] = np.clip(trial[k], st.get('stretch_range', [0.6, 1.6])[0], st.get('stretch_range', [0.6, 1.6])[1])
            cn = cost(trial); better = cn < best
            for kk in X: X[kk] = np.where(better, trial[kk], X[kk])
            best = np.where(better, cn, best)
    for j, i in enumerate(ids):
        n = g.nodes[i]
        n.o = n.o + np.array([X['dx'][j], X['dy'][j], X['dz'][j]]); n.U = n.U * X['su'][j]; n.V = n.V * X['sv'][j]; n.W = n.W * X['sw'][j]
    c.last_cost = float(best.sum())
    g.reports.append(dict(constraint='optimize', checked=N, cost_start=float(cost0.sum()), cost_end=float(best.sum()), worst_node=int(ids[int(np.argmax(best))]), worst_cost=float(best.max())))
    return ids
