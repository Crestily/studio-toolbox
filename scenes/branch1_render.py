"""Render a scene built by engine/branch1.py: clay and colour, every view, pass number + content hash.

python3 scenes/branch1_render.py <scene module> <pass> [views] [--clay-only|--colour-only] [--w 820] [--h 1100]

Naming (the project rule): renders/<dir>/<name>_p<NN>_<view>[_clay]_<sha8>.png, never reused. The frame
carries a margin on all four sides and the margin is printed with the render, because a number measured next
to a cut edge is not a number (main, Dec 4).
"""
import os
import sys
import time
import hashlib
import importlib
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]

from core16 import soft_render                      # noqa: E402
from core12 import mesh_normals                      # noqa: E402
from sample1 import sample_mesh_blue                 # noqa: E402

MARGIN = 1.20                                        # frame margin, all four sides


def _cam(az, el):
    az, el = np.radians(az), np.radians(el)
    u = np.array([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)])   # centre -> camera
    fwd = -u
    right = np.cross(fwd, (0, 0, 1.0)); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    return u, right, up


def _cam_from_view(view):
    pos = np.asarray(view['pos'], float); tgt = np.asarray(view['target'], float)
    u = pos - tgt; u /= np.linalg.norm(u)
    fwd = -u
    right = np.cross(fwd, (0, 0, 1.0)); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    return u, right, up


def project(view, P, W, H):
    """Screen positions of world points."""
    u, right, up = _cam_from_view(view)
    q = np.asarray(P, float) - np.asarray(view['pos'], float)
    z = -(q @ u)
    s = (H / 2.0) / (np.maximum(z, 1e-6) * np.tan(np.radians(view['fov']) / 2.0))
    return np.stack([W / 2 + (q @ right) * s, H / 2 - (q @ up) * s], 1), z


def frame_box(lo, hi, aspect=0.75, fov=34.0, azimuth=37.0, elevation=8.0, margin=MARGIN):
    """The camera that fits the whole subject with a margin on every side of THIS frame: binary search on the
    distance for the smallest one at which every corner of the subject's box lands inside 1/margin of the
    frame. A fitted bounding sphere is too conservative for a tall subject in a narrow frame."""
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = 0.5 * (lo + hi)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    u, right, up = _cam(azimuth, elevation)
    hv = np.tan(np.radians(fov) / 2.0); hh = hv * aspect

    def ok(d):
        q = corners - (c + d * u)
        z = -(q @ u)
        if (z <= 0.01).any():
            return False
        return (np.abs(q @ right) <= z * hh / margin).all() and (np.abs(q @ up) <= z * hv / margin).all()

    lo_d, hi_d = 0.5, 400.0
    for _ in range(40):
        mid = 0.5 * (lo_d + hi_d)
        if ok(mid):
            hi_d = mid
        else:
            lo_d = mid
    return dict(pos=tuple(c + hi_d * u), target=tuple(c), fov=fov)


def px_per_metre(view, H):
    d = float(np.linalg.norm(np.array(view['pos']) - np.array(view['target'])))
    return H / (2 * d * np.tan(np.radians(view['fov']) / 2))


def sample(V, F, density, spacing_scale=1.0):
    out = sample_mesh_blue(V, F, density)
    return out['P'], out['N'], float((density * float(out['achieved'])) ** -0.5) * spacing_scale


def main():
    argv = sys.argv[1:]
    args, flags, opt = [], [], {}
    i = 0
    while i < len(argv):
        t = argv[i]
        if t.startswith('--'):
            flags.append(t)
            if i + 1 < len(argv) and not argv[i + 1].startswith('--'):
                opt[t] = argv[i + 1]
                i += 1
        else:
            args.append(t)
        i += 1
    mod = importlib.import_module(os.path.splitext(os.path.basename(args[0]))[0])
    pas = int(args[1]) if len(args) > 1 else 1
    views = (args[2] if len(args) > 2 else 'side,three4').split(',')
    W = int(opt.get('--w', 820))
    H = int(opt.get('--h', 1100))
    SS = int(opt.get('--ss', 2))
    clay = '--colour-only' not in flags
    colour = '--clay-only' not in flags
    outdir = os.path.join(ROOT, 'renders', 'branch1')
    os.makedirs(outdir, exist_ok=True)

    only = os.environ.get('ONLY')
    names = [k for k in mod.MESHES if len(mod.MESHES[k][1]) and (not only or k in only.split(','))]
    pts = np.vstack([mod.MESHES[k][0] for k in names])
    # RADIUS PER KIND FROM THE GRAPH, for the minimum-stroke rule. The mesh gives 2V/A, which is right for one closed
    # tube and wrong for a merge of thousands: measured 0.183 m for twigs whose real radius is 0.0062 m, i.e. a
    # minimum-stroke floor that silently did nothing. The growth graph carries the radius, so read it there.
    RBY = {}
    RMED = {}
    _net = getattr(mod, 'NET', None)
    if _net is not None and hasattr(_net, 'kind') and hasattr(_net, 'r'):
        for _k in set(_net.kind):
            _rr = [float(_net.r[nd]) for _b in range(len(_net.branches)) if _net.kind[_b] == _k
                   for nd in _net.branches[_b]['path']]
            if _rr:
                # A PER-KIND MEDIAN IS WRONG EXACTLY WHERE THE SAMPLER MATTERS: a tapered tip is a few per cent of the
                # kind's median, so the tips are the least sampled part of the object. The floor uses the kind's 5th
                # percentile radius and prints both, because a floor computed from a derived quantity prints it.
                RBY[_k] = float(np.percentile(_rr, 5))
                RMED[_k] = float(np.median(_rr))
        print('  radius by kind (graph): %s  p5 %s' % ({k: round(v, 5) for k, v in sorted(RMED.items())},
                                                       {k: round(v, 5) for k, v in sorted(RBY.items())}))
    lo, hi = pts.min(0), pts.max(0)
    print('subject bounds %s .. %s  size %s' % (lo.round(2), hi.round(2), (hi - lo).round(2)))

    # INSET. A detail view is the SAME geometry under a camera fitted to a world-space sub-box, so the pixel is
    # finer instead of the object being fatter: a twig 8 mm across is 0.5 px on a 23 m tree at 120 px/m and 5 px
    # on a 1.4 m box at 800 px/m. The box is general (any subject, any box); geometry outside it is not drawn.
    lo_full, hi_full = lo.copy(), hi.copy()
    INSET = opt.get('--inset')
    if INSET:
        b = [float(v) for v in INSET.split(',')]
        if len(b) != 6:
            raise RuntimeError('--inset wants x0,x1,y0,y1,z0,z1')
        lo = np.array([min(b[0], b[1]), min(b[2], b[3]), min(b[4], b[5])])
        hi = np.array([max(b[0], b[1]), max(b[2], b[3]), max(b[4], b[5])])
        keep = ((pts >= lo - 1e-9) & (pts <= hi + 1e-9)).all(1)
        pts = pts[keep]
        print('INSET BOX %s .. %s  size %s  %d of the subject\'s points inside' %
              (lo.round(2), hi.round(2), (hi - lo).round(2), len(pts)))

    # azimuth/elevation per view name; the camera itself is fitted to this subject and this frame
    ANG = {'three4': (37.0, 9.0), 'side': (90.0, 4.0), 'front': (0.0, 4.0), 'back': (180.0, 4.0), 'top': (0.0, 88.0), 'low': (60.0, -6.0),
           'inset': (0.0, 4.0), 'locator': (0.0, 4.0)}
    APRON = float(os.environ.get('INSET_APRON', '0.5'))
    # A FITTED FRAME MUST HOLD WHAT IS DRAWN. The subset keeps faces whose centroid is inside the box plus an apron,
    # so vertices reach past the box; fitting the camera to the bare box put content 23% outside the frame (measured
    # margins -0.23 T, -0.42 L on the p99 inset). The fit box carries the apron when the view is an inset.
    _flo, _fhi = (lo - APRON, hi + APRON) if INSET else (lo, hi)
    ONEP = '--onep' in flags
    FIT = {}
    if ONEP:
        # ONE PIXEL PER METRE IN EVERY VIEW, so a length that looks equal in two views IS equal. Each view is fitted to
        # the subject first, then every camera is pushed back to the SMALLEST fitted px/m of the set: the tightest view
        # still fits and the others gain margin. Printing a range beside the words "one scale" was a label written before
        # the measurement (main, Dec 4).
        for vn in views:
            _az, _el = ANG.get(vn, (37.0, 8.0))
            FIT[vn] = frame_box(_flo, _fhi, aspect=W / float(H), azimuth=_az, elevation=_el)
        _pmin = min(px_per_metre(FIT[vn], H) for vn in views)
        for vn in views:
            v = FIT[vn]
            pv = px_per_metre(v, H)
            if pv > _pmin + 1e-9:
                c = np.array(v['target'], float); pos = np.array(v['pos'], float)
                d = float(np.linalg.norm(pos - c)); u = (pos - c) / d
                FIT[vn] = dict(pos=tuple(c + d * pv / _pmin * u), target=tuple(c), fov=v['fov'])
        print('ONE SCALE: %d views at %.1f px/m (the smallest fitted of the set)' % (len(views), _pmin))
    PPMV = {}
    for vn in views:
        az, el = ANG.get(vn, (37.0, 8.0))
        view = FIT[vn] if ONEP else frame_box(_flo, _fhi, aspect=W / float(H), azimuth=az, elevation=el)
        ppm = px_per_metre(view, H)
        # SAMPLING RULE. dens = (ppm/2)^2 gives a 2 px point spacing; a splat is 1 px, so a tube thinner than
        # about 2 px renders as a dotted line at any scale (measured: a twig at 559 px/m came out as dashes with
        # gaps and looked disconnected; the same box at 4x the density is continuous). For an inset the spacing
        # must be at or under the pixel: dens = (ppm/1.3)^2.
        dens = (ppm / (1.3 if INSET else 2.0)) ** 2 * 1.15
        V, N, C, SP = [], [], [], []
        # SUB-PIXEL RULE. A twig 2.2 mm across on a 12 m tree at 44 px/m is 0.098 of a pixel wide: it cannot be
        # drawn as a tube at this frame, and meshing it finer changes nothing (measured: 6.2x the vertices for an
        # identical picture). Below about 1.5 px a branch is drawn as a line instead: the line is sampled at a
        # sub-pixel spacing along its length so it is continuous, and its width is the pixel.
        DENS_SCALE = {'twig': float(os.environ.get('DENS_TWIG', '4.0')),
                      'fine': float(os.environ.get('DENS_FINE', '6.0')),
                      'secondary': 2.0, 'primary': 1.5, 'stem': 1.5, 'collar': 1.5,
                      # a leaf is a thin SURFACE, so 2V/A is 0 and the stroke floor cannot speak for it: it is sampled at
                      # a fixed 4x so a leaf 3 px long at the four-view scale is a filled speck and not a stray dot.
                      'leaves': float(os.environ.get('LEAF_DENS_SCALE', '4.0'))}
        for k in names:
            v, f = mod.MESHES[k]
            if INSET:
                # MESH ONLY WHAT IS IN THE BOX. The pixel is finer, the object is not fatter, so the density per
                # square metre rises with ppm^2: sampling the whole subject at inset density is 20M+ points and an
                # OOM (measured: exit 137 at 1.4k/1400). Subsetting the faces first keeps the cost at the area on
                # screen. Faces are kept by centroid within the box plus a 0.15 m apron so edges do not open up.
                cen = v[f].mean(1)
                _ap = float(os.environ.get('INSET_APRON', '0.5'))
                inb = ((cen >= lo - _ap) & (cen <= hi + _ap)).all(1)
                f = f[inb]
                if not len(f):
                    continue
                used = np.unique(f)
                remap = -np.ones(len(v), int); remap[used] = np.arange(len(used))
                v, f = v[used], remap[f]
            # MINIMUM STROKE, DECLARED. The sampler is area based, so a thin tube gets few points per metre of its
            # own length and renders as beads however dense the rest of the subject is: measured, a twig at 33 px/m
            # beaded until its density went up 4x. A kind is never sampled coarser than ONE POINT PER PIXEL along its
            # own length, which is the declared 1 px minimum stroke. Radius from the mesh itself, r = 2V/A for a
            # tube, so no kind is named and nothing is hard coded.
            _A = _Vv = 0.0
            if len(f):
                a0 = v[f[:, 0]]; b0 = v[f[:, 1]]; c0 = v[f[:, 2]]
                _A = 0.5 * float(np.linalg.norm(np.cross(b0 - a0, c0 - a0), axis=1).sum())
                _Vv = abs(float(np.einsum('ij,ij->i', a0, np.cross(b0, c0)).sum())) / 6.0
            _r = RBY.get(k, (2.0 * _Vv / _A) if _A > 0 else 0.0)
            _dk = max(dens * DENS_SCALE.get(k, 2.0), (ppm / (2 * np.pi * _r)) if _r > 1e-6 else 0.0)
            # INSET DENSITY CAP, DECLARED. Inset density rises with ppm^2 while the area on screen rises with the box^2,
            # so a fine inset on a dense layer is a memory bomb: measured, a 1.4 m inset box at 500 leaves/m of shoot was
            # killed at exit 137 on a 2 GB box. The cap is a points-per-square-metre ceiling and it prints when it bites.
            if INSET:
                _cap = float(os.environ.get('INSET_DENS_MAX', '250000'))
                if _dk > _cap:
                    print('  %-10s inset density %.0f -> capped at %.0f pts/m2' % (k, _dk, _cap))
                    _dk = _cap
            P, Nn, sp = sample(v, f, _dk)
            V.append(P); N.append(Nn); C.append(np.tile(mod.COLORS.get(k, mod.DEFAULT_COLOR), (len(P), 1))); SP.append(np.full(len(P), sp))
            print('  %-10s %8d pts  spacing %.4f m = %.2f px   r %.4f m = %.2f px across' % (k, len(P), sp, sp * ppm, _r, 2 * _r * ppm))
        V = np.concatenate(V); N = np.concatenate(N); C = np.concatenate(C); SP = np.concatenate(SP)
        grp = np.zeros(len(V), int)
        sc, zz = project(view, V, W, H)
        m = (sc[:, 1].min() / H, 1 - sc[:, 1].max() / H, sc[:, 0].min() / W, 1 - sc[:, 0].max() / W)
        print('view %-7s %.1f px/m  %d points  margins T/B/L/R %.3f %.3f %.3f %.3f' % (vn, ppm, len(V), *m))
        if not INSET:
            PPMV[vn] = round(ppm, 1)
        if INSET:
            import json as _json
            # WHERE THE DETAIL SITS ON THE WHOLE SUBJECT, as a rect in normalised front-view coordinates, so a plate can
            # mark it without re-importing the scene (an import there built an empty subject once and cost a run).
            _vf = frame_box(lo_full, hi_full, aspect=820 / 1100.0, azimuth=0.0, elevation=4.0)
            _bb = [float(x) for x in INSET.split(',')]
            _cc = np.array([[x, y, z] for x in (_bb[0], _bb[1]) for y in (_bb[2], _bb[3])
                            for z in (_bb[4], _bb[5])])
            _sc, _ = project(_vf, _cc, 820, 1100)
            _rect = (_sc.min(0) / np.array([820.0, 1100.0])).tolist() + (_sc.max(0) / np.array([820.0, 1100.0])).tolist()
            _INS = dict(px_per_m=round(ppm, 1), box=_bb, view=vn, locator_rect=_rect, w=W, h=H,
                        points=int(len(V)), spacing_median_px=round(float(np.median(SP)) * ppm, 2))
            _json.dump(_INS, open('/tmp/inset_ppm.json', 'w'))
            _merge_meta(outdir, pas, W, H, inset=_INS)
        if min(m) < 0.03:
            print('  WARNING: subject within 3%% of the frame edge; a base measurement would not be valid')
        kw = dict(mod.CLAY_KW)
        t = time.time()
        if clay:
            img = soft_render(V, N, np.tile((0.66, 0.66, 0.65), (len(V), 1)), grp, view, W, H, mod.LIGHT,
                              spacing=SP, ss=SS, **kw)
            write(outdir, 'tree_b1', pas, vn, 'clay', img, W, H, lo, hi)
            print('  clay %.1f s' % (time.time() - t))
        if colour:
            t = time.time()
            img = soft_render(V, N, C, grp, view, W, H, mod.LIGHT, spacing=SP, ss=SS, **kw)
            write(outdir, 'tree_b1', pas, vn, 'colour', img, W, H, lo, hi)
            print('  colour %.1f s' % (time.time() - t))
    _dump_ppm(PPMV)
    _merge_meta(outdir, pas, W, H, PPMV=PPMV)


def _merge_meta(outdir, pas, W, H, PPMV=None, inset=None):
    """THE NUMBERS LIVE BESIDE THE PICTURE. Global /tmp sidecars are shared state: a throwaway render at another size
    overwrote them and the plate then labelled pass 95 at 16.4 px/m. Pass metadata is written into the renders directory
    next to the images, keyed by pass, and merged when the views run and the inset run are separate calls."""
    import json as _json
    path = os.path.join(outdir, 'tree_b1_p%02d_meta.json' % pas)
    m = {}
    if os.path.exists(path):
        try:
            m = _json.load(open(path))
        except Exception:
            m = {}
    m.setdefault('views', {})
    if PPMV:
        m['views'].update(PPMV)
        m['w'], m['h'] = W, H
    if inset:
        m['inset'] = inset
    _json.dump(m, open(path, 'w'), indent=1)
    return path


def _dump_ppm(PPMV):
    # THE LABEL IS DERIVED FROM THE RUN, not written beside it: a caption that says "one scale" over a printed range is
    # how a label outlives the measurement it described (main, Dec 4).
    import json as _json
    if PPMV:
        _json.dump(PPMV, open('/tmp/views_ppm.json', 'w'))


def write(outdir, name, pas, view, kind, img, W, H, lo, hi):
    tmp = os.path.join(outdir, '_tmp.png')
    Image.fromarray((np.clip(img, 0, 1) * 255).astype('uint8')).save(tmp)
    h = hashlib.sha256(open(tmp, 'rb').read()).hexdigest()[:8]
    fin = os.path.join(outdir, '%s_p%02d_%s_%s_%s.png' % (name, pas, view, kind, h))
    os.replace(tmp, fin)
    # A RUN THAT REPORTS A VIEW AND SAVES NOTHING IS THE SILENT-FAILURE FAMILY: p78 printed "view front 59.7 px/m
    # 256858 points" and wrote no file at all. The written path is asserted, so a view that does not reach disk
    # fails the run instead of appearing in a report.
    if not (os.path.exists(fin) and os.path.getsize(fin) > 0):
        raise RuntimeError('render reported a view but wrote no file: %s' % fin)
    print('  wrote %s' % os.path.basename(fin))


if __name__ == '__main__':
    main()
