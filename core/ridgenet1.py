"""core/ridgenet1.py: a network of height-carrying curves, and the height field built outward from it.

A ridge is placed, not left behind by erosion. A network is a list of segments (x0,y0,z0,x1,y1,z1,gen,id) forming a tree:
curves that wander, descend with a rate you set, and branch. rasterize() gives each segment a cross-section that falls away on both
sides at a side slope; the field is the max over segments, so a valley is where two ridges' flanks meet and the ground left standing
between valleys is the ridge. Same call set builds a crater rim (a closed loop of segments), a coast spine or a canyon wall.
grow() makes a network from rules (heading wander, descent angle range, branch rate and angle, stop height); everything is a
parameter, nothing names a mountain. numpy + scipy only.
"""
import numpy as np


def grow(start, z0, headings, rng, ds=350.0, wander=0.30, descent_deg=(7.0, 17.0), step_prob=0.10, step_drop=(60.0, 160.0),
         branch_prob=0.12, branch_deg=(32.0, 68.0), max_gen=3, z_stop=800.0, max_len=60, knob_prob=0.06, knob_rise=(80.0, 220.0), branch_descent=None, descent_jitter=3.0, long_curve=0.0, long_len=4000.0):
    """Grow a tree of ridge segments from one summit. Returns array (n,8): x0,y0,z0,x1,y1,z1,gen,branch_id.
    descent_deg: along-ridge descent angle range per step; step_prob/step_drop: occasional steep step (a crag shelf) of that many metres;
    knob_prob/knob_rise: the crest rises again (a sub-summit) before continuing down."""
    segs = []; bid = [0]
    rho = np.exp(-ds / long_len)
    def run(p, z, hd, gen, b, c=None):
        # two scales of bend: `wander` is the short one (per step); c is a slowly varying turn rate (AR(1), correlation length long_len m,
        # steady std long_curve rad per step) that rides under it and is inherited by branches
        c = rng.normal(0, long_curve) if c is None else c
        mean_ang = rng.uniform(*branch_descent) if branch_descent else None   # each ridge gets its own steepness
        for _ in range(max_len):
            c = rho * c + np.sqrt(1 - rho * rho) * rng.normal(0, long_curve)
            hd = hd + c + rng.normal(0, wander)
            ang = np.radians(rng.uniform(*descent_deg) if mean_ang is None else max(2.0, mean_ang + rng.normal(0, descent_jitter)))
            dz = ds * np.tan(ang)
            if rng.random() < step_prob:
                dz += rng.uniform(*step_drop)
            if rng.random() < knob_prob:
                dz -= rng.uniform(*knob_rise)
            q = (p[0] + ds * np.cos(hd), p[1] + ds * np.sin(hd)); z1 = z - dz
            segs.append((p[0], p[1], z, q[0], q[1], z1, gen, b))
            if gen < max_gen and rng.random() < branch_prob and z1 > z_stop + 300:
                bid[0] += 1
                sgn = rng.choice([-1, 1]); run(q, z1 - rng.uniform(20, 120), hd + sgn * np.radians(rng.uniform(*branch_deg)), gen + 1, bid[0], c)
            p, z = q, z1
            if z < z_stop:
                break
    for h in headings:
        bid[0] += 1
        run(start, z0, h, 0, bid[0])
    return np.array(segs, float)


def rasterize(X, Y, segs, base=0.0, side_slope=0.85, rounding=60.0, profile_pow=1.0, margin_extra=300.0, per_branch=None):
    """Height field from segments. Cross-section: z_crest(t) - side_slope * d**profile_pow (d in metres; side_slope is rise/run near
    1 km, the exponent flattens or steepens the flank). Max over segments, with a smooth max of width `rounding` metres so the crest is
    not a razor finer than the lattice.
    per_branch: optional dict of arrays indexed by branch id (keys side_slope, rounding, profile_pow) that override the globals per ridge,
    so crest sharpness and flank width can differ between ridges. Keep rounding >= 3 cells. Not a razor finer than the lattice (width >= 3 cells, the rule for sharp folds). Returns the field and the id of the segment that owns each cell."""
    SS0, RD0, PP0 = side_slope, rounding, profile_pow
    h = np.full(X.shape, float(base)); own = np.full(X.shape, -1, int)
    x0, x1 = X[0, 0], X[0, -1]; y0, y1 = Y[0, 0], Y[-1, 0]
    cell = (x1 - x0) / (X.shape[1] - 1)
    pb = per_branch or {}
    for k, (ax, ay, az, bx, by, bz, gen, b) in enumerate(segs):
        b = int(b)
        side_slope = float(pb['side_slope'][b]) if 'side_slope' in pb else SS0
        rounding = float(pb['rounding'][b]) if 'rounding' in pb else RD0
        profile_pow = float(pb['profile_pow'][b]) if 'profile_pow' in pb else PP0
        zmax = max(az, bz); reach = (zmax - base) / side_slope + margin_extra
        reach = reach ** (1.0 / profile_pow) if profile_pow != 1.0 else reach
        xa, xb = min(ax, bx) - reach, max(ax, bx) + reach; ya, yb = min(ay, by) - reach, max(ay, by) + reach
        j0 = int(np.clip((xa - x0) / cell, 0, X.shape[1])); j1 = int(np.clip((xb - x0) / cell + 1, 0, X.shape[1]))
        i0 = int(np.clip((ya - y0) / cell, 0, X.shape[0])); i1 = int(np.clip((yb - y0) / cell + 1, 0, X.shape[0]))
        if j1 <= j0 or i1 <= i0:
            continue
        xs = X[i0:i1, j0:j1]; ys = Y[i0:i1, j0:j1]
        ab = np.array([bx - ax, by - ay]); l2 = ab @ ab
        t = np.clip(((xs - ax) * ab[0] + (ys - ay) * ab[1]) / l2, 0, 1)
        d = np.hypot(xs - (ax + t * ab[0]), ys - (ay + t * ab[1]))
        z = az + (bz - az) * t - side_slope * d ** profile_pow
        cur = h[i0:i1, j0:j1]
        if rounding > 0:
            hh = np.clip(0.5 + 0.5 * (z - cur) / rounding, 0, 1)
            new = cur * (1 - hh) + z * hh + rounding * hh * (1 - hh)      # smooth max (polynomial)
        else:
            new = np.maximum(cur, z)
        win = z > cur
        own[i0:i1, j0:j1] = np.where(win, k, own[i0:i1, j0:j1])
        h[i0:i1, j0:j1] = new
    return h, own


def crest_samples(segs, h, X, Y, per=6):
    """Sample the built field along each branch's crest: returns dict branch_id -> (s along crest in m, field height, designed crest z)."""
    out = {}
    x0, y0 = X[0, 0], Y[0, 0]; cell = (X[0, -1] - x0) / (X.shape[1] - 1)
    for b in np.unique(segs[:, 7]):
        S = segs[segs[:, 7] == b]; ss = []; hs = []; zs = []; s = 0.0
        for ax, ay, az, bx, by, bz, g, _ in S:
            for t in np.linspace(0, 1, per, endpoint=False):
                x = ax + t * (bx - ax); y = ay + t * (by - ay)
                j = int(round((x - x0) / cell)); i = int(round((y - y0) / cell))
                if 0 <= i < h.shape[0] and 0 <= j < h.shape[1]:
                    w = h[max(i - 2, 0):i + 3, max(j - 2, 0):j + 3].max()
                    ss.append(s + t * np.hypot(bx - ax, by - ay)); hs.append(w); zs.append(az + t * (bz - az))
            s += np.hypot(bx - ax, by - ay)
        out[int(b)] = (np.array(ss), np.array(hs), np.array(zs))
    return out


def visible_fraction(cam, pts, h, X, Y, steps=300):
    """Fraction of points with an unobstructed straight line from cam (x,y,z metres) over the field: sampled ray march, nearest cell."""
    x0, y0 = X[0, 0], Y[0, 0]; cell = (X[0, -1] - x0) / (X.shape[1] - 1)
    vis = np.zeros(len(pts), bool)
    for n, p in enumerate(pts):
        t = np.linspace(0.02, 0.985, steps)
        x = cam[0] + t * (p[0] - cam[0]); y = cam[1] + t * (p[1] - cam[1]); z = cam[2] + t * (p[2] - cam[2])
        j = np.clip(np.round((x - x0) / cell).astype(int), 0, h.shape[1] - 1); i = np.clip(np.round((y - y0) / cell).astype(int), 0, h.shape[0] - 1)
        vis[n] = not np.any(h[i, j] > z + 3.0)
    return vis
