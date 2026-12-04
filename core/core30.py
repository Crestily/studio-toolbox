"""Recursive branching that is connected by construction, with a check that proves it.

grow_tree(env, origin, direction, radius, rules, seed) -> segments (a, b, ra, rb, level)
    `env` is one boundary dict/callable or a list of them; a point is inside while inside ANY of them.
    A member is a chain of `pieces` segments, each starting exactly where the previous one ended. Children
    start exactly on their parent: forks at its end, laterals at a piece joint along it. Growth is driven by
    radius, not a fixed count: a child takes `share` of its parent's radius and a branch stops when its
    radius would fall under `min_radius` (or the boundary is reached). Breadth-first, so a member cap cuts
    the finest level evenly instead of one side of the tree.
check_connected(segs, roots=None, tol) -> raises if any member does not start on another member.
"""
import numpy as np
from collections import deque
from core27 import envelope_q, _vnorm, _perp, _rot_about


def _q1(p, env):
    if isinstance(env, (list, tuple)):
        return float(min(envelope_q(p[None], e)[0] for e in env))
    return float(envelope_q(p[None], env)[0])

DEFAULTS = dict(forks=2, laterals=1, fork_angle=45.0, lateral_angle=62.0, length=2.4, length_share=0.72,
                share=0.68, min_radius=0.03, pieces=4, curvature=0.12, gravity=0.04, light_seek=0.10,
                openness=0.5, wobble=0.04, jitter=0.15, turn=137.5, taper=0.82, max_members=6000)


def grow_tree(env, origin=(0, 0, 0), direction=(0, 0, 1), radius=0.25, rules=None, seed=0.0):
    R = dict(DEFAULTS); R.update(rules or {})
    rng = np.random.default_rng(int(abs(seed) * 6151) % (2 ** 32))
    up = np.array([0.0, 0.0, 1.0]); segs = []
    queue = deque([(np.asarray(origin, float), _vnorm(np.asarray(direction, float)), float(radius), float(R['length']), 0)])
    members = 0
    while queue and members < int(R['max_members']):
        p, d, r, L, lv = queue.popleft()
        if r < float(R['min_radius']) or L < 0.04:
            continue
        members += 1
        n = max(1, int(R['pieces'])); step = L / n; joints = [p.copy()]; dirs = [d.copy()]
        q_here = _q1(p, env); cut = False
        for k in range(n):
            room = float(np.clip(1.0 - q_here / max(1e-6, 1.0 - float(R['openness'])), 0.0, 1.0))
            d = _vnorm(d + up * (float(R['light_seek']) * room - float(R['gravity'])) + rng.normal(0, float(R['wobble']) + float(R['curvature']) * 0.3, 3))
            q = p + d * step; q_new = _q1(q, env)
            if q_new > 1.0 and q_new >= q_here:
                cut = True; break
            p = q; q_here = q_new; joints.append(p.copy()); dirs.append(d.copy())
        if len(joints) < 2:
            continue
        m = len(joints) - 1
        for k in range(m):                                    # chained pieces: each starts at the last end
            r0 = r * (1 - (1 - float(R['taper'])) * k / m); r1 = r * (1 - (1 - float(R['taper'])) * (k + 1) / m)
            segs.append((joints[k].copy(), joints[k + 1].copy(), r0, r1, lv))
        r_end = r * float(R['taper']); dd = dirs[-1]
        grown = float(np.linalg.norm(joints[-1] - joints[0]))
        if cut and grown < 0.3 * L:
            continue
        child_L = grown * float(R['length_share'])
        for j in range(int(R['forks'])):                       # forks at the end
            ax = _rot_about(_perp(dd), dd, np.radians(float(R['turn']) * j + 31.0 * lv))
            ang = np.radians(float(R['fork_angle']) * (1 + rng.normal(0, float(R['jitter']))))
            cd = _vnorm(_rot_about(dd, ax, ang) + rng.normal(0, float(R['curvature']) * 0.25, 3))
            queue.append((joints[-1].copy(), cd, r_end * float(R['share']) / float(R['taper']) * (1 + rng.normal(0, 0.08)),
                          child_L * (1 + rng.normal(0, float(R['jitter']))), lv + 1))
        for j in range(int(R['laterals'])):                    # laterals at a joint along the member
            if m < 2: break
            k = int(rng.integers(1, m)); dk = dirs[k]
            ax = _rot_about(_perp(dk), dk, np.radians(float(R['turn']) * (j + 1) + 53.0 * lv + 90.0 * rng.random()))
            cd = _vnorm(_rot_about(dk, ax, np.radians(float(R['lateral_angle']) * (1 + rng.normal(0, float(R['jitter']))))))
            rk = r * (1 - (1 - float(R['taper'])) * k / m)
            queue.append((joints[k].copy(), cd, rk * float(R['share']) * 0.85, child_L * 0.8 * (1 + rng.normal(0, float(R['jitter']))), lv + 1))
    return segs


def check_connected(segs, extra=(), tol=1e-3):
    """Every member except those starting at a root must start on another member. `extra` are (a, b) pairs
    (for example the polyline a subtree is grafted on) that count as parents. Raises AssertionError.
    Children start exactly on a parent's endpoint, so the common case is an O(n) endpoint lookup;
    anything that misses falls back to a point-to-segment distance check (which also catches grafts)."""
    key = lambda p: tuple(np.round(np.asarray(p, float), 6))
    endset = set()
    for s in segs: endset.add(key(s[1]))
    for a, b in extra:
        endset.add(key(a)); endset.add(key(b))
    need = [i for i, s in enumerate(segs) if key(s[0]) not in endset]
    if not need:
        return []
    A = np.array([s[0] for s in segs], float); B = np.array([s[1] for s in segs], float)
    for a, b in extra:
        A = np.vstack([A, np.asarray(a, float)[None]]); B = np.vstack([B, np.asarray(b, float)[None]])
    V = B - A; L2 = np.maximum((V * V).sum(1), 1e-12)
    bad = []
    for i in need:
        p = np.asarray(segs[i][0], float)
        t = np.clip(((p - A) * V).sum(1) / L2, 0, 1)
        d = np.linalg.norm(A + V * t[:, None] - p, axis=1)
        d[i] = 1e9                                            # not its own parent
        if d.min() > tol:
            bad.append((i, float(d.min())))
    return bad


def assert_connected(segs, extra=(), max_roots=0, tol=1e-3):
    """Fail loudly if more than `max_roots` members start on nothing."""
    bad = check_connected(segs, extra=extra, tol=tol)
    if len(bad) > max_roots:
        raise AssertionError('%d detached members (first: member %d, %.4f m from any parent)' % (len(bad), bad[0][0], bad[0][1]))
    return len(segs)


def assert_covered(segs, regions, margin=0.0):
    """Fail if any member end lies outside every extraction region (a clipped region makes branches look detached)."""
    P = np.array([s[1] for s in segs] + [s[0] for s in segs], float)
    ok = np.zeros(len(P), bool)
    for r in regions:
        lo = np.asarray(r['lo'], float) + margin; hi = np.asarray(r['hi'], float) - margin
        ok |= ((P >= lo) & (P <= hi)).all(1)
    if not ok.all():
        raise AssertionError('%d member ends lie outside every extraction region, first at %s' % ((~ok).sum(), np.round(P[~ok][0], 2)))


def prune_outside(segs, env, max_radius=0.05, q_max=1.0):
    """Cut thin members (end radius <= max_radius) whose end lies outside the boundary, and everything
    downstream of them, so no bare tips poke past the foliage and the rest stays connected. Children
    start exactly on a parent's end, so a parent lookup by endpoint is exact."""
    from core28 import _q
    B = np.array([s[1] for s in segs], float)
    out = (_q(B, env) > q_max) & (np.array([s[3] for s in segs]) <= max_radius)
    end_of = {}
    for i, s in enumerate(segs):
        end_of[tuple(np.round(s[1], 6))] = i
    keep = np.ones(len(segs), bool)
    changed = True
    while changed:
        changed = False
        for i, s in enumerate(segs):
            if not keep[i]: continue
            if out[i]:
                keep[i] = False; changed = True; continue
            p = end_of.get(tuple(np.round(s[0], 6)))
            if p is not None and p != i and not keep[p]:
                keep[i] = False; changed = True
    return [s for i, s in enumerate(segs) if keep[i]]
