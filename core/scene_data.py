"""A scene as data. A scene is a JSON dict {"nodes": {id: node}, "objects": [{name, node}]}.
Each node is {"op": <name>, ...args}; inputs are other node ids (strings). The ops are the general
tools, nothing else: sweep, sculpt, blend, blend_all, folds, place, ellipsoid, cavity, blob_cluster,
shell_region, strands, union, bound. A figure is a list of these calls, not a new function."""
import json
import numpy as np
from core11 import *

def _t(x):
    return tuple(x) if isinstance(x, list) else x

class DataScene:
    def __init__(self, spec):
        self.spec = spec if isinstance(spec, dict) else json.load(open(spec))
        self.nodes = self.spec['nodes']

    def field(self, nid):
        n = self.nodes[nid]
        f = getattr(self, 'op_' + n['op'])(n)
        if 'bound' in n and not self.spec.get('joints'):      # bounds are for the rest pose; a posed figure leaves them
            c, r = n['bound']
            f = bound_field(f, tuple(c), r, **({'margin': n['margin']} if 'margin' in n else {}))
        return f

    def _in(self, n, key='in'):
        v = n[key]
        return [self.field(i) for i in v] if isinstance(v, list) else self.field(v)

    def op_sweep(self, n):
        st = [tuple(s) for s in n['stations']]
        dome = tuple(n['dome']) if 'dome' in n else None
        kw = {'dome': dome} if dome else {}
        return lambda P: swept_loft(P, stations=st, safety=n.get('safety', 0.85), **kw)

    def op_sculpt(self, n):
        base = self._in(n); ops = [dict(o, at=tuple(o['at']), size=tuple(o['size'])) for o in n['ops']]
        return lambda P: sculpt(base(P), P, ops)

    def op_blend(self, n):
        fs = self._in(n)
        def f(P):
            d = fs[0](P)
            for g in fs[1:]:
                d = blend(d, g(P), n['k'])
            return d
        return f

    def op_blend_all(self, n):
        fs = self._in(n)
        return lambda P: blend_all([g(P) for g in fs], n['k'])

    def op_union(self, n):
        fs = self._in(n)
        return lambda P: np.min(np.stack([g(P) for g in fs], 0), 0)

    def op_folds(self, n):
        base = self._in(n)
        return lambda P: gather_folds(base(P), P, tuple(n['at']), tuple(n['axis']), spacing=n['spacing'],
                                      amp=n['amp'], radius=n['radius'],
                                      **({'side': tuple(n['side'])} if 'side' in n else {}))

    def op_place(self, n):
        base = self._in(n)
        return lambda P: place_field(lambda Q: base(Q), np.array(n['src']), np.array(n['dst']),
                                     n.get('axis', 'y'), n.get('deg', 0.0))(P)

    def op_ellipsoid(self, n):
        return lambda P: ellipsoid(P, V3(*n['at']), V3(*n['radii']))

    def op_cavity(self, n):
        base = self._in(n)
        return lambda P: cavity(base(P), P, tuple(n['at']), tuple(n['size']), n['depth'], axis=n.get('axis', 'x'),
                                power=n.get('power', 2.0), rim=n.get('rim', 0.0), rim_h=n.get('rim_h', 0.0))

    def op_blob_cluster(self, n):
        bl = [(tuple(a), tuple(b)) for a, b in n['blobs']]
        cut = (tuple(n['cut'][0]), tuple(n['cut'][1])) if 'cut' in n else None
        return lambda P: blob_cluster(P, bl, k=n['k'], cut=cut)

    def op_shell_region(self, n):
        base = self._in(n)
        return lambda P: shell_offset(base(P), P, n['offset'],
                                      region=np.minimum(P[:, 0] - n['x_min'], n['z_max'] - P[:, 2]),
                                      rim=n.get('rim', 0.004), rim_h=n.get('rim_h', 0.002))

    def op_strands(self, n):
        base = self._in(n)
        S = [(tuple(a), tuple(b), tuple(c), w, tw, tuple(up)) if not np.isscalar(up) else (tuple(a), tuple(b), tuple(c), w, tw, up)
             for a, b, c, w, tw, up in n['strands']]
        def f(P):
            d = base(P)
            for (root, mid, tip, w, tw, up) in S:
                d = blend(d, swept_sheet(P, [root, mid, tip], half_w=0.040 * w, half_t=0.024,
                                         taper=(1.0, 0.30), twist=tw, up=up, r=0.006), n['k'])
            return d
        return f

    def op_loft_sections(self, n):
        sec = [list(r) for r in n['sections']]
        return lambda P: loft_sections(P, n.get('axis', 'z'), sec, power=n.get('power', 2.0), cap=n.get('cap', 0.0))

    def op_jointed_chain(self, n):
        return lambda P: jointed_chain(P, [tuple(p) for p in n['pts']], n['radii'], crease=n.get('crease', 0.0),
                                       crease_w=n.get('crease_w', 0.0))

    def op_shell_slab(self, n):
        base = self._in(n)
        return lambda P: np.maximum(np.abs(base(P) - n['offset']) - n['thick'], np.abs(P[:, 2] - n['z']) - n['z_half'])

    def op_shell_window(self, n):
        base = self._in(n); (c1, c2), (h1, h2), e = n['centre'], n['half'], n.get('exp', 4.0)
        def f(P):
            win = ((np.abs((P[:, 1] - c1) / h1) ** e + np.abs((P[:, 2] - c2) / h2) ** e) ** (1.0 / e) - 1.0) * n['scale']
            return shell_offset(base(P), P, n['offset'], region=win, rim=n.get('rim', 0.004), rim_h=n.get('rim_h', 0.004))
        return f

    def op_thin_shell(self, n):
        from core14 import thin_shell
        return thin_shell(self._in(n), n['offset'], n['thickness'])

    def op_round_cut(self, n):
        from core14 import round_cut
        return round_cut(self._in(n), tuple(n['normal']), n['offset'], n['r'])

    def op_limb(self, n):
        from core15 import limb_sections
        st = limb_sections(n['path'], n['r_root'], n['r_end'], [tuple(b) for b in n.get('bulges', [])], n.get('ratio', 1.0),
                           n.get('power', 2.2), n.get('n', 24), n.get('round_end', 0.0))
        return lambda P: swept_loft(P, stations=st, safety=n.get('safety', 0.8), dome=tuple(n['dome']) if 'dome' in n else (0.0, 0.0))

    def op_facets(self, n):
        from core15 import facet_cut
        return facet_cut(self._in(n), n['center'], n['dirs'], n['depths'], n.get('k', 0.006))

    def op_blend_chain(self, n):
        from core15 import blend_chain
        return blend_chain(self._in(n), n['ks'])

    def objects(self, material):
        out = []
        for o in self.spec['objects']:
            fld = self.field(o['node'])
            for j in self.spec.get('joints', []):
                from core17 import joint_bend
                fld = joint_bend(fld, j['pivot'], j['axis'], j['angle'], j['n'], j.get('soft', 0.04), tuple(j['side']) if j.get('side') else None, tuple(j['limit']) if j.get('limit') else None)
            if self.spec.get('warps'):
                from core17 import region_warp
                fld = region_warp(fld, self.spec['warps'])
            if 'pose' in self.spec and o['name'] not in self.spec.get('pose_skip', []):
                from core15 import pose_warp
                fld = pose_warp(fld, self.spec['pose'])
            out.append(Obj(o['name'], fld, material))
        return out
