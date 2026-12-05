"""Exam report driver (no object-specific logic: it takes a scene module with mesh(h, box=) and a name).
usage: python3 scripts/chair_report.py SCENE_MODULE NAME PASS   e.g. chair_timber timber 1
Writes renders/chair/<name>_p<PASS>_<hash8>/ : four orthographic views + 3/4, clay and colour, section sheet, joint detail, verdict.txt, numbers.json."""
import sys, os, json, hashlib, importlib, time
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import formcheck1 as FC
from PIL import Image, ImageDraw

mod, name, PASS = sys.argv[1], sys.argv[2], int(sys.argv[3])
S = importlib.import_module(mod)
HS = [float(x) for x in os.environ.get('HS', '0.003,0.002').split(',')]     # global cell sizes, metres; the finest is the reference
H_LOCAL = [float(x) for x in os.environ.get('HL', '0.001,0.0007').split(',')]
UP, FRONT = (0, 0, 1), (0, -1, 0)
THR = 25.0
SHADING = os.environ.get('SHADING', 'flat')      # flat | smooth | split; a PER-SHEET declaration, printed on the sheet
SPLIT = FC.shading_split_deg()
t0 = time.time()

def mhash(V, F):
    return hashlib.sha256(np.round(V, 6).astype(np.float32).tobytes() + F.astype(np.int32).tobytes()).hexdigest()[:8]

CACHE = os.environ.get('MESH_CACHE', '')     # a build cache: the same build, reloaded, so a report can be run in pieces
def build(h, box=None):
    tag = '%s_h%.4fmm%s.npz' % (mod, 1000 * h, ('_box' if box else ''))
    fn = os.path.join(CACHE, tag) if CACHE else ''
    if fn and os.path.exists(fn):
        zz = np.load(fn); return zz['V'], zz['F']
    VV, FF = S.mesh(h) if box is None else S.mesh(h, box=box)
    if fn:
        os.makedirs(CACHE, exist_ok=True); np.savez(fn, V=VV, F=FF)
    return VV, FF

meshes = {}
for h in HS:
    V, F = build(h); meshes[h] = (V, F); print('h=%g V=%d F=%d %.0fs' % (h, len(V), len(F), time.time() - t0), flush=True)
href = min(HS)
V, F = meshes[href]
H8 = mhash(V, F)
_sfx = '' if SHADING == 'flat' else ('_%s%g' % (SHADING, SPLIT))   # the directory says which shading this sheet is
D = os.path.join(ROOT, 'renders', 'chair', '%s_p%d_%s%s' % (name, PASS, H8, _sfx)); os.makedirs(D, exist_ok=True)
TAG = '%s_p%d_%s%s' % (name, PASS, H8, _sfx)
def stamp(img, text):
    d = ImageDraw.Draw(img); d.text((8, 6), text, fill=(30, 30, 30) if img.mode == 'RGB' else 30, font=FC._font(14)); return img
def png(arr, label, fn, colour=False):
    if colour:
        alb = np.array([0.74, 0.52, 0.31]); bg = FC.BG
        g = arr / FC.CLAY
        rgb = np.where((arr == bg)[..., None], np.array([bg, bg, bg]), np.clip(g[..., None] * alb * 1.02, 0, 1))
        im = Image.fromarray((rgb * 255).astype(np.uint8), 'RGB')
    else:
        im = Image.fromarray((arr * 255).astype(np.uint8))
    stamp(im, label + '   pass %d   %s' % (PASS, H8)); im.save(os.path.join(D, fn)); return im

M = FC.Mesh(V, F)
NC = FC.sheet_normals(M, SHADING, SPLIT)      # built once, reused by every view on this sheet
_hard, _nedge, _hfrac = FC.hard_edges(M, SPLIT if SHADING == 'split' else (180.0 if SHADING == 'smooth' else THR))
print(FC.shading_header(M, SHADING, SPLIT), flush=True)
scale = 0.96 * 720 / M.diag
views = {}
viewstats = {}
for v in ('front', 'left', 'back', 'top', 'three_quarter'):
    R = FC.camera(UP, FRONT, v)
    rr = FC.rasterise(M.V, M.F, R, M.centre, scale, 720, 2, shading=SHADING, Nc=NC)
    img = FC.shade(rr); views[v] = img
    _n = rr['nrm'][rr['mask']]
    viewstats[v] = dict(grazing=float((np.abs(_n[:, 2]) < np.sin(np.radians(15.0))).mean()),
                        tonal_range=float(255 * np.ptp(img[rr['mask'] if rr['mask'].shape[0] == img.shape[0]
                                                          else rr['mask'].reshape(img.shape[0], 2, img.shape[1], 2).all(axis=(1, 3))])))
    for col in (False, True):
        png(img, '%s %s h=%.1f mm' % (name, v, 1000 * href), '%s_%s_%s.png' % (TAG, v, 'colour' if col else 'clay'), col)

# ---- numbers
print('t=%.0fs views done' % (time.time() - t0), flush=True)
R = {}
R['pass'] = PASS; R['hash'] = H8; R['h_reference_mm'] = 1000 * href
R['shading'] = dict(mode=SHADING, split_deg=(None if SHADING == 'flat' else (180.0 if SHADING == 'smooth' else SPLIT)),
                    hard_edges=int(_hard), edges=int(_nedge), hard_fraction=float(_hfrac),
                    line=FC.shading_header(M, SHADING, SPLIT), views=viewstats,
                    note='grazing fraction and tonal range are RENDER-DERIVED: they move when the shading mode moves, so a figure from a flat sheet is not comparable with one from a split sheet')
rep, _M = FC.analyse(V, F, up=UP, front=FRONT, axis='up', n_sections=24, crease_deg=THR, cell=640, out_prefix=os.path.join(D, TAG),
                     title='%s pass %d %s' % (name, PASS, H8), shading=SHADING, split_deg=SPLIT, h=href, unit_label='m')
R['verdict_raw'] = rep['verdict']; R['self_intersections'] = {k: rep['self_intersections'].get(k) for k in ('verdict', 'n_crossing_pairs', 'n_plane_straddle_pairs', 'n_duplicate_faces', 'tol')}
R['sheets'] = {k: rep['sheets'].get(k) for k in ('verdict', 'min_separation', 'threshold', 'n_pairs')}
R['mesh'] = rep['mesh']; R['silhouette'] = {k: rep['silhouette'].get(k) for k in rep['silhouette'] if k not in ('bands', 'width_by_band')}

def crease_pop(V_, F_, thr=THR, inner=None):
    Mx = FC.Mesh(V_, F_)
    ang, mid, a, b, ok = FC.edge_dihedrals(Mx)
    if inner is not None:                      # count only edges whose midpoint is inside the inner box (keeps the clip boundary out)
        keep = np.all((mid >= np.array(inner[0])) & (mid <= np.array(inner[1])), 1)
        ang, mid = ang[keep], mid[keep]
    n = len(ang); over = np.abs(ang) > thr
    conc = ang < -thr; conv = ang > thr
    return dict(edges=int(n), over=int(over.sum()), fraction=float(over.mean()), concave_over=int(conc.sum()), convex_over=int(conv.sum()),
                peak=float(np.abs(ang).max()), peak_concave=float(-ang.min()), median_edge_mm=1000 * Mx.edge_median, closed=bool(Mx.all_closed)), (ang, mid)
CCACHE = os.environ.get('CREASE_CACHE', '')     # the same mesh gives the same count, so a two-cell report can be run in two calls
def crease_cached(V_, F_, tag, inner=None):
    key = hashlib.sha256(np.round(V_, 6).astype(np.float32).tobytes() + F_.astype(np.int32).tobytes()).hexdigest()[:12]
    fn = os.path.join(CCACHE, 'creases_%s_%s.json' % (tag, key)) if CCACHE else ''
    if fn and os.path.exists(fn):
        d = json.load(open(fn)); print('crease count from cache: %s (%d faces, mesh %s)' % (os.path.basename(fn), d['faces'], d['mesh']), flush=True)
        return d['cp'], None
    cp, extra = crease_pop(V_, F_, inner=inner)
    if fn:
        os.makedirs(CCACHE, exist_ok=True); json.dump(dict(cp=cp, faces=len(F_), mesh=key), open(fn, 'w'))
    return cp, extra

print('t=%.0fs analyse done' % (time.time() - t0), flush=True)
R['creases_global'] = {}
for h, (V_, F_) in meshes.items():
    cp, _ = crease_cached(V_, F_, 'h%.1f' % (1000 * h)); R['creases_global']['%.1f mm' % (1000 * h)] = cp
print('t=%.0fs global creases done' % (time.time() - t0), flush=True)
# local joint (leg to seat underside, front-left leg) at finer cells
lo, hi = (-0.300, -0.300, 0.340), (-0.070, -0.070, 0.500)      # mesh box; creases are counted only in the inner box below
inner = ((-0.25, -0.25, 0.36), (-0.12, -0.12, 0.47))
R['creases_joint'] = {}; jm = {}
for h in H_LOCAL:
    Vj, Fj = build(h, box=(lo, hi)); jm[h] = (Vj, Fj)
    cp, _x = crease_cached(Vj, Fj, 'joint%.2f' % (1000 * h), inner=inner); cp['note'] = 'edges counted only inside the inner box (6 mm clear of the mesh clip)'; R['creases_joint']['%.2f mm' % (1000 * h)] = cp
# the same box cut from the h=ref mesh is not needed: the global rows are the whole chair

# ---- measurements (own conditions, from the mesh)
def sec_polys(z=None, x=None):
    a = np.array([0, 0, 1.]) if z is not None else np.array([1., 0, 0])
    return FC.section(M, a, z if z is not None else x)
meas = {}
zz = V[:, 2]
rim = V[(zz > 0.40) & (zz < 0.47) & (np.abs(V[:, 0]) > 0.15) & (np.abs(V[:, 0]) < 0.19) & (np.abs(V[:, 1]) < 0.15)]
ctr = V[(zz > 0.40) & (zz < 0.47) & (np.abs(V[:, 0]) < 0.01) & (np.abs(V[:, 1]) < 0.01)]
meas['seat_top_rim_z_mm'] = 1000 * rim[:, 2].max(); meas['seat_top_centre_z_mm'] = 1000 * ctr[:, 2].max()
meas['dish_depth_mm'] = meas['seat_top_rim_z_mm'] - meas['seat_top_centre_z_mm']
meas['max_z_mm'] = 1000 * zz.max()
meas['seat_width_mm'] = 1000 * np.ptp(V[(zz > 0.42) & (zz < 0.445), 0]); 
sl = V[(zz > 0.42) & (zz < 0.445) & (V[:, 1] < 0.24) ]
meas['seat_depth_mm'] = 1000 * (sl[:, 1].max() - sl[:, 1].min())
meas['bbox_y_extent_mm'] = 1000 * np.ptp(V[:, 1])
def loops_centroids(z):
    s = FC.section(M, np.array([0, 0, 1.]), z); seg = s['seg']
    return s['loops'], seg
def leg_w(z):
    sel = V[(np.abs(V[:, 2] - z) < 0.002) & (V[:, 0] < -0.15) & (V[:, 1] < -0.15)]
    return 1000 * np.ptp(sel[:, 0]), 1000 * np.ptp(sel[:, 1])
meas['front_left_leg_section_mm_at_z0.40'] = leg_w(0.40); meas['front_left_leg_section_mm_at_z0.03'] = leg_w(0.03)
sel = V[(V[:, 2] > 0.56) & (V[:, 2] < 0.82) & (V[:, 0] < -0.2125) & (V[:, 0] > -0.2160) & (V[:, 1] > 0.1)]
# the outer flat face of the left post: least-squares slope of y on z (the face is flat, so its rear edge vertices share the line)
rear = sel[sel[:, 1] > np.median(sel[:, 1]) + 0.0] if False else sel
sl_, ic_ = np.polyfit(rear[:, 2], rear[:, 1], 1)
meas['back_rake_deg_from_post_axis'] = float(np.degrees(np.arctan(sl_)))
meas['loops_at_z0.65 (2 posts + slats)'] = int(FC.section(M, np.array([0, 0, 1.]), 0.65)['loops'])
R['measured'] = meas

print('t=%.0fs local creases done' % (time.time() - t0), flush=True)
# ---- sections: x=0 through the seat centre (side), and plan at z=seat mid
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 3, figsize=(18, 7), gridspec_kw=dict(width_ratios=[1.0, 0.8, 1.0]))
s = FC.section(M, np.array([1., 0, 0]), 0.0)
for p, q in s['seg']: ax[0].plot([p[1], q[1]], [p[2], q[2]], 'k-', lw=1)
ax[0].set_aspect('equal'); ax[0].set_title('section x = 0 (side), full chair, 1:1'); ax[0].set_xlabel('y (m), front is -y'); ax[0].set_ylabel('z (m)')
ax[0].axhline(0.45, color='0.75', lw=.6); ax[0].axhline(0.85, color='0.75', lw=.6)
for p, q in s['seg']: ax[1].plot([p[1], q[1]], [p[2], q[2]], 'k-', lw=1)
ax[1].set_xlim(-0.25, 0.25); ax[1].set_ylim(0.40, 0.47); ax[1].set_aspect('equal'); ax[1].set_title('seat at x = 0, z span x7 vertical exaggeration off: 1:1'); ax[1].axhline(0.45, color='0.75', lw=.6)
ax[1].set_aspect(1.0)
s2 = FC.section(M, np.array([0, 0, 1.]), 0.434)
for p, q in s2['seg']: ax[2].plot([p[0], q[0]], [p[1], q[1]], 'k-', lw=1)
ax[2].set_aspect('equal'); ax[2].set_title('plan section z = 0.434 (seat mid-thickness)'); ax[2].set_xlabel('x (m)'); ax[2].set_ylabel('y (m)')
fig.suptitle('%s   pass %d   %s   h = %.1f mm' % (name, PASS, H8, 1000 * href)); fig.tight_layout()
fig.savefig(os.path.join(D, TAG + '_section.png'), dpi=90); plt.close(fig)

print('t=%.0fs sections figure done' % (time.time() - t0), flush=True)
# ---- joint detail: local mesh at the finest local h, two cameras
hj = min(H_LOCAL); Vj, Fj = jm[hj]
def cam_dir(d, up=(0, 0, 1)):
    d = np.asarray(d, float); d /= np.linalg.norm(d); u = np.asarray(up, float); cu = u - (u @ d) * d; cu /= np.linalg.norm(cu)
    return np.stack([np.cross(cu, d), cu, d])
c = np.array([-0.205, -0.19, 0.42])
for lab, d in (('below_front_left', (0.55, -0.7, -0.45)), ('above_front_left', (0.55, -0.7, 0.45))):
    # d points from the object toward the viewer; the rasteriser's z_c row is "toward the viewer"
    Rj = cam_dir((-d[0], -d[1], -d[2]) if False else d)
    _Mj = FC.Mesh(Vj, Fj); _Ncj = FC.sheet_normals(_Mj, SHADING, SPLIT)
    rr = FC.rasterise(_Mj.V, _Mj.F, Rj, c, 4300, 720, 2, shading=SHADING, Nc=_Ncj)   # Mesh renumbers vertices: V and F must both come from it
    img = FC.shade(rr)
    for col in (False, True):
        png(img, 'leg-seat joint %s h=%.2f mm' % (lab, 1000 * hj), '%s_joint_%s_%s.png' % (TAG, lab, 'colour' if col else 'clay'), col)

print('t=%.0fs joint renders done' % (time.time() - t0), flush=True)
# ---- verdict line
g = R['creases_global']; k = '%.1f mm' % (1000 * href); k2 = '%.1f mm' % (1000 * max(HS))
cr = g[k]; cr2 = g[k2]
vd = rep['verdict']
# The crease clause is printed ONCE per cell. On a one-cell sheet the two cells are the same cell, and printing the same
# number twice in two wordings makes a reader ask whether it is two measurements. No peak angle: peaks were withdrawn
# project-wide, and quoting one in the act of saying it is not quoted is the contradiction that withdrawal exists to stop.
if k == k2:
    _cr_clause = ('creases: %d of %d edges (%.2f%%) over %g deg at h = %s; concave over %d'
                  % (cr['over'], cr['edges'], 100 * cr['fraction'], THR, k, cr['concave_over']))
else:
    _cr_clause = ('creases: %d of %d edges (%.2f%%) over %g deg at h = %s and %d of %d (%.2f%%) at h = %s; concave over %d and %d'
                  % (cr['over'], cr['edges'], 100 * cr['fraction'], THR, k, cr2['over'], cr2['edges'], 100 * cr2['fraction'], k2,
                     cr['concave_over'], cr2['concave_over']))
# THE MEASURED MINIMUM IS AN UPPER BOUND, NOT A LOWER ONE: a finer cell finds more pairs, so the value can only fall as
# the cell refines (6.62 mm at 4.0, 5.58 at 3.0, 5.48 at 2.5). And a sampled minimum is a FAILURE TO FIND, not a proof
# that nothing thinner exists between samples. So the line states what was found, at which cell, and how far above the
# threshold - never "at least".
_sep = rep['sheets'].get('min_separation')
_floor = (('no opposed pair thinner than %.2f mm found at h=%.1f mm (%.2f cells, %.2fx the threshold; converging from above - a sampled minimum can only fall as the cell refines)'
           % (1000 * _sep, 1000 * href, _sep / href, _sep / rep['sheets']['threshold']))
          if _sep else 'no opposed pair (solid members)')
# THE ARM IS PRINTED, NOT ASSERTED IN PROSE. This line used to say "exact triangle test" as fixed text, so a plane-only
# verdict would have claimed to be exact - the label has to come off the run, not off the author.
_arm = FC.arm_label(rep['self_intersections'])
line = ('VERDICT  pass %d %s | fold-backs: %s | resolution floor: %s %s | self-intersection: %s [%s] (%d crossing pairs; plane-straddle-only count %d) | %s') % (
    PASS, H8, vd['fold_backs'], vd['resolution_floor'], _floor,
    vd['self_intersection'], _arm, rep['self_intersections']['n_crossing_pairs'], rep['self_intersections'].get('n_plane_straddle_pairs', -1), _cr_clause)
R['verdict_line'] = line
open(os.path.join(D, TAG + '_verdict.txt'), 'w').write(line + '\n')
# ---- print the verdict line and the cell range ON the sheet: a PASS without the cell range it holds over is unsupported
import textwrap
from PIL import Image as _I, ImageDraw as _ID
_sp = os.path.join(D, TAG + '_sheet.png')
if os.path.exists(_sp):
    _im = _I.open(_sp).convert('RGB')
    _note = os.environ.get('CELLNOTE', '')
    if not _note:
        _ss = rep['sheets']
        if _ss.get('min_separation'):
            _note = ('CELL RANGE: thinnest opposed pair %.2f mm = %.2f cells at h=%.1f mm (the finest cell on this sheet); '
                     'second cell h=%.1f mm. A PASS holds only over the cells it was measured at.' % (
                         1000 * _ss['min_separation'], (1000 * _ss['min_separation']) / (1000 * href), 1000 * href, 1000 * max(HS)))
    _parts = textwrap.wrap(line, 148) + ([_note] if _note else [])
    _bh = 20 * len(_parts) + 14
    _out = _I.new('RGB', (_im.width, _im.height + _bh), (252, 252, 252))
    _out.paste(_im, (0, _bh))
    _dr = _ID.Draw(_out); _f = FC._font(13)
    for _i, _t in enumerate(_parts):
        _dr.text((10, 7 + 20 * _i), _t, fill=(20, 20, 20), font=_f)
    _out.save(_sp)
    # MEASURE THE SCALE BAR BACK OUT OF THE SAVED FILE. A declared scale on a sheet whose job is dimensions is the one
    # place a declared number is not good enough: read the drawn bar's length in pixels and convert with the sheet's own
    # scale, then print both numbers side by side.
    _g = np.asarray(_I.open(_sp).convert('L'))
    _sc = rep['sheet']['scale_px_per_unit']
    _best, _by = 0, 0
    # the bar is the only long run of the exact bar colour (30) anywhere on the sheet: find it by its own pixels
    _runs = []
    for _y in range(_g.shape[0]):
        _r = (_g[_y] == 30)
        if not _r.any():
            continue
        _d = np.diff(np.r_[0, _r.astype(np.int8), 0])
        _st, _en = np.nonzero(_d == 1)[0], np.nonzero(_d == -1)[0]
        if len(_st):
            _k = int(np.argmax(_en - _st))
            if _en[_k] - _st[_k] >= 25:
                _runs.append((int(_en[_k] - _st[_k]), _y))
    _best = max(_runs)[0] if _runs else 0
    _decl = rep['sheet']['bar_declared_units']
    _meas = _best / _sc if _sc else 0.0
    _pm = 1.0 / _sc if _sc else 0.0
    _line = ('SCALE BAR measured from the saved file: %d px at %.1f px/m = %.4g m (+/- %.4g m, one pixel), declared %.4g m'
             ' - %s' % (_best, _sc, _meas, _pm, _decl,
                        ('agrees within two endpoint pixels' if abs(_meas - _decl) <= 2.5 * _pm else 'DISAGREES by %.1f%%' % (100 * (_meas / _decl - 1) if _decl else 0.0))))
    _parts.append(_line)
    _out2 = _I.open(_sp).convert('RGB')
    _bh2 = 20 * len(_parts) + 14
    _fin = _I.new('RGB', (_out2.width, _out2.height + 20), (252, 252, 252))
    _fin.paste(_out2, (0, 0))
    _dr2 = _ID.Draw(_fin); _dr2.text((10, _out2.height + 4), _line, fill=(20, 20, 20), font=FC._font(12))
    _fin.save(_sp)
    print(_line, flush=True)
    print('sheet titled: %s' % _sp, flush=True)
json.dump(R, open(os.path.join(D, TAG + '_numbers.json'), 'w'), indent=1, default=float)
print(line); print(json.dumps(R['measured'], indent=1, default=float)); print(json.dumps(R['creases_joint'], indent=1)); print(D, '%.0fs' % (time.time() - t0))
