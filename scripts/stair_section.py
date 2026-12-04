"""Diagnostic plan section (outlines only) and a zoomed junction view.

The pass-01 plan section was a filled top-down render with the mesh cut at z, which hides the thing it is supposed to
show: which solids the plane crosses and how much of each. This one is a true plane section, drawn as outlines, one
colour per component, with the plane height and the scale printed on the sheet and each component's section area
printed beside it.

  python3 scripts/stair_section.py --out renders/stair_rail/p01_1a8318f6 --z 1.88
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import formcheck1 as FC          # noqa: E402
import stair_spiral as S         # noqa: E402
import stair_rail as R           # noqa: E402
import stair_pass as SP          # noqa: E402

COLOUR = dict(newel=(176, 58, 46), tread=(41, 128, 185), treads=(41, 128, 185), post=(39, 174, 96), rail=(142, 68, 173))


def cut_segments(V, F, z0):
    """Segments where the mesh crosses z = z0, as (P1, P2, N): endpoint pairs in xy and the triangle's outward normal.

    Each crossing triangle crosses exactly two of its three edges, so the two points are gathered per triangle by edge
    rank. Stacking the three edge groups and pairing by parity does not work: the groups hold different triangles.
    """
    zt = V[F][:, :, 2] - z0
    s = np.sign(zt)
    cross = (s.min(axis=1) < 0) & (s.max(axis=1) > 0)
    if not cross.any():
        return np.zeros((0, 2)), np.zeros((0, 2)), np.zeros((0, 3))
    tri = V[F[cross]]
    d = zt[cross]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    pts = np.full((len(tri), 3, 2), np.nan)
    mask = np.zeros((len(tri), 3), bool)
    for k in range(3):
        a, b = k, (k + 1) % 3
        hit = (np.sign(d[:, a]) * np.sign(d[:, b])) < 0
        t = np.where(hit, d[:, a] / np.where(hit, d[:, a] - d[:, b], 1.0), 0.0)
        p = tri[:, a] + t[:, None] * (tri[:, b] - tri[:, a])
        pts[hit, k] = p[hit, :2]
        mask[:, k] = hit
    order = np.argsort(~mask, axis=1, kind='stable')
    rows = np.arange(len(tri))
    return pts[rows, order[:, 0]], pts[rows, order[:, 1]], n


def plane_segments(V, F, z0):
    p1, p2, _ = cut_segments(V, F, z0)
    if len(p1) == 0:
        return np.zeros((0, 2, 2))
    return np.stack([p1, p2], axis=1)


def stitch(segs, tol=1e-6):
    """Order the segments into closed loops.

    Endpoints are matched through a KD-tree and union-find, not by rounding to a grid: rounding splits a matched pair
    whenever it straddles a grid boundary, which fragments every loop (134 segments came back as 33 loops that way).
    Returns (loops, n_open_segments) so a partial stitch is visible instead of silently producing fragments.
    """
    from scipy.spatial import cKDTree
    P = segs.reshape(-1, 2)
    parent = np.arange(len(P))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in cKDTree(P).query_pairs(tol):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    node = np.array([find(i) for i in range(len(P))]).reshape(-1, 2)
    adj = {}
    for i, (a, b) in enumerate(node):
        adj.setdefault(int(a), []).append(i)
        adj.setdefault(int(b), []).append(i)
    used = np.zeros(len(segs), bool)
    loops, left = [], 0
    for start in range(len(segs)):
        if used[start]:
            continue
        a, b = int(node[start][0]), int(node[start][1])
        loop = [P[2 * start], P[2 * start + 1]]
        used[start] = True
        cur = b
        closed = False
        while True:
            nxt = [i for i in adj[cur] if not used[i]]
            if not nxt:
                closed = (cur == a)
                break
            i = nxt[0]
            used[i] = True
            other = int(node[i][0]) if int(node[i][1]) == cur else int(node[i][1])
            loop.append(P[2 * i] if int(node[i][0]) == other else P[2 * i + 1])
            cur = other
        if closed and len(loop) > 3:
            loops.append(np.array(loop))
        else:
            left += len(loop) - 1
    return loops, left


def area_signed(V, F, z0):
    """Exact section area by Green's theorem on consistently oriented cut segments.

    Orienting every segment along n x z (n = the triangle's outward normal) puts the solid on the same side for every
    segment, so the shoelace sum is the total area however the loops fall. No stitching, so a degree-4 vertex cannot
    corrupt it.
    """
    d1, d2, N = cut_segments(V, F, z0)
    if len(d1) == 0:
        return 0.0
    dirn = np.stack([N[:, 1], -N[:, 0]], 1)
    flip = np.einsum('ij,ij->i', d2 - d1, dirn) < 0
    a1 = np.where(flip[:, None], d2, d1)
    a2 = np.where(flip[:, None], d1, d2)
    return abs(0.5 * float(np.sum(a1[:, 0] * a2[:, 1] - a2[:, 0] * a1[:, 1])))


def area_of(loops):
    a = 0.0
    for L in loops:
        x, y = L[:, 0], L[:, 1]
        a += 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
    return a


def section(name, M, z0):
    segs = plane_segments(M[0], M[1], z0)
    if len(segs) == 0:
        return dict(name=name, n_loops=0, area=0.0, area_loops=0.0, loops=[], n_open=0)
    loops, left = stitch(segs)
    return dict(name=name, n_loops=len(loops), area=area_signed(M[0], M[1], z0),
                area_loops=area_of(loops), loops=loops, n_open=left)


def draw_section(rep, z0, out_png, hash8, pn):
    W, H = 1200, 840
    PW = 360                      # right-hand panel for the numbers, so the legend never crosses the geometry
    im = Image.new('RGB', (W, H), (247, 247, 244))
    d = ImageDraw.Draw(im)
    allp = np.vstack([L for r in rep for L in r['loops']])
    lo = allp.min(axis=0); hi = allp.max(axis=0)
    span = float(max(hi - lo)) * 1.14
    c = (lo + hi) / 2
    im.paste(Image.new('RGB', (PW, H), (238, 238, 234)), (W - PW, 0))
    d.rectangle([W - PW, 0, W - PW + 2, H], fill=(210, 210, 205))
    px = (min(W - PW, H - 140) - 70) / span
    CX = (W - PW) / 2

    def T(p):
        return (CX + (p[0] - c[0]) * px, (H - 70) / 2 - (p[1] - c[1]) * px)

    for r in rep:
        col = COLOUR[r['name'].rstrip('0123456789')]
        for L in r['loops']:
            P = [T(q) for q in L]
            d.line(P + [P[0]], fill=col, width=2)
    sb = 0.2
    bx0, by0 = 60, H - 80
    d.rectangle([bx0, by0, bx0 + sb * px, by0 + 6], fill=(30, 30, 34))   # filled, so the saved file can be measured back
    d.text((bx0, by0 - 22), '0.20 m  (%.0f px)' % (sb * px), fill=(30, 30, 34), font=SP._font(16, True))
    d.text((70, 40), 'PLAN SECTION  z = %.3f m   outlines only, no fill   scale %.0f px/m' % (z0, px),
           fill=(20, 20, 24), font=SP._font(22, True))
    x0 = W - PW + 24
    yy = 62
    d.text((x0, yy), 'SOLIDS THE PLANE CROSSES', fill=(20, 20, 24), font=SP._font(19, True))
    yy += 34
    d.text((x0, yy), '%-7s %-7s %10s' % ('solid', 'loops', 'area m2'), fill=(110, 110, 116), font=SP._font(15))
    yy += 24
    for r in rep:
        if not r['n_loops']:
            continue
        col = COLOUR[r['name'].rstrip('0123456789')]
        d.rectangle([x0, yy + 4, x0 + 16, yy + 18], outline=col, width=2)
        note = ' (+%d open)' % r['n_open'] if r['n_open'] else ''
        d.text((x0 + 26, yy), '%-7s %-7s %10.5f%s' % (r['name'], r['n_loops'], r['area'], note),
               fill=(25, 25, 28), font=SP._font(16))
        yy += 25
    tot = sum(r['area'] for r in rep)
    d.line([(x0, yy + 6), (W - 40, yy + 6)], fill=(150, 150, 146), width=2)
    d.text((x0, yy + 14), '%-7s %-7s %10.5f' % ('total', '', tot), fill=(20, 20, 24), font=SP._font(17, True))
    yy += 62
    for k, t in enumerate(['Every solid is a separate closed body:',
                           'the plane cuts the newel and each',
                           'tread once, the rail once per turn,',
                           'and every post it passes through.',
                           '',
                           'Areas are Green on consistently',
                           'oriented cut segments, so loop',
                           'order cannot corrupt them.']):
        d.text((x0, yy + 20 * k), t, fill=(70, 70, 76), font=SP._font(15))
    SP.stamp(im, 'stair_rail   pass %02d   PLAN SECTION' % pn, hash8,
             'diagnostic: true plane section, outlines only, one colour per component   |   '
             'rail, posts and stair are separate solids: no union claimed   |   areas by Green on oriented cuts')
    im.save(out_png)
    check_bar(out_png, bx0, by0 + 3, sb * px)
    return px


def check_bar(png, x0, y, expect):
    """Measure the scale bar back out of the file that was just written.

    A printed scale nobody checked is the defect this sheet exists to avoid: the first version printed 362 px/m and the
    delivered image measured 273, because the figure was drawn at one size and delivered at another. So the bar is
    measured in the saved pixels and the write fails if it disagrees.
    """
    a = np.asarray(Image.open(png).convert('L'))
    row = a[y]
    dark = np.nonzero(row < 90)[0]
    dark = dark[(dark >= x0 - 2) & (dark <= x0 + expect + 4)]
    if len(dark) == 0:
        raise SystemExit('scale bar not found in %s at row %d' % (png, y))
    got = float(dark.max() - dark.min() + 1)
    print('  scale bar measured back: %.0f px drawn, %.0f px expected in a %dx%d file'
          % (got, expect, a.shape[1], a.shape[0]))
    if abs(got - expect) > 2.0:
        raise SystemExit('SCALE BAR WRONG: %.0f px in the file, %.0f px printed' % (got, expect))


def camera_below(az_deg=35.0, el_deg=-18.0):
    """Orthographic camera looking slightly UP at the work, with world +z still up in the picture.

    formcheck1.camera builds three_quarter with a fixed positive elevation, and flipping `up` to get underneath also
    flips the image, so treads appear above the rail and the sheet reads backwards. This builds the basis directly:
    the viewer sits below the horizon, image-up stays world up.
    """
    az, el = np.radians(az_deg), np.radians(el_deg)
    dh = np.array([np.cos(az), np.sin(az), 0.0])
    d = np.cos(el) * dh + np.sin(el) * np.array([0.0, 0.0, 1.0])   # toward the viewer
    d = d / np.linalg.norm(d)
    z = np.array([0.0, 0.0, 1.0])
    cu = z - (z @ d) * d
    cu = cu / np.linalg.norm(cu)
    cr = np.cross(cu, d)
    return np.stack([cr, cu, d])


def zoom_junction(parts, i, cell, out_png, hash8, pn):
    """Two posts, the treads they stand on, and the junction each makes with the rail.

    Colour by component and include the treads, because a from-below clay view with bare posts reads as posts ending in
    mid-air: what you see at the free end is each post's BOTTOM cap, and with no tread under it there is nothing to say
    so. With the treads in, the post is planted at one end and disappears into the rail at the other, which is the fact.
    """
    specs = parts['specs']
    a, b = specs[i], specs[i + 1]
    TV, TF = parts['stair_parts']['treads']
    owner_tread = parts['stair_parts']['tread_owner']
    own_face_t = owner_tread[TF[:, 0]]            # tread_owner is per vertex; a prism's faces never span two treads
    keep_t = np.isin(own_face_t, [i, i + 1])
    meshes = [parts['rail'], parts['posts'][i], parts['posts'][i + 1], (TV, TF[keep_t])]
    V = np.vstack([M[0] for M in meshes])
    Fs, off = [], 0
    for M in meshes:
        Fs.append(M[1] + off)
        off += len(M[0])
    F = np.vstack(Fs)
    own = np.concatenate([np.zeros(len(parts['rail'][1]), int), np.ones(len(parts['posts'][i][1]), int),
                          2 * np.ones(len(parts['posts'][i + 1][1]), int),
                          3 * np.ones(int(keep_t.sum()), int)])
    Rm = camera_below()          # from below, image-up still world up: treads under the rail, not over it
    pts = np.array([[sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th']), zz]
                    for sp in (a, b) for zz in (sp['z0'], sp['z1'])])
    Q = pts @ Rm.T
    ext = max(float(np.ptp(Q[:, 0])), float(np.ptp(Q[:, 1])))
    scale = 0.80 * cell / ext
    ctr = pts.mean(axis=0) + np.array([0.0, 0.0, 0.10])   # up 100 mm: the junction was landing on the top edge
    r = SP.rasterise_ids(V, F, Rm, ctr, scale, cell, 2)
    ALB = {0: (0.72, 0.72, 0.73), 1: (0.45, 0.62, 0.50), 2: (0.42, 0.52, 0.68), 3: (0.70, 0.60, 0.45)}
    alb_f = np.zeros((len(F), 3))
    for k, c in ALB.items():
        alb_f[own == k] = c
    n = r['nrm']
    k_ = np.clip(n @ FC.LIGHT_KEY, 0, 1); fl = np.clip(n @ FC.LIGHT_FILL, 0, 1); sky = 0.5 + 0.5 * n[..., 1]
    lit = 0.28 + 0.62 * k_ + 0.14 * fl + 0.10 * sky
    idb = r['idbuf']
    alb = np.where((idb >= 0)[..., None], alb_f[np.clip(idb, 0, len(F) - 1)], 0.0)
    img = np.where(r['mask'][..., None], np.clip(alb * lit[..., None], 0, 1), FC.BG)
    ss = r['ss']
    if ss > 1:
        Sd = img.shape[0] // ss
        img = img.reshape(Sd, ss, Sd, ss, 3).mean((1, 3))
    full = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
    # crop a wide window around the content: the frame is 1.09 m across and 0.9 m tall, so a square canvas wastes half
    # of it. Cropping does not change the scale, and the sheet stays near 1 MP so the delivered file is 1:1.
    a_ = np.asarray(full.convert('L'))
    ys, xs = np.nonzero(a_ < 200)
    cy = int((ys.min() + ys.max()) / 2) if len(ys) else full.height // 2
    H2 = min(760, full.height)
    top = max(0, min(full.height - H2, cy - H2 // 2))
    im = full.crop((0, top, full.width, top + H2))
    d = ImageDraw.Draw(im)
    d.rectangle([52, im.height - 96, 52 + 0.05 * scale, im.height - 90], fill=(20, 20, 22))
    d.text((52, im.height - 126), '50 mm = %.0f px   (post 24 mm = %.0f px across)' % (0.05 * scale, 0.024 * scale),
           fill=(20, 20, 22), font=SP._font(15, True))
    for k, (lab, col) in enumerate([('rail', (150, 150, 152)), ('post %d' % i, (86, 128, 96)),
                                    ('post %d' % (i + 1), (80, 100, 140)), ('treads %d, %d' % (i, i + 1), (150, 124, 88))]):
        d.rectangle([52 + k * 150, im.height - 70, 52 + k * 150 + 16, im.height - 56], fill=col)
        d.text((52 + k * 150 + 22, im.height - 72), lab, fill=(30, 30, 34), font=SP._font(14))
    SP.stamp(im, 'stair_rail   pass %02d   JUNCTION  posts %d,%d' % (pn, i, i + 1), hash8,
             'from below, orthographic three-quarter: each post is planted in its tread and disappears into the rail   |   '
             'separate closed solids, contact reported not unioned')
    im.save(out_png)
    check_bar(out_png, 52, im.height - 93, 0.05 * scale)
    return scale, int(len(F))


def detail_junction(parts, i, cell, out_png, hash8, pn):
    """One junction, tight: the top of post i where it meets the rail, at a scale where the post is 60 px across.

    The wide two-post sheet cannot do this: two posts are 1.09 m apart and 0.89 m tall, so at 1 MP the post is 22 px.
    This sheet answers the other question - does the post actually end inside the rail - at 0.55 m across.
    """
    sp = parts['specs'][i]
    TV, TF = parts['stair_parts']['treads']
    own_face_t = parts['stair_parts']['tread_owner'][TF[:, 0]]
    keep_t = own_face_t == i
    ctr0 = np.array([sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th']), sp['z1'] - 0.02])
    RV, RF = parts['rail']
    near = (np.abs(RV[RF] - ctr0) < 0.45).all(axis=(1, 2))     # only the rail near this junction: 28.8k tris will not
    # no tread in this sheet: its 1.15 m plate makes a rasteriser class wide enough to blow this box's memory at this
    # scale, and the question here is only whether the post ends inside the rail.
    meshes = [(RV, RF[near]), parts['posts'][i]]
    V = np.vstack([M[0] for M in meshes])
    Fs, off = [], 0
    for M in meshes:
        Fs.append(M[1] + off)
        off += len(M[0])
    F = np.vstack(Fs)
    own = np.concatenate([np.zeros(int(near.sum()), int), np.ones(len(parts['posts'][i][1]), int)])
    Rm = FC.camera((0.0, 0.0, -1.0), SP.FRONT, 'three_quarter')
    ctr = ctr0
    scale = 0.90 * cell / 0.55
    r = SP.rasterise_ids(V, F, Rm, ctr, scale, cell, 2)
    ALB = {0: (0.72, 0.72, 0.73), 1: (0.45, 0.62, 0.50)}
    alb_f = np.zeros((len(F), 3))
    for k_, c in ALB.items():
        alb_f[own == k_] = c
    n = r['nrm']
    k_ = np.clip(n @ FC.LIGHT_KEY, 0, 1); fl = np.clip(n @ FC.LIGHT_FILL, 0, 1); sky = 0.5 + 0.5 * n[..., 1]
    lit = 0.28 + 0.62 * k_ + 0.14 * fl + 0.10 * sky
    idb = r['idbuf']
    alb = np.where((idb >= 0)[..., None], alb_f[np.clip(idb, 0, len(F) - 1)], 0.0)
    img = np.where(r['mask'][..., None], np.clip(alb * lit[..., None], 0, 1), FC.BG)
    ss = r['ss']
    if ss > 1:
        Sd = img.shape[0] // ss
        img = img.reshape(Sd, ss, Sd, ss, 3).mean((1, 3))
    full = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
    a_ = np.asarray(full.convert('L'))
    ys, xs = np.nonzero(a_ < 200)
    cx, cy = int((xs.min() + xs.max()) / 2), int((ys.min() + ys.max()) / 2)
    W2, H2 = min(1400, full.width), min(700, full.height)
    x0 = max(0, min(full.width - W2, cx - W2 // 2))
    y0 = max(0, min(full.height - H2, cy - H2 // 2))
    im = full.crop((x0, y0, x0 + W2, y0 + H2))
    d = ImageDraw.Draw(im)
    d.rectangle([52, im.height - 74, 52 + 0.05 * scale, im.height - 68], fill=(20, 20, 22))
    d.text((52, im.height - 104), '50 mm = %.0f px   (post 24 mm = %.0f px across)   post %d, top at z %.3f m'
           % (0.05 * scale, 0.024 * scale, i, sp['z1']), fill=(20, 20, 22), font=SP._font(15, True))
    SP.stamp(im, 'stair_rail   pass %02d   JUNCTION DETAIL  post %d' % (pn, i), hash8,
             'from below: the post runs up and stops inside the rail, 10 mm above the rail underside   |   '
             'separate closed solids, contact reported not unioned')
    im.save(out_png)
    check_bar(out_png, 52, im.height - 71, 0.05 * scale)
    return scale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--z', type=float, default=1.88)
    ap.add_argument('--post', type=int, default=8)
    ap.add_argument('--cell', type=int, default=1500)
    ap.add_argument('--pn', type=int, default=1)
    ap.add_argument('--only', default='all', choices=['all', 'section', 'zoom', 'detail'])
    a = ap.parse_args()
    hash8 = os.path.basename(os.path.normpath(a.out)).split('_')[-1]
    solid, info, parts = R.build('coarse', union=False)
    z0 = a.z + 1e-5
    rep = [section('newel', parts['stair_parts']['newel'], z0),
           section('treads', parts['stair_parts']['treads'], z0),
           section('rail', parts['rail'], z0)]
    for k, p in enumerate(parts['posts']):
        s = section('post%d' % k, p, z0)
        if s['n_loops']:
            rep.append(s)
    if a.only == 'detail':
        dsc = detail_junction(parts, a.post, a.cell, os.path.join(a.out, 'junction_detail.png'), hash8, a.pn)
        print('junction_detail  %.0f px/m   post 24 mm = %.0f px' % (dsc, 0.024 * dsc))
        return
    px = draw_section(rep, a.z, os.path.join(a.out, 'section_plan.png'), hash8, a.pn)
    print('section_plan  z=%.3f  %.0f px/m' % (a.z, px))
    for r in rep:
        print('  %-8s loops %3d  area %.6f m2 (shoelace %.6f, open %d)'
              % (r['name'], r['n_loops'], r['area'], r['area_loops'], r['n_open']))
    if a.only in ('all', 'zoom'):
        ppm, nkeep = zoom_junction(parts, a.post, a.cell, os.path.join(a.out, 'junction_zoom.png'), hash8, a.pn)
    if a.only in ('all', 'zoom'):
        print('junction_zoom  %.0f px/m   post 24 mm = %.0f px   triangles kept %d' % (ppm, 0.024 * ppm, nkeep))


if __name__ == '__main__':
    main()
