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
  5. The pass hash and the source commit in a corner.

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
    if si:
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


def make_sheet(meshes, verdict, path, title='', declared=None, views=None, sections=None,
               cell=CELL, ss=2, cols=2, root=None, commit=None):
    """Draw the sheet and save it. Returns (PIL image, scale pixels-per-metre, hash8).

    views:    optional list of (label, R) with R rows = right, up, depth. Default: one view per axis plus ISO.
    sections: optional list of dict(img=<PIL image or HxW or HxWx3 array>, caption=str, area=(w, h)). Pre-rendered
              only: sheet1 places them in the grid and prints their captions; it never computes a section.
    """
    if isinstance(meshes, tuple):
        meshes = [meshes]
    meshes = [(np.asarray(V, float), np.asarray(F, np.int64)) for V, F in meshes]
    V = np.vstack([m[0] for m in meshes])
    F = np.vstack([m[1] + off for m, off in zip(meshes, np.cumsum([0] + [len(m[0]) for m in meshes[:-1]]))])
    lo, hi, ext, order = _axes(meshes)
    centre = (lo + hi) / 2
    views = views or _views(ext, order)
    views = [v if isinstance(v, dict) else dict(label=v[0], R=v[1]) for v in views]
    sections = sections or []
    # one shared scale from the largest projected extent of every view
    big = 0.0
    for v in views:
        P = (V - centre) @ v['R'].T
        big = max(big, np.ptp(P[:, 0]), np.ptp(P[:, 1]))
    scale = 0.90 * cell / max(big, 1e-12)
    imgs = []
    for v in views:
        R = v['R']
        P = (V - centre) @ R.T
        c = centre + 0.5 * (P[:, 0].min() + P[:, 0].max()) * R[0] + 0.5 * (P[:, 1].min() + P[:, 1].max()) * R[1]
        ext_v = max(np.ptp(P[:, 0]), np.ptp(P[:, 1]))
        v['scale'] = 0.90 * cell / max(ext_v, 1e-12) if v.get('own_scale') else scale
        r = FC.rasterise(V, F, R, c, v['scale'], cell, ss)
        imgs.append(FC.shade(r))
    hdr_h = 120 + 18 * max(1, len(declared or []))
    ftr_h = 54
    npanel = len(views) + len(sections)
    rows = int(np.ceil(npanel / cols))
    W, H = cols * cell, rows * cell + hdr_h + ftr_h
    sheet = Image.new('RGB', (W, H), (int(BG * 255),) * 3)
    d = ImageDraw.Draw(sheet)
    ft, fn, fs = _font(16), _font(13), _font(12)
    y = 6
    d.text((8, y), title or 'clay, orthographic, one scale, one light', fill=(20, 20, 20), font=ft); y += 22
    vl = verdict_line(verdict or {})
    for line in _wrap(vl, d, fs, W - 16):
        d.text((8, y), line, fill=(40, 40, 40), font=fs); y += 15
    y += 4
    d.text((8, y), 'DECLARED VALUES', fill=(60, 60, 60), font=fs); y += 15
    for name, value, unit in (declared or []):
        d.text((8, y), '%-26s %s %s' % (name, value, unit), fill=(70, 70, 70), font=fs); y += 14
    top = hdr_h
    panels = [(v['label'] + (' [own scale]' if v.get('own_scale') else ''), 'view', img) for v, img in zip(views, imgs)] + \
             [(sec.get('caption', 'section'), 'section', sec) for sec in sections]
    for i, (lab, kind, payload) in enumerate(panels):
        x, yy = (i % cols) * cell, top + (i // cols) * cell
        if kind == 'view':
            sheet.paste(Image.fromarray((payload * 255).astype(np.uint8), 'L').convert('RGB'), (x, yy))
        else:
            img = payload['img']
            if not isinstance(img, Image.Image):
                arr = np.asarray(img)
                img = Image.fromarray((arr * 255).astype(np.uint8) if arr.dtype != np.uint8 else arr)
            if img.mode != 'RGB':
                img = img.convert('RGB')
            aw, ah = payload.get('area', (cell, cell))
            sheet.paste(img.resize((aw, ah)), (x, yy))
        d.rectangle([x, yy, x + cell - 1, yy + cell - 1], outline=(190, 190, 190))
        if kind == 'view' and views[i].get('own_scale'):
            sc = views[i]['scale']
            tgt = 0.25 * cell / sc
            mag = 10 ** np.floor(np.log10(max(tgt, 1e-9)))
            bar = min([m * mag for m in (1, 2, 5, 10)], key=lambda b: abs(b - tgt))
            bx0, by0 = x + cell - 12 - sc * bar, yy + cell - 34
            d.line([(bx0, by0), (bx0 + sc * bar, by0)], fill=(30, 30, 30), width=3)
            d.text((bx0, by0 - 16), '%.3g m' % bar, fill=(40, 40, 40), font=fs)
        d.text((x + 8, yy + 6), lab, fill=(30, 30, 30), font=fn)
        if kind == 'view':
            d.text((x + 8, yy + cell - 20), 'x %.3g   y %.3g   z %.3g m' % tuple(ext), fill=(90, 90, 90), font=fs)
    # scale bar: a round number of metres about a fifth of the panel
    target = 0.2 * cell / scale
    mag = 10 ** np.floor(np.log10(max(target, 1e-9)))
    bar = min([m * mag for m in (1, 2, 5, 10)], key=lambda b: abs(b - target))
    bx, by = 8, H - 26
    d.line([(bx, by), (bx + scale * bar, by)], fill=(30, 30, 30), width=3)
    mixed = any(v.get('own_scale') for v in views)
    d.text((bx + scale * bar + 6, by - 8), bar_caption(bar, mixed), fill=(40, 40, 40), font=fs)
    h8 = mesh_hash(meshes)
    cm = commit or source_commit(root)
    pn = (verdict or {}).get('pass_no')
    d.text((W - 8 - d.textlength('hash %s  commit %s  pass %s' % (h8, cm, pn), font=fs), H - 22),
           'hash %s  commit %s  pass %s' % (h8, cm, pn), fill=(60, 60, 60), font=fs)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet.save(path)
    return sheet, scale, h8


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
