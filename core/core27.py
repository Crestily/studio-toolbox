"""Growth-driven skeletons.

The tools below build a branching structure by growing it inside a stated boundary instead of listing
branches by hand. A shape is then a boundary plus a few rules: fork angle, how much length each
generation keeps, how much it bends, how strongly it falls and how strongly it turns toward open space.
Nothing here knows what the structure is for; every input is a number or a boundary.

A boundary is either a callable taking points (n, 3) and returning a boolean (or a 0..1 value, where
above 0.5 counts as inside), or a dict with centre, radii, power, wobble and seed, which is a smooth
superellipsoid. `envelope_q` turns either into the same normalised radius q: q < 1 is inside, q == 1 is
the surface. Growth uses q to know how much room is left in each direction.

Output is the segment list the rest of the toolbox already eats: (a, b, ra, rb, level), so a grown
skeleton goes straight into segments_field, points_on_segments and the instancing tools.
"""
import numpy as np


# ------------------------------------------------------------------ boundaries

def envelope_q(P, env):
    """Normalised radius of points against a boundary: below 1 is inside, 1 is the surface.
    `env` is a dict(centre, radii, power, wobble, seed) or a callable returning 0..1 (inside >= 0.5)."""
    P = np.asarray(P, float)
    if callable(env):
        inside = np.asarray(env(P), float)
        # a boolean or 0..1 boundary has no distance, so inside maps to 0 and outside to 2
        return np.where(inside >= 0.5, 0.0, 2.0)
    c = np.asarray(env.get('centre', (0.0, 0.0, 0.0)), float)
    r = np.asarray(env['radii'], float)
    power = float(env.get('power', 2.0))
    d = (P - c) / np.maximum(r, 1e-9)
    q = (np.abs(d) ** power).sum(1) ** (1.0 / power)
    wob = float(env.get('wobble', 0.0))
    if wob:
        sd = float(env.get('seed', 0.0))
        u = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        n = (np.sin(7.1 * u[:, 0] + 3.3 * u[:, 1] + sd)
             * np.sin(5.7 * u[:, 1] - 2.1 * u[:, 2] + 1.7 * sd)
             * np.sin(6.3 * u[:, 2] + 4.4 * u[:, 0] - 0.9 * sd))
        q = q * (1.0 + wob * n)
    return q


def envelope_inside(P, env, margin=0.0):
    """True where points are inside the boundary, pulled in by `margin` of its own radius."""
    return envelope_q(P, env) <= (1.0 - float(margin))


# ------------------------------------------------------------------ growth

def _vnorm(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def _perp(d):
    a = np.array([0.0, 0.0, 1.0]) if abs(float(d[2])) < 0.9 else np.array([1.0, 0.0, 0.0])
    p = np.cross(d, a)
    return p / max(np.linalg.norm(p), 1e-12)


def _rot_about(v, axis, ang):
    axis = _vnorm(np.asarray(axis, float))
    c, s = np.cos(ang), np.sin(ang)
    return v * c + np.cross(axis, v) * s + axis * np.dot(axis, v) * (1.0 - c)


def grow(env, rules=None, girth=None, origin=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), seed=0.0):
    """Grow a branching skeleton inside a boundary and return segments (a, b, ra, rb, level).

    rules (all optional, numbers only):
      generations   how many fork rounds the structure makes (default 5)
      forks         children per fork (default 2)
      fork_angle    degrees between a member and its children (default 42)
      length        length of the first member (default 2.5)
      length_share  share of length a child keeps from its parent (default 0.72)
      pieces        sub-segments per member, so a member can curve (default 4)
      curvature     radians of random bend per member (default 0.28)
      gravity       downward pull per member, as a share of the member direction (default 0.10)
      light_seek    upward pull toward open space, as a share of the member direction (default 0.16)
      openness      how far from the boundary the light pull starts to matter, 0..1 (default 0.55)
      wobble        random sideways drift per sub-segment (default 0.05)
      jitter        random spread on length and fork angle (default 0.14)
      turn          degrees each fork rotates its children round the parent, so forks do not stack
                    in one plane (default 137.5)
    girth:
      radius        radius of the first member (default 0.20)
      radius_share  share of radius a child keeps (default 0.62)
      girth_power   how strongly a member's radius follows the sum of its children: 2 is the usual
                    area law, higher keeps a parent thicker where many children leave it (default 2.0)

    Growth stops on a member when its tip reaches the boundary, so the boundary decides the outline and
    the rules decide the character. Deterministic for a given seed.
    """
    R = dict(generations=5, forks=2, fork_angle=42.0, length=2.5, length_share=0.72, pieces=4,
             curvature=0.28, gravity=0.10, light_seek=0.16, openness=0.55, wobble=0.05, jitter=0.14,
             turn=137.5)
    R.update(rules or {})
    G = dict(radius=0.20, radius_share=0.62, girth_power=2.0)
    G.update(girth or {})
    rng = np.random.default_rng(int(abs(seed) * 6151) % (2 ** 32))

    up = np.array([0.0, 0.0, 1.0])
    segs = []          # (a, b, ra, rb, level, parent_index)
    nodes = []         # per member: dict(start, end, dir, level, radius, parent)

    def grow_member(p0, d0, length, level, parent):
        """Walk one member in `pieces` sub-steps, curving as it goes. Returns the member index or None."""
        d = _vnorm(np.asarray(d0, float))
        p = np.asarray(p0, float)
        idx = len(nodes)
        nodes.append(dict(start=p.copy(), end=p.copy(), dir=d.copy(), level=int(level),
                          radius=0.0, parent=parent, children=[]))
        if parent is not None:
            nodes[parent]['children'].append(idx)
        step = float(length) / max(1, int(R['pieces']))
        q_here = float(envelope_q(p[None, :], env)[0])
        for k in range(int(R['pieces'])):
            # a member turns toward open space when it is deep inside, and falls as it grows
            room = float(np.clip(1.0 - q_here / max(1e-6, 1.0 - float(R['openness'])), 0.0, 1.0))
            pull = up * float(R['light_seek']) * room - up * float(R['gravity'])
            d = _vnorm(d + pull + rng.normal(0.0, float(R['wobble']), 3))
            q = p + d * step
            q_new = float(envelope_q(q[None, :], env)[0])
            # A member may start outside the boundary and come in; it only stops when a step would take
            # it further out while it is already outside. That lets a stem start at the ground and rise
            # into a boundary that only describes the space above it.
            if q_new > 1.0 and q_new >= q_here:
                over, out = p, q
                for _ in range(8):
                    mid = 0.5 * (over + out)
                    if float(envelope_q(mid[None, :], env)[0]) > 1.0:
                        out = mid
                    else:
                        over = mid
                p = over
                break
            p = q
            q_here = q_new
        nodes[idx]['end'] = p.copy()
        nodes[idx]['dir'] = _vnorm(p - nodes[idx]['start']) if np.linalg.norm(p - nodes[idx]['start']) > 1e-9 else d
        segs.append([nodes[idx]['start'].copy(), p.copy(), 0.0, 0.0, int(level), idx])
        return idx

    # the first member, then forks until the generation budget runs out or a tip reaches the boundary
    frontier = [(np.asarray(origin, float), _vnorm(np.asarray(direction, float)), float(R['length']), 0, None)]
    while frontier:
        p0, d0, length, level, parent = frontier.pop()
        idx = grow_member(p0, d0, length, level, parent)
        if idx is None or level >= int(R['generations']):
            continue
        d = nodes[idx]['dir']
        grown = float(np.linalg.norm(nodes[idx]['end'] - nodes[idx]['start']))
        if grown < 0.25 * float(length):
            continue            # the boundary cut this member short: no room to fork in
        child_len = grown * float(R['length_share'])
        for j in range(int(R['forks'])):
            axis = _rot_about(_perp(d), d, np.radians(float(R['turn']) * j + 31.0 * level))
            ang = np.radians(float(R['fork_angle']) * (1.0 + rng.normal(0.0, float(R['jitter']))))
            cd = _vnorm(_rot_about(d, axis, ang))
            cd = _vnorm(cd + rng.normal(0.0, float(R['curvature']) * 0.25, 3))
            frontier.append((nodes[idx]['end'], cd,
                             child_len * (1.0 + rng.normal(0.0, float(R['jitter']))),
                             level + 1, idx))

    if not segs:
        return []

    # radii: by generation first, then a girth law so a member that carries many children keeps its girth
    for nd in nodes:
        nd['radius'] = float(G['radius']) * float(G['radius_share']) ** int(nd['level'])
    order = sorted(range(len(nodes)), key=lambda i: -nodes[i]['level'])
    p_pow = float(G['girth_power'])
    for i in order:
        nd = nodes[i]
        if not nd['children']:
            continue
        load = sum(nodes[c]['radius'] ** p_pow for c in nd['children']) ** (1.0 / p_pow)
        nd['radius'] = max(nd['radius'], load)
    for s in segs:
        i = int(s[5])
        s[2] = float(nodes[i]['radius'])
        s[3] = float(nodes[i]['radius']) * 0.92
        s.pop(5)
    return [(np.asarray(a, float), np.asarray(b, float), float(ra), float(rb), int(lv))
            for a, b, ra, rb, lv in segs]


def girth_profile(segs, radius_weight=0.0, samples=24):
    """How thick a grown skeleton is along its own length: (distance from the base, radius) samples.
    A yardstick for checking that a girth law actually holds, without rendering anything."""
    if not segs:
        return np.zeros((0, 2))
    base = np.asarray(segs[0][0], float)
    d = np.array([np.linalg.norm(np.asarray(b, float) - base) for a, b, ra, rb, lv in segs])
    r = np.array([float(rb) for a, b, ra, rb, lv in segs])
    if len(d) < 2:
        return np.stack([d, r], 1)
    edges = np.linspace(0.0, d.max(), int(samples) + 1)
    out = []
    for k in range(int(samples)):
        m = (d >= edges[k]) & (d <= edges[k + 1])
        if m.any():
            out.append((0.5 * (edges[k] + edges[k + 1]), float(r[m].mean())))
    return np.array(out)


def member_count(segs):
    """Members in a grown skeleton, by generation: (levels, counts)."""
    if not segs:
        return np.zeros(0, int), np.zeros(0, int)
    lv = np.array([int(s[4]) for s in segs])
    levels = np.unique(lv)
    return levels, np.array([int((lv == l).sum()) for l in levels])


def extract_bands(segs, lo, hi, relief_scale=0.05, min_h=0.004, max_h=0.06, bands=8,
                  detail=0.33, thin=0.5):
    """Mesh-resolution regions for a grown skeleton, chosen from the members themselves.

    A relief of a given scale cannot be resolved by a mesh coarser than about a third of that scale, and
    a member cannot be resolved by a mesh coarser than about half its radius. This walks the height of the
    structure in `bands` horizontal slices, finds the members present in each slice, and gives that slice
    the finer of the two limits. The slices do not overlap, so the extractor's concatenation of regions
    stays a single surface: a region list that overlaps would mesh the same skin twice.

    Returns a list of dict(lo, hi, h) ready for a scene's EXTRACT table. `detail` is the share of the
    relief scale a cell may take, `thin` the share of the member radius.
    """
    segs = [(np.asarray(a, float), np.asarray(b, float), float(ra), float(rb)) for a, b, ra, rb, lv in segs]
    if not segs:
        return [dict(lo=list(lo), hi=list(hi), h=float(max_h))]
    z0 = min(float(a[2]) for a, b, ra, rb in segs)
    z1 = max(float(b[2]) for a, b, ra, rb in segs)
    z0 = max(z0, float(lo[2])); z1 = min(z1, float(hi[2]))
    edges = np.linspace(z0, z1, int(bands) + 1)
    want = float(relief_scale) * float(detail)
    out = []
    for k in range(int(bands)):
        za, zb = float(edges[k]), float(edges[k + 1])
        rad = []
        for a, b, ra, rb in segs:
            if max(a[2], b[2]) >= za and min(a[2], b[2]) <= zb:
                rad.append(max(ra, rb))
        h = want
        if rad:
            h = min(h, float(thin) * float(np.median(rad)))
            h = min(h, float(thin) * float(np.max(rad)))
        h = float(np.clip(h, float(min_h), float(max_h)))
        out.append(dict(lo=[float(lo[0]), float(lo[1]), za], hi=[float(hi[0]), float(hi[1]), zb], h=h))
    return out


def taper_tips(segs, share=0.3):
    """Members that nothing grows from end in a thin point instead of a blunt cap: their end radius becomes
    `share` of their start radius."""
    ends = {tuple(np.round(np.asarray(s[0], float), 4)) for s in segs}
    out = []
    for a, b, ra, rb, lv in segs:
        if tuple(np.round(np.asarray(b, float), 4)) not in ends:
            rb = min(float(rb), float(ra) * float(share))
        out.append((a, b, ra, rb, lv))
    return out
