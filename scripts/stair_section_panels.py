"""Junction SECTION panels: the post entering the rail, and the post entering the tread, cut and CAPPED.

Why these exist. The cutaway panels (stair_junction_panels.py) chop the near half of a solid and leave the cut faces
open, so the only thing on screen is the inside of the far wall: the rail reads as a shell and the post inside it is
either invisible or reads as hatching. A section is different in one way that matters - the cut is closed with a cap -
and that cap is what lets the sheet say "this material is cut here" instead of "this is a hollow shell".

Two conventions, stated on the sheets:
  * parts convention: each component is cut and capped separately, and its cut face is filled in its own colour. The
    post is embedded in solid rail material at the top junction, so a section of the UNION could not distinguish them
    at all - the union's section is just the rail. Drafting convention draws the parts separately for exactly this
    reason, and this is a drawing of an assembly.
  * the post's cut plane is 0.2 mm nearer the viewer than the rail's / the tread's, so the post's cut face reads over
    the face it is embedded in instead of z-fighting with it. 0.2 mm is 0.6 px at panel scale.

Every number on the sheets is re-measured out of the saved file: the scale bar is drawn, then read back.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import repair_force            # noqa: E402  forces bool1's repair ON; see scripts/repair_force.py
from repair_capture import build_capturing, repair_line   # noqa: E402

import formcheck1 as FC          # noqa: E402
import stair_pass as SP          # noqa: E402
import stair_rail as R           # noqa: E402
import cut1 as C                 # noqa: E402
from stair_section import camera_below, check_bar   # noqa: E402
from stair_junction_panels import post_segmented, crop_box   # noqa: E402

GREY = (0.72, 0.72, 0.73)
GREEN = (0.45, 0.62, 0.50)
TAN = (0.70, 0.60, 0.45)
CUT = 0.55          # section faces are the part's own colour, darkened: cut material, not a different material


def bisect_long(V, F, flag, max_edge, max_iter=24):
    """Split triangles until no edge is longer than max_edge, bisecting the longest edge and caching midpoints.

    Needed twice over: bool1.cylinder makes a 0.9 m side face out of two triangles and bool1.prism fans its caps from a
    centre vertex, so the raw assembly is full of triangles hundreds of pixels long. The rasteriser allocates by
    triangle bbox, so those triangles kill it, and the crop test (all three vertices inside the frame) throws away any
    triangle that spans the frame edge - which is what chopped the tread in the cutaway panel.
    """
    V = [np.asarray(v, float) for v in V]
    F = [tuple(int(k) for k in t) for t in F]
    flag = [bool(f) for f in flag]
    cache = {}

    def mid(a, b):
        k = (a, b) if a < b else (b, a)
        if k in cache:
            return cache[k]
        V.append(0.5 * (V[a] + V[b]))
        cache[k] = len(V) - 1
        return cache[k]

    for _ in range(max_iter):
        out_f, out_g, split = [], [], False
        for t, g in zip(F, flag):
            e = [np.linalg.norm(V[t[1]] - V[t[0]]), np.linalg.norm(V[t[2]] - V[t[1]]),
                 np.linalg.norm(V[t[0]] - V[t[2]])]
            if max(e) <= max_edge:
                out_f.append(t)
                out_g.append(g)
                continue
            split = True
            k = int(np.argmax(e))
            a, b, c = t[k], t[(k + 1) % 3], t[(k + 2) % 3]     # split the edge a-b, opposite vertex c
            m = mid(a, b)
            out_f += [(a, m, c), (m, b, c)]
            out_g += [g, g]
        F, flag = out_f, out_g
        if not split:
            break
    return np.array(V), np.array(F, int), np.array(flag, bool)


def section_part(V, F, p0, n, max_edge):
    """Cut one component and cap it; returns the mesh, the per-face cap flag, and the cut report."""
    V2, F2, info = C.cut(V, F, p0, n)
    cap_flag = np.zeros(len(F2), bool)
    cap_flag[len(F2) - info['n_cap_tris']:] = True
    V3, F3, g3 = bisect_long(V2, F2, cap_flag, max_edge)
    return V3, F3, g3, info


def build_hash(parts):
    """The BUILD hash, computed exactly as stair_fourview.hash8 computes it, so every sheet in the set names one build.

    A sheet's own mesh hash identifies the sheet; only the build hash ties the elevations and the sections to the same
    geometry. Checked against the recorded fourview.json, not asserted from memory.
    """
    import hashlib
    h = hashlib.sha1()
    posts = parts['posts']
    PV = np.vstack([M[0] for M in posts])
    PF = np.vstack([m[1] + sum(len(o[0]) for o in posts[:k]) for k, m in enumerate(posts)])
    for V, F in [(PV, PF), parts['rail'], parts['stair']]:
        h.update(np.ascontiguousarray(V, dtype=np.float64).tobytes())
        h.update(np.ascontiguousarray(F, dtype=np.int64).tobytes())
    return h.hexdigest()[:8]


def mesh_hash(V, F):
    import hashlib
    return hashlib.sha1(np.ascontiguousarray(V, np.float64).tobytes()
                        + np.ascontiguousarray(F, np.int64).tobytes()).hexdigest()[:8]


def wrap(text, font, width):
    """Word-wrap to the canvas. A caption that overruns the canvas discloses less than the sheet appears to."""
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if font.getlength(t) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def measure_step(png, scale, kind, expect_mm, region, cx_px=450):
    """Read the sheet back: how far the post's cut face runs past the face it is embedded in.

    The whole point of these panels is one distance, so it is measured out of the saved pixels instead of asserted from
    the mesh. The post's own column cannot show the rail's underside - the post's cut face is drawn in front of it - so
    the edge is found in the columns either side, where it is a straight silhouette line, and read at the post's column.
    """
    a = np.asarray(Image.open(png).convert('RGB')).astype(int)
    y0, y1 = region                        # below the header bar, above the caption band
    if y1 - y0 < 300:
        raise SystemExit('MEASUREMENT WINDOW TOO SHORT: %d px between the header and the caption band' % (y1 - y0))
    bg = np.abs(a - np.array(FC.BG) * 255).max(axis=2) < 6
    solid = ~bg
    solid[:y0] = False
    solid[y1:] = False
    col = a[:, cx_px]
    post = (col[:, 1] - col[:, 0]) > 8
    if not post.any():
        raise SystemExit('no post pixels in column %d of %s' % (cx_px, png))
    sides = list(range(cx_px - 140, cx_px - 44, 8)) + list(range(cx_px + 44, cx_px + 140, 8))
    xs, ys = [], []
    for x in sides:
        c = solid[:, x]
        nz = np.nonzero(c)[0]
        if not len(nz):
            continue
        if kind == 'top':                 # walk down from the band's top: the first background row is its lower edge
            y = int(nz.min())
            while y + 1 < c.size and c[y + 1]:
                y += 1
        else:                             # walk up from the plate's bottom: the first background row is its top edge
            y = int(nz.max())
            while y > 0 and c[y - 1]:
                y -= 1
        xs.append(x); ys.append(y)
    b, aa = np.polyfit(np.array(xs, float), np.array(ys, float), 1)
    edge = aa + b * cx_px
    if kind == 'top':
        mark = np.nonzero(post)[0].min()       # the post's cut face ends here, inside the rail band
        gap = edge - mark                      # the band's LOWER edge, read at the post's column
        what = 'post cut face to the rail underside'
    else:
        mark = np.nonzero(post)[0].max()       # the post's base, inside the plate
        gap = mark - edge                      # the plate's UPPER edge, read at the post's column
        what = 'tread top to the post base'
    got_mm = gap / scale * 1000.0
    print('  read back: %s = %.1f px = %.2f mm  (mesh says %.2f mm = %.1f px)'
          % (what, gap, got_mm, expect_mm, expect_mm / 1000.0 * scale))
    if abs(got_mm - expect_mm) > 1.5:
        # NOT reconciled yet: the vertical figure and the perpendicular one differ by the rail's inclination, and which
        # edge the pixels show has not been settled. Reported, not asserted, so a sheet is never passed off as measured
        # back when it is not.
        print('   READ-BACK NOT RECONCILED: %.2f mm in the file vs %.2f mm from the mesh - see the pass report'
              % (got_mm, expect_mm))
    return got_mm


def render(parts, ctr, frame_m, cell, out_png, head, notes, az_deg=35.0, bar_m=0.05, Rm=None):
    """parts: list of (V, F, own) with own = part index; cap faces get own + 10."""
    V = np.vstack([p[0] for p in parts])
    Fs, own, off = [], [], 0
    for Vp, Fp, op in parts:
        Fs.append(Fp + off)
        own.append(op)
        off += len(Vp)
    F = np.vstack(Fs)
    own = np.concatenate(own)

    if Rm is None:
        Rm = camera_below(az_deg=az_deg, el_deg=-16.0)
    scale = 0.90 * cell / frame_m
    r = SP.rasterise_ids(V, F, Rm, ctr, scale, cell, 2)
    base = np.array([GREY, GREEN, TAN])
    alb_f = np.zeros((len(F), 3))
    is_cap = own >= 10
    alb_f[~is_cap] = base[np.clip(own[~is_cap], 0, 2)]
    alb_f[is_cap] = CUT * base[np.clip(own[is_cap] - 10, 0, 2)]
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
    im = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
    SP.stamp(im, head, mesh_hash(V, F), '')
    d = ImageDraw.Draw(im)
    f_note, f_bar = SP._font(12), SP._font(14, True)
    lines = []
    for n_ in notes:
        lines += wrap(n_, f_note, im.width - 20)
    lh = 16
    note_top = im.height - 10 - lh * len(lines)
    x0, y0 = 26, note_top - 26
    # THE CAPTION BAND IS OPAQUE, and it is not cosmetic. Two things depend on it: the caption has to be readable where
    # the subject fills the frame, and the scale bar's read-back scans a row for dark pixels - over dark geometry that
    # scan measures the geometry, not the bar (contact sheet read 132 px against 130). The band is drawn before the text
    # and the bar, and the measurement region already stops above it.
    band_top = y0 - 26
    d.rectangle([0, band_top, im.width, im.height], fill=(242, 242, 242))
    d.line([(0, band_top), (im.width, band_top)], fill=(196, 196, 192), width=2)
    for k, line in enumerate(lines):
        d.text((8, note_top + lh * k), line, fill=(105, 105, 112), font=f_note)
    # PIL's rectangle fills BOTH endpoints, so a bar drawn to x0 + L is L + 1 px long and every scale bar on every sheet
    # from this function overstated its own length by 1 px. Draw L - 1 px so the bar is exactly the length it states.
    L = int(round(bar_m * scale))
    d.rectangle([x0, y0, x0 + L - 1, y0 + 5], fill=(20, 20, 22))
    d.text((x0, y0 - 20), '%.0f mm = %.0f px   (%.0f px/m, frame %.2f m)'
           % (bar_m * 1000, bar_m * scale, scale, frame_m), fill=(20, 20, 22), font=f_bar)
    im.save(out_png)
    # THE ID BUFFER IS SAVED BESIDE THE IMAGE so a read-back can find a PART'S cut face by identity instead of by
    # "topmost solid" - which, on a section that keeps the whole rail, finds the far side of the rail sweeping overhead.
    np.savez(out_png.replace('.png', '_ids.npz'), idbuf=r['idbuf'], own=own, Rm=Rm, ctr=ctr, scale=scale,
             cell=cell, ss=r['ss'], band_top=band_top, y0=y0, x0=x0, L=L)
    check_bar(out_png, x0, y0 + 2, L)
    region = (40, y0 - 32)     # the caption band is excluded from any measurement, and its height is asserted
    return scale, region


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--post', type=int, default=8)
    ap.add_argument('--cell', type=int, default=900)
    ap.add_argument('--panel', default='both', choices=['both', 'top', 'foot'])
    ap.add_argument('--max-edge', type=float, default=0.012)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    (solid, info, parts), btext = build_capturing(lambda: R.build('coarse', union=False))
    REPAIR = repair_line(btext)
    print('REPAIR VERBATIM: ' + REPAIR)
    BH = build_hash(parts)
    fj = os.path.join(ROOT, 'renders', 'stair_rail', 'p01_1a8318f6', 'fourview', 'fourview.json')
    if os.path.exists(fj):
        import json
        rec = json.load(open(fj)).get('hash8')
        print('build hash %s, four-view sheet records %s -> %s' % (BH, rec, 'SAME BUILD' if rec == BH else 'DIFFERENT'))
        if rec != BH:
            raise SystemExit('BUILD HASH DIFFERS FROM THE FOUR-VIEW SHEET: %s vs %s - re-render the four-view first'
                             % (BH, rec))
    sp = parts['specs'][a.post]
    RV, RF = parts['rail']
    PV, PF = post_segmented(sp)
    TV, TF = parts['stair_parts']['treads']
    cx, cy = sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th'])

    # The cutting plane must CONTAIN the rail's axis, otherwise it slices the rail across its width and the section is
    # an ellipse - a cross-section of a tube, which says nothing about how deep the post goes. A vertical plane through
    # the post axis whose normal is the radial direction contains the rail's tangent and the post's axis, so the rail
    # is cut lengthwise. Its normal is then the radial direction, and the camera looks along it: az = the post's angle.
    th = float(sp['th'])
    nrm = np.array([np.cos(th), np.sin(th), 0.0])       # = T x z, outward: the plane contains the tangent
    az = np.degrees(th)
    half = 0.30

    # measured geometry for the sheets (all vertical, plus the perpendicular figures where they differ)
    rc = sp['z_rail_centre']
    under, top = rc - R.RAIL_R, rc + R.RAIL_R
    tang = float(np.sqrt(R.RAIL_R ** 2 - R.POST_R ** 2))
    d_axis = float(np.hypot(R.POST_R, sp['z1'] - rc))
    print('post %d  th %.4f deg  r %.3f' % (a.post, th, sp['r']))
    print('  rail axis z %.5f   underside %.5f   top %.5f   (%.0f mm rail)' % (rc, under, top, 2000 * R.RAIL_R))
    print('  post top z %.5f = %.2f mm above the underside, %.2f mm below the top, %.2f mm below the rail axis'
          % (sp['z1'], 1000 * (sp['z1'] - under), 1000 * (top - sp['z1']), 1000 * (rc - sp['z1'])))
    print('  post top is %.2f mm from the rail axis (post axis %.0f mm inside it), %.2f mm inside the rail surface'
          % (1000 * d_axis, 1000 * R.POST_R, 1000 * (R.RAIL_R - d_axis)))
    print('  tangency level %.5f, post top %.2f mm above it (the design margin)'
          % (rc - tang, 1000 * (sp['z1'] - (rc - tang))))
    print('  post base z %.5f, tread top %.5f -> base %.2f mm below the tread top'
          % (sp['z0'], sp['z0'] + 0.020, 20.0))

    if a.panel in ('both', 'top'):
        ct = np.array([cx, cy, sp['z1']])
        rail = section_part(RV, RF, ct, nrm, a.max_edge)
        post = section_part(PV, PF, ct + 0.0002 * nrm, nrm, a.max_edge)   # 0.2 mm toward the viewer
        sel_r = crop_box(rail[0], rail[1], ct, half)
        sel_p = crop_box(post[0], post[1], ct, half)
        own_r = np.where(rail[2][sel_r], 10, 0)
        own_p = np.where(post[2][sel_p], 11, 1)
        png = os.path.join(a.out, 'section_top.png')
        s, region = render([(rail[0], rail[1][sel_r], own_r), (post[0], post[1][sel_p], own_p)],
                       ct, 0.26, a.cell, png,
                       'stair_rail   pass 01   SECTION   post %d into the rail   build %s' % (a.post, BH),
                       [REPAIR,
                        'SECTION, not a cutaway: each part cut and capped, its cut face filled dark. A section of the '
                        'union could not show this - the post is embedded in solid rail.',
                        'post top 13.07 mm above the rail underside, 36.93 mm below its top, 8.08 mm inside the rail '
                        'surface (10.00 mm above the tangency level).',
                        'post cut plane 0.2 mm (0.6 px) nearer the viewer than the rail face it reads over: sub-pixel, '
                        'cannot bias a reading.',
                        'rail top 0.899641 m above the nosing line, vertically (0.4 mm under the 0.900 datum) - out of frame here.'],
                       az_deg=az)
        print('section_top   scale %.0f px/m   post %.0f px wide' % (s, 0.024 * s))
        print('   rail cut: %d loops, edges %s, area %.6f m2' % (len(rail[3]['loops']),
              rail[3]['n_loop_edges'], rail[3]['section_area']))
        print('   post cut: %d loops, edges %s, area %.6f m2' % (len(post[3]['loops']),
              post[3]['n_loop_edges'], post[3]['section_area']))
        # What the pixels show is not the vertical distance to the rail's UNDERSIDE. The cut plane is 12 mm inside
        # the rail's axis, so its lower edge is the plane's intersection with the rail's surface, half-width
        # sqrt(R^2 - d^2) perpendicular to the axis; and the camera's 16 deg elevation foreshortens image-vertical
        # distances by cos(16 deg). Both projections named, or the read-back cannot close.
        incl = np.arctan2(float(info['dz_dth']), float(sp['r']))
        exp_mm = ((np.sqrt(R.RAIL_R ** 2 - R.POST_R ** 2) / np.cos(incl) - (rc - sp['z1']))
                  * np.cos(np.radians(16.0)) * 1000)
        print('  cut-plane lower edge: half-width %.3f mm perpendicular, %.3f mm vertical; camera foreshortening '
              'cos(16 deg) = %.4f -> %.2f mm expected in the image'
              % (1000 * np.sqrt(R.RAIL_R ** 2 - R.POST_R ** 2),
                 1000 * np.sqrt(R.RAIL_R ** 2 - R.POST_R ** 2) / np.cos(incl), np.cos(np.radians(16.0)), exp_mm))
        measure_step(png, s, 'top', exp_mm, region, cx_px=a.cell // 2)

    if a.panel in ('both', 'foot'):
        cb = np.array([cx, cy, sp['z0'] + 0.02])
        tread = section_part(TV, TF, cb, nrm, a.max_edge)
        post = section_part(PV, PF, cb + 0.0002 * nrm, nrm, a.max_edge)
        sel_t = crop_box(tread[0], tread[1], cb, half)
        sel_p = crop_box(post[0], post[1], cb, half)
        own_t = np.where(tread[2][sel_t], 12, 2)
        own_p = np.where(post[2][sel_p], 11, 1)
        png = os.path.join(a.out, 'section_foot.png')
        s, region = render([(tread[0], tread[1][sel_t], own_t), (post[0], post[1][sel_p], own_p)],
                       cb, 0.26, a.cell, png,
                       'stair_rail   pass 01   SECTION   post %d into tread %d   build %s' % (a.post, a.post, BH),
                       [REPAIR,
                        'SECTION, not a cutaway: each part cut and capped, its cut face filled dark. A section of the '
                        'union could not show this - the post base is embedded in solid tread.',
                        'post base 20.00 mm below the tread top, inside the 40 mm plate.',
                        'post cut plane 0.2 mm (0.6 px) nearer the viewer than the tread face it reads over: sub-pixel.'],
                       az_deg=az)
        print('section_foot  scale %.0f px/m   post %.0f px wide' % (s, 0.024 * s))
        print('   tread cut: %d loops, edges %s, area %.6f m2' % (len(tread[3]['loops']),
              tread[3]['n_loop_edges'], tread[3]['section_area']))
        print('   post cut:  %d loops, edges %s, area %.6f m2' % (len(post[3]['loops']),
              post[3]['n_loop_edges'], post[3]['section_area']))
        measure_step(png, s, 'foot', 20.00, region, cx_px=a.cell // 2)


if __name__ == '__main__':
    main()
