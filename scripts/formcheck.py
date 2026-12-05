"""One command: multi-view form validator for any mesh.

  python3 scripts/formcheck.py MESH [--out DIR] [--up 0,0,1] [--front 0,-1,0] [--axis auto|up|x,y,z]
                               [--sections 24] [--crease 20] [--against AFTER_MESH]

MESH is a .npz with arrays V and F, or a Wavefront .obj (v / f lines, polygons fan-triangulated).
Writes DIR/<name>_sheet.png (six clay orthographic views), _sections.png (outlines and areas), _creases.png (close-ups
of concave creases, when there are any), <name>_report.json and <name>_report.txt, and prints the text report.
--against compares MESH (before) with AFTER_MESH in clay for the local-edit criterion: DIR/<name>_edit.png.
up / front are the only things you tell it about the object: the object faces along +front.
See core/formcheck1.py for what each number is and docs/FORMCHECK.md for how to read them.
"""
import sys, os, json, argparse
import numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core')]
import formcheck1 as FC


def load(path):
    if path.endswith('.npz'):
        d = np.load(path, allow_pickle=True)
        return np.asarray(d['V'], float), np.asarray(d['F'], np.int64)
    V, F = [], []
    for ln in open(path):
        if ln.startswith('v '):
            V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('f '):
            ids = [int(t.split('/')[0]) for t in ln.split()[1:]]
            ids = [i - 1 if i > 0 else len(V) + i for i in ids]
            for k in range(1, len(ids) - 1):
                F.append([ids[0], ids[k], ids[k + 1]])
    return np.array(V, float), np.array(F, np.int64)


def vec(s):
    return tuple(float(x) for x in s.split(','))


# SAMPLES PER FEATURE IS THE NUMBER THE FLOOR VERDICT IS MADE OF, AND IT HAS TWO LANDMARKS, NOT ONE. The decision's own arm is
# "threshold > 2 x sample spacing", which is the feature spanning more than two samples: that is the REPRESENTABILITY FLOOR, the
# point below which content is not represented at all, NOT the point at which it is resolved. Measured elsewhere in this repo:
# the multi-scale lane found 1.66 samples per wavelength aliasing and about 6 clean; subdivision found 1.58 aliasing and 6.30
# clean. So a body between the floor and six samples per feature passes the test and is still not resolved, and the single word
# PASS cannot say which of the two it is. This prints which one, with the arithmetic, because a reader who sees "at the floor"
# knows to distrust the fine detail on that sheet and a reader who sees "PASS" does not.
FLOOR_SAMPLES = 2.0
CLEAN_SAMPLES = 6.0


def floor_line(sh):
    """The floor verdict with the condition it passed, the numbers behind it, and how far it is from each landmark."""
    thr, sp, v = sh.get('threshold'), sh.get('sample_spacing'), sh.get('verdict', '?')
    med = 1000.0 * (sh.get('median_edge') or 0.0)
    if sh.get('not_meaningful'):
        return ('floor %s on a NOT-MEANINGFUL reading: the field is exactly zero on this body, so there is no feature to resolve '
                '(median edge %.4g mm)' % (v, med))
    if not thr or not sp:
        return ('floor %s, and the threshold or the sample spacing was not recorded, so the margin CANNOT be printed' % v)
    spf = thr / sp
    head = ('floor %s at %.2f samples per feature: threshold %.4g mm against a sample spacing of %.4g mm, median edge %.4g mm, '
            '%d pair(s) under it' % (v, spf, 1000.0 * thr, 1000.0 * sp, med, sh.get('n_pairs', 0)))
    if v != 'PASS':
        return head
    if spf < CLEAN_SAMPLES:
        return (head + ' - AT THE REPRESENTABILITY FLOOR, NOT RESOLVED: %.2f samples per feature is %.1f per cent above the '
                'floor of %.1f and %.1f per cent below the %.1f measured clean elsewhere in this repo, so the fine detail on this '
                'body is not to be trusted and one per cent either way flips this word'
                % (spf, 100.0 * (spf / FLOOR_SAMPLES - 1.0), FLOOR_SAMPLES, 100.0 * (1.0 - spf / CLEAN_SAMPLES), CLEAN_SAMPLES))
    return head + ' - cleanly resolved: %.2f samples per feature, at or above the %.1f measured clean' % (spf, CLEAN_SAMPLES)


def text_report(name, r):
    m, s, sec, lr, cr = r['mesh'], r['silhouette'], r['sections'], r['left_right'], r['creases']
    L = []
    L.append('FORM CHECK  %s' % name)
    L.append('mesh: %d verts, %d faces, %d components, %s, boundary edges %d, non-manifold edges %d' % (
        m['vertices'], m['faces'], m['components'], 'closed' if m['closed'] else 'OPEN', m['boundary_edges'], m['nonmanifold_edges']))
    L.append('      bbox diag %.4g, volume %.4g, surface area %.4g, median edge %.3g' % (m['diag'], m['volume'], m['area'], m['median_edge']))
    vd = r.get('verdict')
    if vd:
        L.append('')
        L.append('VERDICT   fold-backs: %s   |   resolution floor: %s   |   self-intersection: %s   |   creases: %s' % (
            vd['fold_backs'], vd.get('resolution_floor', 'NOT REPORTED'), vd.get('self_intersection', '-'), vd['creases']))
        si = r.get('self_intersections') or {}
        if si:
            L.append('          %d crossing triangle pairs, %d faces in the same place as another, tolerance %.3g mm%s' % (
                si['n_crossing_pairs'], si['n_duplicate_faces'], 1000 * si['tol'],
                (', first at ' + str(np.round(si['crossing_at'], 3).tolist())) if si.get('crossing_at') else ''))
        sh = r.get('sheets') or {}
        if sh:
            L.append('          ' + floor_line(sh))
            L.append('          thinnest opposite-facing pair %.3g mm at %s, against a %.3g mm median edge (%d pairs under it, %d samples at %.2g mm spacing)' % (
                1000 * (sh['min_separation'] or 0), np.round(sh['at'], 3).tolist() if sh['at'] else '-',
                1000 * sh['threshold'], sh['n_pairs'], sh['samples'], 1000 * sh['sample_spacing']))
        if vd['fold_backs'] == 'FAIL':
            L.append('          ' + vd['note'])
    L.append('')
    L.append('2  SILHOUETTE, front against side (orthographic, same scale)')
    L.append('   height %.4g | front width %.4g (%.3f of height) | side width %.4g (%.3f of height) | front/side width %.3f' % (
        s['height'], s['front_width'], s['front_w_over_h'], s['side_width'], s['side_w_over_h'], s['front_over_side_width']))
    L.append('   silhouette area front %.4g  side %.4g  ratio %.3f' % (s['front_silhouette_area'], s['side_silhouette_area'], s['area_ratio_front_over_side']))
    L.append('   width by height band, top first (front span / side span / ratio):')
    for i, (a, b, c) in enumerate(zip(s['band_span_front'], s['band_span_side'], s['band_ratio_front_over_side'])):
        L.append('     band %2d  %8.4g  %8.4g  %6.2f' % (i + 1, a, b, c))
    L.append('')
    ax = r['axis']
    L.append('5  CROSS SECTIONS along %s axis %s, %d planes, extent %.4g' % (ax['mode'], np.round(ax['vector'], 3).tolist(), len(sec['areas']), sec['axis_extent']))
    if sec['open_components_present']:
        L.append('   NOTE: open components present, areas count closed components only')
    if sec.get('metric') == 'outline length':
        L.append('   NOTE: no closed component, so the column below is section OUTLINE LENGTH, not area')
    if sec.get('overlap_note'):
        L.append('   NOTE: ' + sec['overlap_note'])
    L.append('   pos%%   area        loops   step ratio')
    for i, (f, a, lp) in enumerate(zip(sec['fractions'], sec['areas'], sec['loops'])):
        st = '' if i == 0 else '%6.2f' % sec['step_ratios'][i - 1]
        L.append('   %4.0f  %10.4g   %3d   %s' % (100 * f, a, lp, st))
    if 'largest_rise' in sec:
        L.append('   largest rise x%.2f at %.0f%%; largest drop x%.2f at %.0f%%; max/min area %.1f' % (
            sec['largest_rise']['ratio'], 100 * sec['largest_rise']['at_fraction'], sec['largest_drop']['ratio'],
            100 * sec['largest_drop']['at_fraction'], sec['max_over_min_area']))
    if sec.get('pinches_bulges_refused'):
        L.append('   pinches and bulges: REFUSED (' + sec['pinches_bulges_refused'][:60] + '...)')
    else:
      L.append('   pinches: %s' % (', '.join('%.0f%% (x%.2f)' % (100 * p['at_fraction'], p['ratio_to_lower_peak']) for p in sec['pinches']) or 'none'))
      L.append('   bulges:  %s' % (', '.join('%.0f%% (x%.2f)' % (100 * p['at_fraction'], p['ratio_to_higher_trough']) for p in sec['bulges']) or 'none'))
    L.append('')
    L.append('   LEFT-RIGHT deviation (mirror across the plane normal to the front view\'s right axis, offset %.3g from bbox centre)' % lr['offset_from_bbox_centre'])
    L.append('   max %.4g (%.2f%% of diag) at %s on the %s | p99 %.2f%% | p95 %.2f%% | mean %.2f%% | sample spacing %.2g' % (
        lr['max'], 100 * lr['max_frac_diag'], np.round(lr['max_at'], 3).tolist(), lr['max_side'], 100 * lr['p99_frac_diag'],
        100 * lr['p95_frac_diag'], 100 * lr['mean_frac_diag'], lr['sample_spacing']))
    L.append('')
    if cr.get('refused'):
        L.append('4  CREASES, FOLD-BACKS, PINCH/BULGE: REFUSED')
        L.append('   ' + cr['reason'])
        L.append('')
        L.append('IMAGES FOR THE EYE: *_sheet.png (forms 1 and 3), *_sections.png (outline lengths, not areas); no crease close-ups on a refused mesh')
        L.append('')
        L.append('FLAGS')
        for f in r['flags'] or ['none']:
            L.append('  - ' + f)
        return '\n'.join(L)
    L.append('THRESHOLDS (core/formcheck1.py top): crease > %.0f deg, fold-back > %.0f deg, chains < %d edges dropped, left-right flag %.0f%% of diagonal, pinch < %.2f, bulge > %.2f, thin = host radius < %.1f x edge' % (
        cr['threshold_deg'], cr['fold_deg'], FC.CHAIN_MIN_EDGES, 100 * FC.LR_FLAG, FC.PINCH_FLAG, FC.BULGE_FLAG, FC.THIN_RATIO))
    L.append('')
    L.append('4  FOLD-BACKS (a mesh fault: adjacent faces folded over each other, |signed dihedral| > %.0f deg) %d edges in %d chains' % (cr['fold_deg'], cr['n_fold_edges'], len(cr['folds'])))
    for i, c in enumerate(cr['folds'][:10]):
        L.append('   F%-2d %6.1f deg  %4d edges  length %.3g  at (%.3f, %.3f, %.3f)  host radius %.3g' % (i + 1, c['max_deg'], c['edges'], c['length'], *c['at'], c['host_radius']))
    L.append('')
    L.append('4  JUNCTION CREASES (signed dihedral of core/test_fuse_join.py, concave %.0f to %.0f deg)' % (cr['threshold_deg'], cr['fold_deg']))
    L.append('   SCORE IS THE POPULATION, not the peak: %d concave edges of %d (%.3f%%) above the threshold, in %d chains. The peak '
             'angle is a faceting measurement: on a smooth joint it falls with cell size, so quote %.1f deg only against a second '
             'cell size.' % (cr['n_concave_edges'], cr['n_edges'], 100 * cr['frac_above'], len(cr['chains']), cr['sharpest_concave']))
    L.append('   %d convex edges above threshold; %d thin-geometry chains set aside, %d short chains dropped as noise' % (
        cr['n_convex_edges_above'], len(cr['thin_chains']), cr['dropped_chains']))
    if cr['n_open_sheet_edges_above_unsigned']:
        L.append('   %d edges above threshold on OPEN sheets, sign meaningless there, not listed' % cr['n_open_sheet_edges_above_unsigned'])
    for i, c in enumerate(cr['chains'][:25]):
        L.append('   #%-2d %6.1f deg max (mean %5.1f)  %4d edges  length %.3g  at (%.3f, %.3f, %.3f)' % (
            i + 1, c['max_deg'], c['mean_deg'], c['edges'], c['length'], *c['at']))
    if len(cr['chains']) > 25:
        L.append('   ... %d more in the json' % (len(cr['chains']) - 25))
    L.append('')
    L.append('IMAGES FOR THE EYE: 1 basic form without texture, 3 three-quarter no deformity -> *_sheet.png; 4 masses not cut -> *_creases.png;')
    L.append('                    6 local edits -> run with --against AFTER_MESH to get *_edit.png')
    L.append('')
    L.append('FLAGS')
    for f in r['flags'] or ['none']:
        L.append('  - ' + f)
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mesh')
    ap.add_argument('--out', default='formcheck_out')
    ap.add_argument('--name', default=None)
    ap.add_argument('--up', default='0,0,1')
    ap.add_argument('--front', default='0,-1,0')
    ap.add_argument('--axis', default='auto')
    ap.add_argument('--sections', type=int, default=24)
    ap.add_argument('--crease', type=float, default=FC.CREASE_DEG)
    ap.add_argument('--cell', type=int, default=640)
    ap.add_argument('--against', default=None)
    a = ap.parse_args()
    name = a.name or os.path.splitext(os.path.basename(a.mesh))[0]
    os.makedirs(a.out, exist_ok=True)
    V, F = load(a.mesh)
    axis = a.axis if a.axis in ('auto', 'up') else vec(a.axis)
    pre = os.path.join(a.out, name)
    rep, M = FC.analyse(V, F, up=vec(a.up), front=vec(a.front), axis=axis, n_sections=a.sections, crease_deg=a.crease,
                        cell=a.cell, out_prefix=pre, title='%s  clay, orthographic, one scale, one light' % name)
    if a.against:
        V2, F2 = load(a.against)
        rep['edit'] = FC.compare(M, FC.Mesh(V2, F2), vec(a.up), vec(a.front), pre + '_edit.png')
    txt = text_report(name, rep)
    if a.against:
        e = rep['edit']
        txt += '\n\nEDIT %s -> %s (an aid; the criterion is the picture %s_edit.png): max surface displacement before->after %.4g, after->before %.4g, %.1f%% of the surface moved more than 0.5%% of the diagonal' % (
            a.mesh, a.against, name, e['before_to_after_max'], e['after_to_before_max'], 100 * e['frac_surface_moved_over_0p5pct_diag'])
    open(pre + '_report.txt', 'w').write(txt + '\n')
    json.dump(rep, open(pre + '_report.json', 'w'), indent=1)
    print(txt)


if __name__ == '__main__':
    main()
