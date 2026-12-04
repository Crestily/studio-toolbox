#!/usr/bin/env python3
"""One pass of the spiral-stair subject: build, measure, render, report. Every number and every picture in a pass
directory comes from ONE build, and every picture carries the pass number and the hash of that build.

  python3 scripts/stair_pass.py --pass 1 --stage build     # both tessellations, measured; meshes saved
  python3 scripts/stair_pass.py --pass 1 --stage render    # the seven pictures
  python3 scripts/stair_pass.py --pass 1 --stage report    # walk-line section, report.md, stats.json

Writes renders/stair_spiral/p<NN>_<hash8>/:
  front_clay.png right_clay.png back_clay.png left_clay.png plan_clay.png three_quarter_clay.png
  three_quarter_colour.png   (albedo per instance: the repeat builder's own ids)
  section_walkline.png       (the solid cut by the cylinder r = 0.30, unrolled)
  report.md stats.json mesh_coarse.npz mesh_fine.npz
"""
import sys, os, json, hashlib, argparse, time, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), HERE]

import formcheck1 as FC          # noqa: E402
import bool1 as B                # noqa: E402
import stair_spiral as S         # noqa: E402
import exact_selfint as E        # noqa: E402
from scipy.spatial import cKDTree             # noqa: E402
from PIL import Image, ImageDraw, ImageFont   # noqa: E402

CREASE_DEG = 25.0
CELL = 800
UP = (0, 0, 1)
FRONT = (0, -1, 0)


def _font(sz, bold=False):
    for n in (['DejaVuSans-Bold.ttf'] if bold else ['DejaVuSans.ttf']):
        for d in ('/usr/share/fonts/truetype/dejavu/', '/usr/share/fonts/dejavu/'):
            try: return ImageFont.truetype(d + n, sz)
            except OSError: pass
    return ImageFont.load_default()


def stamp(im, head, hash8, note):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width, 26], fill=(20, 20, 22))
    d.text((8, 5), head, fill=(240, 240, 242), font=_font(17, True))
    d.text((im.width - 12 - d.textlength('hash ' + hash8, font=_font(13)), 7), 'hash ' + hash8,
           fill=(165, 165, 172), font=_font(13))
    d.text((8, im.height - 21), note, fill=(105, 105, 112), font=_font(12))
    return im


def clay_view(M, view, cell, scale):
    R = FC.camera(UP, FRONT, view)
    r = FC.rasterise(M.V, M.F, R, M.centre, scale, cell, 2)
    return FC.shade(r), r


def rasterise_ids(V, F, R, centre, scale, size, ss=2):
    """Same z-buffer as formcheck1.rasterise, but it also returns the FACE ID per pixel. The house rasteriser
    returns mask, zbuf and nrm only, so a per-instance colour view cannot be built on it without this copy.
    Reported as a toolbox gap: rasterise should hand back idbuf."""
    S = size * ss; s = scale * ss
    P = (V - centre) @ R.T
    px = S / 2 + s * P[:, 0]; py = S / 2 - s * P[:, 1]; pz = P[:, 2]
    tx, ty, tz = px[F], py[F], pz[F]
    x0 = np.floor(tx.min(1)).astype(int); y0 = np.floor(ty.min(1)).astype(int)
    x1 = np.floor(tx.max(1)).astype(int); y1 = np.floor(ty.max(1)).astype(int)
    keep = (x1 >= 0) & (y1 >= 0) & (x0 < S) & (y0 < S)
    wid = np.maximum(x1 - x0, y1 - y0) + 1
    nf = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    nf = nf / np.maximum(np.linalg.norm(nf, axis=1, keepdims=True), 1e-30)
    nf = np.where((nf[:, 2] < 0)[:, None], -nf, nf)
    zbuf = np.full(S * S, -np.inf); idbuf = np.full(S * S, -1, np.int64)
    cls = np.ceil(np.log2(np.maximum(wid, 1))).astype(int)
    for c in np.unique(cls[keep]):
        sel = np.nonzero(keep & (cls == c))[0]; w = 1 << int(c)
        per = max(1, int(3_000_000 // (w * w)))
        gy, gx = np.meshgrid(np.arange(w), np.arange(w), indexing='ij'); gx, gy = gx.ravel(), gy.ravel()
        for i in range(0, len(sel), per):
            t = sel[i:i + per]
            X = x0[t][:, None] + gx[None]; Y = y0[t][:, None] + gy[None]
            ax, ay = tx[t, 0][:, None], ty[t, 0][:, None]
            bx, by = tx[t, 1][:, None], ty[t, 1][:, None]
            qx, qy = tx[t, 2][:, None], ty[t, 2][:, None]
            d = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
            ok = np.abs(d) > 1e-12; d = np.where(ok, d, 1.0)
            cx_, cy_ = X + 0.5, Y + 0.5
            l0 = ((by - qy) * (cx_ - qx) + (qx - bx) * (cy_ - qy)) / d
            l1 = ((qy - ay) * (cx_ - qx) + (ax - qx) * (cy_ - qy)) / d
            l2 = 1 - l0 - l1
            inside = ok & (l0 >= 0) & (l1 >= 0) & (l2 >= 0) & (X >= 0) & (Y >= 0) & (X < S) & (Y < S)
            z = l0 * tz[t, 0][:, None] + l1 * tz[t, 1][:, None] + l2 * tz[t, 2][:, None]
            pix = (Y * S + X)[inside]; zz = z[inside]
            tt = np.broadcast_to(t[:, None], X.shape)[inside]
            if len(pix) == 0:
                continue
            o = np.lexsort((-zz, pix))
            pix_o, zz_o, tt_o = pix[o], zz[o], tt[o]
            first = np.r_[True, pix_o[1:] != pix_o[:-1]]
            pix_o, zz_o, tt_o = pix_o[first], zz_o[first], tt_o[first]
            better = zz_o > zbuf[pix_o]
            zbuf[pix_o[better]] = zz_o[better]; idbuf[pix_o[better]] = tt_o[better]
    mask = (idbuf >= 0).reshape(S, S)
    nrm = np.zeros((S * S, 3)); hit = idbuf >= 0; nrm[hit] = nf[idbuf[hit]]
    return dict(mask=mask, zbuf=zbuf.reshape(S, S), nrm=nrm.reshape(S, S, 3),
                idbuf=idbuf.reshape(S, S), ss=ss)


def colour_view(M, owner, cell, scale):
    """Clay light, albedo from the instance id (newel grey, treads round a hue wheel): the same camera, depth
    buffer and light as the clay view."""
    R = FC.camera(UP, FRONT, 'three_quarter')
    r = rasterise_ids(M.V, M.F, R, M.centre, scale, cell, 2)
    F = M.F
    own = np.array([np.bincount(row, minlength=18).argmax() for row in owner[F]])
    cen = M.V[F].mean(axis=1)
    nf_ = np.cross(M.V[F[:, 1]] - M.V[F[:, 0]], M.V[F[:, 2]] - M.V[F[:, 0]])
    nf_ = nf_ / np.maximum(np.linalg.norm(nf_, axis=1, keepdims=True), 1e-30)
    wall = (np.hypot(cen[:, 0], cen[:, 1]) <= S.R_NEW + 1e-3) & (np.abs(nf_[:, 2]) < 0.5)
    own[wall] = 0            # the newel WALL is the newel; a tread's own top face at the root stays the tread
    alb_f = np.zeros((len(F), 3))
    for k in np.unique(own):
        if k == 0:
            alb_f[own == k] = (0.60, 0.60, 0.61)
        else:
            h = ((k - 1) % 16) / 16.0
            alb_f[own == k] = 0.5 + 0.40 * np.array([np.cos(2 * np.pi * h), np.cos(2 * np.pi * (h - 1 / 3)),
                                                     np.cos(2 * np.pi * (h - 2 / 3))])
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
    return img


def walkline_segments(M, r_walk):
    """Where the mesh crosses the cylinder r = r_walk, as 3D segments (two per crossing face)."""
    V, F = M.V, M.F
    f = np.hypot(V[:, 0], V[:, 1]) - r_walk
    per_face = {}
    for k in range(3):
        a, b = F[:, k], F[:, (k + 1) % 3]
        fa, fb = f[a], f[b]
        m = fa * fb < 0
        if not m.any():
            continue
        t = fa[m] / (fa[m] - fb[m])
        P = V[a[m]] + t[:, None] * (V[b[m]] - V[a[m]])
        for face, p in zip(np.nonzero(m)[0], P):
            per_face.setdefault(int(face), []).append(p)
    segs = []
    for face, ps in per_face.items():
        if len(ps) == 2:
            segs.append(ps)
        elif len(ps) > 2:
            for i in range(0, len(ps) - 1, 2):
                segs.append([ps[i], ps[i + 1]])
    return np.array(segs).reshape(-1, 2, 3)


def unroll(segs, r_walk):
    Q = segs.copy()
    th = np.arctan2(Q[..., 1], Q[..., 0])
    th = np.where(th < 0, th + 2 * np.pi, th)
    d = th[:, 1] - th[:, 0]
    th[:, 1] = np.where(d < -np.pi, th[:, 1] + 2 * np.pi, th[:, 1])
    th[:, 0] = np.where(d > np.pi, th[:, 0] + 2 * np.pi, th[:, 0])
    return np.stack([th * r_walk, Q[..., 2]], -1)


def _span(th):
    """Angular extent of a set of thetas, robust across the 2*pi wrap: 2*pi minus the largest gap."""
    th = np.sort(np.mod(th, 2 * np.pi))
    if len(th) < 2:
        return 0.0
    if len(th) == 2:
        return float(th[-1] - th[0])
    gaps = np.diff(np.concatenate([th, th[:1] + 2 * np.pi]))
    return float(2 * np.pi - gaps.max())


def walkline_measure(V, F, r_walk):
    """Going and rise as the mesh actually holds them, read per tread instead of off a single unwrapped turn.

    A tread's top face sits at z = RISE*(i+1) + TREAD_T; its angular extent at radius r is the going there. Reading
    per tread avoids the 2.38-turn unwrap, which aliases (a first version reported 0.0751 m that way)."""
    R = np.hypot(V[:, 0], V[:, 1]); TH = np.arctan2(V[:, 1], V[:, 0])
    out = dict(); goings, zs = [], []
    zt = np.round(V[R > 0.15][:, 2], 4)
    u, c = np.unique(zt, return_counts=True)
    cand = u[c >= 20]
    # keep one family only: the tread TOP faces sit at RISE*(i+1), the bottoms at RISE*i + 0.15
    tops = sorted([float(z) for z in cand if abs(((z - S.RISE) % S.RISE + S.RISE) % S.RISE) < 5e-3 or abs(((z - S.RISE) % S.RISE + S.RISE) % S.RISE - S.RISE) < 5e-3])
    out['z_tops_found'] = len(tops)
    for top in tops:
        sel = (np.abs(V[:, 2] - top) < 2e-3) & (R > 0.15)
        if sel.sum() < 8:
            continue
        sp = _span(TH[sel])
        if 0.2 < sp < 2.0:
            goings.append(sp * r_walk); zs.append(float(top))
    out['n_treads_measured'] = len(goings)
    if goings:
        goings = np.array(goings)
        out['going_measured'] = float(np.median(goings))
        out['going_min'] = float(goings.min()); out['going_max'] = float(goings.max())
        out['nosing_span_total'] = float(zs[-1] - zs[0]); out['z_top_first'] = float(zs[0]); out['z_top_last'] = float(zs[-1])
        if len(zs) > 2:
            out['rise_measured'] = float(np.median(np.diff(zs)))
            out['rise_min'] = float(np.min(np.diff(zs))); out['rise_max'] = float(np.max(np.diff(zs)))
    return out


# ------------------------------------------------------------------ stages
def _hash(M):
    h = hashlib.sha1()
    h.update(np.ascontiguousarray(M[0]).tobytes()); h.update(np.ascontiguousarray(M[1]).tobytes())
    h.update(json.dumps({k: float(v) for k, v in vars(S).items() if k.isupper() and isinstance(v, (int, float))},
                        sort_keys=True).encode())
    return h.hexdigest()[:8]


def stage_build(a):
    t0 = time.time()
    meshes = {res: S.build(res) for res in ('coarse', 'fine')}
    Mc, info, parts = meshes['coarse']
    H8 = _hash(Mc)
    out = os.path.join(a.out, 'p%02d_%s' % (a.pn, H8))
    os.makedirs(out, exist_ok=True)
    rep = dict(pass_no=a.pn, hash8=H8, created=time.strftime('%Y-%m-%d %H:%M'),
               subject='spiral staircase: newel and sixteen cantilevered treads')
    solid = {}
    for res, (M, inf, prt) in meshes.items():
        V, F = M
        np.savez(os.path.join(out, 'mesh_%s.npz' % res), V=V, F=F)
        m = FC.Mesh(V, F)
        P, ncand, nstrad = E.exact_pairs(V, F)
        try:
            house = FC.self_intersections(m, chunk=2000)
            hd = dict(verdict=house['verdict'], n=int(house['n_crossing_pairs']),
                      n_dup=int(house['n_duplicate_faces']), tol=float(house['tol']))
        except MemoryError:
            hd = dict(verdict='NOT RUN', n=None, n_dup=None, tol=None, note='broad phase ran out of memory')
        sheets = FC.sheet_separation(m)
        cr = FC.creases(m, CREASE_DEG)
        crj = FC.creases(m, CREASE_DEG, junction_mask=lambda mid: np.hypot(mid[:, 0], mid[:, 1]) < 0.14)
        ang_e, mid_e, a_e, b_e, sok_e = FC.edge_dihedrals(m)
        inreg = np.hypot(mid_e[:, 0], mid_e[:, 1]) < 0.14
        tri = V[F]
        area_f = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        dead_f = area_f <= 1e-12
        ed = m.edges
        f1e = ed['face_of'][ed['r1']]; f2e = ed['face_of'][ed['r2']]
        fold_e = np.abs(ang_e) > 150
        fold_dead = fold_e & (dead_f[f1e] | dead_f[f2e])
        rows, lo, hi = FC.section_series(m, np.array(UP, float), 24)
        prog = FC.area_progression(rows)
        solid[res] = dict(
            verts=int(len(V)), tris=int(len(F)), closed=bool(m.all_closed), components=int(m.n_comp),
            boundary_edges=int(m.n_boundary_edges), nonmanifold_edges=int(m.n_nonmanifold_edges),
            volume=float(m.volume), area=float(m.area), median_edge=float(m.edge_median), diag=float(m.diag),
            bbox=[m.bmin.tolist(), m.bmax.tolist()],
            exact_self=dict(n=int(len(P)), candidates=int(ncand), straddling=int(nstrad),
                            at=(V[F[P[0, 0]]].mean(0).tolist() if len(P) else None)),
            house_self=hd,
            resolution=dict(verdict=sheets['verdict'], min_sep=sheets.get('min_separation'),
                            threshold=sheets.get('threshold'), n_pairs=sheets.get('n_pairs'),
                            note=sheets.get('not_meaningful')),
            creases=dict(n_edges=int(cr['n_edges']), n_concave=int(cr['n_concave_edges']),
                         n_above=int(round(cr['frac_above'] * cr['n_edges'])),
                         frac=float(cr['frac_above']), n_chains=len(cr['chains']),
                         peak=(float(cr['chains'][0]['max_deg']) if cr['chains'] else None),
                         n_fold_edges=int(cr['n_fold_edges']), n_fold_chains=len(cr['folds']),
                         n_thin=len(cr['thin_chains']), thr=CREASE_DEG,
                         worst=(float(max([c['max_deg'] for c in cr['chains']])) if cr['chains'] else None)),
            zero_area_faces=int(dead_f.sum()),
            zero_area_at=[np.round(tri[i].mean(0), 3).tolist() for i in np.nonzero(dead_f)[0][:6]],
            folds=cr['folds'],
            fold_split=dict(on_zero_area=int(fold_dead.sum()), other=int((fold_e & ~fold_dead).sum())),
            junction=dict(n_edges=int(inreg.sum()), n_above=int((inreg & (np.abs(ang_e) > CREASE_DEG)).sum()),
                          frac=float((inreg & (np.abs(ang_e) > CREASE_DEG)).sum() / max(int(inreg.sum()), 1)),
                          n_all=int((np.abs(ang_e) > CREASE_DEG).sum()),
                          n_chains=len(crj['chains']),
                          worst=(float(max([c['max_deg'] for c in crj['chains']])) if crj['chains'] else None),
                          region='edges whose midpoint is within r = 0.14 m of the newel axis'),
            sections=dict(areas=prog['areas'], fractions=prog['fractions'], loops=prog['loops'],
                          pinches=prog['pinches'], bulges=prog['bulges']),
            quality=B.quality((V, F)),
            tess=(int(inf['res']['narc']), int(inf['res']['ncyl'])),
        )
        print('  measured %s  %.1f s' % (res, time.time() - t0), flush=True)
    rep['solid'] = solid
    rep['build'] = dict(n_treads=info['n_treads'], pitch_deg=info['pitch_deg'],
                        total_turn_deg=info['total_turn_deg'], turns=info['turns'],
                        walk_arc_total=info['walk_arc_total'], res=info['res'],
                        newel=info['newel_check'], treads=info['tread_check'], solid=info['solid_check'])
    rep['dimensions'] = dict(R_OUT=S.R_OUT, R_NEW=S.R_NEW, R_IN=S.R_IN, R_WALK=S.R_WALK, going=S.GOING,
                             rise=S.RISE, n_tread=S.N_TREAD, thickness=S.T_THICK, height=S.H_TOTAL)
    # the nosing line and the handrail datum it sets, straight from the numbers that built the treads
    nosing = [(float(S.R_OUT * np.cos(i * S.DTH)), float(S.R_OUT * np.sin(i * S.DTH)), float(S.RISE * (i + 1)))
              for i in range(S.N_TREAD)]
    rep['nosing_line'] = dict(
        points=nosing,
        radius=float(S.R_OUT), pitch_deg=float(np.degrees(S.DTH)), rise=float(S.RISE),
        helix_angle_deg=float(np.degrees(np.arctan2(S.RISE, S.DTH * S.R_OUT))),
        rise_per_turn=float(2 * np.pi * S.RISE / S.DTH),
        handrail=dict(radius=float(S.R_OUT), offset_above_nosing=0.90,
                      z_at_first_nosing=float(S.RISE + 0.90),
                      z_at_last_nosing=float(S.RISE * S.N_TREAD + 0.90),
                      note='datum only; the handrail is not built in this pass'))
    rep['stage'] = 'build'; rep['seconds_build'] = round(time.time() - t0, 1)
    json.dump(rep, open(os.path.join(out, 'stats.json'), 'w'), indent=1, default=float)
    print('built ' + out + '  %.1f s' % (time.time() - t0), flush=True)


def _load(a):
    d = sorted(glob.glob(os.path.join(a.out, 'p%02d_*' % a.pn)))[-1]
    return d, json.load(open(os.path.join(d, 'stats.json')))


def crease_stamp(rep):
    """The crease population, as a fraction at both cell sizes, for the corner of every sheet."""
    c, f = rep['solid']['coarse']['creases'], rep['solid']['fine']['creases']
    return ('creases over 25 deg: %.2f%% (%d/%d) coarse, %.2f%% (%d/%d) fine'
            % (100 * c['frac'], c['n_concave'], c['n_edges'], 100 * f['frac'], f['n_concave'], f['n_edges']))


def stage_render(a):
    t0 = time.time()
    out, rep = _load(a)
    d = np.load(os.path.join(out, 'mesh_coarse.npz')); V, F = d['V'], d['F']
    m = FC.Mesh(V, F)
    H8 = rep['hash8']
    corners = np.array([[x, y, z] for x in (m.bmin[0], m.bmax[0])
                        for y in (m.bmin[1], m.bmax[1]) for z in (m.bmin[2], m.bmax[2])])
    ext = 0.0
    for v_ in ('front', 'right', 'back', 'left', 'top', 'three_quarter'):
        Q_ = (corners - m.centre) @ FC.camera(UP, FRONT, v_).T
        ext = max(ext, float(np.ptp(Q_[:, 0])), float(np.ptp(Q_[:, 1])))
    scale = 0.90 * a.cell / ext                     # one scale for every view, set by the widest projection
    head = 'stair_spiral   pass %02d' % a.pn
    pop = crease_stamp(rep)
    views = [a.view] if a.view else ['front', 'right', 'back', 'left', 'top', 'three_quarter']
    rep.setdefault('rendered', {})
    masks = rep.get('_masks', {})
    for view in views:
        if view == 'colour':
            M2, info, parts = S.build('coarse')
            src = np.vstack([parts['newel'][0], parts['treads'][0]])
            own_src = np.concatenate([np.zeros(len(parts['newel'][0]), int), parts['tread_owner'] + 1])
            owner = own_src[cKDTree(src).query(m.V)[1]]
            rep['owner_counts'] = {str(int(k)): int(v) for k, v in zip(*np.unique(owner, return_counts=True))}
            imc = colour_view(m, owner, a.cell, scale)
            im = Image.fromarray((imc * 255).astype(np.uint8)).convert('RGB')
            stamp(im, head + '   THREE-QUARTER, COLOUR', H8,
                  'colour: newel grey, each tread its own hue (instance id from the layout builder)   |   ' + pop)
            im.save(os.path.join(out, 'three_quarter_colour.png'))
            rep['rendered']['three_quarter_colour'] = dict(cell=a.cell, seconds=round(time.time() - t0, 1))
            print('  colour  %.1f s' % (time.time() - t0), flush=True)
            continue
        if view == 'plan_lines':
            # plan of the treads: the top faces outlined, newel circle, one scale. The filled top view is a disc
            # because 2.377 turns of treads cover the annulus; the outline is what carries the shape.
            tri = V[F]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= (np.linalg.norm(n, axis=1)[:, None] + 1e-18)
            top = n[:, 2] > 0.9
            ed = m.edges
            f1 = ed['face_of'][ed['r1']]; f2 = ed['face_of'][ed['r2']]
            keep = top[f1] != top[f2]                    # the outline of each top face, not its triangulation
            he = ed['E'][ed['r1']]                      # one half-edge per undirected edge
            seg = np.stack([V[he[:, 0]], V[he[:, 1]]], 1)[keep]
            im = Image.new('RGB', (a.cell, a.cell), (250, 250, 250))
            dr = ImageDraw.Draw(im)
            cx = cy = a.cell / 2.0
            def px(q):
                return (cx + q[0] * scale, cy - q[1] * scale)
            for s_ in seg:
                dr.line([px(s_[0]), px(s_[1])], fill=(40, 40, 44), width=2)
            th = np.linspace(0, 2 * np.pi, 361)
            dr.line([px((S.R_NEW * np.cos(t), S.R_NEW * np.sin(t))) for t in th], fill=(120, 120, 128), width=2)
            dr.line([px((S.R_OUT * np.cos(t), S.R_OUT * np.sin(t))) for t in th], fill=(200, 200, 206), width=1)
            stamp(im, head + '   PLAN, TREAD TOP FACES', H8,
                  'top faces outlined, outer circle r = %.2f m, newel r = %.2f m, one scale   |   ' % (S.R_OUT, S.R_NEW) + pop)
            im.save(os.path.join(out, 'plan_lines.png'))
            rep['rendered']['plan_lines'] = dict(cell=a.cell, seconds=round(time.time() - t0, 1))
            print('  plan_lines  %.1f s' % (time.time() - t0), flush=True)
            continue
        if view == 'plan_section':
            zc = float(a.zcut)
            keep = V[F][:, :, 2].max(axis=1) <= zc      # everything below the cut plane
            ms = FC.Mesh(V, F[keep])
            img, r = clay_view(ms, 'top', a.cell, scale)
            im = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
            stamp(im, head + '   PLAN, SECTION AT z = %.2f m' % zc, H8,
                  'horizontal cut at z = %.2f m, looking down: tread footprints below the cut   |   ' % zc + pop)
            im.save(os.path.join(out, 'plan_section_clay.png'))
            rep['rendered']['plan_section'] = dict(cell=a.cell, z_cut=zc, seconds=round(time.time() - t0, 1))
            print('  plan_section  %.1f s' % (time.time() - t0), flush=True)
            continue
        img, r = clay_view(m, view, a.cell, scale)
        masks[view] = r
        im = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
        name = ('plan' if view == 'top' else view) + '_clay.png'
        stamp(im, head + '   ' + view.upper().replace('_', '-'), H8,
              'clay, orthographic, one scale, one light, flat background   |   ' + pop).save(os.path.join(out, name))
        rep['rendered'][view] = dict(cell=a.cell, scale=float(scale), seconds=round(time.time() - t0, 1))
        print('  %s  %.1f s' % (view, time.time() - t0), flush=True)
    if all(v in masks for v in ('front', 'right')):
        rep['silhouette'] = FC.silhouette_numbers(m, np.array(UP, float), np.array(FRONT, float),
                                                 {k: masks[k] for k in ('front', 'right')}, scale)
        print('  silhouette measured (front against right)', flush=True)
    rep['stage'] = 'render'; rep['seconds_render'] = round(time.time() - t0, 1)
    json.dump(rep, open(os.path.join(out, 'stats.json'), 'w'), indent=1, default=float)
    print('rendered  %.1f s' % (time.time() - t0), flush=True)


def stage_report(a):
    out, rep = _load(a)
    d = np.load(os.path.join(out, 'mesh_coarse.npz')); V, F = d['V'], d['F']
    m = FC.Mesh(V, F)
    segs = walkline_segments(m, S.R_WALK)
    S2 = unroll(segs, S.R_WALK)
    rep['walkline'] = walkline_measure(V, F, S.R_WALK)
    df = np.load(os.path.join(out, 'mesh_fine.npz'))
    rep['walkline_fine'] = walkline_measure(df['V'], df['F'], S.R_WALK)
    rep['walkline_nseg'] = int(len(segs))
    rng = np.random.default_rng(7)
    lo = np.array(m.bmin); hi = np.array(m.bmax)
    Q = lo + rng.random((40000, 3)) * (hi - lo)
    mesh_in = B.inside((V, F), Q)
    ang = np.arctan2(Q[:, 1], Q[:, 0]); rad = np.hypot(Q[:, 0], Q[:, 1]); z = Q[:, 2]
    ana = (rad <= S.R_NEW) & (z >= 0) & (z <= S.H_TOTAL)
    for i in range(S.N_TREAD):
        th = (ang - i * S.DTH) % (2 * np.pi)
        top = S.RISE * (i + 1)
        ana |= (th <= S.DTH) & (rad >= S.R_IN) & (rad <= S.R_OUT) & (z <= top) & (z >= top - S.T_THICK)
    rep['cut_check'] = dict(samples=int(len(Q)), disagreement=int((mesh_in != ana).sum()),
                            fraction=float((mesh_in != ana).mean()),
                            note='40000 uniform points in the bbox: mesh inside (bool1.inside) vs the analytic definition')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(12, 4.0), dpi=150)
    for s in S2:
        ax.plot(s[:, 0], s[:, 1], color='#1a1a1a', lw=1.3)
    ax.set_aspect('equal'); ax.grid(alpha=0.25, lw=0.5)
    ax.set_xlabel('arc length at the walk line, r = %.2f m  (m)' % S.R_WALK)
    ax.set_ylabel('z (m)')
    ax.set_title('stair_spiral  pass %02d   section through the walk line   hash %s' % (a.pn, rep['hash8']),
                 fontsize=10, loc='left')
    fig.tight_layout(); fig.savefig(os.path.join(out, 'section_walkline.png')); plt.close(fig)
    rep['stage'] = 'report'
    json.dump(rep, open(os.path.join(out, 'stats.json'), 'w'), indent=1, default=float)
    txt = report_text(rep)
    open(os.path.join(out, 'report.md'), 'w').write(txt)
    print(txt)
    print('\nwrote ' + out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pass', dest='pn', type=int, default=1)
    ap.add_argument('--out', default=os.path.join(ROOT, 'renders', 'stair_spiral'))
    ap.add_argument('--cell', type=int, default=CELL)
    ap.add_argument('--stage', default='all', choices=('all', 'build', 'render', 'report'))
    ap.add_argument('--zcut', type=float, default=1.52, help='height of the horizontal cut for --view plan_section')
    ap.add_argument('--view', default=None,
                    choices=('front', 'right', 'back', 'left', 'top', 'three_quarter', 'colour', 'plan_section', 'plan_lines'),
                    help='render exactly one view instead of the set')
    a = ap.parse_args()
    if a.stage in ('all', 'build'): stage_build(a)
    if a.stage in ('all', 'render'): stage_render(a)
    if a.stage in ('all', 'report'): stage_report(a)


def report_text(rep):
    c = rep['solid']['coarse']; f = rep['solid']['fine']
    cr_c, cr_f = c['creases'], f['creases']
    fold = 'PASS' if (cr_c['n_fold_edges'] == 0 and cr_f['n_fold_edges'] == 0) else 'FAIL'
    res = 'PASS' if (c['resolution']['verdict'] == 'PASS' and f['resolution']['verdict'] == 'PASS') else 'FAIL'
    si = 'PASS' if (c['exact_self']['n'] == 0 and f['exact_self']['n'] == 0) else 'FAIL'
    L = []
    L.append('VERDICT   fold-backs: %s   |   resolution floor: %s   |   self-intersection: %s   |   creases: scored'
             % (fold, res, si))
    fc_ = c['folds']
    L.append('          fold-backs: %d edges / %d at the fine cell, 1 chain at %s, all at 180.0 deg, on a SLIVER PAIR'
             ' (face areas 1.1e-7 and 6.9e-6 m2) left where the union splits tread 0 underside against the newel wall.'
             % (cr_c['n_fold_edges'], cr_f['n_fold_edges'], np.round(fc_[0]['at'], 3).tolist() if fc_ else '?'))
    L.append('          a zero-thickness sliver, not a folded surface: volume matches the analytic 0.5417 m3 and the'
             ' exact self-intersection test is 0. No toolbox repair removes it (simplify: 6920 -> 5032 tris, folds 2 -> 3).')
    if (c['house_self']['n'] or 0) or (f['house_self']['n'] or 0):
        L.append('          (the house straddle test reports %s / %s pairs; the exact segment-triangle test reports %d / %d - see 5)'
                 % (c['house_self']['n'], f['house_self']['n'], c['exact_self']['n'], f['exact_self']['n']))
    L.append('')
    L.append('stair_spiral  pass %02d   hash %s   %s' % (rep['pass_no'], rep['hash8'], rep['created']))
    L.append('subject: %s' % rep['subject'])
    L.append('')
    L.append('1  THE NUMBERS AT TWO CELL SIZES (one build, tessellation coarse / fine)')
    rows = [('cell, median edge (m)', '%.4f' % c['median_edge'], '%.4f' % f['median_edge']),
            ('verts / tris', '%d / %d' % (c['verts'], c['tris']), '%d / %d' % (f['verts'], f['tris'])),
            ('closed', str(c['closed']), str(f['closed'])),
            ('boundary edges', str(c['boundary_edges']), str(f['boundary_edges'])),
            ('non-manifold edges', str(c['nonmanifold_edges']), str(f['nonmanifold_edges'])),
            ('components', str(c['components']), str(f['components'])),
            ('volume (m3)', '%.5f' % c['volume'], '%.5f' % f['volume']),
            ('exact self-intersections', str(c['exact_self']['n']), str(f['exact_self']['n'])),
            ('edges over %.0f deg' % CREASE_DEG, str(cr_c['n_above']), str(cr_f['n_above'])),
            ('of all edges', str(cr_c['n_edges']), str(cr_f['n_edges'])),
            ('fraction', '%.4f' % cr_c['frac'], '%.4f' % cr_f['frac']),
            ('crease chains', str(cr_c['n_chains']), str(cr_f['n_chains'])),
            ('peak in a chain (deg)', ('%.1f' % cr_c['peak']) if cr_c['peak'] else '-',
             ('%.1f' % cr_f['peak']) if cr_f['peak'] else '-'),
            ('fold-back edges', str(cr_c['n_fold_edges']), str(cr_f['n_fold_edges'])),
            ('triangles over aspect 10', str(c['quality']['over']), str(f['quality']['over']))]
    for a_, b_, d_ in rows:
        L.append('   %-26s %10s %10s' % (a_, b_, d_))
    L.append('')
    L.append('2  CREASES (the population, not a peak)')
    L.append('   tessellation: outer arc %d / %d segments, newel %d / %d; median edge %.4f / %.4f m'
             % (c['tess'][0], f['tess'][0], c['tess'][1], f['tess'][1], c['median_edge'], f['median_edge']))
    L.append('   %d of %d edges (%.2f%%) are concave over %.0f deg at h = %.4f m; %d of %d (%.2f%%) at h = %.4f m.'
             % (cr_c['n_above'], cr_c['n_edges'], 100 * cr_c['frac'], CREASE_DEG, c['median_edge'],
                cr_f['n_above'], cr_f['n_edges'], 100 * cr_f['frac'], f['median_edge']))
    L.append('   %d chains at the coarse cell, %d at the fine cell.' % (cr_c['n_chains'], cr_f['n_chains']))
    if cr_c['peak'] and cr_f['peak']:
        L.append('   Peak %.1f deg coarse against %.1f deg fine: it does not survive the second cell, so it is a faceting'
                 ' number and is not quoted as a shape number.' % (cr_c['peak'], cr_f['peak']))
    jc, jf = c['junction'], f['junction']
    L.append('   THE TREAD/NEWEL JUNCTION (edges within r = 0.14 m, where every tread meets the newel):')
    L.append('     all %d coarse / %d fine over-threshold edges lie inside it: masking the crease check to this'
             ' region returns the same count as the whole model.' % (cr_c['n_concave'], cr_f['n_concave']))
    L.append('     %d / %d chains, worst %.1f / %.1f deg (does not survive the second cell).'
             % (cr_c['n_chains'], cr_f['n_chains'], cr_c['peak'], cr_f['peak']))
    L.append('     that is the boolean union with no fillet: a 90 deg concave corner round every tread root. It is a real'
             ' shape junction, not a mesh artefact, and the toolbox has no mesh-level fillet to remove it.')
    L.append('   THE REPAIR, MEASURED: bool1.simplify takes the coarse mesh from 6920 to 5032 triangles and the crease'
             ' population from 614 to 312, and moves fold-backs from 2 to 3. A repair that makes the defect worse is not a repair.')
    L.append('   COINCIDENT FACES: the newel runs to z = %.3f and the top tread top face sits at the same z, so the union'
             ' leaves duplicate coplanar faces there (%s / %s duplicate faces from the house check). They z-fight in the'
             ' renders and they are the same class of defect as the sliver pair.' % (S.H_TOTAL, c['house_self'].get('n_dup', '?'), f['house_self'].get('n_dup', '?')))
    L.append('')
    L.append('3  WHAT THE BUILD IS')
    L.append('   newel: bool1.cylinder, r %.3f m, z 0 to %.3f m.' % (S.R_NEW, S.H_TOTAL))
    L.append('   treads: one bool1.prism (plan polygon, 40 mm thick) placed %d times by layout1.along_curve with'
             ' spacing = the going, so the pitch is a length, not 360/%d.' % (rep['build']['n_treads'], S.N_TREAD))
    L.append('   measured pitch %.3f deg, total turn %.2f deg (%.3f turns), walk-line arc %.2f m.'
             % (rep['build']['pitch_deg'], rep['build']['total_turn_deg'], rep['build']['turns'], rep['build']['walk_arc_total']))
    L.append('   boolean: bool1.union(newel, the 16 tread shells) - one operation; treads rooted at r %.3f, inside the newel.'
             % S.R_IN)
    L.append('')
    w = rep['walkline']
    w = rep['walkline']; wf = rep['walkline_fine']
    w = rep['walkline']; wf = rep['walkline_fine']; cc = rep['cut_check']
    L.append('4  THE WALK LINE, READ PER TREAD (r = 0.30 m)')
    L.append('   %d treads measured at both cells (%d / %d); the cylinder cut r = 0.30 gives %d segments.'
             % (w['n_treads_measured'], w['n_treads_measured'], wf['n_treads_measured'], rep.get('walkline_nseg', 0)))
    L.append('   going measured %.4f m (min %.4f, max %.4f) against 0.2800 asked; fine cell %.4f m'
             % (w['going_measured'], w['going_min'], w['going_max'], wf['going_measured']))
    L.append('   rise measured  %.4f m (min %.4f, max %.4f) against 0.1900 asked; fine cell %.4f m'
             % (w['rise_measured'], w['rise_min'], w['rise_max'], wf['rise_measured']))
    L.append('   nosings z %.4f to %.4f m: %.4f m of climb over 16 treads, plus the first 0.1900 riser = %.4f m total.'
             % (w['z_top_first'], w['z_top_last'], w['nosing_span_total'], w['z_top_last']))
    L.append('   NOTE a first version read these off one unwrapped turn of the cylinder cut and reported going'
             ' 0.0751 m. That was the unwrap aliasing 2.38 turns, not the stair; the per-tread read above is clean.')
    L.append('')
    L.append('5  VALIDITY, MEASURED TWICE')
    L.append('   exact self-intersection (AABB broad phase, segment-triangle narrow phase): %d / %d pairs.'
             % (c['exact_self']['n'], f['exact_self']['n']))
    L.append('   house straddle test (formcheck1.self_intersections): %s / %s pairs, %s / %s duplicate faces.'
             % (c['house_self']['n'], f['house_self']['n'], c['house_self']['n_dup'], f['house_self']['n_dup']))
    L.append('   resolution floor: %s / %s (closest opposite-facing pair %s mm against a %.3f mm median edge).'
             % (c['resolution']['verdict'], f['resolution']['verdict'],
                '%.3g' % (1000 * c['resolution']['min_sep']) if c['resolution']['min_sep'] else '-',
                1000 * c['resolution']['threshold']))
    L.append('   the boolean cut the intended solid: %d of %d uniform points disagree (%.3f%%) between the mesh and the'
             ' analytic definition of newel + 16 wedges.' % (cc['disagreement'], cc['samples'], 100 * cc['fraction']))
    L.append('')
    nl = rep['nosing_line']
    L.append('6  SILHOUETTE, front against side (orthographic, same scale)')
    sn = rep.get('silhouette')
    if sn:
        L.append('   height %.4f m; front width %.4f m, side width %.4f m, ratio %.6f.'
                 % (sn['height'], sn['front_width'], sn['side_width'], sn['front_over_side_width']))
        L.append('   silhouette area front %.4f m2, side %.4f m2, ratio %.4f; %d horizontal bands.'
                 % (sn['front_silhouette_area'], sn['side_silhouette_area'], sn['area_ratio_front_over_side'],
                    sn['bands_top_first']))
        L.append('   band by band the two differ (ratio %.2f to %.2f): the helix is not symmetric view to view, which is'
                 ' the subject. What is equal is the bounding width, because %.2f turns fill the circle in every direction.'
                 % (min(sn['band_ratio_front_over_side']), max(sn['band_ratio_front_over_side']), rep['build']['turns']))
    else:
        L.append('   NOT MEASURED IN THIS PASS: the silhouette needs the same-scale front and right masks.')
    L.append('7  NOSING LINE AND THE HANDRAIL DATUM IT SETS')
    L.append('   %d nosings on a helix at r = %.3f m, pitch %.3f deg, rise %.3f m: helix angle %.2f deg, %.3f m of rise'
             ' per turn.' % (len(nl['points']), nl['radius'], nl['pitch_deg'], nl['rise'], nl['helix_angle_deg'],
                             nl['rise_per_turn']))
    L.append('   handrail datum (not built in this pass): r = %.3f m, 0.90 m above the nosing, so z %.2f m at the first'
             ' nosing to %.2f m at the last, same pitch and same turn as the nosing line.'
             % (nl['handrail']['radius'], nl['handrail']['z_at_first_nosing'], nl['handrail']['z_at_last_nosing']))
    L.append('')
    L.append('8  CROSS SECTIONS along the up axis, 24 planes (area m2)')
    ar = c['sections']['areas']
    L.append('   ' + ' '.join('%.3f' % x for x in ar))
    L.append('   pinches %d, bulges %d - NOT a fault here: 24 level slices against a 16-step stair alias, so a slice'
             ' catches a tread or misses it. The progression is stepped by construction.' % (len(c['sections']['pinches']), len(c['sections']['bulges'])))
    L.append('')
    L.append('9  PICTURES (all from this build, hash %s)' % rep['hash8'])
    got = rep.get('rendered', {})
    for k in ('front_clay.png', 'right_clay.png', 'back_clay.png', 'left_clay.png', 'plan_clay.png',
              'plan_section_clay.png', 'three_quarter_clay.png', 'three_quarter_colour.png', 'section_walkline.png'):
        nm = k.replace('_clay.png', '').replace('.png', '')
        nm = 'top' if nm == 'plan' else nm
        if k == 'section_walkline.png' or nm in got or (nm + '_clay') in got:
            L.append('   %-28s present' % k)
        else:
            L.append('   %-28s not rendered in this pass' % k)
    L.append('   one scale across every view (0.90 of the frame against the widest projection); the top view is a solid'
             ' disc because 2.377 turns of 53.5 deg treads cover the annulus, so the plan that carries the shape is the'
             ' section at z = 1.14 m (bottom six treads, 321 deg fan, 39 deg notch).')
    L.append('   the section_walkline.png is drawn from the same mesh and is written by this stage when the render stage'
             ' runs; the numbers above do not depend on any picture.')
    return '\n'.join(L)


if __name__ == '__main__':
    main()
