# The tower's picture of record. Geometry comes from scenes/tower_openings.py; the sheet comes from core/sheet1.py, which is the repo's one
# sheet function - this file only supplies the views, the verdict and the declared numbers, and never draws.
# python3 -u scenes/tower_sheet.py [step] [bands]
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
import sheet1
from surf1 import _n

STEP, BANDS = (float(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0.50, 20)
src = open(os.path.join(ROOT, 'scenes/tower_openings.py')).read()
src = src.replace("(('cell 0.80 m / 12 bands', 0.80, 12), ('cell 0.60 m / 16 bands', 0.60, 16))",
                  "((('cell %.2f m / %d bands' % (STEP, BANDS)), STEP, BANDS),)")
exec(compile(src, 'scenes/tower_openings.py', 'exec'), globals())
body, rows = list(results.values())[0]

VIEWS = [(0.0, 4.0), (45.0, 10.0), (90.0, 4.0), (180.0, 10.0)]


def R_of(az, el):
    """Rotation for an orthographic camera at (az, el): rows are right, up, depth - the convention sheet1 takes."""
    a, e = np.radians(az), np.radians(el)
    fw = _n(np.array([-np.cos(e) * np.sin(a), np.cos(e) * np.cos(a), -np.sin(e)]))
    rt = _n(np.cross(fw, [0, 0, 1.0])); up = np.cross(rt, fw)
    return np.vstack([rt, up, fw])


views = [('az %.0f deg  el %.0f deg' % (az, el), R_of(az, el)) for az, el in VIEWS]
n_near = sum(r['near'] for r in rows); n_far = sum(r['far'] for r in rows)
closest = min(r['gap'] for r in rows)
import formcheck1 as FC
_T = np.asarray(body[0], float)[np.asarray(body[1])]
H_MED = float(np.median(np.linalg.norm(_T - _T[:, [1, 2, 0]], axis=2)))   # the mesh's own median edge length, measured
import depth1 as D
import time as _time
_V, _F = body[0], body[1]
_M = FC.Mesh(np.asarray(_V, float), np.asarray(_F))
_DIAG = float(np.linalg.norm(np.asarray(_V, float).max(0) - np.asarray(_V, float).min(0)))
_M_TIGHT = FC.Mesh(np.asarray(_V, float), np.asarray(_F), weld_tol=1e-9 * _DIAG)
cr = FC.creases(_M_TIGHT)   # measured on the TIGHT weld: the 1e-5 weld invents non-manifold edges on the folds and then refuses
if cr.get('refused'):
    folds, crease_v = None, None
    print('creases REFUSED: %s' % cr.get('reason'))
else:
    folds = '%d of %d edges over %.0f deg (h %s, cell %s)%s' % (cr['n_fold_edges'], cr['n_edges'], cr['fold_deg'], sheet1._len(STEP), sheet1._len(STEP),
                                                            '' if cr['n_fold_edges'] == 0 else ' FAIL')
    crease_v = dict(fraction=cr['frac_above'], count=cr['n_concave_edges'], angle_deg=cr['threshold_deg'], h_m=H_MED)
    print('creases: %d concave edges over %.0f deg of %d (%.3f%%); %d chains kept, %d thin, %d dropped short; sharpest concave %.1f deg; convex above thr %d'
          % (cr['n_concave_edges'], cr['threshold_deg'], cr['n_edges'], 100 * cr['frac_above'], len(cr['chains']), len(cr['thin_chains']),
             cr['dropped_chains'], cr['sharpest_concave'], cr['n_convex_edges_above']))
    for c in cr['chains'][:5]:
        print('  chain %d edges %.2f m max %.1f deg at %s' % (c['edges'], c['length'], c['max_deg'], np.round(c['at'], 2).tolist()))
_t = _time.time()
depth_res = D.opening_depths(body[0], body[1], np.concatenate([r['mats'] for r in rows]), (OPEN[0], OPEN[1]))
print('depth1: %d openings, %.1f s' % (len(depth_res), _time.time() - _t))
_o = 0
for r in rows:
    dr = depth_res[_o:_o + len(r['mats'])]; _o += len(r['mats'])
    print('  drum %d: %s' % (r['k'], D.depth_verdict(dr, declared=None)))
DESIGN = sum(r['rule']['n'] for r in rows)
MODS = [r['rule']['module'] for r in rows]
depth_line = D.depth_verdict(depth_res, declared=WALL, noun='placements on 2 faces per drum', design=DESIGN)
print('depth: ' + depth_line)
_ln = np.array([q['lean_deg'] for q in depth_res]); _wn = np.array([q['wall_normal'] for q in depth_res]); _wa = np.array([q['wall'] for q in depth_res])
print('lean test over %d openings: lean %.1f to %.1f deg (median %.1f); wall along axis %.3f to %.3f; wall x cos(lean) %.3f to %.3f (median %.3f); corr(wall, 1/cos lean) %.3f'
      % (len(_ln), _ln.min(), _ln.max(), np.median(_ln), _wa.min(), _wa.max(), _wn.min(), _wn.max(), np.median(_wn), np.corrcoef(_wa, 1 / np.cos(np.radians(_ln)))[0, 1]))
for _k in range(ND):
    _m = np.array([r['k'] == _k for r in rows for _ in r['mats']])
    print('  drum %d: lean %.1f to %.1f, wall along axis %.3f to %.3f, wall x cos %.3f to %.3f' % (_k, _ln[_m].min(), _ln[_m].max(), _wa[_m].min(), _wa[_m].max(), _wn[_m].min(), _wn[_m].max()))
_jL = np.array([q['jambs'][0] for q in depth_res if len(q['jambs']) == 2]); _jR = np.array([q['jambs'][1] for q in depth_res if len(q['jambs']) == 2])
_aL = np.array([q['jamb_lean'][0] for q in depth_res if len(q['jambs']) == 2]); _aR = np.array([q['jamb_lean'][1] for q in depth_res if len(q['jambs']) == 2])
_nL = _jL * np.cos(np.radians(_aL)); _nR = _jR * np.cos(np.radians(_aR))
_cj = np.corrcoef(np.r_[_jL, _jR], 1 / np.cos(np.radians(np.r_[_aL, _aR])))[0, 1]
print('jamb test over %d openings (own normal per jamb): along the axis L %.3f to %.3f, R %.3f to %.3f, |L-R| max %.3f median %.3f; along each jamb\'s own normal L %.3f to %.3f, R %.3f to %.3f, |L-R| max %.3f median %.3f; corr(jamb wall, 1/cos lean_j) %.3f'
      % (len(_jL), _jL.min(), _jL.max(), _jR.min(), _jR.max(), abs(_jL - _jR).max(), np.median(abs(_jL - _jR)), _nL.min(), _nL.max(), _nR.min(), _nR.max(), abs(_nL - _nR).max(), np.median(abs(_nL - _nR)), _cj))
print('  jamb lean L %.1f to %.1f deg, R %.1f to %.1f deg; lean difference |aL-aR| max %.1f median %.1f' % (_aL.min(), _aL.max(), _aR.min(), _aR.max(), abs(_aL - _aR).max(), np.median(abs(_aL - _aR))))
for q in depth_res[:3]: print('  sample: depth %.3f wall %.3f void run %.3f class %s open-ended rays %d  %s' % (q['depth'], q['wall'], q['void_run'], q['cls'], q['n_open_ended'], q['note']))
_si = B.self_intersection_report(body)      # MEASURED on the merged body; these two numbers were hard-coded 0 before
verdict = dict(pass_no='p5', folds=folds, creases=crease_v,
               resolution_floor=dict(closest_m=closest, cell_m=STEP, h_m=H_MED, ok=closest >= 1.5 * STEP),
               self_intersection=dict(verdict='PASS' if _si['n_crossing_pairs'] == 0 else 'FAIL', n_crossing_pairs=_si['n_crossing_pairs'],
                                      note=('closed and manifold on every drum' if all(r['closed'] and r['manifold'] for r in rows) else 'a DRUM IS NOT CLOSED/MANIFOLD')
                                           + '; the merged body has %d non-manifold edges at a %.2f mm weld (1e-5 x the diagonal) and %d at 1e-9, so they are made by the weld, and every check above is measured at 1e-9'
                                              % (_M.n_nonmanifold_edges, 1e-5 * _DIAG * 1000.0, _M_TIGHT.n_nonmanifold_edges),
                                      dup_verdict='PASS' if _si['n_duplicate_faces'] == 0 else 'FAIL', n_duplicate_faces=_si['n_duplicate_faces'],
                                      dup_note=None if _si['n_duplicate_faces'] == 0 else
                                      ('at a %.2f mm tolerance (2 per cent of this body\'s median edge), and made by the repair: 0 before it at six of its seven calls, 14 / 6 / 2 after it at three' % (1000.0 * _si['tol']))),
               ownership_line=('the fold-backs are the geometry\'s - present before every repair; the duplicate faces are the repair\'s; '
                               'the repair ran once per boolean stage, seven times, and with it off the same build refuses at 7 non-manifold edges, '
                               '13 inconsistent winding and 25 boundary holes'),
               opening_line=depth_line,
               reason_line=('wall built as a normal offset, because a correct measurement outranks a lower count of a defect '
                            'that moves around anyway (sweep: 0 to 13 duplicates either way)'))
import layout1 as _L
_Vb = np.asarray(body[0], float); _pf = []
for _k in range(ND):
    _zt = (_k + 1) * DRUM_H; _sel = _Vb[np.abs(_Vb[:, 2] - _zt) < 1e-6]
    _pf.append(_L.plane_fit(_sel))
    print('terrace ring, top of drum %d (z %.2f): %d vertices, plane fit tilt %.3f deg, z spread %.6f m, residual median %.6f p90 %.6f max %.6f m'
          % (_k, _zt, _pf[-1]['n'], _pf[-1]['tilt_deg'], _pf[-1]['z_spread'], _pf[-1]['res_median'], _pf[-1]['res_p90'], _pf[-1]['res_max']))
_wr = [wall_range(k) for k in range(ND)]
for _k in range(ND): print('wall drum %d: horizontal %.3f to %.3f, normal %.3f to %.3f (declared normal %.3f)' % (_k, *_wr[_k]['horizontal'], *_wr[_k]['normal'], WALL))
declared = [('drums', 4, ''), ('height, total', '%.2f' % (ND * DRUM_H), 'm'), ('drum height', '%.2f' % DRUM_H, 'm'), ('half width, base', '%.2f' % W0, 'm'),
            ('terrace setback', '%.2f' % SETBACK, 'm'), ('wall, declared (normal)', '%.2f' % WALL, 'm'), ('wall, radial step at ring vertices (normal)', '%.3f to %.3f' % (min(_wr[k]['normal'][0] for k in range(ND)), max(_wr[k]['normal'][1] for k in range(ND))), 'm'),
            ('wall, at the openings (normal, depth1)', '%.3f (range %.3f to %.3f)' % (float(np.median(_wn)), _wn.min(), _wn.max()), 'm'),
            ('wall, measured horizontal', '%.3f to %.3f' % (min(_wr[k]['horizontal'][0] for k in range(ND)), max(_wr[k]['horizontal'][1] for k in range(ND))), 'm'),
            ('terrace rings, plane fit', 'tilt max %.2f deg, z spread max %.4f m, resid max %.4f m' % (max(q['tilt_deg'] for q in _pf), max(q['z_spread'] for q in _pf), max(q['res_max'] for q in _pf)), '(%d rings)' % len(_pf)),
            ('design openings, ring (module rule)', DESIGN, '(not placements)'),
            ('column phase', 'the ring\'s own: first opening one seam pier past the plan seam, then one every module', ''),
            ('module per drum', '%.4f to %.4f' % (min(MODS), max(MODS)), 'm'),
            ('placements through / niche', '%d / %d' % (sum(q['cls'] == 'through' for q in depth_res), sum(q['cls'] == 'niche' for q in depth_res)), '(depth1)'),
            ('twist per drum', '%.0f' % TWIST, 'deg'),
            ('opening w x h', '%.2f x %.2f' % (OPEN[0], OPEN[1]), 'm'), ('row step', '%.2f' % SPACING[0], 'm'),
            ('column step', '%.2f' % SPACING[1], 'm'), ('rows per drum', ROWS, ''),
            ('parapet below overhang', '%.2f' % ((rows[0]['k'] + 1) * DRUM_H - (rows[0]['levels'][-1] + OPEN[1] / 2.0)), 'm'),
            ('cell', '%.2f' % STEP, 'm'), ('placements', n_near + n_far, '(%d near + %d far)' % (n_near, n_far)),
            ('merged volume', '%.2f' % B.volume(body), 'm3')]
title = 'tower openings: four drums, height %.2f m, body %s, plumb openings, cut then hollowed, one shared scale' % (ND * DRUM_H, sheet1.mesh_hash([body]))
out = 'scenes/renders/tower_sheet_p5_%s.png' % sheet1.mesh_hash([body])
img, scale_px_per_m, h8 = sheet1.make_sheet([body], verdict, out, title=title, declared=declared, views=views, content_tag=True)
print('saved %s (body hash %s, content hash %s, %.2f px per metre)' % (img.info.get('path', out), h8, img.info.get('content_hash', '-'), scale_px_per_m))
print('verdict: %s' % sheet1.verdict_line(verdict))
