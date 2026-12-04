# core20.py - a form target in numbers, a brush stack, and a solver that carves a shape until it matches.
# Nothing here knows what the shape is: a target is data, the ops are a list, the solver compares numbers.
import json
import numpy as np
from core11 import *
from core8 import _axis_uv

@tool('data')
def form_target(path):
    """Read a form target: sections (a cross-section table), planes (facets), measure (the numbers the
    shape must hit), start (the block the shape is carved out of)."""
    with open(path) as f: return json.load(f)

def section_field(P, target, knobs=None):
    """The base solid from the target's section table. One table describes any body.
    A section is (t, cu, cv, hu, hv): the position along the body's axis, the two centre offsets and
    the two half-sizes, named outright. A target written the older way can use z for t, cx/cy for the
    offsets and w/d/h for the halves, and those are placed on the loft's two free axes by the body's
    own axis. knobs scale the halves: w, h, and any station can carry its own key."""
    k = knobs or {}
    ax = target.get('axis', 'z')
    st = []
    for s in target['sections']:
        nm = s.get('name', '')
        if 'hu' in s or 'hv' in s:                     # named halves: no axis guessing
            hu = float(s.get('hu', s.get('hv'))) * k.get('w', 1.0) * k.get(nm, 1.0)
            hv = float(s.get('hv', s.get('hu'))) * k.get('h', 1.0) * k.get(nm + '_h', 1.0)
        else:
            w = s.get('w', s.get('d')) * k.get('w', 1.0) * k.get(nm, 1.0)
            d = s.get('d', s.get('w')) * k.get('d', 1.0) * k.get(nm + '_d', 1.0)
            h = s.get('h', s.get('w')) * k.get('h', 1.0) * k.get(nm + '_h', 1.0)
            if ax == 'z':   hu, hv = d, w              # loft up z: x is depth, y is width
            elif ax == 'x': hu, hv = w, h              # loft along x: y is width, z is height
            else:           hu, hv = d, h              # loft along y: x is depth, z is height
        t = s.get('t', s.get('z'))
        cu = s.get('cu', s.get('cx', 0.0)); cv = s.get('cv', s.get('cy', 0.0))
        st.append((t, cu, cv, hu, hv, s.get('p', target.get('power', 2.6))))
    return loft_sections(P, ax, st, power=target.get('power', 2.6), cap=target.get('cap', 0.01))

def carve(block, solid, P):
    """Cut a block down to a solid: what is outside the solid is removed, nothing is added."""
    return np.maximum(block(P), solid(P))


def offset_brush(d, P, c, size, amount, axis='x', power=2.0):
    """Move the surface by a number, along the field. A smooth region sinks by `amount` metres when it
    is positive and rises when it is negative, fading to nothing at the region's rim, so there is no
    crease at the edge. This is a displacement: ask for 6 mm and the surface moves 6 mm. A cavity is a
    hole punch, and a dome add is a bump whose size and amount fight each other, so neither can be
    used to hit a measurement."""
    i = 'xyz'.index(axis); a, b = [k for k in range(3) if k != i]
    c = np.asarray(c, float)
    u = (P[:, a] - c[a]) / max(float(size[0]), 1e-6)
    v = (P[:, b] - c[b]) / max(float(size[1]), 1e-6)
    rho = (np.abs(u) ** power + np.abs(v) ** power) ** (1.0 / power)
    t = np.clip(1.0 - rho, 0.0, 1.0)
    return d + amount * (t * t * (3.0 - 2.0 * t))


def grad_mag(field, p, eps=0.0015):
    """How steep the field is at one point. A field built by blending is not a true distance field, so
    one metre of SDF is not one metre of surface: adding `a` to the field moves the surface by a/|grad|,
    so the offset brush scales an amount by this to make the amount the distance it moves. Six probes,
    once per op."""
    p = np.asarray(p, float); g = 0.0
    for i in range(3):
        a = p.copy(); b = p.copy(); a[i] -= eps; b[i] += eps
        g += (float(field(b[None, :])[0]) - float(field(a[None, :])[0])) ** 2
    return float(np.sqrt(g) / (2.0 * eps))

def brush_stack(d, P, ops):
    """Apply an ordered list of ops to a field. Each op: kind, at, size, amount, axis, soft, mirror,
    mask, normal, offset. Kinds are the existing sculpt ops plus 'plane' (a flat facet cut anywhere),
    so a whole head is a list of numbers. mirror repeats the op on the other side of y=0."""
    out = d
    for op in ops:
        for sgn in ((1, -1) if op.get('mirror') else (1,)):
            o = dict(op); at = list(o.get('at', (0, 0, 0))); at[1] *= sgn
            o['at'] = tuple(at)
            if o.get('mirror') and o.get('normal'): o['normal'] = (o['normal'][0], o['normal'][1] * sgn, o['normal'][2])
            if o.get('mirror') and o.get('pts'): o['pts'] = [[q[0], q[1] * sgn, q[2]] for q in o['pts']]
            if o.get('kind') == 'curve':
                out = curve_brush(out, P, o['pts'], width=float(o.get('width', 0.006)),
                                  height=float(o.get('amount', 0.004)), kind=o.get('mode', 'ridge'),
                                  power=float(o.get('power', 2.0)))
            elif o.get('kind') == 'ring':
                out = ring_brush(out, P, o.get('at', (0, 0, 0)), o.get('size', (0.01, 0.01)),
                                 axis=o.get('axis', 'y'), width=float(o.get('width', 0.004)),
                                 height=float(o.get('amount', 0.004)), kind=o.get('mode', 'ridge'),
                                 power=float(o.get('power', 2.0)), tilt=float(o.get('tilt', 0.0)))
            elif o.get('kind') == 'almond':
                out = almond_opening(out, P, o.get('at', (0, 0, 0)), o.get('size', (0.02, 0.01)),
                                     axis=o.get('axis', 'x'), depth=float(o.get('amount', 0.01)),
                                     up=float(o.get('up', 1.0)), dn=float(o.get('dn', 0.55)),
                                     power=float(o.get('power', 2.0)), rim=float(o.get('rim', 0.0)),
                                     rim_h=float(o.get('rim_h', 0.0)), bevel=float(o.get('bevel', 0.002)),
                                     tilt=float(o.get('tilt', 0.0)), band=o.get('band'))
            elif o.get('kind') == 'offset':
                out = offset_brush(out, P, o.get('at', (0, 0, 0)), o.get('size', (0.01, 0.01)),
                                   float(o.get('amount', 0.004)) * float(o.get('scale', 1.0)),
                                   axis=o.get('axis', 'x'), power=float(o.get('power', 2.0)))
            elif o.get('kind') == 'plane':
                g = None
                if o.get('gate'):
                    gt = o['gate']
                    g = ellipsoid(P, np.asarray(gt['at'], float), np.asarray(gt['size'], float))
                out = planar_cut(out, P, o.get('normal', (0, 0, 1)), float(o.get('offset', 0.0)), gate=g,
                                 bevel=float(o.get('bevel', 0.003)), depth=o.get('depth'), side=float(o.get('side', 1.0)))
            else:
                out = sculpt(out, P, [o])
    return out

def almond_opening(d, P, c, radii, axis='x', depth=0.012, up=1.0, dn=0.55, power=2.0,
                   rim=0.0, rim_h=0.0, bevel=0.002, tilt=0.0, band=None):
    """Hollow a surface through an almond-shaped opening: a tall arc above, a shallow arc below, the
    two meeting at points. up/dn scale each half. One tool for an eye, a leaf, a mouth, a slot."""
    u, v, w = _axis_uv(P, np.asarray(c, float), axis)
    if tilt:
        a = np.radians(tilt); ca, sa = np.cos(a), np.sin(a)
        u, v = u * ca - v * sa, u * sa + v * ca
    ru, rv = float(radii[0]), float(radii[1])
    t = 0.35 * rv
    blend = clamp(0.5 + 0.5 * v / t)
    rvv = rv * (dn + (up - dn) * blend)
    rho = (np.abs(u / ru) ** power + np.abs(v / rvv) ** power) ** (1.0 / power)
    s = (rho - 1.0) * min(ru, rv)
    slot = np.maximum(s, np.maximum(-(w + depth), w - 0.02))
    if band: slot = np.maximum(slot, -(d + float(band)))     # a skin-deep dish, never a tunnel
    out = smax_safe(d, -slot, bevel)
    if rim_h:
        rband = np.exp(-((s - rim * 0.5) / max(rim * 0.5, 1e-6)) ** 2) * clamp(1.0 - np.abs(w) / 0.05)
        out = out - rim_h * rband
    return out

def part_solid(P, part):
    """One part from numbers: a ball, an ellipsoid, a box or a capsule, mirrored across y=0 when the
    part says so. A part is measured on its own, so it never widens the form it sits on."""
    out = None
    for sgn in ((1, -1) if part.get('mirror') else (1,)):
        at = list(part['at']); at[1] *= sgn
        k = part.get('kind', 'ball'); c = np.asarray(at, float); sz = np.asarray(part['size'], float)
        if k in ('ball', 'ellipsoid'): f = ellipsoid(P, c, sz)
        elif k == 'box': f = box(P, c, sz, float(part.get('r', 0.002)))
        else:
            to = np.asarray(part.get('to', (0, 0, 0)), float)
            if part.get('mirror'): to = to * np.array([1, sgn, 1])   # a mirrored capsule points the other way
            f = taper_capsule(P, c, c + to, float(part.get('r0', sz[0])), part.get('r1'))
        out = f if out is None else np.minimum(out, f)
    return out

_TARGETS = {}
def load_target(path):
    """Read a target file once and keep it: a feature target is read on every field call otherwise."""
    if path not in _TARGETS: _TARGETS[path] = form_target(path)
    return _TARGETS[path]

def poly_dist(P, pts):
    """Distance from every point to a polyline. The basis of every curve-shaped op."""
    pts = np.asarray(pts, float)
    best = np.full(len(P), np.inf)
    for a, b in zip(pts[:-1], pts[1:]):
        ab = b - a; L2 = float(ab @ ab)
        t = np.clip(((P - a) @ ab) / max(L2, 1e-12), 0.0, 1.0)
        q = a + t[:, None] * ab
        best = np.minimum(best, np.linalg.norm(P - q, axis=1))
    return best

def curve_brush(d, P, pts, width=0.006, height=0.004, kind='ridge', power=2.0):
    """Raise a ridge or cut a groove along a polyline. One op for a nose bridge, a nasolabial line,
    a brow, a lip line, a seam, a crease. width is how far it fades out, height how far it moves."""
    r = poly_dist(P, pts) / max(width, 1e-6)
    f = np.clip(1.0 - r ** power, 0.0, 1.0) ** 2
    return d - height * f if kind == 'ridge' else d + height * f

def ring_brush(d, P, centre, radii, axis='y', width=0.004, height=0.004, kind='ridge', power=2.0, tilt=0.0):
    """A raised or cut ring around a point in a plane: a helix rim, a lip edge, an eyelid, a seam."""
    u, v, w = _axis_uv(P, np.asarray(centre, float), axis)
    if tilt:
        a = np.radians(tilt); ca, sa = np.cos(a), np.sin(a)
        u, v = u * ca - v * sa, u * sa + v * ca
    ru, rv = float(radii[0]), float(radii[1])
    rho = (np.abs(u / ru) ** power + np.abs(v / rv) ** power) ** (1.0 / power)
    s = (rho - 1.0) * min(ru, rv)
    f = np.exp(-(s / max(width, 1e-6)) ** 2)
    return d - height * f if kind == 'ridge' else d + height * f

def surface_x(field, yz, lo, hi, side=-1, n=241):
    """Where the surface is along one axis at a set of (y, z) stations: the outermost point of the
    field on each line. Lets a feature be placed by where it sits on the body instead of by a
    hand-typed depth, which goes stale the moment the mass under it changes."""
    yz = np.asarray(yz, float).reshape(-1, 2)
    ts = np.linspace(lo[0], hi[0], n)
    Q = np.zeros((len(yz) * n, 3)); Q[:, 0] = np.tile(ts, len(yz))
    Q[:, 1] = np.repeat(yz[:, 0], n); Q[:, 2] = np.repeat(yz[:, 1], n)
    inside = (field(Q) < 0).reshape(len(yz), n)
    out = []
    for i in range(len(yz)):
        idx = np.where(inside[i])[0]
        out.append(np.nan if not len(idx) else ts[idx.min() if side < 0 else idx.max()])
    return np.array(out)


def snap_ops(d, ops, lo, hi, n=241):
    """Rewrite brush ops that ask for it so they sit on the current surface: `snap` gives the offset
    along the axis (negative = further out on the front). Ops without `snap` pass through untouched."""
    need, stations = [], []
    for oi, o in enumerate(ops):
        s = o.get('snap')
        if not s: continue
        pts = [o['at']] if 'at' in o else []
        if o.get('pts'): pts = o['pts']
        for pi, q in enumerate(pts):
            need.append((oi, pi, float(s.get('off', 0.0)), float(s.get('side', -1))))
            stations.append((q[1], q[2]))
    out = [dict(o) for o in ops]
    xs = surface_x(d, stations, lo, hi, side=-1) if need else []
    for (oi, pi, off, side), x in zip(need, xs):
        if not np.isfinite(x): continue
        tgt = out[oi]
        if 'pts' in tgt: tgt['pts'] = [list(q) for q in tgt['pts']]; tgt['pts'][pi][0] = float(x + off)
        else: tgt['at'] = [float(x + off)] + list(tgt['at'][1:])
    for o in out:                                  # an offset amount is a distance only after this
        if o.get('kind') == 'offset' and 'scale' not in o:
            o['scale'] = float(np.clip(grad_mag(d, o.get('at', (0, 0, 0))), 0.2, 5.0))
    return out


def form_solid(P, target, knobs=None, block=None, skip_brush=False):
    """One shape from one target file: a block, the target's section table, then the target's facet
    list. Every subject goes through this, so a head, a hair mass or a shoe differ only in numbers.
    A blended feature can defer its brush ops (`defer_brush`), so a nostril, a lid or a lip line is cut
    into the host surface instead of into a separate blob that then has to meet the host cleanly.
    A brush op that carries `snap` is placed on the mass under it instead of at a hand-typed depth."""
    lo = np.asarray(target['start']['lo'], float); hi = np.asarray(target['start']['hi'], float)
    if block is None:
        r = float(target['start'].get('r', 0.004))
        block = lambda Q: box(Q, (lo + hi) / 2.0, (hi - lo) / 2.0, r)
    deferred, feats, subs = [], [], []
    for bp in target.get('blend', []):                     # a feature blended on: its own target, or a part
        k = float(bp.get('k', 0.010))
        mir = bool(bp.get('mirror'))
        if bp.get('target'):
            ft = load_target(bp['target'])
            g = (lambda Q, ft=ft, kn=bp.get('knobs'): form_solid(Q, ft, kn, skip_brush=bool(ft.get('defer_brush'))))
            feats.append((g, k))
            if mir: feats.append((lambda Q, g=g: g(Q * np.array([1.0, -1.0, 1.0])), k))   # the same feature on the other side
            if ft.get('defer_brush'): deferred += ft.get('brush', [])
        else:
            pt = bp['part']
            feats.append((lambda Q, pt=pt: part_solid(Q, pt), k))
    for sp in target.get('subtract', []):                  # hollow: remove another target's volume
        subs.append(lambda Q, sp=sp: -form_solid(Q, load_target(sp['target']), sp.get('knobs')))
    def mass(Q):                                           # the host surface before any brush touches it
        h = np.maximum(block(Q), section_field(Q, target, knobs))
        for f, k in feats: h = blend(h, f(Q), k)
        for g in subs: h = np.maximum(h, g(Q))
        return h
    d = mass(P)
    ops = deferred + list(target.get('brush') or [])
    if ops and not skip_brush: d = brush_stack(d, P, snap_ops(mass, ops, lo, hi))
    for fc in target.get('facets', []):                    # a feature that is only facets: its own file,
        fo = load_target(fc['target']).get('brush') or []  # welded on after the host's, and snapped to it
        d = brush_stack(d, P, snap_ops(mass, fo, lo, hi))
    if target.get('despike'): d = despike(d, P, float(target['despike']))
    return d


def despike(d, P, r=0.002):
    """Remove thin spikes and stray bits: open then close at radius r. The rest of the shape stays."""
    opened = np.maximum(d, -(np.minimum(d + r, r) - r))
    return np.minimum(opened, -np.maximum(-(d - r), r) + r)

def _spans(field, axis, bases, lo, hi, n=401):
    """How far a field runs along one axis, through each base point. One thin scan per sample
    instead of a volume grid: same answer, 0.5 mm accurate, a fraction of the cost."""
    i = 'xyz'.index(axis)
    ts = np.linspace(lo[i], hi[i], n)
    B = np.asarray(bases, float)
    P = np.repeat(B, n, 0); P[:, i] = np.tile(ts, len(B))
    ins = (field(P) < 0).reshape(len(B), n)
    lo_a = np.where(ins, ts[None, :], np.inf).min(1)
    hi_a = np.where(ins, ts[None, :], -np.inf).max(1)
    ok = np.isfinite(lo_a) & np.isfinite(hi_a)
    return (lo_a[ok], hi_a[ok]) if ok.any() else (None, None)

def _bases(lo, hi, scan, fix, fix_val, band=0.0, n=15):
    """Base points for a line scan: one grid over the axes that are neither scanned nor fixed,
    plus a band of layers around the fixed axis. A width scan is n lines, not a volume."""
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    si = 'xyz'.index(scan); fi = None if fix is None else 'xyz'.index(fix)
    free = [k for k in range(3) if k != si and k != fi]
    if len(free) == 1:
        a = np.linspace(lo[free[0]], hi[free[0]], n)
        A = a[:, None]; P = np.zeros((len(a), 3)); P[:, free[0]] = a
    else:
        a = np.linspace(lo[free[0]], hi[free[0]], n); b = np.linspace(lo[free[1]], hi[free[1]], n)
        A, B = np.meshgrid(a, b, indexing='ij')
        P = np.zeros((A.size, 3)); P[:, free[0]] = A.ravel(); P[:, free[1]] = B.ravel()
    if fi is not None:
        P[:, fi] = fix_val
        if band:
            P = np.concatenate([P + np.eye(3)[fi] * dz for dz in np.linspace(-band, band, 5)], 0)
    return P

def _line_points(axis, base, lo, hi, n=401):
    """The points of a thin line scan: one line along `axis` through each base point."""
    i = 'xyz'.index(axis)
    ts = np.linspace(lo[i], hi[i], n)
    B = np.asarray(base, float)
    P = np.repeat(B, n, 0); P[:, i] = np.tile(ts, len(B))
    return P, ts

def measure(field, target, lo, hi, n=13, res=401):
    """Measure a field by scanning thin lines, not by filling a volume: width and depth at heights,
    the surface point at a landmark, overall height. Returns {name: value} in metres.
    Every probe of every measure is collected first and the field is evaluated once, so a table of
    ten measures costs one build, not ten."""
    jobs, chunks = [], []
    for q in target['measure']:
        kind = q.get('kind', 'width'); band = q.get('band', 0.0); z = q.get('z')
        if kind == 'height':
            base = _bases(lo, hi, 'z', None, 0.0, 0.0, n=9)
            P, ts = _line_points('z', base, lo, hi, res)
            jobs.append((q, kind, len(base), ts, None)); chunks.append(P)
        elif kind in ('width', 'depth'):
            axis = 'y' if kind == 'width' else 'x'
            base = _bases(lo, hi, axis, 'z', float(z), float(band), n=n)
            if q.get('window'):                      # measure inside a box, not across the whole body
                wl = np.asarray(q['window']['lo'], float); wh = np.asarray(q['window']['hi'], float)
                base = base[np.all((base >= wl) & (base <= wh), axis=1)]
            P, ts = _line_points(axis, base, lo, hi, res)
            jobs.append((q, kind, len(base), ts, None)); chunks.append(P)
        else:                                        # 'at': the surface point nearest a landmark
            c = np.asarray(q['centre'], float); r = float(q.get('radius', 0.02))
            g = [np.linspace(c[k] - r, c[k] + r, 13) for k in range(3)]
            P = np.stack(np.meshgrid(*g, indexing='ij'), -1).reshape(-1, 3)
            P = P[np.linalg.norm(P - c, axis=1) <= r]
            jobs.append((q, kind, None, None, c)); chunks.append(P)
    vals = field(np.concatenate(chunks)) if chunks else np.array([])
    out, at = {}, 0
    for q, kind, nb, ts, c in jobs:
        k = len(q.get('_P', [])) if False else (nb * len(ts) if nb else None)
        if kind == 'height':
            v = vals[at:at + nb * len(ts)].reshape(nb, len(ts)); at += nb * len(ts)
            ins = v < 0
            lo_a = np.where(ins, ts[None, :], np.inf).min(1); hi_a = np.where(ins, ts[None, :], -np.inf).max(1)
            ok = np.isfinite(lo_a) & np.isfinite(hi_a)
            out[q['name']] = None if not ok.any() else float(hi_a[ok].max() - lo_a[ok].min())
        elif kind in ('width', 'depth'):
            v = vals[at:at + nb * len(ts)].reshape(nb, len(ts)); at += nb * len(ts)
            ins = v < 0
            lo_a = np.where(ins, ts[None, :], np.inf).min(1); hi_a = np.where(ins, ts[None, :], -np.inf).max(1)
            ok = np.isfinite(lo_a) & np.isfinite(hi_a)
            out[q['name']] = None if not ok.any() else float((hi_a - lo_a)[ok].max())
        else:
            m = np.linalg.norm(c - c)  # placeholder to keep the slice obvious
            r = float(q.get('radius', 0.02))
            g = [np.linspace(c[i] - r, c[i] + r, 13) for i in range(3)]
            P = np.stack(np.meshgrid(*g, indexing='ij'), -1).reshape(-1, 3)
            keep = np.linalg.norm(P - c, axis=1) <= r
            v = vals[at:at + int(keep.sum())]; at += int(keep.sum())
            ax = 'xyz'.index(q.get('axis', 'x'))
            ins = v < 0
            out[q['name']] = None if not ins.any() else float(P[keep][ins][:, ax].max() if q.get('side', 1) > 0
                                                              else P[keep][ins][:, ax].min())
    return out

def solve(build, target, knobs, lo, hi, rounds=5, steps=None, verbose=True):
    """Coordinate descent on the knobs: build, measure, compare with the target, step the knob that
    owns the worst number. Stops when every number is inside its tolerance or the rounds run out."""
    steps = dict(steps or {k: 0.10 for k in knobs})
    def evaluate(kn, n=13, res=401):
        got = measure(build(kn), target, lo, hi, n=n, res=res)
        rows, err = [], 0.0
        for q in target['measure']:
            g = got.get(q['name'])
            if 'want' not in q:                      # a watch: reported, not solved for
                rows.append((q['name'], None if g is None else round(g, 4), None, None)); continue
            w = float(q['want'])
            rows.append((q['name'], None if g is None else round(g, 4), w,
                         None if g is None else round(g - w, 4)))
            err += 1e4 if g is None else ((g - w) / max(abs(w), 1e-6)) ** 2
        return err, rows
    best, rows = evaluate(knobs, 7, 201)
    hist = [(dict(knobs), best)]
    for r in range(rounds):
        moved = False
        for k in list(knobs):
            for sgn in (1, -1):
                trial = dict(knobs); trial[k] = knobs[k] * (1.0 + sgn * steps[k])
                e, rw = evaluate(trial, 7, 201)
                if e < best - 1e-9:
                    best, knobs, rows, moved = e, trial, rw, True
        steps = {k: v * 0.55 for k, v in steps.items()}
        hist.append((dict(knobs), best))
        if verbose:
            print('round %d  error %.5f  knobs %s' % (r + 1, best, {k: round(v, 4) for k, v in knobs.items()}))
        if not moved: break
    err, rows = evaluate(knobs)                     # the table is printed at full resolution
    return knobs, err, rows, hist
