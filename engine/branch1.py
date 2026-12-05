"""branch1: a general branching-growth engine. Numbers only; no object names anywhere.

A network is grown by space colonisation (Prusinkiewicz, Lane and Runions, "Modeling Trees with a Space
Colonization Algorithm", Eurographics 2007): attraction points fill a growth volume, every growing node
advances one step toward the mean direction of the points near it, the points it reaches are consumed, and
the loop repeats until nothing is left to reach. Nothing in the process knows what the network is. Hierarchy,
competition and death are consequences of it: a node with points near it grows, a node without them stops,
and a branch that loses its points dies where it stands.

The same five stages serve any branching network - a crown, a root system, a vessel bed, a river delta:

  1 axis      a stem's own path and its section, from a [normalised height, radius] table if the caller has one
  2 growth    colonisation in stages of decreasing step (coarse architecture first, then the fine network)
  3 taper     pipe-model radii over the graph:  r_parent^n = sum(r_child^n)
  4 mechanics load droop (a branch bends under what it carries) and collision resolution between branches
  5 surface   variable-radius sweeps, plus a fillet-union collar at every fork (core/skin1.py)

Stage 6 (where a later layer attaches) is `sites()`: one attachment per terminal of a chosen kind, so a
foliage, capillary or leaf stage binds to the graph instead of floating near it.

A network is a node cloud plus a parent per node. Branches are derived, not typed: `contract()` walks the
node graph along its dominant child at every fork, so a branch is a run that carries the axis through its
forks and every lateral is its own branch. `kinds()` then reads the branch tree and labels each branch by its
depth from the axis - which is why a network grown by this file has structural kinds without anyone naming
them at growth time.

Run the self-test:  python3 -m engine.branch1
"""
import math, os as _os
from .thresholds import REC
import numpy as np
_DEPDBG = bool(_os.environ.get('DEBUG_DEP'))
from scipy.spatial import cKDTree

# ------------------------------------------------------------------------------------------ spatial attraction
def attract(volume, lo, hi, n, seed=0, min_dist=0.0, weight=None, tries=60):
    """n attraction points inside a growth volume.

    volume(P) -> (N,) signed field, positive inside. weight(P) -> (N,) in 0..1 is an extra acceptance
    probability (put points on the outside of a crown, or away from an axis); None means uniform.
    min_dist keeps points apart by dart throwing on a grid; it costs a python loop, so leave it 0 for
    the fine stages and set it only where a coarse stage needs even spacing."""
    rng = np.random.default_rng(seed)
    lo = np.asarray(lo, float)
    hi = np.asarray(hi, float)
    out = []
    grid = {}
    cell = max(float(min_dist), 1e-9)
    if min_dist <= 0:
        for _ in range(tries):
            m = max(4000, 3 * (n - len(out)))
            P = lo + rng.random((m, 3)) * (hi - lo)
            ok = np.ones(m, bool) if volume is None else (volume(P) > 0)
            if weight is not None:
                ok &= rng.random(m) < np.clip(weight(P), 0, 1)
            take = P[ok][:n - len(out)]
            out.extend(take.tolist())
            if len(out) >= n:
                break
        return np.array(out, float) if out else np.zeros((0, 3))
    for _ in range(tries):
        m = max(4000, 3 * (n - len(out)))
        P = lo + rng.random((m, 3)) * (hi - lo)
        ok = np.ones(m, bool) if volume is None else (volume(P) > 0)
        if weight is not None:
            ok &= rng.random(m) < np.clip(weight(P), 0, 1)
        for p in P[ok]:
            if len(out) >= n:
                break
            k = tuple((p / cell).astype(np.int64))
            bad = False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        for q in grid.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                            if float(((p - q) ** 2).sum()) < min_dist * min_dist:
                                bad = True
                                break
                        if bad:
                            break
                    if bad:
                        break
                if bad:
                    continue
            grid.setdefault(k, []).append(p)
            out.append(p.tolist())
        if len(out) >= n:
            break
    return np.array(out, float) if out else np.zeros((0, 3))


def attract_clustered(volume, lo, hi, n, clusters=40, sigma=0.6, seed=0, weight=None):
    """Attraction points in clumps instead of a uniform fill. Light is not spread evenly through a crown: it
    comes in patches between the limbs, so the points a network grows toward are grouped, and the network
    leaves gaps between the groups. sigma is the clump radius in the same units as the volume."""
    rng = np.random.default_rng(seed)
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    centres = attract(volume, lo, hi, clusters, seed=seed, weight=weight)
    if not len(centres):
        return np.zeros((0, 3))
    per = int(np.ceil(n / max(len(centres), 1)))
    out = []
    for c in centres:
        P = c + rng.normal(0, sigma, (per, 3))
        ok = np.ones(len(P), bool) if volume is None else (volume(P) > 0)
        out.append(P[ok][:per])
    P = np.vstack(out)
    return P[:n] if len(P) > n else P


def _unit(v, eps=1e-9):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, eps)


# ------------------------------------------------------------------------------------------ 2 growth
def grow(seeds, points, step=0.12, influence=0.55, kill=0.24, max_iter=400, straight=0.35,
         tropism=(0.0, 0.0, 1.0), tropism_w=0.0, direction_field=None, direction_w=0.0,
         floor=None, max_nodes=400000, branch_min=0.0, seed_rng=0, max_turn=None,
         forward_only=False):
    """One colonisation run.

    seeds: list of (position, direction). Each seed starts a growing node; its parent is -1 in the returned
    array, so the caller joins the run to its own network by offsetting and re-pointing those.
    points: (N,3) attraction points.
    influence: a point pulls only on nodes within this distance. kill: a point is consumed when a node comes
    this close. step: how far a node advances per iteration. straight: how much a node keeps its own heading
    (0 = pure mean direction of the points, 1 = no turning). tropism/direction_field add a vector preference
    (light, gravity, a flow) with weights tropism_w/direction_w. floor: nodes are held at or above this z
    (a ground run that slides along the floor instead of leaving it).
    branch_min: a node needs at least this many claimed points to advance; raising it is what makes a weak
    branch die rather than crawl.

    Returns dict(P, parent, direction, gen): node positions, local parent (-1 = a seed), the heading each node
    was grown with, and the generation (iteration) it appeared in."""
    seeds = list(seeds)
    if not seeds:
        return dict(P=np.zeros((0, 3)), parent=np.zeros(0, int), direction=np.zeros((0, 3)), gen=np.zeros(0, int))
    P = [np.asarray(s[0], float) for s in seeds]
    par = [-1] * len(seeds)
    dirs = [_unit(s[1]) for s in seeds]
    gen = [0] * len(seeds)
    active = list(range(len(seeds)))
    SUMANG, NEARANG, NCLAIM = [], [], []
    BLEND = []          # per node: (angle between the blended request and the attraction it came from,
    #                                    angle between the previous heading and that same attraction)
    alive = np.asarray(points, float).reshape(-1, 3)
    trop = _unit(np.asarray(tropism, float)) if tropism_w else None
    it = 0
    while len(alive) and it < max_iter and len(P) < max_nodes:
        it += 1
        A = np.array([P[i] for i in active])
        d, idx = cKDTree(A).query(alive, distance_upper_bound=influence)
        ok = idx < len(A)
        if not ok.any():
            break
        claimed = alive[ok]
        owner = idx[ok]
        if forward_only:
            # AN ATTRACTOR BEHIND THE TIP IS ONE THE BRANCH HAS ALREADY PASSED. Inside a hollow crown every node
            # sees shell in all directions, so an unrestricted sum cancels to horizontal however the volume is
            # shaped (measured: 93.6-106.4 deg from vertical at every stage, filled or shelled). Keeping only the
            # points ahead of the heading makes the request a direction the branch can actually follow.
            _dv = claimed - A[owner]
            _hd = np.array([dirs[active[o]] for o in owner])
            _m = np.einsum('ij,ij->i', _dv, _hd) > 0.0
            claimed, owner = claimed[_m], owner[_m]
            if not len(claimed):
                break
        v = _unit(claimed - A[owner])
        sums = np.zeros((len(active), 3))
        cnt = np.zeros(len(active))
        np.add.at(sums, owner, v)
        np.add.at(cnt, owner, 1)
        fresh = np.nonzero(cnt > branch_min)[0]
        if not len(fresh):
            break
        newP = np.zeros((len(fresh), 3))
        newd = np.zeros((len(fresh), 3))
        for k, j in enumerate(fresh):
            i = active[j]
            d_attr = _unit(sums[j])
            d0 = d_attr
            if straight:
                d0 = _unit(d0 + straight * dirs[i])
            if trop is not None:
                d0 = _unit(d0 + tropism_w * trop)
            if direction_field is not None:
                df = np.asarray(direction_field(P[i][None]), float).reshape(3)
                d0 = _unit(d0 + direction_w * _unit(df))
            if max_turn is not None:
                # a direction constraint in the integrator itself, not in any one stage: the heading may turn by
                # at most max_turn degrees per step. Both hierarchies inherit it, so a wandering crown and a
                # wandering root either both straighten or the constraint is in the wrong place.
                prev = dirs[i]
                ca = float(np.clip(np.dot(prev, d0), -1.0, 1.0))
                perp = d0 - prev * ca
                np_ = float(np.linalg.norm(perp))
                # max_turn is degrees per metre, so the constraint is a curvature bound rather than a per-step
                # count: two runs with different steps must feel the same limit.
                lim = np.radians(float(max_turn) * float(step))
                if ca < np.cos(lim):
                    if np_ > 1e-9:
                        u = perp / np_
                        d0 = _unit(prev * np.cos(lim) + u * np.sin(lim))
                    else:
                        d0 = prev
            # the deciding question, answered per node: the SUM of every claimed point's direction, and the
            # NEAREST single point's direction. If they differ, a nearest-point rule would drag a branch
            # sideways through a succession of neighbours even though the volume says otherwise.
            _own = claimed[owner == j]
            if len(_own):
                _sum_d = _unit(_own.mean(0) - P[i])
                _near = _own[int(np.argmin(np.linalg.norm(_own - P[i], axis=1)))]
                _near_d = _unit(_near - P[i])
                SUMANG.append(float(np.degrees(np.arccos(np.clip(_sum_d[2], -1, 1)))))
                NEARANG.append(float(np.degrees(np.arccos(np.clip(_near_d[2], -1, 1)))))
                NCLAIM.append(len(_own))
            _ca = float(np.clip(np.dot(d_attr, d0), -1.0, 1.0))
            _ca2 = float(np.clip(np.dot(d_attr, dirs[i]), -1.0, 1.0))
            BLEND.append((np.degrees(np.arccos(_ca)), np.degrees(np.arccos(_ca2))))
            p = P[i] + step * d0
            if floor is not None and p[2] < floor:
                p[2] = floor
            newP[k] = p
            newd[k] = d0
        base = len(P)
        for k, j in enumerate(fresh):
            P.append(newP[k])
            par.append(active[j])
            dirs.append(newd[k])
            gen.append(it)
        dk, _ = cKDTree(newP).query(alive, distance_upper_bound=kill)
        alive = alive[~(dk < kill)]
        active = list(range(base, len(P)))
    bl = np.array(BLEND) if BLEND else np.zeros((0, 2))
    return dict(P=np.array(P, float), parent=np.array(par, int), direction=np.array(dirs, float),
                gen=np.array(gen, int),
                blend_dev=float(bl[:, 0].mean()) if len(bl) else float('nan'),
                attr_vs_heading=float(bl[:, 1].mean()) if len(bl) else float('nan'),
                sum_deg=float(np.mean(SUMANG)) if SUMANG else float('nan'),
                near_deg=float(np.mean(NEARANG)) if NEARANG else float('nan'),
                n_claim=float(np.mean(NCLAIM)) if NCLAIM else float('nan'))


# ------------------------------------------------------------------------------------------ the graph
class LevelLaw:
    """The branching law, stated rather than implied: per level, how many children a parent leaves, and how the
    children compare with the parent. One child continues the axis (the leader) at 0.7-0.9 of the parent's
    radius and most of its length; the rest are laterals, much thinner and shorter. The first split is the
    biggest and each level divides less than the one before it. That single apical term is what produces a
    visible path from the ground to the top of the crown, and with it the taper and the hierarchy arrive
    together. Area conservation is checked, not assumed: leader^2 + laterals * lateral^2 should come to 1."""

    def __init__(self, branch_ratio=(4, 3, 3, 2, 2), leader_radius=(0.80, 0.78, 0.76, 0.74, 0.72),
                 lateral_radius=(0.42, 0.38, 0.34, 0.31, 0.28), lateral_length=(0.72, 0.68, 0.64, 0.60, 0.56),
                 leader_length=(0.86, 0.84, 0.82, 0.80, 0.78)):
        self.branch_ratio = list(branch_ratio)
        self.leader_radius = list(leader_radius)
        self.lateral_radius = list(lateral_radius)
        self.lateral_length = list(lateral_length)
        self.leader_length = list(leader_length)

    def at(self, level):
        i = min(level, len(self.branch_ratio) - 1)
        return dict(branch_ratio=self.branch_ratio[i], leader_radius=self.leader_radius[i],
                    lateral_radius=self.lateral_radius[i], lateral_length=self.lateral_length[i],
                    leader_length=self.leader_length[i])

    def area_residual(self, level):
        """How far a level's radii are from conserving area: 1.0 conserves, <1 thins too fast, >1 thickens."""
        t = self.at(level)
        return float(t['leader_radius'] ** 2 + max(0, t['branch_ratio'] - 1) * t['lateral_radius'] ** 2)

    def table(self, levels=5):
        lines = []
        for d in range(levels):
            t = self.at(d)
            lines.append('law level %d: %d children (1 leader + %d laterals), leader radius %.2f, lateral radius '
                         '%.2f, lateral length %.2f, leader length %.2f, area %.2f'
                         % (d, t['branch_ratio'], max(0, t['branch_ratio'] - 1), t['leader_radius'],
                            t['lateral_radius'], t['lateral_length'], t['leader_length'], self.area_residual(d)))
        return lines


class Network:
    """A branching network: nodes, one parent per node, and everything derived from that.

    The caller assembles the node cloud (a stem path, one or more colonisation runs joined to it, more runs
    for another system such as roots) and this class derives the rest: branches, hierarchy, radii, kinds.
    Every derived table is a column, so nothing downstream has to know how the cloud was made."""

    def __init__(self, nodes, parent, system=None, lateral=None):
        self.P = np.asarray(nodes, float).reshape(-1, 3)
        self.parent = np.asarray(parent, int).reshape(-1)
        self.n = len(self.P)
        self.system = np.asarray(system if system is not None else ['main'] * self.n, dtype=object)
        # lateral[i]: node i begins a new branch by construction (the first node of a growth run seeded from
        # an existing network is a lateral, not a continuation of the branch it left from)
        self.lateral = np.zeros(self.n, bool) if lateral is None else np.asarray(lateral, bool).reshape(-1)
        self.children = [[] for _ in range(self.n)]
        for i, p in enumerate(self.parent):
            if p >= 0:
                self.children[int(p)].append(i)
        self.seg_len = np.zeros(self.n)
        for i, p in enumerate(self.parent):
            if p >= 0:
                self.seg_len[i] = float(np.linalg.norm(self.P[i] - self.P[int(p)]))
        self.r = np.zeros(self.n)                 # radius at each node (stage 3)
        self.branch_of = np.full(self.n, -1, int)
        self.branches = []                        # list of dict(path=[nodes], parent=branch id, tip=node)
        self.bparent = np.zeros(0, int)
        self.depth = np.zeros(0, int)
        self.order = np.zeros(0, int)
        self.kind = np.zeros(0, dtype=object)
        self.load = np.zeros(self.n)

    # ---- 2b contraction: the axis runs through a fork, every lateral is its own branch
    def contract(self):
        kids = self.children
        size = np.ones(self.n, int)                  # subtree size, once: the axis rule asks for it at every fork
        for i in reversed(self._topo_nodes()):
            for k in kids[i]:
                size[i] += size[k]
        roots = [i for i in range(self.n) if self.parent[i] < 0]
        starts = set(roots)
        starts.update(int(i) for i in np.nonzero(self.lateral)[0])
        for i in range(self.n):
            if len(kids[i]) >= 2:
                starts.update(kids[i])                 # every child of a fork begins a branch
        # a node with no parent that is not a root start is impossible; walk every branch down its axis
        starts = sorted(starts)
        taken = np.zeros(self.n, bool)
        branches = []
        for s in starts:
            if taken[s]:
                continue
            path = [s]
            taken[s] = True
            cur = s
            while True:
                if not kids[cur]:
                    break
                if len(kids[cur]) == 1:
                    if self.lateral[kids[cur][0]]:
                        break                          # the branch ends here; a lateral starts its own
                    nxt = kids[cur][0]
                else:
                    # the axis continues along the child that carries the most of the network AND keeps the
                    # heading: a limb leaving at a wide angle is a lateral even when it is large, which is what
                    # keeps a stem a stem through every socket on it
                    p = self.parent[cur]
                    d0 = _unit(self.P[cur] - self.P[p]) if p >= 0 else None
                    score = []
                    for k in (kids[cur] if all(self.lateral[k] for k in kids[cur]) else [k for k in kids[cur] if not self.lateral[k]]):
                        sc = float(size[k])
                        if d0 is not None:
                            c = float(np.dot(d0, _unit(self.P[k] - self.P[cur])))
                            sc *= 0.5 + 0.5 * max(c, 0.0)
                        score.append(sc)
                    nxt = kids[cur][int(np.argmax(score))]
                if taken[nxt]:
                    break
                path.append(nxt)
                taken[nxt] = True
                cur = nxt
            branches.append(dict(path=path, tip=path[-1], start=s))
        for b, br in enumerate(branches):
            for i in br['path']:
                self.branch_of[i] = b
        # parent branch: the branch that owns the start node's parent
        bparent = np.full(len(branches), -1, int)
        for b, br in enumerate(branches):
            p = self.parent[br['start']]
            if p >= 0:
                bparent[b] = self.branch_of[p]
        self.branches = branches
        self.bparent = bparent
        # depth from the axis, and Strahler order, both read off the branch tree
        bchildren = [[] for _ in branches]
        for b, p in enumerate(bparent):
            if p >= 0:
                bchildren[p].append(b)
        self.bchildren = bchildren
        depth = np.zeros(len(branches), int)
        for b in self._topo_branches():
            if bparent[b] >= 0:
                depth[b] = depth[bparent[b]] + 1
        order = np.ones(len(branches), int)
        for b in reversed(self._topo_branches()):
            ks = [order[c] for c in bchildren[b]]
            if not ks:
                order[b] = 1
            else:
                ks.sort(reverse=True)
                order[b] = ks[0] if (len(ks) == 1 or ks[0] > ks[1]) else ks[0] + 1
        self.depth = depth
        self.order = order
        return self

    def _subtree_size(self, i):
        s, stack = 0, [i]
        while stack:
            k = stack.pop()
            s += 1
            stack.extend(self.children[k])
        return s

    def _topo_branches(self):
        """Branch ids in order of increasing depth (parents before children)."""
        out, stack = [], [b for b, p in enumerate(self.bparent) if p < 0]
        while stack:
            b = stack.pop(0)
            out.append(b)
            stack.extend(self.bchildren[b])
        return out

    # ---- STAGE LEDGER: every stage that writes geometry records what it wrote.
    def stage(self, name):
        """Record a fingerprint of the geometry as this stage leaves it. A later stage that silently resets an
        earlier one shows up as a fingerprint returning to an earlier value, which no amount of reading the code
        catches reliably: it happened twice in this project (the bump erased after the sweep, the leader taper
        overwritten by apply_profile)."""
        import hashlib as _h
        if not hasattr(self, 'ledger'):
            self.ledger = []
        _r = _h.md5(np.ascontiguousarray(np.round(np.asarray(self.r, float), 6)).tobytes()).hexdigest()[:8]
        _p = _h.md5(np.ascontiguousarray(np.round(np.asarray(self.P, float), 6)).tobytes()).hexdigest()[:8]
        self.ledger.append((str(name), _r, _p, int(len(self.r))))
        return self

    def stage_report(self):
        led = getattr(self, 'ledger', [])
        if not led:
            return []
        out = ['  STAGE LEDGER  stage                     r-hash    P-hash    nodes']
        seen = {}
        for k, (nm, rh, ph, n) in enumerate(led):
            out.append('  %-26s %s  %s  %6d' % (nm, rh, ph, n))
            if k and rh == led[k - 1][1] and ph == led[k - 1][2]:
                out.append('    ^ NO EFFECT: identical to the stage before it')
            for j in range(k - 1):
                if rh == led[j][1] and ph == led[j][2]:
                    out.append('    ^ RESET: this stage left the geometry exactly as "%s" did, so "%s" between '
                               'them was overwritten' % (led[j][0], led[j + 1][0]))
        return out

    # ---- 3 taper: the pipe model over the node graph
    def pipe(self, exponent=2.3, tip_radius=0.004, taper_smooth=0.35, base_radius=None, axial_taper=0.0):
        """r_parent^n = sum(r_child^n), applied at every node: a node's radius is what its subtree has to
        carry, so the trunk is thick because the whole network hangs on it, and the finest twig is thin
        because nothing hangs on it. The branch axis then carries the taper down its own length, which is
        the same equation read one node at a time."""
        r = np.zeros(self.n)
        for i in reversed(self._topo_nodes()):
            ks = self.children[i]
            if not ks:
                r[i] = tip_radius
            else:
                r[i] = float((np.sum(r[ks] ** exponent)) ** (1.0 / exponent))
        # KEEP THE BOTTOM-UP RESULT, because every later step multiplies or clamps it and a radius nobody can
        # attribute to a step is a radius nobody can debug. The scene prints pipe vs final at the axis forks.
        self.r_pipe = r.copy()
        # a branch's own profile: smooth along the axis, then never let it grow toward the tip
        for br in self.branches:
            path = br['path']
            if len(path) < 2:
                continue
            v = r[path].copy()
            for _ in range(2):
                v[1:-1] = (1 - taper_smooth) * v[1:-1] + taper_smooth * 0.5 * (v[:-2] + v[2:])
            v = np.minimum.accumulate(v)
            if axial_taper > 0.0:
                # taper along the axis itself: the pipe law sets a node's radius from what hangs on it, so an
                # unbranched chain has r_i = r_child at every node and comes out as a cylinder. A real axis
                # thins as it goes whether or not it branches, so the law carries that separately.
                seg = np.linalg.norm(np.diff(self.P[path], axis=0), axis=1)
                s = np.concatenate([[0.0], np.cumsum(seg)])
                if s[-1] > 1e-9:
                    v = v * (1.0 - float(axial_taper) * (s / s[-1]))
                v = np.maximum(v, tip_radius * 0.5)
            r[path] = v
        # a fork can hand a child a radius larger than its parent's, because each branch axis smooths its own
        # profile; the pipe model says no node carries more than what hangs on it, so clamp down the graph
        n_clamped, worst = 0, 1.0
        for i in self._topo_nodes():
            q = self.parent[i]
            if q >= 0 and r[i] > r[q]:
                n_clamped += 1
                worst = max(worst, float(r[i]) / max(1e-9, float(r[q])))
                r[i] = r[q]
        self.clamped_nodes, self.clamp_worst = n_clamped, worst
        if base_radius is not None:
            # the graph fixes the DISTRIBUTION of size (who carries what); the absolute size is a scene number.
            # Scaling every radius keeps the ratios and every taper, and lets a network be built at any scale.
            roots = [b for b, p in enumerate(self.bparent) if p < 0]
            top = max([r[self.branches[b]['path'][0]] for b in roots], default=0.0)
            if top > 0:
                r *= float(base_radius) / top
        self.r = r
        self.exponent = exponent
        self.tip_radius = tip_radius
        return self

    def _topo_nodes(self):
        out, stack = [], [i for i in range(self.n) if self.parent[i] < 0]
        while stack:
            i = stack.pop()
            out.append(i)
            stack.extend(self.children[i])
        return out

    # ---- hierarchy labels, read off the graph
    def kinds(self, names=('axis', 'primary', 'secondary', 'twig', 'fine')):
        """A branch's kind is its depth from the axis, capped at the last name. Nothing is typed at growth
        time: the depth is the number of forks the network had to pass through to reach it, so a branch that
        competes its way up the tree is a primary and one that lives on a primary is a secondary."""
        d = self.depth
        k = np.array([names[min(int(x), len(names) - 1)] for x in d], dtype=object)
        self.kind = k
        return self

    def stats(self):
        kinds = {}
        for b, k in enumerate(self.kind):
            e = kinds.setdefault(k, dict(branches=0, nodes=0, length=0.0))
            e['branches'] += 1
            e['nodes'] += len(self.branches[b]['path'])
            e['length'] += float(sum(self.seg_len[i] for i in self.branches[b]['path']))
        hist = np.bincount(self.depth) if len(self.depth) else np.zeros(1, int)
        return dict(kinds=kinds, depth_hist=hist, n_nodes=self.n, n_branches=len(self.branches),
                    r_base=float(self.r[[b for b, p in enumerate(self.bparent) if p < 0][0]]) if len(self.branches) else 0.0,
                    r_min=float(self.r[self.r > 0].min()) if (self.r > 0).any() else 0.0,
                    r_max=float(self.r.max()) if self.n else 0.0)

    # ---- 4 mechanics
    def mechanics(self, droop=0.0, modulus=1.0, floor=None, collisions=0, collision_margin=0.02,
                  collision_iters=3, smooth=0.0, max_droop=0.35, collision_min_radius=0.02):
        """Two loads, in order.

        droop: a branch bends under what it carries. Each node is rotated about its support by an angle that
        grows with the mass above it and with the span, and falls with its own stiffness (a tube's second
        moment is r^4): theta = droop * load * L^2 / (modulus * r^4), clamped. Applied down the graph, the
        rotations accumulate toward the tips, so a limb sags as one curve and not as a translated copy.
        collisions: branches that come within the sum of their radii plus a margin are pushed apart along the
        line between them. Only the push is applied, so the network stays connected and the paths only bend.
        """
        if droop:
            self._mass()
            disp = np.zeros((self.n, 3))
            order = self._topo_nodes()
            for i in order:
                p = self.parent[i]
                if p < 0:
                    continue
                L = self.seg_len[i]
                st = max(self.r[i] ** 4, 1e-12)
                ang = min(max_droop, droop * self.load[i] * L * L / (modulus * st))
                if ang <= 0:
                    disp[i] = disp[p]
                    continue
                d = self.P[i] - self.P[p]
                g = np.array([0.0, 0.0, -1.0])
                axis = np.cross(d, g)
                na = np.linalg.norm(axis)
                if na < 1e-9:
                    disp[i] = disp[p]
                    continue
                axis /= na
                R = _rot(axis, ang)
                disp[i] = disp[p] + (R @ d - d)
            for i in order:
                self.P[i] += disp[i]
        if collisions:
            self._collide(collision_margin, collision_iters, min_radius=collision_min_radius)
        if smooth:
            for br in self.branches:
                path = br['path']
                if len(path) < 3:
                    continue
                Q = self.P[path].copy()
                for _ in range(int(smooth)):
                    Q[1:-1] = 0.5 * Q[1:-1] + 0.25 * (Q[:-2] + Q[2:])
                self.P[path] = Q
        if floor is not None:
            self.P[:, 2] = np.maximum(self.P[:, 2], floor)
        self._recompute()
        return self

    def _mass(self):
        m = np.zeros(self.n)
        for i in reversed(self._topo_nodes()):
            own = np.pi * self.r[i] ** 2 * max(self.seg_len[i], 1e-6) * 1.0
            m[i] = own + float(np.sum(m[self.children[i]]))
        self.load = m
        return m

    def _collide(self, margin, iters, min_radius=0.0, max_pairs=400000):
        # only the members thick enough to be worth separating: a twig that grazes another twig is not a
        # collision a viewer can see, and searching every pair at the thickest radius is what costs memory
        segs = [(i, self.parent[i]) for i in range(self.n)
                if self.parent[i] >= 0 and 0.5 * (self.r[i] + self.r[self.parent[i]]) >= min_radius]
        if not segs:
            return
        A = np.array([self.P[a] for a, _ in segs])
        B = np.array([self.P[b] for _, b in segs])
        ra = np.array([self.r[a] for a, _ in segs])
        rb = np.array([self.r[b] for _, b in segs])
        rr = 0.5 * (ra + rb) + margin
        segs_i = np.array(segs, int)
        mid = 0.5 * (A + B)
        push = np.zeros((self.n, 3))
        cnt = np.zeros(self.n)
        for _ in range(int(iters)):
            tr = cKDTree(mid)
            pairs = tr.query_pairs(float(2 * rr.max()), output_type='ndarray')
            if not len(pairs):
                break
            if len(pairs) > max_pairs:
                pairs = pairs[::int(np.ceil(len(pairs) / max_pairs))]
            i, j = pairs[:, 0], pairs[:, 1]
            keep = rr[i] + rr[j] > 0
            i, j = i[keep], j[keep]
            # closest points between the two segments (a cheap midpoint-to-midpoint push is enough here)
            dvec = mid[j] - mid[i]
            dist = np.linalg.norm(dvec, axis=1)
            need = rr[i] + rr[j]
            over = need - dist
            sel = over > 1e-6
            if not sel.any():
                break
            i, j, dvec, dist, over = i[sel], j[sel], dvec[sel], dist[sel], over[sel]
            nd = np.where(dist[:, None] < 1e-9, np.array([[1.0, 0, 0]]), dvec / np.maximum(dist[:, None], 1e-9))
            step = 0.5 * over[:, None] * nd
            ai, bi = segs_i[:, 0][i], segs_i[:, 1][i]
            aj, bj = segs_i[:, 0][j], segs_i[:, 1][j]
            np.add.at(push, ai, -step); np.add.at(push, bi, -step)
            np.add.at(push, aj, step); np.add.at(push, bj, step)
            np.add.at(cnt, ai, 1.0); np.add.at(cnt, bi, 1.0)
            np.add.at(cnt, aj, 1.0); np.add.at(cnt, bj, 1.0)
            m = cnt > 0
            self.P[m] += push[m] / cnt[m][:, None]
            push[:] = 0
            cnt[:] = 0
            A = np.array([self.P[a] for a, _ in segs])
            B = np.array([self.P[b] for _, b in segs])
            mid = 0.5 * (A + B)

    def _recompute(self):
        for i, p in enumerate(self.parent):
            if p >= 0:
                self.seg_len[i] = float(np.linalg.norm(self.P[i] - self.P[int(p)]))

    # ---- 5 surface
    def sweep(self, facet=0.02, min_sides=4, max_sides=24, station=0.0, cap='round', shape=None):
        """Variable-radius sweep of every branch: one tube per branch, sides from the radius (a tube is only
        as round as its own size needs), a radius at every station, round caps at the tips. Returns a list of
        (V, F, branch id) so the caller can group them by kind or colour."""
        out = []
        skipped = []
        for b, br in enumerate(self.branches):
            path = br['path']
            # A ONE-NODE BRANCH IS A REAL INTERNODE, NOT NOTHING. Measured: 944 branches carry a single node that sits
            # one internode (median 0.0900 m) from the node it attaches to, so each is 9 cm of branch whose segment
            # belonged to no branch and was never meshed. They are skipped only when they have no parent, because then
            # there is no segment at all.
            if len(path) < 2 and int(self.bparent[b]) < 0:
                skipped.append(b)
                continue
            Q = self.P[path]
            r = self.r[path]
            # THE FIRST INTERNODE OF EVERY BRANCH WAS NEVER MESHED. `path` starts at the branch's own first node,
            # which sits one internode (median 9.0 cm) beyond the node where the branch attaches; the attach node
            # itself is exactly on the parent's polyline (median 0.000000 m over 1491 branches). So every branch's
            # tube began in mid-air, buried inside a thick parent and floating clear of a thin one: measured on the
            # twig inset, 6.5 cm of air at the base of a twig whose parent radius is 4.7 mm. Prepending the attach
            # node with the branch's OWN base radius closes it without thickening the child.
            import os as _os2
            if not _os2.environ.get('ATTACH_OFF'):
                _pn = int(self.parent[path[0]])
                if _pn >= 0:
                    Q = np.vstack([self.P[_pn][None], Q])
                    r = np.concatenate([[r[0]], r])
            if station > 0:
                Q, r = _resample_radius(Q, r, station)
            sides = int(np.clip(np.ceil(2 * np.pi * float(r.max()) / facet), min_sides, max_sides))
            sh = None if shape is None else (lambda u, th, Bv, Nv, b=b: shape(b, u, th, Bv, Nv))
            V, F = _tube(Q, r, sides, cap=cap, shape=sh)
            out.append((V, F, b))
        # A BUILDER THAT SKIPS INPUT MUST REPORT WHAT IT SKIPPED, every run. `sweep` used to drop every branch with
        # len(path) < 2 in silence, and 944 one-node branches (85 m of short shoot) were in the graph and absent from
        # every picture. A picture cannot show what was never drawn.
        self.swept = len(out)
        self.skipped = len(skipped)
        print('  SWEEP: %d branches meshed, %d skipped%s'
              % (len(out), len(skipped),
                 (' (%s, no segment to mesh)' % ', '.join(sorted({self.kind[b] for b in skipped}))) if skipped else ''))
        return out

    def taper_tips(self, frac=0.3, cap=0.02, floor=0.05, name='tip taper'):
        """A TERMINAL BRANCH ENDS IN A POINT, NOT A CUT. Its radius is scaled to `floor` of itself at the tip and back
        to full over L = min(frac x its own length, cap), measured along its own arc length. The fraction keeps a short
        twig proportional (a fixed 2 cm would eat two thirds of it) and the cap keeps a long branch from tapering over a
        visible distance. Keys on a branch having no children, so no kind is named."""
        kids = {}
        for b in range(len(self.branches)):
            p = int(self.bparent[b])
            if p >= 0:
                kids[p] = kids.get(p, 0) + 1
        n = 0
        Ls = []
        for b, br in enumerate(self.branches):
            if kids.get(b, 0):
                continue
            path = br['path']
            if len(path) < 2:
                continue
            Q = self.P[path]
            s_ = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
            total = float(s_[-1])
            L = min(float(frac) * total, float(cap))
            if L <= 1e-9 or total <= 1e-9:
                continue
            w = np.clip((total - s_) / L, 0.0, 1.0)
            self.r[path] = self.r[path] * np.maximum(float(floor), w)
            n += 1
            Ls.append(L)
        self.stage(name)
        return n, (float(np.median(Ls)) if Ls else 0.0)

    def bump_departures(self, h=0.12, w=1.8, min_ratio=0.25, child_k=1.0, ramp_power=2.0, min_width=0.0):
        """A COLLAR IS A LOCAL INCREASE IN THE PARENT'S OWN RADIUS, NOT A SEPARATE SOLID. Unioning a fillet
        solid onto a parent and child leaves two radii meeting at a corner, and the union of two tubes is a
        swelling whatever the fillet is - measured: 13 collar components on a trunk with 7 attachments, visible as
        a string of beads, unchanged when the fillet was halved. Bumping the parent's radius along its own arc
        length keeps the stem ONE surface.

        The bump is the MAXIMUM of the departures' Gaussians, not their product: overlapping departures near the
        base must not compound (measured when they did: 455 departures compounded the stem radius at 1 m from
        0.68 to 1.32). A departure counts only when the child is a real fraction of the parent's radius, so twig
        attachments do not thicken a limb. Returns the number of departures that produced a bump."""
        prof = {}
        n = 0
        _rat, _amp, _rmp = [], [], []
        for b, br in enumerate(self.branches):
            p = self.bparent[b]
            if p < 0:
                continue
            node = br['start']
            pn = int(self.parent[node])
            ppath = self.branches[p]['path']
            if pn not in ppath:
                continue
            rp = float(self.r[pn])
            rc = float(self.r[node])
            if rp <= 0 or rc <= 0:
                continue
            # A THRESHOLD ON A CONTINUOUS RATIO IS A STEP, and in a picture a step reads as inconsistency: a
            # child at 0.26 of its parent gets a collar and one at 0.24 gets none. The size ramps from zero
            # instead, with a declared exponent, so every junction of the same ratio swells the same amount and
            # the collar disappears smoothly as the child does. min_ratio is now the scale of the ramp, not a gate.
            # LIVENESS: BUMP_RAMP_OFF=1 sets the clip to a constant 1.0 with everything else fixed, which is the
            # only way to show whether the clip changes the output at all.
            if _os.environ.get('BUMP_RAMP_OFF'):
                _ramp = 1.0
            else:
                _ramp = float(np.clip((rc / max(1e-9, rp) / max(1e-9, float(min_ratio))) ** float(ramp_power), 0.0, 1.0))
            k = ppath.index(pn)
            Q = self.P[ppath]
            s_ = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
            # THE BUMP'S AXIAL REACH SCALES WITH THE PARENT RADIUS, so on a thin upper stem the same 12% lands over
            # a few centimetres and reads as a kink: measured 0.47 m of stem at z 8.91 and 0.16 m at z 15.53 for the
            # same amplitude. min_width puts a floor under the reach so the collar is distributed where the stem is
            # thin, without changing its height.
            width = max(1e-9, float(w) * rp, float(min_width))
            g = np.exp(-((s_ - float(s_[k])) / width) ** 2)
            # THE SWELL'S HEIGHT IS CARRIED BY THE CHILD, NOT BY THE PARENT. A bump taller than the child's own
            # radius is a pimple by construction: the parent bulges and the child never rises out of it.
            # Measured on the stem: 0.048 m swell where the child is 0.105 m, visible as a knob in silhouette.
            amp = _ramp * min(float(h), float(child_k) * rc / rp)
            _rat.append(rc / rp); _amp.append(amp); _rmp.append(_ramp)
            g = amp * g
            prof[p] = g if p not in prof else np.maximum(prof[p], g)
            n += 1
        for b, g in prof.items():
            self.r[self.branches[b]['path']] *= (1.0 + g)
        if _os.environ.get('BUMP_NPZ') and prof:
            import hashlib as _hl
            _keys = sorted(prof)
            _flat = np.concatenate([prof[b] for b in _keys])
            np.savez(_os.environ['BUMP_NPZ'], keys=np.array(_keys), flat=np.round(_flat, 9),
                     r=np.asarray(self.r, float), P=np.asarray(self.P, float),
                     rp=np.asarray(getattr(self, 'r_pipe', np.zeros(self.n)), float),
                     order=np.asarray(self.order, int) if hasattr(self, 'order') else np.zeros(self.n, int))
            print('  bump gains: %d junctions, %d prof points, md5 %s, max gain %.4f, r md5 %s'
                  % (n, len(_flat), _hl.md5(np.ascontiguousarray(np.round(_flat, 6)).tobytes()).hexdigest()[:8],
                     float(_flat.max()), _hl.md5(np.ascontiguousarray(np.round(np.asarray(self.r, float), 6)).tobytes()).hexdigest()[:8]))
        # THE COLLAR'S SIZE AT THE MEDIAN RATIO, printed so the number exists instead of being argued about: the
        # ramp makes the collar a function of the child/parent ratio, so the median ratio is where half the
        # junctions sit and its contribution is what the typical junction actually gains.
        if _rat:
            _mr = float(np.median(_rat)); _mrm = float(np.median(_rmp)); _ma = float(np.median(_amp))
            _full = sum(1 for v in _rmp if v >= 0.999)
            print('  collar ramp: %d departures, ratio p10/50/90 %.3f/%.3f/%.3f, ramp at median %.3f,'
                  ' radius gain at median %.2f%%, %d at full ramp, %d below the ramp scale'
                  % (n, float(np.percentile(_rat, 10)), _mr, float(np.percentile(_rat, 90)), _mrm,
                     100.0 * _ma, _full, sum(1 for v in _rmp if v <= 0.0)))
        return n

    def collars(self, min_radius=0.035, fillet=0.75, h_rel=4.0, sides_up=(0, 0, 1), max_depth=3, max_count=64):
        """Fillet-union collars at the forks, through core/skin1.py (the skinning engine's operator, not a
        second blend). For a fork whose branches are thick enough to show a crease, the parent and child are
        rebuilt as two capped sweep fields and joined with fillet_union: min(a,b) everywhere except inside
        the corner, where it is an arc tangent to both surfaces, so the join is G1 and only the crease gains
        material. The collar solid is slightly inside both tubes and only reaches outside them in the crease,
        so what shows in the render is the fillet and nothing else.

        Returns a list of (V, F, branch id). Cheap: each collar is meshed in its own small box."""
        import sys, os
        here = os.path.dirname(os.path.abspath(__file__))
        root = os.path.dirname(here)
        if os.path.join(root, 'core') not in sys.path:
            sys.path.insert(0, os.path.join(root, 'core'))
        import core41, core12, skin1
        out = []
        for b, br in enumerate(self.branches):
            p = self.bparent[b]
            if p < 0:
                continue
            node = br['start']
            rp = float(self.r[self.parent[node]])
            rc = float(self.r[node])
            if min(rp, rc) < min_radius or self.depth[b] > max_depth:
                continue
            # A COLLAR BELONGS ONLY WHERE A BRANCH ACTUALLY DEPARTS. A fork in the parent's own chain - a
            # segment boundary with no lateral leaving - has nothing to blend, and collaring it puts a swelling
            # at every joint, which is what turns a trunk into a string of beads (13 collar components on a
            # trunk with 7 real attachments).
            if not bool(self.lateral[node]):
                continue
            if len(out) >= max_count:
                break
            # the two tubes, cut back to a short run either side of the fork
            ppath = self.branches[p]['path']
            k = ppath.index(self.parent[node]) if self.parent[node] in ppath else len(ppath) - 1
            pa = ppath[max(0, k - 2):k + 3]
            cpath = br['path'][:min(4, len(br['path']))]
            if len(pa) < 2 or len(cpath) < 2:
                continue
            A = self.P[pa]
            C = self.P[cpath]
            ra = float(self.r[pa[-1]])
            rca = float(self.r[cpath[0]])
            secA = (lambda u, ra=ra: (np.full(np.shape(u), 0.995 * ra), np.full(np.shape(u), 0.995 * ra), np.full(np.shape(u), 2.0), 0 * u, 0 * u))
            secC = (lambda u, rca=rca: (np.full(np.shape(u), 0.995 * rca), np.full(np.shape(u), 0.995 * rca), np.full(np.shape(u), 2.0), 0 * u, 0 * u))
            try:
                fa = core41.sweep_field(A, secA, ds=0.02, up=sides_up, cap='round')
                fc = core41.sweep_field(C, secC, ds=0.02, up=sides_up, cap='round')
            except Exception as e:
                if os.environ.get('BRANCH1_DEBUG'):
                    print('collar failed at branch %d: %r' % (b, e))
                continue
            rr = float(fillet) * min(ra, rca)
            f = lambda Q, fa=fa, fc=fc, rr=rr: skin1.fillet_union(fa(Q), fc(Q), rr)
            mid = 0.5 * (self.P[node] + self.P[self.parent[node]])
            span = max(3.0 * max(ra, rca), 4.0 * rr)
            lo = mid - span
            hi = mid + span
            # h is bounded below by the grid budget, not only by the radius: a collar box can be a metre
            # across, and a 4 mm voxel over that is 135 million samples.
            h = max(min(ra, rca) / float(h_rel), 0.004, span / 110.0)
            if os.environ.get('BRANCH1_DEBUG'):
                n_est = int(np.prod(np.floor((hi - lo) / h))) if h > 0 else -1
                print('  collar %d: rp %.3f rc %.3f span %.2f h %.4f samples %d' % (b, rp, rc, span, h, n_est),
                      flush=True)
            try:
                V, F, _n = core12.mesh_extract(f, lo, hi, h=h)
            except Exception as e:
                if os.environ.get('BRANCH1_DEBUG'):
                    print('collar failed at branch %d: %r' % (b, e))
                continue
            if len(F):
                out.append((V, F, b))
        return out

    def check_law(self, law, levels=5):
        """Measure the tree against a LevelLaw. Per level: children per parent against the law's count, the
        thickest child's radius ratio against the law's leader, the median child's against its laterals, and
        the spread of child radii at that level. A level whose spread spans an order of magnitude is a mixture
        of two different things wearing one level number, which is the signature of placement deciding
        topology instead of the law."""
        nb = len(self.branches)
        kids = np.zeros(nb, int)
        for b in range(nb):
            q = int(self.bparent[b])
            if q >= 0:
                kids[q] += 1
        r0 = np.array([float(self.r[self.branches[b]['path'][0]]) for b in range(nb)])
        out = []
        for d in range(levels):
            bs = [b for b in range(nb) if int(self.depth[b]) == d]
            if not bs:
                continue
            ratios = np.array([r0[b] / max(1e-9, r0[int(self.bparent[b])]) for b in bs if int(self.bparent[b]) >= 0])
            tgt = law.at(d)
            pc = []
            for b in bs:
                pth = self.P[self.branches[b]['path']]
                ln_b = float(np.sum(np.linalg.norm(np.diff(pth, axis=0), axis=1))) if len(pth) > 1 else 0.0
                dz = abs(float(pth[-1][2] - pth[0][2])) if len(pth) > 1 else 0.0
                pc.append(ln_b / max(0.05, dz))                 # path length over climb: 1.0 = straight
            out.append(dict(level=d, count=len(bs), pc_med=float(np.median(pc)) if pc else float('nan'),
                            pc_max=float(np.max(pc)) if pc else float('nan'),
                            kids=float(np.mean([kids[b] for b in bs])),
                            kids_t=tgt['branch_ratio'],
                            lead=float(ratios.max()) if len(ratios) else float('nan'),
                            lead_t=tgt['leader_radius'],
                            lat=float(np.median(ratios)) if len(ratios) else float('nan'),
                            lat_t=tgt['lateral_radius'],
                            spread=(float(ratios.min()), float(ratios.max())) if len(ratios) else (0, 0)))
        return out

    def hierarchy(self, levels=6):
        """The branching law, measured rather than assumed: per level, how many children a branch leaves, the
        child's start radius as a fraction of its parent's, and its length as a fraction of its parent's,
        with the measured radius in metres. Also the area ratio at every fork: the sum of the children's
        cross-sections over the parent's. A law that conserves area gives 1.0; a law that thins children
        faster than the pipe model allows gives less, and a law that thickens them gives more."""
        nb = len(self.branches)
        kids = np.zeros(nb, int)
        for b in range(nb):
            p = int(self.bparent[b])
            if p >= 0:
                kids[p] += 1
        r0 = np.array([float(self.r[self.branches[b]['path'][0]]) for b in range(nb)])
        ln = np.array([float(np.sum(np.linalg.norm(np.diff(self.P[self.branches[b]['path']], axis=0), axis=1)))
                       if len(self.branches[b]['path']) > 1 else 0.0 for b in range(nb)])
        rows = []
        for d in range(levels):
            bs = [b for b in range(nb) if int(self.depth[b]) == d]
            if not bs:
                continue
            par = [b for b in bs if int(self.bparent[b]) >= 0]
            br = float(np.mean([kids[b] for b in bs])) if bs else 0.0
            rr = float(np.mean([r0[b] / max(1e-9, r0[int(self.bparent[b])]) for b in par])) if par else float('nan')
            lr = float(np.mean([ln[b] / max(1e-6, ln[int(self.bparent[b])]) for b in par])) if par else float('nan')
            rows.append(dict(level=d, count=len(bs), branch_ratio=br, radius_ratio=rr, length_ratio=lr,
                             r_mean=float(np.mean([r0[b] for b in bs])),
                             r_min=float(np.min([r0[b] for b in bs])),
                             r_max=float(np.max([r0[b] for b in bs]))))
        # area conservation at the forks, node by node
        area = []
        for i in range(self.n):
            ks = self.children[i]
            if len(ks) < 2:
                continue
            area.append(float(np.sum(self.r[ks] ** 2)) / max(1e-18, float(self.r[i]) ** 2))
        self.area_ratio = (float(np.median(area)) if area else float('nan'),
                           float(np.mean(area)) if area else float('nan'), len(area))
        return rows

    def apply_profile(self, kinds=('stem',), end_ratio=0.45, power=0.7, fade_to_law=0.0, fade_power=1.0, law=None, law0=False):
        """A declared radius profile along a branch: the radius at its end as a fraction of its start, and the
        curve between. The pipe distribution decides the ratios between levels; this decides the shape along a
        level, which the pipe cannot - a chain with one child per node is a cylinder, and a trunk whose crown
        hangs on laterals collapses above them. Applied after the pipe, then the graph is re-clamped so a child
        never starts thicker than its parent."""
        for b, br in enumerate(self.branches):
            if self.kind[b] not in kinds:
                continue
            path = br['path']
            if len(path) < 2:
                continue
            seg = np.linalg.norm(np.diff(self.P[path], axis=0), axis=1)
            s = np.concatenate([[0.0], np.cumsum(seg)])
            if s[-1] <= 1e-9:
                continue
            t = s / s[-1]
            # THE PROFILE MUST TAPER THE LAW'S OWN VALUE, NOT THE CURRENT ONE. Taken from self.r it inherits every
            # earlier multiplier at the base - measured: the stem's profile started at 0.7301 where the pipe value
            # was 0.3550, so the profile inflated the stem 2.06x at its base and 3.64x at 0.9 of its length, and a
            # global TRUNK_SCALE was then halving the whole tree to hide it.
            r0 = float(np.asarray(law, float)[path[0]]) if (law0 and law is not None) else float(self.r[path[0]])
            _rp = r0 * (1.0 - (1.0 - float(end_ratio)) * t ** float(power))
            # A PROFILE THAT REPLACES THE LAW OWNS THE SHAPE WHETHER OR NOT IT SHOULD. Measured: on the stem the
            # final radius sat at 2.99x its pipe value at the base and 7.3x at the top, because the profile is a
            # height curve and the pipe value collapses toward the top while the curve does not. The blend below
            # hands the branch back to the law over its length with a declared exponent: at t = 0 the profile
            # decides, at t = 1 the law decides, and fade_to_law = 0 leaves the old behaviour untouched.
            if law is not None and float(fade_to_law) > 0.0:
                _w = float(fade_to_law) * t ** float(fade_power)
                _lw = np.maximum(np.asarray(law, float)[path], 1e-9)
                _rp = _rp * (_lw / np.maximum(_rp, 1e-9)) ** _w
            self.r[path] = _rp
        n_clamped = 0
        for i in self._topo_nodes():
            q = self.parent[i]
            if q >= 0 and self.r[i] > self.r[q]:
                self.r[i] = self.r[q]
                n_clamped += 1
        return n_clamped

    # ---- 6 attachment sites for a later layer
    def sites(self, kind='fine', per=1, along=0.85):
        """Where a later layer attaches: the terminals of the finest kind of branch (a leaf, a capillary
        tuft). One site per terminal by default, with the direction the branch was heading, so the layer is
        bound to the graph rather than sprinkled near it. `per` > 1 spreads sites along the last stretch."""
        pos, dirs, host = [], [], []
        for b, br in enumerate(self.branches):
            if self.kind[b] != kind:
                continue
            path = br['path']
            if len(path) < 2:
                continue
            for k in range(per):
                t = along + (1.0 - along) * (k / max(per - 1, 1)) if per > 1 else 1.0
                i = path[min(len(path) - 1, int(round(t * (len(path) - 1))))]
                j = path[max(0, min(len(path) - 1, int(round(t * (len(path) - 1))) - 1))]
                pos.append(self.P[i])
                dirs.append(_unit(self.P[i] - self.P[j]) if i != j else np.array([0, 0, 1.0]))
                host.append(b)
        if not pos:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, int)
        return np.array(pos), np.array(dirs), np.array(host, int)


# ------------------------------------------------------------------------------------------ surface helpers
def _rot(axis, ang):
    a = np.asarray(axis, float)
    a = a / max(np.linalg.norm(a), 1e-12)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * (K @ K)


def _resample_radius(Q, r, step):
    """Resample a path to roughly `step` spacing, carrying the radius along (linear in r)."""
    L = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(L)])
    if s[-1] < 1e-9:
        return Q, r
    n = max(2, int(np.ceil(s[-1] / step)) + 1)
    t = np.linspace(0, s[-1], n)
    out = np.stack([np.interp(t, s, Q[:, k]) for k in range(3)], 1)
    return out, np.interp(t, s, r)


def _frames(Q, up=(0, 0, 1.0)):
    """Parallel-transport frames along a polyline: no twist, and stable where the tangent turns."""
    T = np.gradient(Q, axis=0)
    T = _unit(T)
    up = np.asarray(up, float)
    B = np.zeros_like(T)
    a = np.cross(T[0], up)
    if np.linalg.norm(a) < 1e-6:
        a = np.cross(T[0], np.array([1.0, 0, 0]))
    B[0] = _unit(a)
    for i in range(1, len(T)):
        v = np.cross(T[i - 1], T[i])
        s = np.linalg.norm(v)
        if s < 1e-9:
            B[i] = B[i - 1]
        else:
            B[i] = _rot(v / s, np.arctan2(s, float(np.dot(T[i - 1], T[i])))) @ B[i - 1]
        B[i] = _unit(B[i] - T[i] * float(np.dot(B[i], T[i])))
    N = np.cross(T, B)
    return T, B, N


def _tube(Q, r, sides, cap='round', shape=None):
    """A tube around a polyline with a radius per station. shape(u, theta) -> radius multiplier, for a
    section that is not a circle (a fluted base, a buttress ridge)."""
    T, B, N = _frames(Q)
    m = len(Q)
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ct, st = np.cos(th), np.sin(th)
    rings = []
    for i in range(m):
        u = i / max(m - 1, 1)
        rad = r[i] * (np.ones_like(th) if shape is None else np.broadcast_to(np.asarray(shape(u, th, B[i], N[i]), float), th.shape))
        rings.append(Q[i] + rad[:, None] * (ct[:, None] * B[i] + st[:, None] * N[i]))
    rings = np.array(rings)
    V = [rings.reshape(-1, 3)]
    F = []
    for i in range(m - 1):
        a = i * sides + np.arange(sides)
        b = (i + 1) * sides + np.arange(sides)
        q = np.stack([a, b, np.roll(b, -1), np.roll(a, -1)], 1)
        F.append(np.stack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3))
    V = np.concatenate(V)
    F = np.concatenate(F)
    nv = len(V)
    # BASE CAP: a flat fan at the last ring. The dome I tried first (two rings mirrored along -T) left an open
    # notch at the very tip where the ground plane grazes it, and a picture of record that shows the inside of a
    # solid is worse than no picture. The ground plane now terminates the base, so the fan sits flush on it.
    c0 = len(V)
    V = np.vstack([V, Q[0][None]])
    base = np.arange(sides)
    F = np.vstack([F, np.stack([np.roll(base, -1), base, np.full(sides, c0)], 1)])
    if cap == 'round':
        # a hemispherical tip: two extra rings, so a twig ends in a point and not a disc
        rad = float(r[-1])
        extra = []
        for f in (0.72, 0.38):
            ang = np.arccos(f)
            ring = Q[-1] + rad * (np.sin(ang) * (ct[:, None] * B[-1] + st[:, None] * N[-1]) + np.cos(ang) * T[-1][None])
            extra.append(ring)
        tip = Q[-1] + rad * T[-1]
        prev = (m - 1) * sides + np.arange(sides)
        for ring in extra:
            a = prev
            b = len(V) + np.arange(sides)
            V = np.vstack([V, ring])
            q = np.stack([a, b, np.roll(b, -1), np.roll(a, -1)], 1)
            F = np.vstack([F, np.stack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3)])
            prev = b
        c1 = len(V)
        V = np.vstack([V, tip[None]])
        F = np.vstack([F, np.stack([prev, np.roll(prev, -1), np.full(sides, c1)], 1)])
    else:
        c1 = len(V)
        V = np.vstack([V, Q[-1][None]])
        top = (m - 1) * sides + np.arange(sides)
        F = np.vstack([F, np.stack([top, np.roll(top, -1), np.full(sides, c1)], 1)])
    return V, F


def merge(meshes):
    """Concatenate (V, F) pairs into one mesh."""
    if not meshes:
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    V, F, o = [], [], 0
    for v, f in meshes:
        V.append(np.asarray(v, float))
        F.append(np.asarray(f, int) + o)
        o += len(v)
    return np.vstack(V), np.vstack(F)


# ------------------------------------------------------------------------------------------ self-test
def _selftest():
    """A network with no subject: points in a slab, two seeds, then the whole pipeline."""
    rng = np.random.default_rng(1)
    vol = lambda P: 1.0 - np.linalg.norm((P - np.array([0, 0, 5.0])) / np.array([3.0, 3.0, 2.0]), axis=1)
    pts = attract(vol, (-3.2, -3.2, 3.0), (3.2, 3.2, 7.2), 4000, seed=3)
    run = grow([((0, 0, 4.0), (0, 0, 1.0))], pts, step=0.15, influence=0.7, kill=0.3)
    net = Network(run['P'], run['parent']).contract().pipe().kinds()
    net.mechanics(droop=0.02, collisions=4)
    st = net.stats()
    print('nodes %d  branches %d  kinds %s' % (net.n, len(net.branches), {k: v['branches'] for k, v in st['kinds'].items()}))
    print('depth hist', st['depth_hist'].tolist(), 'r base %.3f  r min %.4f' % (st['r_base'], st['r_min']))
    meshes = [(v, f) for v, f, b in net.sweep()]
    V, F = merge(meshes)
    print('surface: %d verts %d tris' % (len(V), len(F)))
    cols = net.collars(min_radius=0.02)
    print('collars: %d' % len(cols))
    assert len(F) > 0 and net.n > 50
    print('ok')


if __name__ == '__main__':
    _selftest()

def grow_tips(seeds, step=0.12, max_nodes=400000, angle=35.0, angle_order=0.0, angle_sd=0.0, angle_sd_order=0.0, trop_sd=0.0, trop_sd_order=0.0, droop=0.0, droop_order=0.0, dep_a=0.0, dep_b=0.0, dep_scale=0.0, dep_rate=1.0, dep_len_decay=0.30, dep_len=None, golden=137.507764, apical=0.75,
              lateral_share=0.60, order_decay=0.80, vigour0=1.0, vigour_min=0.03, self_cost=0.0,
              competition_radius=0.9, competition_k=1.2, fork_len=0.60, up_bias=0.10, out_bias=0.06,
              bias_rate=0.05, length_vigour=0.0, plane='golden', lateral_at=1.0, internode_decay=1.0,
              up_bias_tip=None, bias_span=6.0,
              forks_per_tip=99,
              max_order=5, seed_rng=0, points=None, attr_w=0.0, attr_radius=0.6,
              axis_hold=0.0, axis_dir=(0.0, 0.0, 1.0), axis_hold_grow=0.0, azimuth_world=False):
    """THE OTHER GROWTH MODE: no attractors, no target volume. Every tip carries a direction, a length
    increment and a vigour; a tip forks at a DECLARED angle in a plane that turns by a fixed irrational angle
    between successive forks; the continuing child keeps most of the parent's vigour and the lateral takes a
    share that falls with its order (apical dominance); and every tip's vigour decays with the density of other
    tips near it, which is the only thing that makes a crown instead of a ball. The attraction field, when
    given, MODIFIES vigour (a tip with attractors ahead of it keeps more) and never drives direction.
    Returns the same run dict as grow(): P, parent, direction."""
    rng = np.random.default_rng(seed_rng)
    P, par, dirs = [], [], []
    ORD, VIG = [], []
    tips = []
    for pos, d in seeds:
        d = _unit(np.asarray(d, float))
        P.append(np.asarray(pos, float)); par.append(-1); dirs.append(d); ORD.append(0); VIG.append(float(vigour0))
        tips.append([len(P) - 1, d.copy(), float(vigour0), 0, 0.0, 0, 0, 0.0, 0.0])
    up_bias_tip = up_bias if up_bias_tip is None else float(up_bias_tip)
    A = None if points is None else np.asarray(points, float).reshape(-1, 3)
    kdA = None if A is None else cKDTree(A)
    while tips and len(P) < max_nodes:
        if len(tips) > 1:
            Q = np.array([P[t[0]] for t in tips])
            cnt = cKDTree(Q).query_ball_point(Q, competition_radius, return_length=True)
            for t, c in zip(tips, cnt):
                t[2] *= float(np.exp(-competition_k * max(0, int(c) - 1) * step))
        if kdA is not None and attr_w:
            for t in tips:
                q, d = P[t[0]], t[1]
                idx = kdA.query_ball_point(q, attr_radius)
                if idx:
                    v = A[idx] - q
                    t[2] *= 1.0 + attr_w * (float(((v @ d) > 0).mean()) - 0.5)
        if self_cost > 0:
            # A SHOOT PAYS FOR ITS OWN LENGTH. The only death condition in this law was neighbours, so a lineage that
            # left the populated crown had nothing decaying its vigour and marched until the node budget ended
            # (measured: 2,216.8 m at 24,900 nodes with up_tip 0.60, 1,027.1 m at 10,633 nodes with step 0.10). A
            # growth process whose only limiting term is competitive has unbounded solutions by construction, so no
            # guard fixes it - the guard only stops a model with no equilibrium. A real shoot pays for its own
            # extension in tissue and hydraulic resistance, alone, with no reference to its neighbours, so this is a
            # decay per metre travelled that applies whether or not there is anyone nearby. Declared, not damped: at
            # 0.0 the law is exactly what it was.
            for t in tips:
                t[2] *= float(np.exp(-self_cost * step))
        nxt = []
        for t in tips:
            i, d, vig, order, acc, fc, nf, travelled, cmass = t
            REC.check('grow_tips/vigour_min', vig, vigour_min)
            if vig < vigour_min:
                continue
            out = np.array([P[i][0], P[i][1], 0.0])
            out = out / max(1e-9, float(np.linalg.norm(out)))
            # THE BIASES MUST NOT ACCUMULATE. Added as a vector every step they integrate over the whole path:
            # at 0.07 per metre a tip that travels 20 m accumulates 1.4 units of outward pull, which swamps the
            # declared fork angle and flattens the whole crown into one plane (measured: 0.89 of the branch
            # length inside a 60-degree azimuth band, and 0.95 of it on one side of the trunk). A bias is a
            # fixed angular pull per step toward a declared target direction, so it converges instead of piling up.
            # THE UP BIAS IS A RATE THAT GROWS ALONG THE BRANCH. A real limb leaves steeply and turns
            # progressively upward as gravitropism accumulates, which is why a tree's outline is convex; a
            # constant bias sets one angle for the whole limb and produces an umbrella (measured: up 0.04 / out
            # 0.12 gave long horizontal limbs and a crown whose tips sat in the 45-67 deg band only).
            _prog = min(1.0, travelled / max(1e-9, bias_span))
            _ub = up_bias + (up_bias_tip - up_bias) * _prog
            # A BRANCH IS A CANTILEVER, NOT A STRUT. Measured before this: elevation along the branch RISES
            # toward the tip - order 1 53.6 to 56.5 deg, order 2 39.1 to 50.2 - because the up bias grows with
            # arc length and nothing opposes it. A real limb rises where it leaves the parent and bends outward
            # and downward toward its tip. The droop grows with arc length and with order: a first-order limb is
            # stiff, a fourth-order twig hangs.
            _dr = float(droop) * min(1.0, travelled / max(1e-9, bias_span)) * (1.0 + float(droop_order) * order)
            # THE AXIS IS HELD ALONG ITS WHOLE RUN, NOT ONLY WHERE IT IS EXTENDED. Measured: the stem grown by the
            # tips engine left the vertical at its base and leaned, and the appended leader had to be damped to
            # hide it (4.13 m off the base axis, 169 trunk radii). The damping belongs on the axis itself: a
            # declared pull toward a declared direction, applied every step to order 0 only, so it is a direction
            # bias and not an accumulating force. axis_hold_grow lets the pull strengthen with arc length, as a
            # leader's own straightening does near the top.
            if axis_hold > 0 and order == 0:
                _ad = np.asarray(axis_dir, float)
                _ad = _ad / max(1e-9, float(np.linalg.norm(_ad)))
                _k = float(axis_hold) * (1.0 + float(axis_hold_grow) * min(1.0, travelled / max(1e-9, bias_span)))
                d = _unit(d + _k * (_ad - d))
            _tgt = _ub * np.array([0.0, 0.0, 1.0]) + out_bias * out - _dr * np.array([0.0, 0.0, 1.0])
            # THE SPREAD COMES FROM TROPISM, NOT FROM THE DECLARED ANGLE. Measured: perturbing the declared fork
            # angle widened the realised spread at order 1 only, because the realised angle is set by tropism and
            # competition. So the perturbation goes where the control actually is: a per-branch factor on the
            # bias rate, drawn deterministically from the node index, with its spread scaled by order - a
            # first-order limb obeys the global tropism, a fourth-order twig is noise.
            _jj = 0.0
            if trop_sd > 0:
                _h = np.sin((i + 1) * 12.9898) * 43758.5453
                _jj = (abs(_h) % 1.0) * 2.0 - 1.0
                _rate = bias_rate * (1.0 + trop_sd * (1.0 + trop_sd_order * order) * _jj)
            else:
                _rate = bias_rate
            if float(np.linalg.norm(_tgt)) > 1e-9:
                d = _unit(d + _rate * (_unit(_tgt) - d))
            # the LENGTH INCREMENT is the third thing a tip carries: a vigorous tip reaches further, a weak one
            # makes short twigs, which is what puts long shoots outside and short twigs inside a crown
            # VIGOUR CHANGES REACH, NOT LENGTH SPENT. Scaling the segment length by vigour puts the long
            # segments at the rim, where competition has killed the neighbours and the survivors are vigorous,
            # so branch mass piles up at the outer edge of the crown (measured: outer three shells 0.50 of the
            # length). The length increment stays fixed; vigour decides survival, forking and where a tip gets.
            adv = step * (1.0 - length_vigour * (1.0 - min(1.0, vig)))
            acc += adv
            # INTERNODE LENGTH SCALES WITH ORDER: a trunk makes long internodes and a twig makes short ones, so
            # the lower orders claim the length before the higher ones exist. Without it the length budget
            # inverts (measured: order 2 held 0.202 of the total length and order 3 held 0.342, a ratio of 1.70,
            # where a real tree has each order holding half to two thirds of the one below).
            # A TIP FORKS A DECLARED NUMBER OF TIMES IN ITS LIFE, not once per internode forever. Without this
            # the tip count doubles at every fork and the length budget explodes at order 2 whatever the vigour
            # decay does (measured: order 2 held 0.46 to 0.52 of the total length at every decay tried).
            # WHERE A LATERAL DEPARTS ALONG ITS PARENT IS A DECLARED DISTRIBUTION. Measured: order-1 laterals
            # left nothing below 0.3 of trunk height and 0.21 in the top tenth, which empties the crown core.
            # p(h) proportional to h^a (1-h)^b on the parent's normalised length.
            # THE COUNT AND THE PLACEMENT ARE TWO INDEPENDENT DECLARED QUANTITIES, BY CONSTRUCTION.
            # n = rate * parent_length is how many laterals a parent has; the forks sit at the QUANTILES of
            # the density's own CDF, h_i = F^-1((i + 0.5) / n). The distribution then decides only WHERE they
            # go and can never move the count, and no change to a or b can move it either. The previous version
            # divided the fork interval by p(h), which made the count an emergent property of the distribution
            # (measured: tips 895 -> 449 when a went 0 -> 2), the same conflation of two properties into one knob.
            # The parent of a lateral is the segment since the last fork, so travelled and cmass reset there.
            _fl = fork_len * (internode_decay ** order)
            if dep_a > 0 and dep_scale > 0:
                # A KNOB THAT SILENTLY IGNORES ITS VALUE IS WORSE THAN NO KNOB. With the lateral-density law active the
                # fork interval below is overwritten, so fork_len is never read: measured, 0.85 / 0.45 / 0.25 built
                # identical trees to the decimal (983.0 m, 1492 branches). The build's own threshold table had already
                # said so - grow_tips/fork_quantile is dead_by_margin. So setting it now fails loudly instead.
                if abs(float(fork_len) - 0.60) > 1e-9:
                    raise SystemExit('fork_len=%.3f has NO EFFECT while the lateral-density law is active '
                                     '(dep_a > 0 and dep_scale > 0): the fork interval is overwritten by the density '
                                     'rule, so fork_len is never read. Measured: 0.85/0.45/0.25 built identical trees. '
                                     'Tune dep_rate (laterals per metre of parent) instead.' % float(fork_len))
                _L = (float(dep_len[order]) if (dep_len is not None and order < len(dep_len)
                                               and dep_len[order] > 0) else
                      float(dep_scale) * (float(dep_len_decay) ** order))
                _n = max(1.0, float(dep_rate) * _L)
                _B = math.exp(math.lgamma(dep_a + 1.0) + math.lgamma(dep_b + 1.0)
                              - math.lgamma(dep_a + dep_b + 2.0))
                # A PARENT THAT OUTLIVES ITS DECLARED LENGTH STARTS A NEW PARENT. Without this the density
                # budget is spent once and the lineage runs on as a bare strand: measured, one class of the tree
                # held 7278 nodes, forked zero times and ended in 204 tips. Re-normalising every _L metres keeps
                # the rate per metre exactly as declared, so the count stays exact and no tip outlives its budget.
                if travelled >= _L:
                    # nf resets with the parent, or the lineage's fork budget is spent once and never renewed:
                    # measured, a class of 204 branches at n = 1.08 forked zero times because its target had
                    # already risen above the mass a whole parent can carry.
                    travelled = 0.0
                    cmass = 0.0
                    nf = 0
                _h = min(0.9995, max(0.0005, travelled / _L))
                cmass += ((_h ** dep_a) * ((1.0 - _h) ** dep_b) / _B) * (adv / _L)
                _fl = 0.0 if cmass >= (nf + 0.5) / _n else 1e9
            if _fl < 1e6:
                REC.check('grow_tips/fork_quantile', acc, _fl)
            REC.check('grow_tips/forks_per_tip', nf, forks_per_tip)
            REC.check('grow_tips/max_order', order, max_order)
            if (acc >= _fl and order < max_order and nf < forks_per_tip
                    and len(P) + 2 < max_nodes):
                axis = np.cross(d, np.array([0.0, 0.0, 1.0]))
                if np.linalg.norm(axis) < 1e-6:
                    axis = np.array([1.0, 0.0, 0.0])
                axis = _unit(axis)
                a = np.radians(golden) * fc if plane == 'golden' else float(rng.random() * 2.0 * np.pi)
                axis = _unit(axis * np.cos(a) + np.cross(d, axis) * np.sin(a))
                # A GOLDEN SEQUENCE IS EVEN ONLY ABOUT A FIXED AXIS. Rotating by 137.5 deg about a perpendicular
                # that turns with the parent traces a curve on the sphere, not a circle about the vertical, so
                # successive forks project to uneven world azimuths (measured: lateral azimuth max/min 1.00 at
                # the trunk, 3.00 at order 1, 6.00 at order 2, 7.25 at order 3). With azimuth_world the increment
                # is applied to the WORLD azimuth of the parent's own direction instead, so the sequence advances
                # evenly in projection; the departure angle is unchanged because the lateral is still built by
                # rotating d by _ang toward that world direction.
                if azimuth_world and plane == 'golden':
                    _az = np.arctan2(d[1], d[0]) + np.radians(golden) * fc
                    _u = np.array([np.cos(_az), np.sin(_az), 0.0])
                    if float(np.linalg.norm(_u - d * float(_u @ d))) < 1e-6:
                        _u = np.array([1.0, 0.0, 0.0])
                    axis = _unit(_u - d * float(_u @ d))
                # THE DEPARTURE ANGLE IS A FUNCTION OF ORDER, WITH A DISTRIBUTION, NOT A CONSTANT. Measured
                # before this: median 34.6 / 34.8 / 34.4 / 35.4 deg at orders 1..4, a constant to within 1 deg
                # with a 4 deg spread, so the angle was never declared as a function of anything. Lower orders
                # leave steeply, higher orders splay wide.
                _ang = float(angle) + float(angle_order) * order
                if float(angle_sd) > 0:
                    # THE SPREAD WIDENS WITH ORDER: a first-order fork is a decision, a fourth-order fork is noise.
                    _ang = _ang + float(rng.normal(0.0, float(angle_sd) * (1.0 + float(angle_sd_order) * order)))
                _ang = float(np.clip(_ang, 5.0, 85.0))
                dl = _unit(d * np.cos(np.radians(_ang)) + axis * np.sin(np.radians(_ang)))
                # A LATERAL DOES NOT START AT THE FORK. In a real shoot the lateral bud sits a fraction of the
                # way along the parent's own extension, so the parent always claims some length before any child
                # exists, and that fraction is what sets how much length a lineage can take before it has to hand
                # some over. Declared, not inferred: if the radial peak lands too early the fraction is too large.
                # THE APICAL CONTINUES THE SAME PARENT LINEAGE, so it keeps the travelled distance and the
                # accumulated density mass; only the lateral starts a fresh parent of its own.
                # A LATERAL STARTS ITS OWN LINEAGE: travelled, density mass and fork count all begin at zero,
                # because the quantiles are taken on ITS parent's length, not on the stem's. Inheriting nf made a
                # lateral four fork-generations down demand the fifth quantile of its own density at birth and
                # never fork again (measured: 0.4 forks per order-1 lineage where the law declared 4).
                for dd, vv, oo, back, _tr, _cm, _nf in ((d, vig * apical, order, 1.0, travelled + adv, cmass, nf + 1),
                                                        (dl, vig * lateral_share * (order_decay ** order), order + 1,
                                                         lateral_at, 0.0, 0.0, 0)):
                    P.append(P[i] + dd * adv + d * (adv * (back - 1.0) if back < 1.0 else 0.0))
                    par.append(i); dirs.append(dd); ORD.append(oo); VIG.append(float(vv))
                    nxt.append([len(P) - 1, dd.copy(), float(vv), oo, 0.0, fc + 1, _nf, _tr, _cm])
                continue
            P.append(P[i] + d * adv); par.append(i); dirs.append(d); ORD.append(order); VIG.append(float(vig))
            nxt.append([len(P) - 1, d.copy(), float(vig), order, acc, fc, nf, travelled + adv, cmass])
        tips = nxt
    # DEAD BY PATHWAY IS CHECKABLE: a parameter whose only downstream effect is a comparison that is never
    # approached cannot matter, however connected it looks. vigour is compared against vigour_min to decide
    # whether a lineage dies; the margin below is how far the whole population sits from that line.
    _vg = np.asarray(VIG, float)
    print('  vigour margin: min %.4f vs vigour_min %.4f (x%.1f); %d of %d nodes within 10x of the line'
          % (float(_vg.min()), float(vigour_min), float(_vg.min() / max(1e-9, float(vigour_min))),
             int((_vg < 10.0 * float(vigour_min)).sum()), len(_vg)))
    return dict(P=np.array(P, float), parent=np.array(par, int), direction=np.array(dirs, float),
                order=np.array(ORD, int), vigour=np.array(VIG, float))
