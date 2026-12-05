"""

OWNER: the toolbox agent. Three agents edited this file in one night and produced a stale pin inside an hour.
Send the change you need here, or make it and say so in the same message - and update core/test_sheet1.py in the
SAME commit as the change. A pin that describes a module that no longer exists is worse than no pin.
sheet1: ONE sheet function, so that a picture of record is the same object everywhere.

  import sheet1
  sheet1.make_sheet(meshes, verdict, 'renders/x_sheet.png', title='...', h_m=0.0035)

meshes: one (V, F) or a list of them. verdict: the dict below. The sheet, top to bottom:
  1. VERDICT LINE, same words every time: fold-backs; resolution floor with the closest approach in METRES AND
     CELLS; self-intersection; creases as a fraction and count over a stated angle at a stated h. Any PASS under
     1.5 cells is flagged UNSUPPORTED inside the line, so a pass that the grid cannot support never reads clean.
  2. DECLARED VALUES block, from gate.declare (every number the build relied on, name and unit).
  3. FOUR ORTHOGRAPHIC clay views, one light, flat background, ONE shared scale, with a scale bar.
  4. VIEW LABELS DERIVED FROM THE BBOX, never passed in: the widest axis is the span, the view looking along it
     is FRONT; the second axis gives SIDE, the smallest gives TOP, plus one angled orthographic (ISO). Each
     panel prints the axis extents under it, so a wrong label is visible on the picture.
  5. The pass hash and the commit the body was BUILT FROM in a corner.

It measures and draws; it never builds geometry. verdict keys (all optional, missing ones print as not measured):
  folds            int                                   fold-back count
  resolution_floor dict(closest_m, cell_m, h_m, ok)      closest approach, and whether the grid supports it
  self_intersection dict(verdict, n_crossing_pairs, n_duplicate_faces)
  creases          dict(fraction, count, angle_deg, h_m)
  pass_no          int or str                            printed next to the hash
"""
import os
import hashlib
import subprocess
import numpy as np
from PIL import Image, ImageDraw
import formcheck1 as FC

BG = FC.BG
CLAY = FC.CLAY
CELL = 520


def _font(size):
    return FC._font(size)


def mesh_hash(meshes):
    h = hashlib.sha256()
    for V, F in meshes:
        h.update(np.round(np.asarray(V, float), 6).astype(np.float32).tobytes())
        h.update(np.asarray(F, np.int32).tobytes())
    return h.hexdigest()[:8]


def source_commit(root=None):
    root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        return subprocess.run(['git', '-C', root, 'rev-parse', '--short', 'HEAD'],
                              capture_output=True, text=True, timeout=10).stdout.strip() or 'no-git'
    except Exception:
        return 'no-git'


def _len(m):
    """A length in plain notation, never scientific: metres from 1 m up, millimetres below, no exponent at any size."""
    if m != m: return 'nan'
    return ('%.2f m' % m) if abs(m) >= 1.0 else ('%.1f mm' % (1000 * m))


def verdict_line(v):
    """The one sentence every sheet starts with. Same words, every time."""
    folds = v.get('folds')
    rf = v.get('resolution_floor') or {}
    si = v.get('self_intersection') or {}
    cr = v.get('creases') or {}
    parts = []
    parts.append('FOLDBACKS %s' % ('not measured' if folds is None else folds))
    if rf:
        cells_n = rf['closest_m'] / rf['cell_m'] if rf.get('cell_m') else float('nan')
        flag = ''
        if rf.get('ok') and cells_n < 1.5:
            flag = ' UNSUPPORTED'
        parts.append('RESOLUTION floor: closest approach %s = %.2f cells (h %s, cell %s)%s'
                     % (_len(rf['closest_m']), cells_n, _len(rf.get('h_m', float('nan'))),
                        _len(rf['cell_m']), flag))
    else:
        parts.append('RESOLUTION floor: not measured')
    if si and 'dup_verdict' in si:
        # SPLIT form: crossings and duplicate geometry are two quantities with two verdicts. A zero-crossing mesh with duplicate faces
        # must not read "SELF-INTERSECTION FAIL": it does not intersect itself. `verdict` here is the crossing verdict only.
        n_ = si.get('note')
        parts.append('SELF-INTERSECTION %s (%d crossing pairs%s)' % (si.get('verdict', '?'), si.get('n_crossing_pairs', -1), ('; ' + n_) if n_ else ''))
        d_ = si.get('dup_note')
        parts.append('DUPLICATE GEOMETRY %s (%d faces%s)' % (si['dup_verdict'], si.get('n_duplicate_faces', -1), ('; ' + d_) if d_ else ''))
        # OWNERSHIP, immediately after the duplicate count, because that count and the fold count can have different owners: on the tower the
        # duplicate faces are made by the repair while the fold-backs are present before it. A reader who takes the two numbers as one defect
        # gets a wrong model of the body, so the sheet says whose each number is. Absent key, nothing is printed.
        _own = v.get('ownership_line')
        if _own:
            parts.append(_own)
    elif si:
        parts.append('SELF-INTERSECTION %s (%d crossing pairs, %d duplicate faces)'
                     % (si.get('verdict', '?'), si.get('n_crossing_pairs', -1), si.get('n_duplicate_faces', -1)))
    else:
        parts.append('SELF-INTERSECTION not measured')
    if cr:
        parts.append('CREASES %.2f%% of edges, %d over %.0f deg at h %s'
                     % (100 * cr.get('fraction', float('nan')), cr.get('count', -1), cr.get('angle_deg', float('nan')),
                        _len(cr.get('h_m', float('nan')))))
    else:
        parts.append('CREASES not measured')
    # ONE OPTIONAL PASSTHROUGH, after CREASES: a pre-formatted sentence the caller measured and owns the wording of. It is a string
    # and not a structured field on purpose - the verdict line is a reading surface, and a passthrough cannot print a number the
    # caller did not measure. Absent key, nothing is printed: the same discipline as phasebias returning '' rather than a line of
    # zeros when it is off. First use: the tower's opening depth (88 openings, all through, 0 niche), which belongs on the sheet
    # rather than in a log, because an opening 1.10 by 1.80 m says nothing about whether it is a window or a recess.
    _extra = v.get('opening_line')
    if _extra:
        parts.append(str(_extra))
    # SECOND OPTIONAL PASSTHROUGH, after the opening line: a one-line reason for a design decision, in the caller's own words. Same
    # discipline as opening_line - a string, absent by default, so a sheet without a decision to explain is unchanged. First use: why the
    # tower's wall is a normal offset rather than a horizontal one, which is a judgement the picture cannot carry by itself.
    _reason = v.get('reason_line')
    if _reason:
        parts.append(str(_reason))
    # THIRD OPTIONAL PASSTHROUGH: a stated limitation - a variable the numbers on the sheet depend on that nothing pins. Same discipline,
    # and it exists because a count that moves with an unstated variable must not sit on a sheet silently. First use: the tower's column
    # phase, which decides where the seam pier falls relative to the two cut faces and is set by nothing.
    _caveat = v.get('caveat_line')
    if _caveat:
        parts.append(str(_caveat))
    missing = [n for n, ok in (('FOLDBACKS', folds is not None), ('RESOLUTION floor', bool(rf)),
                               ('SELF-INTERSECTION', bool(si)), ('CREASES', bool(cr))) if not ok]
    if missing:
        # one statement, not two: the status names what did not run, and only the checks that ran are spelled out after it
        ran = [x for x in parts if not x.endswith('not measured')]
        return '  |  '.join(['PARTIAL, not verified: %s' % ', '.join(missing)] + ran)
    return '  |  '.join(parts)


def _axes(meshes):
    """Derived from the combined bbox: widest axis = span (front looks along it), second = side, smallest = top."""
    V = np.vstack([np.asarray(m[0], float) for m in meshes])
    ext = V.max(0) - V.min(0)
    order = np.lexsort((np.arange(3), -ext))       # widest first, ties by axis order
    return V.min(0), V.max(0), ext, order


def _views(ext, order):
    """Default view set: one per axis (widest first) plus one angled orthographic. Labels state ONLY which axis
    the view looks along, never a role (front/side/top): a bbox cannot know which way is front, and a label that
    claims one is a judgement the picture cannot support. Z is called (plan) because the repo builds Z up."""
    names = 'XYZ'
    def R_for(right, up, depth):
        return np.stack([np.eye(3)[right], np.eye(3)[up], np.eye(3)[depth]])
    out = []
    for ax in order:
        others = [a for a in range(3) if a != ax]
        label = 'along +%s' % names[ax] + (' (plan)' if ax == 2 else '')
        out.append((label, R_for(others[0], others[1], int(ax))))
    d = np.array([1.0, 1.0, 0.6]); d /= np.linalg.norm(d)
    rt = np.cross(d, [0, 0, 1.0]); rt /= np.linalg.norm(rt)
    up = np.cross(rt, d)
    out.append(('ISO (orthographic)', np.stack([rt, up, d])))
    return out


def parts_total(parts, total, what='mesh'):
    """A merged copy must equal the sum of its parts. Refuses otherwise.

    The point renderer loaded a mesh at exactly 2x because a file carried both per-part arrays and a merged copy, and it
    rendered double for an unknown number of passes before anyone noticed. Cheap invariant, large blast radius.
    """
    n = [int(x) for x in parts]
    s = sum(n)
    if s != int(total):
        raise ValueError('%s: %d parts sum to %d, but the merged copy has %d - the file carries both and they disagree '
                         '(a merged copy is not the sum of its parts)' % (what, len(n), s, int(total)))
    return s


def _surface_faces(V, F, spec):
    """Resolve a surface spec to face indices plus its NAME. An unlabelled per-surface number is worse than a labelled
    whole-subject one, so the name is required."""
    name = spec.get('name')
    if not name:
        raise ValueError('a surface needs a name: the caption has to say which surface the number is about')
    if 'faces' in spec:
        idx = np.asarray(spec['faces'], np.int64)
    elif 'comp' in spec:
        _, lab = FC.components(F, len(V))
        idx = np.nonzero(lab == int(spec['comp']))[0]
    elif 'box' in spec:
        lo, hi = np.asarray(spec['box'][0], float), np.asarray(spec['box'][1], float)
        cen = V[F].mean(1)
        idx = np.nonzero(((cen >= lo) & (cen <= hi)).all(1))[0]
    else:
        raise ValueError('surface %r: give faces, comp or box' % name)
    if not len(idx):
        raise ValueError('surface %r selects no faces - the number would be about nothing' % name)
    return idx, name


def _tone(img, mask):
    """Peak-to-peak grey levels, 0..255, over the pixels in `mask`."""
    if mask is None or not mask.any():
        return 0.0
    return float(255.0 * np.ptp(img[mask]))


def _distinct(img, mask):
    if mask is None or not mask.any():
        return 0
    return int(len(np.unique(np.round(img[mask] * 255.0).astype(np.int16))))


def _fid_mask(r, img, faces):
    """Pixels at the image's resolution that show one of `faces` (the rasteriser's id buffer, downsampled with it)."""
    m = np.isin(r['fid'], np.asarray(faces, np.int64))
    if m.shape[0] != img.shape[0]:
        ss = r['ss']
        m = m.reshape(img.shape[0], ss, img.shape[1], ss).mean(axis=(1, 3)) >= 0.5
    return m


def tone_caption(name, surface, whole, distinct, warn_frac=0.2):
    """The panel's tonal line: THE SURFACE FIRST, the whole subject second.

    The chair sheet said "tonal 137 of 255 levels" under every view, which was true and useless: the panel that banded spanned
    25.8. The view had range, the surface did not. Same fault as the grazing fraction and the crease window.
    """
    line = '%s tonal %.0f of 255 (whole subject %.0f); %d distinct levels' % (name, surface, whole, distinct)
    if whole > 0 and surface < warn_frac * whole:
        line += '   WARNING: %s spans %.0f%% of the view\'s range - the view has range, the surface does not' % (
            name, 100.0 * surface / whole)
    return line


def _panel_bar(d, x, y, cell, scale, fs, label=True, lines=1):
    """A scale bar drawn INSIDE a panel that carries its own scale. `lines` lifts it clear of the caption block."""
    tgt = 0.25 * cell / scale
    mag = 10 ** np.floor(np.log10(max(tgt, 1e-9)))
    bar = min([m * mag for m in (1, 2, 5, 10)], key=lambda b: abs(b - tgt))
    bx0, by0 = x + cell - 12 - scale * bar, y + cell - 34 - 13 * max(0, lines - 1)
    d.line([(bx0, by0), (bx0 + scale * bar, by0)], fill=(30, 30, 30), width=3)
    if label:
        d.text((bx0, by0 - 16), '%.3g m' % bar, fill=(40, 40, 40), font=fs)
    return bar


PROFILE_KNOBS = ('STUDIO_MIN_DENSITY_M', 'STUDIO_SUBPIXEL_COVERAGE', 'STUDIO_COV_KERNEL')


def build_profile_set():
    """The build-profile knobs that are set in the ENVIRONMENT right now, as 'NAME=value' strings.

    A profile knob changes how much geometry a build makes: STUDIO_MIN_DENSITY_M floors the point spacing, so a subject that is
    703633 points at the default comes out at 1155 and the build exits 0. Nothing in the output said so, so the number on the sheet
    read as a full build's number.
    """
    out = []
    for k in PROFILE_KNOBS:
        v = os.environ.get(k)
        if v in (None, '', '0'):
            continue
        if k == 'STUDIO_COV_KERNEL' and v == '3':      # 3 is the default, so setting it to 3 changes nothing
            continue
        out.append('%s=%s' % (k, v))
    return out


def profile_refusal(profile=None):
    """A sheet that would record numbers from a floored build either SAYS SO or is not written. Returns the refusal text, or None.

    WHY A REFUSAL AND NOT A WARNING: a warning on stderr is read by the agent that ran the build and by nobody who reads the sheet
    afterwards, and the sheet is what gets quoted. Two ways out, and no third: unset the knob and rebuild, or DECLARE the profile so
    it goes into the sheet's own title. Declaring it after the fact is not a third way, because the numbers are already made.
    """
    set_now = build_profile_set()
    if not set_now or profile:
        return None
    return ('REFUSED: this sheet would record numbers from a build profile (%s), and a floored build is not a full build: the same '
            'subject is 703633 points at the default and 1155 with a density floor, and the build exits 0 either way. Two ways out, '
            'and no third: unset %s and rebuild, or pass profile=%r so the profile goes into the sheet title and every reader of the '
            'sheet sees what made its numbers.'
            % (', '.join(set_now), set_now[0].split('=')[0], ', '.join(set_now)))


def make_sheet(meshes, verdict, path, title='', declared=None, views=None, sections=None,
               cell=CELL, ss=2, cols=2, root=None, commit=None, surfaces=None, insets=None, parts=None,
               return_info=False, warn_frac=0.2, content_tag=False, profile=None):
    """Draw the sheet and save it. Returns (PIL image, scale pixels-per-metre, hash8), plus `info` if return_info.

    views:    optional list of (label, R) with R rows = right, up, depth. Default: one view per axis plus ISO.
    sections: optional list of dict(img=<PIL image or HxW or HxWx3 array>, caption=str, area=(w, h)). Pre-rendered
              only: sheet1 places them in the grid and prints their captions; it never computes a section.
    surfaces: optional dict label -> dict(name=..., faces=/comp=/box=). The panel then prints the TONAL RANGE OF THAT
              SURFACE first and the whole subject second, with a warning when the surface spans under `warn_frac` of the
              view's range - the panel that banded spanned 25.8 levels while the view said 137, and the view's number was
              true and useless.
    insets:   optional list of dict(name=..., region=((lo3),(hi3)), view=<label or index>, cell=..., note=...). Each inset
              gets the region at its own higher scale with its own bar, prints its px/m and its ratio to the overview, and
              the locator rectangle is drawn on the overview in the SAME loop iteration that renders the inset, so the two
              cannot drift.
    parts:    optional dict(total=<n>, parts=[...]) - asserts the merged copy equals the sum of its parts, or refuses.
    profile:  the build profile the numbers came from, as 'NAME=value'. REQUIRED when a profile knob is set in the environment:
              see profile_refusal(). Declared, it is appended to the sheet's title, so the sheet carries what made its numbers.
    """
    _ref = profile_refusal(profile)
    if _ref:
        raise SystemExit(_ref)
    if profile:
        title = ('%s  [PROFILE %s]' % (title, ', '.join(build_profile_set()) or profile)).strip()
    if isinstance(meshes, tuple):
        meshes = [meshes]
    meshes = [(np.asarray(V, float), np.asarray(F, np.int64)) for V, F in meshes]
    V = np.vstack([m[0] for m in meshes])
    F = np.vstack([m[1] + off for m, off in zip(meshes, np.cumsum([0] + [len(m[0]) for m in meshes[:-1]]))])
    info = dict(insets=[], surfaces={}, parts=None, scale=None)
    if parts is not None:
        info['parts'] = dict(total=int(parts['total']), sum=parts_total(parts['parts'], parts['total']))
    lo, hi, ext, order = _axes(meshes)
    centre = (lo + hi) / 2
    views = views or _views(ext, order)
    views = [v if isinstance(v, dict) else dict(label=v[0], R=v[1]) for v in views]
    sections = sections or []
    surfaces = surfaces or {}
    # one shared scale from the largest projected extent of every view
    big = 0.0
    for v in views:
        P = (V - centre) @ v['R'].T
        big = max(big, np.ptp(P[:, 0]), np.ptp(P[:, 1]))
    scale = 0.90 * cell / max(big, 1e-12)
    info['scale'] = scale
    imgs, rasters, masks_img = [], [], []
    for v in views:
        R = v['R']
        P = (V - centre) @ R.T
        c = centre + 0.5 * (P[:, 0].min() + P[:, 0].max()) * R[0] + 0.5 * (P[:, 1].min() + P[:, 1].max()) * R[1]
        ext_v = max(np.ptp(P[:, 0]), np.ptp(P[:, 1]))
        v['scale'] = 0.90 * cell / max(ext_v, 1e-12) if v.get('own_scale') else scale
        r = FC.rasterise(V, F, R, c, v['scale'], cell, ss)
        img = FC.shade(r)
        m = r['mask']
        if m.shape[0] != img.shape[0]:
            m = m.reshape(img.shape[0], ss, img.shape[1], ss).mean(axis=(1, 3)) >= 0.5
        imgs.append(img); rasters.append(r); masks_img.append(m)

    # ---- per-surface tonal range: the surface first, the whole subject second
    cap_lines = []
    for i, v in enumerate(views):
        whole = _tone(imgs[i], masks_img[i])
        spec = surfaces.get(v['label'])
        if spec is None:
            # NO declared surface: no caption. The number that used to go here was the whole-subject grey-level range, which is a figure
            # about the render's shading, not about the object - it measures how much of the 0-255 range the lighting spans, and it cannot
            # be acted on by anyone reading a sheet about a building. A number nobody can account for is worse than a blank line (main's
            # ruling, 4 Dec): it is either explained in one sentence or it comes off. It comes off. Declared surfaces keep theirs, because
            # there the surface's own range against the view's is a real finding (the panel that banded spanned 26 of 255 while the view
            # said 137).
            cap_lines.append([])
            continue
        idx, name = _surface_faces(V, F, spec)
        fm = _fid_mask(rasters[i], imgs[i], idx)
        st = _tone(imgs[i], fm)
        dl = _distinct(imgs[i], fm)
        cap_lines.append([tone_caption(name, st, whole, dl, warn_frac)])
        info['surfaces'][v['label']] = dict(name=name, surface=st, whole=whole, distinct=dl, ratio=(st / whole) if whole else 0.0,
                                            faces=int(len(idx)))

    rasters = None      # the id buffers are not needed past the captions; holding them cost ~300 MB on a 2x2 sheet

    # ---- detail insets: the locator and the inset come from ONE set of region numbers, in the same iteration
    panels_extra = []
    loc_on_view = {}
    for ins in (insets or []):
        name = ins.get('name') or 'detail'
        region = ins.get('region')
        if region is None:
            raise ValueError('inset %r: give region=((lo3),(hi3))' % name)
        rlo, rhi = np.asarray(region[0], float), np.asarray(region[1], float)
        rsize = rhi - rlo
        if (rsize <= 0).any():
            raise ValueError('inset %r: region has no extent (%r..%r)' % (name, rlo, rhi))
        vlabel = ins.get('view', views[0]['label'])
        vi = next((k for k, v in enumerate(views) if v['label'] == vlabel), None)
        if vi is None:
            vi = int(vlabel) if str(vlabel).isdigit() else 0
        v = views[vi]
        R = v['R']
        icell = int(ins.get('cell', cell))
        rc = 0.5 * (rlo + rhi)
        P = (np.array([rlo, rhi]) - rc) @ R.T
        rext = max(np.ptp(P[:, 0]), np.ptp(P[:, 1]))
        iscale = 0.90 * icell / max(rext, 1e-12)
        r = FC.rasterise(V, F, R, rc, iscale, icell, ss)
        img = FC.shade(r)
        # the locator on the overview panel: same R, same centre, same scale as the panel it sits on
        Po = (V - centre) @ R.T
        co = centre + 0.5 * (Po[:, 0].min() + Po[:, 0].max()) * R[0] + 0.5 * (Po[:, 1].min() + Po[:, 1].max()) * R[1]
        sc_o = v['scale']
        corners = np.array([[x, y, z] for x in (rlo[0], rhi[0]) for y in (rlo[1], rhi[1]) for z in (rlo[2], rhi[2])])
        Pc = (corners - co) @ R.T
        px = cell / 2 + sc_o * Pc[:, 0]
        py = cell / 2 - sc_o * Pc[:, 1]
        box = (px.min(), py.min(), px.max(), py.max())
        ratio = iscale / sc_o
        loc_on_view[vi] = box          # the locator belongs on the OVERVIEW panel, not on the inset itself
        panels_extra.append(dict(label='detail %s [own scale]' % name, img=img, own_scale=True, scale=iscale,
                                 view_index=vi, locator=None,
                                 lines=['%s at %.1f px/m (x%.2f the panel\'s %.1f px/m)' % (name, iscale, ratio, sc_o),
                                        'locator %.3g x %.3g x %.3g m on "%s"' % (rsize[0], rsize[1], rsize[2], v['label'])]))
        info['insets'].append(dict(name=name, px_per_m=iscale, overview_px_per_m=sc_o, ratio=ratio, locator=box,
                                   view=v['label'], region=(rlo.tolist(), rhi.tolist())))

    hdr_h = 120 + 18 * max(1, len(declared or [])) + (16 if info['parts'] else 0)
    ftr_h = 54 + (16 if any(info['surfaces']) else 0)
    npanel = len(views) + len(sections) + len(panels_extra)
    rows = int(np.ceil(npanel / cols))
    W, H = cols * cell, rows * cell + hdr_h + ftr_h
    sheet = Image.new('RGB', (W, H), (int(BG * 255),) * 3)
    d = ImageDraw.Draw(sheet)
    ft, fn, fs = _font(16), _font(13), _font(12)
    y = 6
    d.text((8, y), title or 'clay, orthographic, one scale, one light', fill=(20, 20, 20), font=ft); y += 22
    vl = verdict_line(verdict or {})
    # ONE CLAIM PER LINE. verdict_line joins its claims with '  |  ' so the string stays a single sentence for logs and messages; on the
    # sheet each claim gets its own line and the pipes come out, because six claims in one wrapped paragraph is complete and unreadable.
    for claim in vl.split('  |  '):
        for line in _wrap(claim, d, fs, W - 16):
            d.text((8, y), line, fill=(40, 40, 40), font=fs); y += 15
        y += 2
    y += 4
    d.text((8, y), 'DECLARED VALUES', fill=(60, 60, 60), font=fs); y += 15
    for name, value, unit in (declared or []):
        d.text((8, y), '%-26s %s %s' % (name, value, unit), fill=(70, 70, 70), font=fs); y += 14
    if info['parts']:
        d.text((8, y), 'parts %d sum to %d = total %d (invariant holds)' % (len(parts['parts']), info['parts']['sum'],
                                                                            info['parts']['total']), fill=(70, 70, 70), font=fs)
    top = hdr_h
    panels = []
    for i, v in enumerate(views):
        panels.append(dict(label=v['label'] + (' [own scale]' if v.get('own_scale') else ''), img=imgs[i],
                           own_scale=bool(v.get('own_scale')), scale=v['scale'], view_index=i,
                           locator=loc_on_view.get(i),
                           lines=cap_lines[i] + ['x %.3g   y %.3g   z %.3g m' % tuple(ext)]))
    for sec in sections:
        img = sec['img']
        if not isinstance(img, Image.Image):
            arr = np.asarray(img)
            img = Image.fromarray((arr * 255).astype(np.uint8) if arr.dtype != np.uint8 else arr)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        aw, ah = sec.get('area', (cell, cell))
        panels.append(dict(label=sec.get('caption', 'section'), img=img.resize((aw, ah)), own_scale=False,
                           scale=scale, view_index=None, locator=None, lines=[]))
    panels += panels_extra
    for i, pn in enumerate(panels):
        x, yy = (i % cols) * cell, top + (i // cols) * cell
        img = pn['img']
        if not isinstance(img, Image.Image):
            img = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), 'L').convert('RGB')
        img = img.copy()
        if pn['locator'] is not None:                     # drawn here, on the panel, from the inset's own numbers
            x0, y0, x1, y1 = pn['locator']
            ImageDraw.Draw(img).rectangle([x0, y0, x1, y1], outline=(220, 40, 40), width=2)
        sheet.paste(img, (x, yy))
        d.rectangle([x, yy, x + cell - 1, yy + cell - 1], outline=(190, 190, 190))
        if pn['own_scale']:
            _panel_bar(d, x, yy, cell, pn['scale'], fs, lines=len(pn['lines'][:3]))
        d.text((x + 8, yy + 6), pn['label'], fill=(30, 30, 30), font=fn)
        for k, line in enumerate(pn['lines'][:3]):
            d.text((x + 8, yy + cell - 20 - 13 * (len(pn['lines'][:3]) - 1 - k)), line, fill=(90, 90, 90), font=_font(10))
    target = 0.2 * cell / scale
    mag = 10 ** np.floor(np.log10(max(target, 1e-9)))
    bar = min([m * mag for m in (1, 2, 5, 10)], key=lambda b: abs(b - target))
    bx, by = 8, H - 26
    d.line([(bx, by), (bx + scale * bar, by)], fill=(30, 30, 30), width=3)
    mixed = any(v.get('own_scale') for v in views) or bool(panels_extra)
    d.text((bx + scale * bar + 6, by - 8), bar_caption(bar, mixed), fill=(40, 40, 40), font=fs)
    if any(info['surfaces']):
        d.text((8, H - 44), 'a high distinct-level count does not mean the surface is clean: dither fixes starvation, not '
                            'banding (2 levels added to a 155-level window, 33 to a 111-level one)', fill=(60, 60, 60), font=_font(10))
    h8 = mesh_hash(meshes)
    cm = commit or source_commit(root)
    pn = (verdict or {}).get('pass_no')
    d.text((W - 8 - d.textlength('hash %s  built from %s  pass %s' % (h8, cm, pn), font=fs), H - 22),
           'hash %s  built from %s  pass %s' % (h8, cm, pn), fill=(60, 60, 60), font=fs)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet.save(path)
    # content_tag: the body hash says what was measured, the file name says what the reader is looking at. A caption correction or a moved
    # callout makes a new file instead of silently overwriting the one a previous report pointed at. Off by default so no existing sheet moves.
    if content_tag:
        with open(path, 'rb') as _fh:
            _bytes = _fh.read()
        _ch = hashlib.sha256(_bytes).hexdigest()[:8]
        _root, _ext = os.path.splitext(path)
        _tagged = '%s_%s%s' % (_root, _ch, _ext)
        os.replace(path, _tagged)
        info['content_hash'] = _ch
        info['path'] = _tagged
        sheet.info['content_hash'] = _ch
        sheet.info['path'] = _tagged
    else:
        info['path'] = path
        sheet.info['path'] = path
    return (sheet, scale, h8, info) if return_info else (sheet, scale, h8)


def bar_caption(bar, mixed):
    """The footer bar's label. On a mixed sheet it names its scope, or a reader applies it to every panel."""
    return ('shared scale %.3g m (panels without [own scale])' % bar) if mixed else '%.3g m' % bar


def _wrap(text, draw, font, width):
    words, lines, cur = text.split(' '), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=font) <= width:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines
