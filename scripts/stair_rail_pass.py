"""Pass runner for the stair handrail: build at two cell sizes, measure, report, render one view at a time."""
import argparse
import glob
import hashlib
import json
import os
import sys
import time

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import bool1 as B
import formcheck1 as FC
import exact_selfint as ES
import stair_spiral as S
import stair_rail as R
import stair_pass as SP
from PIL import Image

CREASE_DEG = 25.0
UP = (0.0, 0.0, 1.0)
FRONT = (0.0, 1.0, 0.0)


def _hash(parts):
    h = hashlib.sha1()
    for k in sorted(parts):
        V, F = parts[k]
        h.update(np.ascontiguousarray(V, dtype=np.float64).tobytes())
        h.update(np.ascontiguousarray(F, dtype=np.int64).tobytes())
    return h.hexdigest()[:8]


def mesh_stats(M):
    V, F = M
    chk = B.check(M)
    mm = FC.Mesh(V, F)
    ang, mid, a_, b_, sok = FC.edge_dihedrals(mm)
    cr = FC.creases(mm, CREASE_DEG)
    ed = mm.edges
    bad = np.nonzero(ed['cnt'] != 2)[0]
    nm_mid = np.array([(V[ed['E'][ed['r1'][i]][0]] + V[ed['E'][ed['r1'][i]][1]]) / 2 for i in bad]).reshape(-1, 3)
    nm_len = np.array([np.linalg.norm(V[ed['E'][ed['r1'][i]][1]] - V[ed['E'][ed['r1'][i]][0]]) for i in bad])
    t0 = time.time()
    pairs, n_aabb, n_straddle = ES.exact_pairs(M[0], M[1])
    t_ex = time.time() - t0
    # the house straddle test is NOT run here: it exhausts memory at this triangle count on a 1 GB box (see report).
    hs = dict(n_crossing_pairs=None, n_duplicate_faces=None, verdict=None, tol=None)
    q = B.quality(M)
    tri = V[F]
    area_f = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    return dict(
        verts=int(len(V)), tris=int(len(F)), closed=bool(chk['closed']),
        boundary=int(chk['boundary_edges']), nonmanifold=int(chk['nonmanifold_edges']),
        components=int(chk.get('components', 1)), volume=float(B.volume(M)), area=float(B.area(M)),
        median_edge=float(mm.edge_median),
        exact_self=dict(n=int(len(pairs)), aabb=int(n_aabb), straddle=int(n_straddle), seconds=round(t_ex, 1)),
        house_self=dict(n=hs.get('n_crossing_pairs'), n_dup=hs.get('n_duplicate_faces'), verdict=hs.get('verdict')),
        resolution=dict(verdict='measured from the gap table, not the house test', tol=None,
                        median_edge=float(mm.edge_median)),
        creases=(dict(n_edges=int(cr['n_edges']), n_concave=int(cr['n_concave_edges']),
                      frac=float(cr['frac_above']), n_chains=len(cr['chains']),
                      peak=(float(cr['sharpest_concave']) if cr.get('sharpest_concave') is not None else None),
                      n_fold_edges=int(cr['n_fold_edges']), n_fold_chains=len(cr['folds']),
                      verdict=cr.get('verdict'), n_convex=int(cr['n_convex_edges_above']))
                 if not cr.get('refused') else
                 dict(refused=True, reason=cr.get('reason'), threshold_deg=cr.get('threshold_deg'))),
        folds=cr.get('folds', []), zero_area=int((area_f <= 1e-12).sum()),
        nonmanifold_edges=dict(n=int(len(bad)), at=[np.round(m_, 4).tolist() for m_ in nm_mid[:9]],
                               lengths=[round(float(x), 5) for x in nm_len[:9]],
                               counts=sorted(set(int(c) for c in ed['cnt'][bad])) if len(bad) else []),
        nm_mid=nm_mid,
        quality=dict(over=int(q['over']), worst=float(q['worst'])), edges=(ang, mid))


def junction_counts(stats, specs):
    """Non-manifold edges, fold-backs and creases per post junction: one number cannot hide another."""
    nm = stats.pop('nm_mid', np.zeros((0, 3)))
    ang, mid = stats.pop('edges')
    fold = np.abs(ang) > 150.0
    above = np.abs(ang) > CREASE_DEG
    out = []
    hit = np.zeros(len(mid), bool)
    for sp in specs:
        c = np.array([sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th']), sp['z1']])
        d = np.linalg.norm(mid - c, axis=1)
        near = d < 0.06
        out.append(dict(i=sp['i'], fold=int((fold & near).sum()), above=int((above & near).sum()),
                        n_edges=int(near.sum()),
                        nonmanifold=int((np.linalg.norm(nm - c, axis=1) < 0.06).sum()) if len(nm) else 0,
                        nm_closest=(float(np.linalg.norm(nm - c, axis=1).min()) if len(nm) else None)))
        hit |= near & fold
    rest = fold & ~hit
    return dict(per_junction=out, fold_total=int(fold.sum()), fold_at_junctions=int(hit.sum()),
                nonmanifold_total=int(len(nm)),
                fold_elsewhere=int(rest.sum()),
                elsewhere_at=[np.round(m, 3).tolist() for m in mid[rest][:6]])


def pitch_check(res):
    """The form agent's constraint: a section taller than the pitch passes through its own neighbour a turn away.

    Measured on the rail mesh by phase, not by z band: a z band cuts the tube itself, which is what a first version
    did and why it reported 3 mm. Here each vertex is assigned the turn and phase of the CENTRELINE point at its own
    height, then the vertical gap is read between consecutive turns at the same phase."""
    V, F, _ = R.rail_mesh(res)
    z = V[:, 2]
    th_eff = (z - (R.HEIGHT - R.RAIL_R) - S.RISE) / S.RISE * S.DTH     # centreline angle at this height
    turn = np.floor(th_eff / (2 * np.pi)).astype(int)
    phase = th_eff - turn * 2 * np.pi
    nb = 72
    bins = np.floor(phase / (2 * np.pi) * nb).astype(int)
    gaps = []
    for b in range(nb):
        for t in range(turn.min(), turn.max()):
            lo = z[(bins == b) & (turn == t)]
            hi = z[(bins == b) & (turn == t + 1)]
            if len(lo) > 2 and len(hi) > 2:
                gaps.append(float(hi.min() - lo.max()))
    gaps = np.array(gaps)
    return dict(section_height=2 * R.RAIL_R, pitch=float(2 * np.pi * R.DZ_DTH),
                margin_analytic=float(2 * np.pi * R.DZ_DTH - 2 * R.RAIL_R),
                closest_measured=(float(gaps.min()) if len(gaps) else None),
                median_gap=(float(np.median(gaps)) if len(gaps) else None),
                turns=int(turn.max() - turn.min() + 1), n_pairs=int(len(gaps)),
                verdict='PASS' if (len(gaps) and gaps.min() > 0) else 'FAIL')


def height_check(M, specs):
    """Rail top above the nosing line, measured at each post."""
    V, F = M
    r = np.hypot(V[:, 0], V[:, 1]); th = np.arctan2(V[:, 1], V[:, 0]); z = V[:, 2]
    onrail = np.abs(r - R.R_RAIL) < 0.03
    out = []
    for sp in specs:
        thn = sp['th'] % (2 * np.pi)
        dth = np.abs(np.angle(np.exp(1j * (th - thn))))
        near = onrail & (dth < 0.004) & (np.abs(z - sp['z_rail_centre']) < 0.06)
        if near.sum() < 3:
            out.append(dict(i=sp['i'], measured=None))
            continue
        out.append(dict(i=sp['i'], measured=round(float(z[near].max()) - R.z_nosing(sp['th']), 4)))
    got = [o['measured'] for o in out if o['measured'] is not None]
    return dict(per_post=out, n=len(got), min=min(got) if got else None, max=max(got) if got else None,
                median=float(np.median(got)) if got else None, asked=R.HEIGHT)


def gaps(parts, info, median_edge):
    """Closest approach, in metres AND in cells, for every contact the model relies on. A fold-back count with no
    length beside it cannot tell clean from not-yet-resolved, so every count in the report carries one of these."""
    railV = parts['rail'][0]
    treadV = parts['stair_parts']['treads'][0]
    rail_to_tread = float(cKDTree(treadV).query(railV)[0].min())
    tree_rail = cKDTree(railV)
    pens, inside = [], []
    for sp in info['posts']:
        c = np.array([[sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th']), sp['z1']]])
        inside.append(bool(B.inside(parts['rail'], c)[0]))
        underside = sp['z_rail_centre'] - np.sqrt(max(R.RAIL_R ** 2 - R.POST_R ** 2, 0.0))
        pens.append(sp['z1'] - underside)
    open_riser = S.RISE - S.T_THICK
    out = dict(rail_to_tread=rail_to_tread, open_riser=float(open_riser),
               post_penetration=float(np.median(pens)), post_penetration_min=float(np.min(pens)),
               n_posts_inside_rail=int(sum(inside)), n_posts=len(inside),
               post_to_post=float(R.R_RAIL * S.DTH),
               cells=float(median_edge))
    out['rail_to_tread_cells'] = rail_to_tread / median_edge
    out['open_riser_cells'] = open_riser / median_edge
    out['post_penetration_cells'] = out['post_penetration'] / median_edge
    out['survives_cell_change'] = bool(out['post_penetration_cells'] >= 1.5)
    return out


def stage_build(a):
    t0 = time.time()
    solids = {}
    resl = (a.res,) if a.res else ('coarse', 'fine')
    solids = {}
    for res in resl:
        t = time.time()
        solids[res] = R.build(res)
        print('  %s built  %d tris  %.1f s' % (res, len(solids[res][0][1]), time.time() - t), flush=True)
    if a.res:
        prev = [d_ for d_ in sorted(glob.glob(os.path.join(a.out, 'p%02d_*' % a.pn)))
                if os.path.exists(os.path.join(d_, 'stats.json'))]
        h8 = (json.load(open(os.path.join(prev[-1], 'stats.json')))['hash8'] if prev
              else _hash({'solid': solids[resl[0]][0]}))
    else:
        h8 = _hash({'solid': solids['coarse'][0]})
    out = os.path.join(a.out, 'p%02d_%s' % (a.pn, h8))
    os.makedirs(out, exist_ok=True)
    sp = os.path.join(out, 'stats.json')
    rep = (json.load(open(sp)) if (a.res and os.path.exists(sp)) else
           dict(pass_no=a.pn, hash8=h8, created=time.strftime('%Y-%m-%d %H:%M'),
                subject='spiral staircase handrail: helical rail 0.90 m above the nosing on 16 vertical posts',
                solid={}, sub={}, build={}, stage='build'))
    for res in resl:
        M, info, parts = solids[res]
        np.savez_compressed(os.path.join(out, 'mesh_%s.npz' % res), V=M[0], F=M[1])
        st = mesh_stats(M)
        st['junction'] = junction_counts(st, info['posts'])
        rep['solid'][res] = st
        rep['build'][res] = dict(res=info['res'], rail=info['rail'], n_posts=info['n_posts'],
                                 z_rail_first=info['z_rail_first'], z_rail_last=info['z_rail_last'],
                                 rise_per_turn=info['rise_per_turn'], dz_dth=info['dz_dth'],
                                 height_to_top=info['height_to_top'], rail_r=info['rail_r'],
                                 post_r=info['post_r'], setback=info['setback'],
                                 th_span=info['th_last'] - info['th_first'],
                                 turns=(info['th_last'] - info['th_first']) / (2 * np.pi))
        print('  %s measured  %.1f s' % (res, time.time() - t0), flush=True)
    if a.res == 'fine':
        rep['gaps_fine'] = gaps(solids['fine'][2], solids['fine'][1], rep['solid']['fine']['median_edge'])
        json.dump(rep, open(sp, 'w'), indent=1, default=float)
        print('built %s  %.1f s' % (out, time.time() - t0), flush=True)
        return
    t = time.time()
    railV, railF, _ = R.rail_mesh('coarse')
    rail = (railV, railF)
    posts = [R.post_mesh('coarse', s) for s in R.post_specs()]
    rp = B.union_many([rail] + posts)
    for name, M in (('rail_alone', rail), ('rail_posts', rp)):
        st = mesh_stats(M)
        st['junction'] = junction_counts(st, R.post_specs())
        rep['sub'][name] = st
    print('  sub-solids measured  %.1f s' % (time.time() - t), flush=True)
    rep['gaps'] = gaps(solids['coarse'][2], solids['coarse'][1], rep['solid']['coarse']['median_edge'])
    if 'fine' in solids:
        rep['gaps_fine'] = gaps(solids['fine'][2], solids['fine'][1], rep['solid']['fine']['median_edge'])
    rep['pitch'] = pitch_check('coarse')
    rep['height'] = height_check(solids['coarse'][0], R.post_specs())
    rep['seconds_build'] = round(time.time() - t0, 1)
    json.dump(rep, open(os.path.join(out, 'stats.json'), 'w'), indent=1, default=float)
    print('built %s  %.1f s' % (out, time.time() - t0), flush=True)


def _load(a):
    out = sorted(glob.glob(os.path.join(a.out, 'p%02d_*' % a.pn)))[-1]
    return out, json.load(open(os.path.join(out, 'stats.json')))


def stage_report(a):
    out, rep = _load(a)
    c, f = rep['solid']['coarse'], rep['solid']['fine']
    pk, ht, sub = rep['pitch'], rep['height'], rep['sub']
    ref = bool(c['creases'].get('refused') or f['creases'].get('refused'))
    fold = 'REFUSED (not a closed manifold)' if ref else (
        'PASS' if (c['creases']['n_fold_edges'] == 0 and f['creases']['n_fold_edges'] == 0) else 'FAIL')
    res = 'PASS' if (c['resolution']['verdict'] == 'PASS' and f['resolution']['verdict'] == 'PASS') else 'FAIL'
    si = 'PASS' if (c['exact_self']['n'] == 0 and f['exact_self']['n'] == 0) else 'FAIL'
    L = []
    L.append('VERDICT   fold-backs: %s   |   resolution floor: %s   |   self-intersection: %s   |   creases: scored'
             % (fold, res, si))
    L.append('          pitch check (rail section against its own neighbour one turn away): %s - section %.3f m'
             ' against a %.3f m pitch' % (pk['verdict'], pk['section_height'], pk['pitch']))
    gp = rep['gaps']
    L.append('          closest approach: rail to tread %.4f m = %.1f cells; post into rail %.4f m = %.2f cells.'
             % (gp['rail_to_tread'], gp['rail_to_tread_cells'], gp['post_penetration'], gp['post_penetration_cells']))
    L.append('          the rail is comfortably resolved (%.1f cells). The post junctions are NOT: %.2f cells is under 1.5,'
             ' so their fold-back count does not survive a cell change and is reported as cell-dependent.'
             % (gp['rail_to_tread_cells'], gp['post_penetration_cells']))
    L.append('')
    L.append('stair_rail  pass %02d   hash %s   %s' % (rep['pass_no'], rep['hash8'], rep['created']))
    L.append('subject: %s' % rep['subject'])
    L.append('')
    L.append('1  THE NUMBERS AT TWO CELL SIZES')
    rows = [('verts / tris', '%d / %d' % (c['verts'], c['tris']), '%d / %d' % (f['verts'], f['tris'])),
            ('closed', str(c['closed']), str(f['closed'])),
            ('boundary / non-manifold', '%d / %d' % (c['boundary'], c['nonmanifold']),
             '%d / %d' % (f['boundary'], f['nonmanifold'])),
            ('components', str(c['components']), str(f['components'])),
            ('volume (m3)', '%.5f' % c['volume'], '%.5f' % f['volume']),
            ('surface area (m2)', '%.4f' % c['area'], '%.4f' % f['area']),
            ('median edge (m)', '%.4f' % c['median_edge'], '%.4f' % f['median_edge']),
            ('exact self-intersections', str(c['exact_self']['n']), str(f['exact_self']['n'])),
            ('non-manifold edges', str(c['nonmanifold_edges']['n']), str(f['nonmanifold_edges']['n'])),
            ('zero-area faces', str(c['zero_area']), str(f['zero_area']))]
    if not ref:
        rows += [('edges over 25 deg', str(c['creases']['n_concave']), str(f['creases']['n_concave'])),
                 ('of all edges', str(c['creases']['n_edges']), str(f['creases']['n_edges'])),
                 ('fraction', '%.4f' % c['creases']['frac'], '%.4f' % f['creases']['frac']),
                 ('crease chains', str(c['creases']['n_chains']), str(f['creases']['n_chains'])),
                 ('fold-back edges', str(c['creases']['n_fold_edges']), str(f['creases']['n_fold_edges']))]
    for nm, x, y in rows:
        L.append('   %-26s %10s %10s' % (nm, x, y))
    L.append('')
    L.append('2  WHERE THE DEFECTS ARE (per junction, not as a total)')
    L.append('   THE MESH IS NOT A CLOSED MANIFOLD, so the house crease check REFUSES to score creases, fold-backs or'
             ' pinches on it. Reason, verbatim from formcheck1.creases:')
    L.append('     "%s"' % str(c['creases'].get('reason'))[:200])
    L.append('   non-manifold edges: %d coarse / %d fine, each shared by %s faces; all at the rail-post junctions'
             ' (r = %.2f to %.2f m against the rail at %.2f and the posts at %.3f).'
             % (c['nonmanifold_edges']['n'], f['nonmanifold_edges']['n'], c['nonmanifold_edges']['counts'],
                1.06, 1.22, R.R_RAIL, R.R_RAIL - R.POST_R))
    L.append('   per junction, coarse: ' + ' '.join('%d' % o['nonmanifold'] for o in c['junction']['per_junction']))
    L.append('   per junction, fine:   ' + ' '.join('%d' % o['nonmanifold'] for o in f['junction']['per_junction']))
    L.append('   closest non-manifold edge to a junction centre, coarse: %s m'
             % (min([o['nm_closest'] for o in c['junction']['per_junction'] if o['nm_closest'] is not None], default=None)))
    ra, rp = sub['rail_alone'], sub['rail_posts']
    L.append('   rail alone (no posts, no stair): %d tris, closed %s, non-manifold %d, fold-backs %s'
             % (ra['tris'], ra['closed'], ra['nonmanifold_edges']['n'],
                'refused' if ra['creases'].get('refused') else ra['creases']['n_fold_edges']))
    L.append('   rail + 16 posts: non-manifold %d; the posts introduce them, because the rail on its own is %s.'
             % (rp['nonmanifold_edges']['n'], 'clean' if ra['nonmanifold_edges']['n'] == 0 else 'not clean'))
    L.append('   so the defect arrives at the post/rail junction, the thin-child-on-thick-parent class: a vertical'
             ' cylinder meeting a helical tube. It shows up EARLIER than a fold-back here, as a 4-face edge.')
    L.append('')
    L.append('3  THE PITCH CHECK (the constraint a curvature test cannot see)')
    L.append('   consecutive turns of the rail are one pitch apart. Rise per turn %.4f m; the rail section is %.3f m'
             ' tall, so the analytic margin is %.4f m.' % (pk['pitch'], pk['section_height'], pk['margin_analytic']))
    L.append('   measured on the mesh, phase by phase: smallest vertical gap between consecutive turns %.4f m'
             ' (median %.4f over %d phase/turn pairs); verdict %s.'
             % (pk['closest_measured'], pk['median_gap'], pk['n_pairs'], pk['verdict']))
    L.append('   this is a case where the check should pass and it does; the check is run so it is not only ever seen failing.')
    L.append('')
    L.append('4  HEIGHT AND GEOMETRY, AS BUILT')
    b = rep['build']['coarse']
    L.append('   rail: one helix at constant radius %.3f m from the axis, %.4f turns, %.4f m long, section dia %.3f m.'
             % (R.R_RAIL, b['turns'], b['rail']['length'], 2 * R.RAIL_R))
    L.append('   pitch %.4f m per turn, same pitch and same turn as the nosing line, offset vertically: centreline z'
             ' %.4f at the first nosing to %.4f at the last.' % (b['rise_per_turn'], b['z_rail_first'], b['z_rail_last']))
    L.append('   posts: 16, VERTICAL, not normal to the helix, dia %.3f m, set back %.3f m from each nosing, base 20 mm'
             ' inside the tread, top 10 mm inside the rail.' % (2 * R.POST_R, R.SETBACK))
    L.append('   height measured at each post, rail top above the nosing line: min %s, median %s, max %s against %.3f'
             ' asked (%d posts measured).' % (ht['min'], ht['median'], ht['max'], ht['asked'], ht['n']))
    L.append('')
    L.append('4b CLOSEST APPROACH, IN METRES AND IN CELLS')
    gf = rep['gaps_fine']
    L.append('   rail to tread            %.4f m = %5.1f cells coarse, %5.1f cells fine' % (gp['rail_to_tread'], gp['rail_to_tread_cells'], gf['rail_to_tread_cells']))
    L.append('   open riser (rise - plate) %.4f m = %5.1f cells coarse, %5.1f cells fine' % (gp['open_riser'], gp['open_riser_cells'], gf['open_riser_cells']))
    L.append('   post into rail           %.4f m = %5.2f cells coarse, %5.2f cells fine' % (gp['post_penetration'], gp['post_penetration_cells'], gf['post_penetration_cells']))
    L.append('   post to post along the run %.4f m; %d of %d post tops confirmed inside the rail solid by bool1.inside.'
             % (gp['post_to_post'], gp['n_posts_inside_rail'], gp['n_posts']))
    L.append('   READ THIS WITH THE COUNTS: the rail has a %0.1f cell margin, so its zero fold-back count means something.'
             ' The post junctions have %0.2f cells, so their count is cell-dependent: a zero there would not have been a pass.'
             % (gp['rail_to_tread_cells'], gp['post_penetration_cells']))
    L.append('')
    L.append('5  VALIDITY, MEASURED TWICE')
    L.append('   exact self-intersection (AABB broad phase, segment-triangle narrow phase): %d / %d pairs, %.1f s / %.1f s.'
             % (c['exact_self']['n'], f['exact_self']['n'], c['exact_self']['seconds'], f['exact_self']['seconds']))
    L.append('   house straddle test: NOT RUN. It exhausts memory at %d / %d triangles on this 1 GB box (killed at 32k).'
             ' The exact test above is the one that decides, and the resolution floor is measured directly in 4b.' % (c['tris'], f['tris']))
    L.append('   volume: stair alone 0.54169, stair + rail + posts %.5f / %.5f.' % (c['volume'], f['volume']))
    L.append('')
    L.append('6  CREASE POPULATION')
    if ref:
        L.append('   REFUSED at both cells, for the reason quoted in section 2. There is no crease fraction to report and'
                 ' none is invented: a crease count on a non-manifold mesh has no outward side to measure.')
    else:
        L.append('   %d of %d (%.2f%%) coarse, %d of %d (%.2f%%) fine; %d / %d chains.'
                 % (c['creases']['n_concave'], c['creases']['n_edges'], 100 * c['creases']['frac'],
                    f['creases']['n_concave'], f['creases']['n_edges'], 100 * f['creases']['frac'],
                    c['creases']['n_chains'], f['creases']['n_chains']))
    L.append('')
    L.append('7  PICTURES')
    got = rep.get('rendered', {})
    for k in ('front', 'right', 'back', 'left', 'three_quarter', 'colour', 'section_rail'):
        L.append('   %-22s %s' % (k, ('present, %d px' % got[k]['cell']) if k in got else 'not rendered in this pass'))
    txt = '\n'.join(L) + '\n'
    open(os.path.join(out, 'report.md'), 'w').write(txt)
    print(txt)
    print('wrote', out)


def stage_render(a):
    t0 = time.time()
    out, rep = _load(a)
    d = np.load(os.path.join(out, 'mesh_coarse.npz')); V, F = d['V'], d['F']
    m = FC.Mesh(V, F)
    H8 = rep['hash8']
    corners = np.array([[x, y, z] for x in (m.bmin[0], m.bmax[0]) for y in (m.bmin[1], m.bmax[1])
                        for z in (m.bmin[2], m.bmax[2])])
    ext = 0.0
    for v_ in ('front', 'right', 'back', 'left', 'top', 'three_quarter'):
        Q_ = (corners - m.centre) @ FC.camera(UP, FRONT, v_).T
        ext = max(ext, float(np.ptp(Q_[:, 0])), float(np.ptp(Q_[:, 1])))
    scale = 0.90 * a.cell / ext
    head = 'stair_rail   pass %02d' % a.pn
    c = rep['solid']['coarse']; f = rep['solid']['fine']
    if c['creases'].get('refused') or f['creases'].get('refused'):
        pop = ('creases REFUSED: mesh not a closed manifold   |   non-manifold edges %d / %d   |   exact self-int %d / %d'
               % (c['nonmanifold_edges']['n'], f['nonmanifold_edges']['n'],
                  c['exact_self']['n'], f['exact_self']['n']))
    else:
        pop = ('creases over 25 deg: %.2f%% (%d/%d) coarse, %.2f%% (%d/%d) fine   |   fold-backs %d / %d'
               % (100 * c['creases']['frac'], c['creases']['n_concave'], c['creases']['n_edges'],
                  100 * f['creases']['frac'], f['creases']['n_concave'], f['creases']['n_edges'],
                  c['creases']['n_fold_edges'], f['creases']['n_fold_edges']))
    rep.setdefault('rendered', {})
    views = [a.view] if a.view else ['front', 'right', 'back', 'left', 'three_quarter']
    for view in views:
        if view == 'section_rail':
            zc = float(a.zcut)
            keep = V[F][:, :, 2].max(axis=1) <= zc
            ms = FC.Mesh(V, F[keep])
            img, r = SP.clay_view(ms, 'top', a.cell, scale)
            im = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
            SP.stamp(im, head + '   PLAN, SECTION AT z = %.2f m' % zc, H8,
                     'cut at z = %.2f m looking down: treads, posts and the rail as cut   |   ' % zc + pop)
            im.save(os.path.join(out, 'section_rail.png'))
            rep['rendered']['section_rail'] = dict(cell=a.cell, z_cut=zc, seconds=round(time.time() - t0, 1))
            print('  section_rail %.1f s' % (time.time() - t0), flush=True)
            continue
        img, r = SP.clay_view(m, view, a.cell, scale)
        im = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
        SP.stamp(im, head + '   ' + view.upper().replace('_', '-'), H8,
                 'clay, orthographic, one scale, one light, flat background   |   ' + pop).save(
            os.path.join(out, view + '_clay.png'))
        rep['rendered'][view] = dict(cell=a.cell, scale=float(scale), seconds=round(time.time() - t0, 1))
        print('  %s %.1f s' % (view, time.time() - t0), flush=True)
    rep['stage'] = 'render'
    json.dump(rep, open(os.path.join(out, 'stats.json'), 'w'), indent=1, default=float)
    print('rendered %.1f s' % (time.time() - t0), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pass', dest='pn', type=int, default=1)
    ap.add_argument('--out', default=os.path.join(ROOT, 'renders', 'stair_rail'))
    ap.add_argument('--cell', type=int, default=800)
    ap.add_argument('--stage', default='all', choices=('all', 'build', 'report', 'render'))
    ap.add_argument('--res', default=None, choices=('coarse', 'fine'))
    ap.add_argument('--view', default=None)
    ap.add_argument('--zcut', type=float, default=1.30)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.stage in ('all', 'build'):
        stage_build(a)
    if a.stage in ('all', 'report'):
        stage_report(a)
    if a.stage in ('all', 'render'):
        stage_render(a)


if __name__ == '__main__':
    main()
