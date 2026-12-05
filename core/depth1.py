# depth1: is an opening a hole or a niche? General: a closed mesh, a list of placements (a frame with z along the surface normal, pointing out) and the
# mouth size. Nothing in here knows what the mesh is.
#
# For each opening, rays are fired along the normal (the whole line, both ways) from a grid across the mouth, and from two jamb points just beside the mouth.
#   jamb rays   : the outer surface is the first crossing met coming in from outside; the local wall is the solid run from there to the next crossing.
#   mouth rays  : the void run is the distance from that outer surface plane to the first solid met going inward. A niche stops at its back; a hole
#                 runs on into whatever lies behind the wall.
#   depth       : min(void run, local wall). A hole that gets through the wall is as deep as the wall, not as deep as the room behind it.
#   class       : 'niche' if the median void run is under `thru` x the local wall (default 0.9), 'through' if it reaches the wall's inner face,
#                 'blocked' if the mouth rays start inside solid (the opening is not open at the outer surface).
# The line is cast through every triangle (Moller-Trumbore), so the run is exact to the mesh, not to a cell.
import numpy as np


def line_hits(V, F, o, d, eps=1e-12, return_faces=False):
    """All signed distances t along the line o + t d where it crosses a triangle of (V, F), sorted ascending. d is a unit vector."""
    T = V[F]; e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    h = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(a) > eps
    f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
    s = o - T[:, 0]
    u = f * np.einsum('ij,ij->i', s, h)
    q = np.cross(s, e1); v = f * (q @ d)
    t = f * np.einsum('ij,ij->i', e2, q)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
    if return_faces:
        idx = np.nonzero(hit)[0]; o_ = np.argsort(t[hit]); return t[hit][o_], idx[o_]
    return np.sort(t[hit])


def _dedupe(t, tol):
    """A line through a shared edge or vertex hits two triangles at one t: count it once."""
    if len(t) == 0: return t
    keep = np.r_[True, np.diff(t) > tol]
    return t[keep]


def opening_depths(V, F, mats, size, grid=(5, 5), jamb=0.3, thru=0.9, tol=1e-6):
    """V (n,3), F (m,3): closed mesh. mats (k,4,4): x across the mouth, y along it, z the surface normal pointing OUT, translation on the outer
    surface at the mouth centre. size = (width, height) of the mouth. grid: rays across the mouth, inside 80 per cent of it. jamb: how far beside
    the mouth edge the wall-thickness rays sit (m). Returns a list of dicts, one per opening:
      jambs (the wall read at each jamb separately, left then right when both read), lean_deg (opening axis against the local wall normal), wall_normal (wall x cos lean: the thickness along the normal), depth, wall, ratio (depth / wall), void_run (median, may be inf), cls, n_through, n_blocked, n_open_ended (rays that never meet solid again), note."""
    V = np.asarray(V, float); F = np.asarray(F, int); out = []
    w, h = size
    gu = (np.linspace(-1, 1, grid[0]) * 0.4 * w) if grid[0] > 1 else np.zeros(1)
    gv = (np.linspace(-1, 1, grid[1]) * 0.4 * h) if grid[1] > 1 else np.zeros(1)
    for M in np.asarray(mats, float):
        R = M[:3, :3]; c = M[:3, 3]; ux, uy = R[:, 0], R[:, 1]
        n = R[:, 2] / np.linalg.norm(R[:, 2])
        # jamb: wall thickness and the outer surface position, on both sides of the mouth
        T_list, ts_list, nrm, side_of = [], [], [], []
        for sgn in (-1.0, 1.0):
            p = c + sgn * (0.5 * w + jamb) * ux
            t, fi = line_hits(V, F, p, n, return_faces=True); keep = np.r_[True, np.diff(t) > tol] if len(t) else np.zeros(0, bool); t = t[keep]; fi = fi[keep]
            if len(t) >= 2:
                t = t[::-1]; fi = fi[::-1]                   # descending: outermost crossing first (the outer surface, coming in from outside)
                ts_list.append(t[0]); T_list.append(t[0] - t[1]); side_of.append(sgn)
                tri = V[F[fi[0]]]; nn_ = np.cross(tri[1] - tri[0], tri[2] - tri[0]); nrm.append(nn_ / max(np.linalg.norm(nn_), 1e-30))
        if not T_list:
            out.append(dict(depth=float('nan'), wall=float('nan'), ratio=float('nan'), void_run=float('nan'), cls='unmeasured', n_through=0,
                            n_blocked=0, n_open_ended=0, note='no jamb ray crossed the wall twice: nothing to measure the wall against')); continue
        wall = float(np.median(T_list)); ts = float(np.median(ts_list))
        wn = np.mean(nrm, 0); wn /= max(np.linalg.norm(wn), 1e-30)
        lean = float(np.degrees(np.arccos(np.clip(abs(wn @ n), 0, 1))))   # angle between the opening's axis and the local wall normal (outer surface at the jamb)
        runs = []; blocked = 0; openended = 0
        for a in gu:
            for b in gv:
                p = c + a * ux + b * uy
                t = _dedupe(line_hits(V, F, p, n), tol)
                if len(t) == 0:
                    openended += 1; runs.append(float('inf')); continue
                below = t[t < ts - tol]                      # crossings inward of the outer surface plane
                above = t[t >= ts - tol]                     # crossings outward of it (should be none at an open mouth)
                if len(above) % 2 == 1:                      # the ray is already inside solid at the outer surface plane
                    blocked += 1; runs.append(0.0); continue
                if len(below) == 0:
                    openended += 1; runs.append(float('inf')); continue
                runs.append(float(ts - below[-1]))
        runs = np.array(runs); fin = runs[np.isfinite(runs)]
        void = float(np.median(runs)) if len(runs) else float('nan')
        through = int((runs >= thru * wall).sum())
        cls = 'blocked' if blocked > len(runs) / 2 else ('niche' if void < thru * wall else 'through')
        depth = min(void, wall) if np.isfinite(void) else wall
        note = ''
        if openended: note = '%d of %d mouth rays never met solid again: the line leaves the building, so the opening reaches past more than one wall' % (openended, len(runs))
        out.append(dict(depth=depth, wall=wall, ratio=depth / wall, void_run=void, cls=cls, n_through=through, n_blocked=blocked,
                        n_open_ended=openended, note=note, lean_deg=lean, wall_normal=wall * np.cos(np.radians(lean)), jambs=[float(x) for x in T_list], jamb_sides=side_of,
                        jamb_lean=[float(np.degrees(np.arccos(np.clip(abs(v_ @ n), 0, 1)))) for v_ in nrm]))
    return out


def depth_verdict(res, declared=None, noun='openings', design=None):
    """One sentence, computed from `res` (the list opening_depths returns): median, range, count, how many are niches, the wall.

    `noun` names what was measured and `design` gives the count it is a sample of: a builder that cuts two faces of a closed ring
    measures PLACEMENTS, not the building's openings, and "88 openings" on a sheet then reads as the design count. Measured
    4 Dec: 88 placements on 2 faces per drum of a 132-opening ring."""
    ok = [r for r in res if r['cls'] != 'unmeasured']
    if not ok: return 'opening depth: not measured (%d openings, none had a measurable wall)' % len(res)
    d = np.array([r['depth'] for r in ok]); wl = np.array([r['wall'] for r in ok])
    wn_ = np.array([r.get('wall_normal', r['wall']) for r in ok])
    nich = sum(r['cls'] == 'niche' for r in ok); blk = sum(r['cls'] == 'blocked' for r in ok); thr = sum(r['cls'] == 'through' for r in ok)
    unm = len(res) - len(ok)
    dec = ('declared %.3f m; ' % declared) if declared is not None else ''
    s = ('opening depth, %smeasured %.3f m, range %.3f to %.3f, over %d %s%s; %d through, %d niche, %d blocked%s; local wall ALONG THE OPENING AXIS %.3f m (range %.3f to %.3f); along the surface normal %.3f m (range %.3f to %.3f)'
         % (dec, np.median(d), d.min(), d.max(), len(ok), noun, (' of %d design openings' % design) if design else '', thr, nich, blk, ('; %d UNMEASURED' % unm) if unm else '', np.median(wl), wl.min(), wl.max(), np.median(wn_), wn_.min(), wn_.max()))
    oe = sum(r['n_open_ended'] for r in ok)
    return s + ('; %d rays left the building' % oe if oe else '')
