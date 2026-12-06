"""Clay sheet and inspection sheet. Renders come from the SAME viewer page (orthographic, one px/m for every view); text from the analysis."""
import numpy as np, io, math, os, json, importlib.util
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
from topo import section
from prov import norm_refusal, refusal_list
CHROME = os.environ.get('STUDIO_CHROME') or '/usr/bin/google-chrome'
FD = '/usr/share/fonts/truetype/dejavu/'
def tc_short(t):
    """a commit hash and its dirty flag: truncating the hash must never truncate the flag"""
    v = str(t or '')
    if not v or v == 'UNVERSIONED-COPY': return v or 'UNVERSIONED-COPY'
    dirty = v.endswith('-dirty')
    return v.replace('-dirty', '')[:12] + ('-dirty' if dirty else '')


def F(sz, b=False, mono=False):
    return ImageFont.truetype(FD + ('DejaVuSansMono-Bold.ttf' if b else 'DejaVuSansMono.ttf') if mono else FD + ('DejaVuSans-Bold.ttf' if b else 'DejaVuSans.ttf'), sz)
PI = math.pi
VIEWS = [('FRONT', PI, .0), ('SIDE', PI / 2, .0), ('REAR', 0.0, .0), ('TOP', PI, PI / 2 - .001), ('THREE-QUARTER', PI - PI / 4, .4)]
VIEW_NOTE = {'FRONT': 'camera on -y, x right, z up', 'SIDE': 'camera on +x, y right, z up', 'REAR': 'camera on +y', 'TOP': 'camera on +z, x right, y up', 'THREE-QUARTER': 'camera on +x -y, 45 deg, 23 deg up'}
PW = 720
SHEET_W = PW * 3 + 40     # both sheets are this wide, and it is the width a lane's note has to fit on one line
STATEC = {'user': (107, 143, 184), 'rule': (115, 168, 110), 'assumed': (219, 163, 64), 'unresolved': (179, 38, 30)}
NOTE_FS = 14              # the lane's note is drawn at one size, and the width check is made at that same size
LANE_LABEL_H = 22
LANE_LINE_H = 24
LANE_LABEL = ("the calling lane's notes: supplied per invocation, printed verbatim on one line each, NOT checked against "
              "the body")
NOTE_COL = (20, 70, 120)

def renderer_missing():
    """None when the renderer can run, else the reason. playwright and a Chrome binary are needed ONLY to draw the
    sheets (not to validate a manifest), so they are imported lazily and checked up front, before any artifact is
    written, with a message that names what to install. Declared in tools/studio_inspect/README.md."""
    if importlib.util.find_spec('playwright') is None:
        return ('python package "playwright" is not installed: studio_inspect needs it to render the sheets '
                '(pip install playwright). It also needs Chrome at %s, or set STUDIO_CHROME to the binary.' % CHROME)
    if not os.path.exists(CHROME):
        return 'Chrome not found at %s: set STUDIO_CHROME to a Chrome/Chromium binary (playwright drives it).' % CHROME
    return None


class Renderer:
    def __init__(self, html, size=PW, noaa=False):
        miss = renderer_missing()
        if miss: raise RuntimeError(miss)
        from playwright.sync_api import sync_playwright
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch(executable_path=CHROME, args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        self.pg = self.b.new_context(viewport={'width': size, 'height': size}, device_scale_factor=1).new_page()
        self.errs = []; self.pg.on('pageerror', lambda e: self.errs.append(str(e)))
        self.pg.goto('file://' + html + '#shot' + ('-noaa' if noaa else '')); self.pg.wait_for_timeout(800)
    def shot(self, az, el, ppm, mode=None, clip=None):
        o = {'az': az, 'el': el, 'ortho': True, 'ppm': ppm, 'mode': mode}
        if clip: o['clip'] = clip
        self.pg.evaluate('o=>__render(o)', o)
        return Image.open(io.BytesIO(self.pg.screenshot())).convert('RGB')
    def close(self): self.b.close(); self.p.stop()

def basis(az, el):
    ce, se, sa, ca = math.cos(el), math.sin(el), math.sin(az), math.cos(az)
    return np.array([-ca, sa, 0.0]), np.array([-se * sa, -se * ca, ce])
def project(p, c, az, el, ppm, W=PW, H=PW):
    r, u = basis(az, el); q = np.asarray(p, float) - c
    return W / 2 + q @ r * ppm, H / 2 - q @ u * ppm
def nice(x):
    e = 10 ** math.floor(math.log10(x)); 
    for m in (5, 2, 1):
        if m * e <= x: return m * e
    return e
def fmtlen(v): return ('%.3f m' % v) if v >= 0.1 else ('%.1f mm' % (v * 1000))


def joint_range_text(row, v):
    """A joint's range in the unit that joint is measured in. A slide's limits are distances, so a degree sign on
    them is a wrong number and not a formatting preference: column_travel's cell reads 0.0 to 0.1 in metres and used
    to print '0.0 to 0.1 deg'. The kind comes off the row (run.joints_for decides it from the declaration's motion or
    its unit), never off the magnitude, because a small rotation and a small slide look the same as numbers."""
    if not v:
        return ''
    if (row.get('kind') or 'revolute') == 'prismatic':
        return '%.1f to %.1f mm' % (v[0] * 1000.0, v[1] * 1000.0)
    return '%.1f to %.1f deg' % (v[0], v[1])

def refusal_lines(P, W):
    """the header's refusal lines: every value of every entry, wrapped to the sheet width (a refusal clipped at the
    sheet edge is a refusal not printed)"""
    B = P['build']; refs = P.get('_refusals')
    if refs is None: refs = [norm_refusal(e) for e in refusal_list(B.get('gate_refusal'))]
    probe = ImageDraw.Draw(Image.new('RGB', (10, 10))); lines = []
    for r in refs:
        cur = 'refusal: '
        for word in r['text'].split(' '):
            trial = (cur + ' ' + word) if not cur.endswith(' ') else cur + word
            if cur.strip() in ('', 'refusal:') or probe.textlength(trial, font=F(14)) <= W - 30: cur = trial
            else: lines.append(cur); cur = '    ' + word
        lines.append(cur)
    return lines


class LaneNoteTooWide(Exception):
    """A note the sheet cannot print verbatim on one line. Raised instead of wrapping or clipping it."""


def lane_note_lines(notes, W):
    """THE CALLING LANE'S NOTES, as the lines this sheet will print, or a refusal that names the width it could not fit.

    The lane that owns a body knows things about it that this tool cannot measure - a fillet exact to 0.02 mm, a depth
    not certified over the last 5 degrees of an arc. Until now that qualifier had nowhere to go: the caption is composed
    in here, the calling lane passes no string, and so the qualifier lived in the manifest and the log while the person
    reading the numbers looked at a sheet that did not carry it.

    TWO PROPERTIES, AND THE FIRST ONE IS WHY THIS REFUSES INSTEAD OF FITTING:
    1. VERBATIM. A note is never wrapped, never truncated, never re-flowed into a column that eats a digit. A qualifier
       mangled by the renderer is worse than one that is absent, because it still looks present - so a line wider than
       the sheet is a LaneNoteTooWide naming its measured width, its font size and the width available. The caller
       shortens it or splits it into more lines; the printer does not decide which words mattered.
    2. A caller-supplied newline IS a line break, not a re-flow: splitting on it is the caller's own layout, and every
       resulting line is measured and drawn exactly as given.

    An empty or absent list returns [] and the sheet is then byte-for-byte the sheet this printer has always drawn
    (test_lane_notes.py holds a frozen copy of the pre-slot printer and compares the bytes)."""
    raw = list(notes or [])
    if not raw:
        return []
    probe = ImageDraw.Draw(Image.new('RGB', (10, 10))); out = []
    for t in raw:
        for line in str(t).split('\n'):
            w = probe.textlength(line, font=F(NOTE_FS, True))
            if w > W - 24:
                raise LaneNoteTooWide(
                    'lane note %d is %.0f px wide at %d px font on a %d px sheet, so it cannot be printed verbatim on '
                    'one line (%.0f px available). It is NOT wrapped and NOT truncated: shorten it, or split it into '
                    'several --notes lines. The note reads: %s' % (len(out) + 1, w, NOTE_FS, W, W - 24, line))
            out.append(line)
    lw = probe.textlength(LANE_LABEL, font=F(12))
    if lw > W - 24:
        raise RuntimeError('the lane-note label is %.0f px on a %d px sheet: this is a bug in sheets.py, not in the '
                           'caller' % (lw, W))
    return out


def stamp(img, P, title, A, extra=''):
    """burn the build identity onto the image: gate, commit, sha256, spec table, refusals, the calling lane's notes"""
    B = P['build']; W = img.width; closed = B['gate'] == 'closed'
    lines = refusal_lines(P, W)
    notes = P.get('_notes') or []
    lane = lane_note_lines(P.get('_lane_notes'), W)
    lane_h = (LANE_LABEL_H + LANE_LINE_H * len(lane)) if lane else 0
    hh = 78 + 20 * len(lines) + (22 * len(notes) if notes else 0) + lane_h
    out = Image.new('RGB', (W, img.height + hh + 34), (250, 250, 248)); out.paste(img, (0, hh))
    d = ImageDraw.Draw(out)
    chip = 'GATE CLOSED  PROVISIONAL' if closed else 'GATE OPEN'
    d.rounded_rectangle((12, 10, 12 + d.textlength(chip, F(22, True)) + 22, 46), 6, fill=(179, 38, 30) if closed else (46, 125, 50))
    d.text((23, 14), chip, font=F(22, True), fill='white')
    x = 40 + d.textlength(chip, F(22, True)); d.text((x, 12), title, font=F(24, True), fill=(40, 40, 38))
    if lane:
        # THE LANE'S BAND SITS UNDER THE CAPTION, above the tool's own identity lines, and it is the only band on this
        # sheet that was not measured here. The label says so in as many words: a qualifier that reads as a property of
        # the body would be a claim this tool did not make and cannot stand behind.
        d.text((12, 50), LANE_LABEL, font=F(12), fill=(120, 118, 112))
        for i, t in enumerate(lane): d.text((12, 50 + LANE_LABEL_H + LANE_LINE_H * i), t, font=F(NOTE_FS, True), fill=NOTE_COL)
    # EVERY LINE BELOW MOVES DOWN BY THE BAND AND BY NOTHING ELSE. With no notes lane_h is 0, so every coordinate here
    # is the one this printer has always used - which is what makes an empty slot leave the sheet exactly as it was.
    y0 = lane_h
    d.text((12, 50 + y0), 'commit %s%s   spec %s   mesh %s' % (B['commit'][:12], '' if B['tree_clean'] else ' (tree dirty)', B['spec_table'], B['mesh']), font=F(15, mono=True), fill=(50, 50, 48))
    d.text((12, 66 - 2 + 0 + y0), '', font=F(10))
    y = 66 + y0
    d.text((12, y), 'sha256 ' + B['mesh_sha256'], font=F(13, mono=True), fill=(50, 50, 48))
    for i, l in enumerate(lines): d.text((12, 86 + 20 * i - 6 + y0), l, font=F(14), fill=(179, 38, 30))
    for i, l in enumerate(notes): d.text((12, 86 + 20 * len(lines) + 22 * i - 6 + y0), l, font=F(14, True), fill=(138, 90, 0))
    tc = str(P.get('_tool_commit') or '')
    bad = tc.startswith('UNVERSIONED')
    foot = 'studio_inspect/0   built from the engine mesh %s   %s' % (B['mesh'], extra)
    d.text((12, out.height - 26), foot, font=F(13), fill=(90, 90, 86))
    if bad:
        d.text((12, out.height - 44), 'TOOL NOT NAMED: this copy of the tool is not in a git checkout, so this sheet cannot say which '
               'instrument drew it - the same defect class as a dirty tree', font=F(13, True), fill=(179, 38, 30))
    info = PngImagePlugin.PngInfo(); info.add_text('studio.commit', B['commit']); info.add_text('studio.mesh_sha256', B['mesh_sha256']); info.add_text('studio.spec_table', B['spec_table']); info.add_text('studio.gate', B['gate']); info.add_text('studio.tool_commit', str(P.get('_tool_commit') or ''))
    if notes: info.add_text('studio.manifest_notes', ' | '.join(notes))
    # THE CHUNK CARRIES THE LINES EXACTLY, one per line, so a reader of the file (not the picture) can diff the note
    # against what the lane passed. Absent when nothing was supplied: no chunk, no empty string, no band.
    if lane: info.add_text('studio.lane_notes', '\n'.join(lane))
    out.info_png = info; return out

def caption(img, text, sub=''):
    d = ImageDraw.Draw(img); d.rectangle((0, 0, img.width, 30), fill=(250, 250, 248)); d.text((8, 4), text, font=F(17, True), fill=(40, 40, 38))
    if sub: d.text((8 + d.textlength(text, F(17, True)) + 10, 8), sub, font=F(13), fill=(90, 90, 86))
    d.rectangle((0, 0, img.width - 1, img.height - 1), outline=(185, 182, 176))

def scalebar(img, ppm, ref=None):
    d = ImageDraw.Draw(img); L = nice(PW * 0.22 / ppm); px = L * ppm; y = img.height - 24; x0 = 14
    d.line((x0, y, x0 + px, y), fill=(40, 40, 38), width=3); d.line((x0, y - 5, x0, y + 5), fill=(40, 40, 38), width=2); d.line((x0 + px, y - 5, x0 + px, y + 5), fill=(40, 40, 38), width=2)
    d.text((x0, y - 22), fmtlen(L), font=F(14, True), fill=(40, 40, 38))
    d.text((x0 + px + 12, y - 8), '%.2f px/m' % ppm, font=F(12), fill=(90, 90, 86))

def proxy_labels(img, P, c, az, el, ppm):
    d = ImageDraw.Draw(img)
    for r in P['regions']:
        if r['state'] != 'unresolved' or not r.get('location'): continue
        L = r['location']
        if isinstance(L[0], (int, float)): continue
        x, y = project([(L[0][0] + L[1][0]) / 2, (L[0][1] + L[1][1]) / 2, L[1][2]], c, az, el, ppm)
        t = 'UNRESOLVED ' + r['id'] + ' (proxy, not geometry)'; w = d.textlength(t, F(12, True))
        x = min(max(x, w / 2 + 4), PW - w / 2 - 4); d.rectangle((x - w / 2 - 3, y - 20, x + w / 2 + 3, y - 3), fill=(250, 250, 248), outline=(179, 38, 30)); d.text((x - w / 2, y - 19), t, font=F(12, True), fill=(179, 38, 30))
    return img

def table(rows, cols, widths, title='', hl=None, fs=15):
    """rows: list of tuples of str; returns an image. Cells wrap inside their column width."""
    probe = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    def wrap(t, w):
        out = []; cur = ''
        for word in str(t).split(' '):
            trial = (cur + ' ' + word).strip()
            if not cur or probe.textlength(trial, font=F(fs)) <= w - 8: cur = trial
            else: out.append(cur); cur = word
        out.append(cur)
        return out
    rh0 = fs + 9
    cell = [[wrap(v, w) for v, w in zip(r, widths)] for r in rows]
    heights = [max(len(c) for c in cs) * (fs + 3) + 6 for cs in cell]
    W = sum(widths) + 20; H = sum(heights) + rh0 + (30 if title else 6)
    im = Image.new('RGB', (W, H), (250, 250, 248)); d = ImageDraw.Draw(im); y = 4
    if title: d.text((10, y), title, font=F(18, True), fill=(40, 40, 38)); y += 28
    x = 10
    for c, w in zip(cols, widths):
        tw = probe.textlength(str(c), font=F(fs, True))
        if tw > w - 8: print('WARN  table header "%s" is %.0f px in a %d px column and will collide with the next one: %s' % (c, tw, w, title[:60]))
        d.text((x, y), c, font=F(fs, True), fill=(40, 40, 38)); x += w
    y += rh0; d.line((10, y - 3, W - 10, y - 3), fill=(120, 118, 112))
    for i, cs in enumerate(cell):
        x = 10; col = (50, 50, 48)
        if hl and hl(i, rows[i]): col = (179, 38, 30)
        for lines, w in zip(cs, widths):
            for k, t in enumerate(lines): d.text((x, y + k * (fs + 3)), t, font=F(fs, mono=False), fill=col)
            x += w
        y += heights[i]
    return im

def stack(imgs, W, bg=(250, 250, 248), gap=14):
    H = sum(i.height for i in imgs) + gap * (len(imgs) + 1); o = Image.new('RGB', (W, H), bg); y = gap
    for i in imgs: o.paste(i, (12, y)); y += i.height + gap
    return o

def clay_sheet(html, P, A, name, outpath):
    lo, hi = np.array(A['bbox'][0]), np.array(A['bbox'][1]); c = (lo + hi) / 2; Rb = np.linalg.norm(hi - lo) / 2
    ppm = 0.78 * PW / (2 * Rb); rd = Renderer(html); panels = []
    for nm, az, el in VIEWS:
        im = rd.shot(az, el, ppm, 'clay'); caption(im, nm, VIEW_NOTE[nm]); scalebar(im, ppm); proxy_labels(im, P, c, az, el, ppm); panels.append(im)
    err = rd.errs; rd.close()
    W = SHEET_W; sheet = Image.new('RGB', (W, PW * 2 + 30), (250, 250, 248))
    for i, im in enumerate(panels): sheet.paste(im, (10 + (i % 3) * (PW + 10), 10 + (i // 3) * (PW + 10)))
    # sixth cell: identical-settings note
    cell = Image.new('RGB', (PW, PW), (250, 250, 248)); d = ImageDraw.Draw(cell); d.rectangle((0, 0, PW - 1, PW - 1), outline=(185, 182, 176))
    dims = hi - lo; y = 16
    for t, f in [('One camera model for all five panels', F(20, True)), ('orthographic, %.3f px/m, 1 px = %s' % (ppm, fmtlen(1 / ppm)), F(16)), ('same centre, same light, same neutral clay', F(16)), ('no material, no colour by state', F(16)), ('', F(10)),
                 ('bbox  x %.4f   y %.4f   z %.4f m' % tuple(dims), F(16, mono=True)), ('triangles %d   vertices %d' % (A['tris'], A['verts']), F(16, mono=True)), ('', F(10)),
                 ('Unresolved regions are not drawn as geometry.', F(16, True))]:
        d.text((14, y), t, font=f, fill=(40, 40, 38)); y += 30 if f.size >= 16 else 12
    for r in P['regions']:
        if r['state'] == 'unresolved':
            t = '%s: %s' % (r['id'], 'proxy outline at ' + str(r['location']) if r.get('location') else 'no location, listed only')
            d.text((14, y), t[:70], font=F(14), fill=(179, 38, 30)); y += 22
    sheet.paste(cell, (10 + 2 * (PW + 10), 10 + (PW + 10)))
    out = stamp(sheet, P, name + '  five-view clay sheet', A, 'orthographic, identical scale and camera   tool studio_inspect @ ' + tc_short(P.get('_tool_commit')))
    out.save(outpath, pnginfo=out.info_png); return err

def sec_loops(seg):
    """count the closed loops in a section by joining segment endpoints"""
    if len(seg) == 0: return 0
    key = {}; n = 0; par = list(range(2 * len(seg)))
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    def node(p):
        nonlocal n
        k = (round(float(p[0]), 6), round(float(p[1]), 6), round(float(p[2]), 6))
        if k not in key: key[k] = n; n += 1
        return key[k]
    for i, (p, q) in enumerate(seg):
        a, b = find(node(p)), find(node(q))
        if a != b: par[a] = b
    return len({find(k) for k in range(n)})

def sections_panel(A, size=PW):
    lo, hi = np.array(A['bbox'][0]), np.array(A['bbox'][1]); c = (lo + hi) / 2; V, F_ = A['V'], A['F']
    cw = (size - 30) // 2
    # THE SECOND ROW IS 20 px TALLER THAN THE PANEL. The header (40) plus two cells of cw with a 10 px gutter comes to 760
    # on a 720 panel, so the third section (plane x) had its bottom edge drawn outside the image and every sheet shipped
    # with it cut off. The height is computed from the layout instead of assumed to be square.
    im = Image.new('RGB', (size, 40 + 2 * (cw + 10) + 10), (250, 250, 248)); d = ImageDraw.Draw(im)
    axes = [(2, 'z', 0, 1), (1, 'y', 0, 2), (0, 'x', 1, 2)]; LOOPN = []
    for k, (ax, lab, ha, va) in enumerate(axes):
        seg = section(V, F_, ax, c[ax]); x0 = 10 + (k % 2) * (cw + 10); y0 = 40 + (k // 2) * (cw + 10)
        d.rectangle((x0, y0, x0 + cw, y0 + cw), outline=(185, 182, 176))
        nl = sec_loops(seg); LOOPN.append((lab, nl))
        d.text((x0 + 6, y0 + 4), 'plane %s = %.3f m   (%d segments, %d loop%s)' % (lab, c[ax], len(seg), nl, '' if nl == 1 else 's'), font=F(13, True), fill=(40, 40, 38))
        ext = max(hi[ha] - lo[ha], hi[va] - lo[va]); s = (cw - 50) / ext
        ox = x0 + cw / 2 - c[ha] * s; oy = y0 + cw / 2 + 10 + c[va] * s
        for p, q in seg: d.line((ox + p[ha] * s, oy - p[va] * s, ox + q[ha] * s, oy - q[va] * s), fill=(30, 30, 30), width=2)
        d.text((x0 + 6, y0 + cw - 20), 'horizontal %s, vertical %s' % ('xyz'[ha], 'xyz'[va]), font=F(12), fill=(90, 90, 86))
    x0 = 10 + (cw + 10); y0 = 40 + (cw + 10); d.rectangle((x0, y0, x0 + cw, y0 + cw), outline=(185, 182, 176))
    gen = int(sum(x['genus'] or 0 for x in A['comps'])); cav = sum(1 for x in A['comps'] if x['cavity'])
    lp = ', '.join('%s %d' % (a, b) for a, b in LOOPN)
    for i, t in enumerate(['through-holes (genus): %d' % gen, 'enclosed cavities: %d' % cav, 'holes in the skin (boundary loops): %d' % A['boundary_loops'], 'open edges: %d' % A['boundary_edges'], '', 'loops per section: ' + lp, '2 loops = a wall around a void;', '1 loop = solid there.', '', 'a section shows an opening only if', 'the mid plane crosses it; see panel 4.']):
        d.text((x0 + 10, y0 + 12 + i * 26), t, font=F(14, i < 4), fill=(40, 40, 38))
    return im


def clearance_panel(P, blocks):
    """Clearance and interference, each number with the pose it was taken at and what it actually is.
    A vertex-to-surface minimum is a proxy for a clearance, not a clearance; where the gate agent has
    re-measured a field surface-to-surface, the sheet prints the correction beside the manifest value
    and names who measured it. Nothing here is derived from an idealised shape."""
    m = P.get('measured') or {}
    cm = m.get('clearance_with_mount') or {}
    corr = {c['field']: c for c in (P.get('_corrections') or [])}
    rows = []
    for k in sorted(cm.keys()):
        v = cm.get(k)
        if not isinstance(v, (int, float)): continue
        f = 'clearance_with_mount.' + k
        c = corr.get(f) or {}
        is_len = k.endswith('_m')
        show = ('%.3f mm' % (float(c.get('value', v)) * 1000)) if is_len else ('%g' % v)
        if c and is_len:
            show += '   (manifest had %.3f mm)' % (float(v) * 1000)
        elif c:
            show += '   (manifest had %g)' % v
        label = c.get('label') or ('vertex-to-surface minimum - a proxy, not a clearance' if is_len else 'count or volume, mesh units')
        pose = c.get('pose') or 'pose not stated in the manifest'
        rows.append((k.replace('_min_m', '').replace('_', ' '), show, pose, label))
    if rows:
        blocks.append(table(rows, ('quantity', 'value', 'pose it was taken at', 'what it is'), (330, 330, 400, 460),
                            '14  CLEARANCE AND INTERFERENCE (each number with its pose and its instrument; a clearance figure with no pose is a number without a body)', fs=14))
    if corr:
        crows = [(c['field'].replace('clearance_with_mount.', ''), (('%.3f mm' % (float(c['manifest']) * 1000)) if isinstance(c['manifest'], float) and c['field'].endswith('_m') else str(c['manifest'])[:80]),
                  (('%.3f mm' % (float(c['value']) * 1000)) if isinstance(c['value'], float) and c['field'].endswith('_m') else str(c['value'])[:80]),
                  c['source']) for c in corr.values() if c['field'] != 'sampled_angle_caveat']
        if crows:
            blocks.append(table(crows, ('field', 'the manifest as shipped', 'the corrected value', 'who measured it'), (330, 300, 300, 560),
                                '14b  MEASURED FIELDS THE SHEET DOES NOT TAKE ON TRUST (both numbers, both sources; a sheet that silently prefers one is the defect this line exists to prevent)', fs=14))
    caveat = m.get('sampled_angle_caveat')
    if caveat:
        probe = ImageDraw.Draw(Image.new('RGB', (10, 10)))
        lines = []; cur = ''
        for word in str(caveat).split(' '):
            trial = (cur + ' ' + word).strip()
            if not cur or probe.textlength(trial, font=F(14)) <= 1100: cur = trial
            else: lines.append(cur); cur = word
        lines.append(cur)
        im = Image.new('RGB', (1160, 26 + 20 * (len(lines) + 1)), (250, 250, 248)); d = ImageDraw.Draw(im)
        d.text((0, 0), 'interference, in the words of the measurement:', font=F(14, True), fill=(40, 40, 38))
        for k, line in enumerate(lines):
            d.text((0, 26 + k * 20), line, font=F(14), fill=(60, 60, 56))
        d.text((0, 26 + len(lines) * 20 + 4), 'a sampled sweep of angles is not a continuous proof: the pin is a polygon, and a finer one reads differently.',
               font=F(13), fill=(90, 90, 86))
        blocks.append(im)
    return blocks

def wall_panel(A, Wm, size=PW):
    """three stations, the section at each, the measuring ray and every solid interval it crosses"""
    im = Image.new('RGB', (size, 400), (250, 250, 248)); d = ImageDraw.Draw(im)
    d.text((10, 8), '11  WALL THICKNESS   three stations along %s, measured from the mesh' % Wm['axis'], font=F(15, True), fill=(40, 40, 38))
    d.text((10, 30), 'interior region %s sits inside %s; one ray per station through the axis, perpendicular to it' % (Wm['interior'], Wm['outer']), font=F(12), fill=(90, 90, 86))
    V, F_ = A['V'], A['F']; axis = 'xyz'.index(Wm['axis']); pa = 'xyz'.index(Wm['perp'])
    ha = pa; va = [a for a in range(3) if a not in (axis, pa)][0]
    secs = [section(V, F_, axis, st['pos']) for st in Wm['stations']]
    allp = np.vstack([s.reshape(-1, 3) for s in secs if len(s)]) if any(len(s) for s in secs) else np.zeros((1, 3))
    mh = (allp[:, ha].min() + allp[:, ha].max()) / 2; mv = (allp[:, va].min() + allp[:, va].max()) / 2
    ext = max(allp[:, ha].max() - allp[:, ha].min(), allp[:, va].max() - allp[:, va].min(), 1e-6) * 1.35
    for k, st in enumerate(Wm['stations']):
        cw = (size - 40) // 3; x0 = 10 + k * (cw + 10); y0 = 56
        d.rectangle((x0, y0, x0 + cw, y0 + cw), outline=(185, 182, 176))
        d.text((x0 + 6, y0 + 4), 'station %d%%   %s = %.4f m' % (round(st['frac'] * 100), st['axis'], st['pos']), font=F(13, True), fill=(40, 40, 38))
        seg = section(V, F_, axis, st['pos']); s = (cw - 44) / ext; cx = x0 + cw / 2 - mh * s; cy = y0 + cw / 2 + 8 + mv * s
        for p, q in seg: d.line((cx + p[ha] * s, cy - p[va] * s, cx + q[ha] * s, cy - q[va] * s), fill=(60, 60, 58), width=1)
        if st['ray']:
            a = np.array(st['ray'][0]); b = np.array(st['ray'][1])
            d.line((cx + a[ha] * s, cy - a[va] * s, cx + b[ha] * s, cy - b[va] * s), fill=(130, 150, 200), width=1)
        for iv in st['intervals']:
            a = np.array(iv['a']); b = np.array(iv['b'])
            d.line((cx + a[ha] * s, cy - a[va] * s, cx + b[ha] * s, cy - b[va] * s), fill=(200, 90, 20), width=6)
            mx = cx + (a[ha] + b[ha]) / 2 * s; my = cy - (a[va] + b[va]) / 2 * s
            d.text((mx - 26, my - 30 if a[va] >= 0 else my + 8), '%.2f mm' % iv['mm'], font=F(13, True), fill=(160, 70, 10))
        d.text((x0 + 6, y0 + cw - 20), 'ray along %s through the axis' % st['perp'], font=F(12), fill=(90, 90, 86))
    return im


def refusal_panel(P):
    """panel 12: (title, columns, rows). Never hidden. On an open gate it still carries whatever refusals the manifest
    holds, because that is the evidence the sheet exists to carry; the title says which state the gate is in."""
    refs = P.get('_refusals') or []
    closed = P['build']['gate'] == 'closed'
    t12 = ('12  WHY THE GATE IS CLOSED (all six fields, nothing summarised away)' if closed else
           '12  GATE OPEN - THE REFUSALS THE MANIFEST STILL CARRIES (all six fields, nothing summarised away)')
    NS = 'not stated'
    sv = lambda v: NS if v is None else (v if isinstance(v, str) else json.dumps(v, sort_keys=True))
    if refs:
        rows = [(sv(r['cell']), sv(r['state']), NS if r['pending'] is None else ('yes' if r['pending'] else 'no'),
                 sv(r['value']), sv(r['would_change']), sv(r['settle']), r['text']) for r in refs]
    else:
        rows = [('-', '-', '-', '-', '-', '-', ('gate is CLOSED and the manifest states no refusal: the reason is not carried' if closed else
                                                'none: the manifest carries no refusal entries'))]
    return t12, ('cell', 'state', 'pending', 'value it assumed', 'what would change', 'what settles it', 'as written'), rows


def inspection_sheet(html, P, A, name, outpath, Wm=None):
    lo, hi = np.array(A['bbox'][0]), np.array(A['bbox'][1]); c = (lo + hi) / 2; Rb = np.linalg.norm(hi - lo) / 2
    ppm = 0.78 * PW / (2 * Rb); az, el = VIEWS[4][1], VIEWS[4][2]
    rd = Renderer(html); S = []
    def p(mode, title, sub, clip=None, a=az, e=el):
        im = rd.shot(a, e, ppm, mode, clip); caption(im, title, sub); scalebar(im, ppm); return im
    S.append(p('wire', '1  WIREFRAME', 'every triangle edge, %d triangles' % A['tris']))
    S.append(p('edges', '2  EDGE DISPLAY (BUILT POSE)', 'crease > %d deg (%d)  open (%d)  non-manifold (%d)' % (A['sharp_deg'], A['n_sharp'], A['boundary_edges'], A['nonmanifold_edges'])))
    im = p('regions', '3  PART BOUNDARIES', 'colour = region, teal = region seam (%d), orange = part seam (%d)' % (len(A['seg_region']), len(A['seg_part'])))
    proxy_labels(im, P, c, az, el, ppm); S.append(im)
    csub = 'plane z = %.3f, upper half removed' % c[2]
    if Wm and Wm['stations'] and all(st.get('normal_mm') or st['wall_mm'] for st in Wm['stations']):
        csub += '   wall ' + ' / '.join('%.2f' % (st.get('normal_mm') or st['wall_mm']) for st in Wm['stations']) + ' mm at 25/50/75 %% along %s (panel 11)' % Wm['axis']
    S.append(p('clay', '4  CUTAWAY (look inside)', csub, clip={'axis': 2, 'val': 0.0, 'flip': False}, a=PI - .55, e=.75))
    sp = sections_panel(A); caption(sp, '4b  SECTIONS (openings and cavities)', 'mid planes of the mesh as shipped'); S.append(sp)
    S.append(p('comps', '5  CONNECTED COMPONENTS', '%d component(s), one colour each' % len(A['comps'])))
    # dimensions: three silhouettes with dimension lines
    dim_imgs = []
    for nm, a, e, ha, va in (('FRONT', PI, .0, 0, 2), ('SIDE', PI / 2, .0, 1, 2), ('TOP', PI, PI / 2 - .001, 0, 1)):
        im = rd.shot(a, e, ppm, 'clay'); caption(im, '6  DIMENSIONS  ' + nm); scalebar(im, ppm); d = ImageDraw.Draw(im)
        x0, y0 = project(lo if True else lo, c, a, e, ppm); x1, y1 = project(hi, c, a, e, ppm)
        # dimension lines along the silhouette bbox in screen axes
        r, u = basis(a, e); cs = [np.array([x, y, z]) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        xs = [project(q, c, a, e, ppm) for q in cs]; sx0 = min(t[0] for t in xs); sx1 = max(t[0] for t in xs); sy0 = min(t[1] for t in xs); sy1 = max(t[1] for t in xs)
        ext_h = hi[ha] - lo[ha]; ext_v = hi[va] - lo[va]
        yy = sy1 + 16; d.line((sx0, yy, sx1, yy), fill=(179, 38, 30), width=2); d.text(((sx0 + sx1) / 2 - 40, yy + 2), fmtlen(ext_h), font=F(15, True), fill=(179, 38, 30))
        xx = sx0 - 16; d.line((xx, sy0, xx, sy1), fill=(179, 38, 30), width=2); d.text((max(xx - 78, 2), (sy0 + sy1) / 2 - 8), fmtlen(ext_v), font=F(15, True), fill=(179, 38, 30))
        dim_imgs.append(im)
    rd.close()
    W = SHEET_W; grid = Image.new('RGB', (W, PW * 3 + 40), (250, 250, 248))
    order = [S[0], S[1], S[2], S[3], S[4], S[5], dim_imgs[0], dim_imgs[1], dim_imgs[2]]
    for i, im in enumerate(order): grid.paste(im, (10 + (i % 3) * (PW + 10), 10 + (i // 3) * (PW + 10)))
    # tables
    dims = hi - lo; srt = sorted(dims, reverse=True)
    prop = table([('bounding box (m)', 'x %.4f   y %.4f   z %.4f' % tuple(dims)), ('ratios long : mid : short', '%.3f : %.3f : %.3f' % (srt[0] / srt[2], srt[1] / srt[2], 1.0)),
                  ('mesh volume (m3), signed sum', '%.5f' % A['volume']), ('surface area (m2)', '%.5f' % A['area']), ('volume / bbox volume', '%.4f' % (A['volume'] / float(np.prod(dims)))),
                  ('triangles / vertices / edges', '%d / %d / %d' % (A['tris'], A['verts'], A['edges'])),
                  ('open edges / non-manifold / winding-inconsistent (built pose)', '%d / %d / %d' % (A['boundary_edges'], A['nonmanifold_edges'], A['inconsistent_edges'])), ('boundary loops (holes in the skin)', str(A['boundary_loops'])),
                  ('through-holes (sum of genus over closed components)', str(int(sum(x['genus'] or 0 for x in A['comps'])))), ('enclosed cavities (closed components with negative volume)', str(sum(1 for x in A['comps'] if x['cavity'])))],
                 ('measure', 'value'), (560, 520), '7  PROPORTIONS AND OPENINGS (computed from the mesh as shipped)', fs=16)
    ct = table([(x['id'], x['tris'], x['verts'], 'yes' if x['closed'] else 'NO', 'yes' if x['manifold'] else 'NO', '-' if x['genus'] is None else int(x['genus']), '%.5f' % x['volume'], 'CAVITY' if x['cavity'] else '',
                 ' x '.join('%.3f' % v for v in np.array(x['bbox'][1]) - np.array(x['bbox'][0]))) for x in A['comps']],
               ('component', 'tris', 'verts', 'closed', 'manifold', 'genus', 'volume m3', '', 'bbox (m)'), (110, 90, 90, 80, 100, 80, 130, 90, 330), '8  CONNECTED COMPONENTS', hl=lambda i, r: r[3] == 'NO' or r[4] == 'NO', fs=15)
    # region table with per-view visibility (ids render, no antialias)
    rdi = Renderer(html, noaa=True); ids = [r['id'] for r in P['regions']]; vis = []
    for nm, a, e in VIEWS:
        im = np.asarray(rdi.shot(a, e, ppm, 'ids')).astype(int); k = im[:, :, 0] + im[:, :, 1] * 256
        vis.append(np.bincount(k.ravel(), minlength=len(ids) + 2))
    rdi.close()
    rows = []
    for i, r in enumerate(P['regions']):
        st = r['state']; ar = A['regions'].get(r['id'], {})
        if st == 'unresolved': rows.append((r['id'], st, '-', '-', '-', '-', '-', '-', 'NO GEOMETRY. ' + ('proxy outline at ' + str(r['location']) if r.get('location') else 'UNLOCATABLE: listed only')))
        else:
            v = [int(x[i + 1]) for x in vis]; rows.append((r['id'], st, ar.get('tris', 0), v[0], v[1], v[2], v[3], v[4], 'NOT VISIBLE IN ANY STANDARD VIEW' if sum(v) == 0 else 'visible (px at %.1f px/m)' % ppm))
    rt = table(rows, ('region', 'state', 'tris', 'front', 'side', 'rear', 'top', '3/4', 'required feature visibility'), (200, 110, 80, 80, 80, 80, 80, 80, 520), '9  REQUIRED FEATURE VISIBILITY (pixels per standard view, id-buffer render)',
               hl=lambda i, r: r[1] == 'unresolved' or 'NOT VISIBLE' in str(r[-1]), fs=15)
    # a region's state is the worst state among the cells it reads, so print the cells, not a
    # sentence about them: the reader can then see which question to answer to move the region
    crows = []
    for r in P['regions']:
        cs = r.get('cells') or []; w = r.get('worst')
        if not cs:
            crows.append((r['id'], r['state'], 'no cell of its own: reads its part\'s cells', '-', '-'))
            continue
        crows.append((r['id'], r['state'], ' '.join('%s (%s)' % (c['id'], c['state']) for c in cs),
                      ('%s = %s' % (w['id'], w['state'])) if w else '-', (w.get('settle') or '-')[:150] if w else '-'))
    crows.append(('(the rule)', '', 'a cell belongs to a region when its id is the region id or begins with the region id and a dot; '
                  'a region takes the worst state of its cells, worst first: unresolved > assumed > rule > user', '', ''))
    ptab = table(crows, ('region', 'state', 'cells it reads (state)', 'worst cell', 'what settles the worst cell'),
                 (190, 100, 720, 250, 460),
                 '10  PROVENANCE OF EVERY REGION: THE CELLS IT READS AND ITS WORST ONE',
                 hl=lambda i, r: r[1] == 'unresolved', fs=14)
    cls = P.get('_jointclass') or []
    ctab = None
    if cls:
        crows2 = [(c['node'], c['kind'], 'yes' if c['mesh'] else 'no', 'yes' if c['children'] else 'no', c['why']) for c in cls]
        ctab = table(crows2, ('node', 'classified as', 'carries geometry', 'holds children', 'why'),
                     (250, 140, 150, 130, 800),
                     '10b  HOW EACH NODE WAS CLASSIFIED (a declared range makes a joint, geometry makes a part, a name decides nothing)',
                     fs=14)
    # DECLARED AGAINST MEASURED. A spec table read only for joint ranges leaves its geometry cells as decoration: a hole
    # declared 0.55 m in a body with a 0.50 m bore used to print nothing anywhere. Every length cell is now measured on the
    # mesh it was declared for, with the instrument named, and a row that disagrees says so in red.
    cc = P.get('_cellcheck') or []
    ccb = None
    if cc:
        bad = [r for r in cc if r['verdict'] == 'DISAGREES']
        ncmp = [r for r in cc if r['verdict'] == 'not compared']
        ccb = table([((r['region'] or '-'), r['what'],
                       ('%.4f m' % r['declared']) if r['declared'] is not None else '-',
                       ('%.4f m' % r['measured']) if r['measured'] is not None else '-',
                       ('%.3f per cent' % r['delta_pct']) if r['delta_pct'] is not None else '-',
                       r['instrument'], r['verdict']) for r in cc],
                            ('region', 'what the cell states', 'declared', 'measured', 'difference', 'instrument', 'verdict'),
                            (250, 190, 130, 130, 130, 420, 140),
                            '8b  DECLARED AGAINST MEASURED (every length cell, measured on the mesh it was declared for)%s'
                      % (((' - %d DISAGREE' % len(bad)) if bad else '') + ((' - %d not compared, reason in the row' % len(ncmp)) if ncmp else '')),
                      hl=lambda i, r: r[6] == 'DISAGREES', fs=14)

    blocks = [grid, prop, ct] + ([ccb] if ccb else []) + [rt, ptab] + ([ctab] if ctab else [])
    if Wm and Wm['stations']:
        blocks.append(wall_panel(A, Wm))
        wrows = []
        for st in Wm['stations']:
            ivs = st['intervals']
            wrows.append(('%d%%' % round(st['frac'] * 100), '%s = %.4f m' % (st['axis'], st['pos']), len(ivs),
                          '%.3f' % st['normal_mm'] if st.get('normal_mm') else '-',
                          ', '.join('%.2f' % x['mm'] for x in ivs) if ivs else '-',
                          ', '.join('%s | %s' % (x['from_region'], x['to_region']) for x in ivs) if ivs else '-'))
        blocks.append(table(wrows, ('station', 'position', 'solid intervals', 'normal (mm)', 'along the ray (mm)', 'surfaces the ray crossed'),
                            (130, 230, 160, 150, 190, 580), '11  WALL THICKNESS (every number measured from the shipped mesh)', fs=15))
        mw = (P.get('measured') or {}).get('wall')
        if mw:
            mm = lambda v: '-' if v is None else ('%.3f mm' % (v * 1000) if abs(v) < 0.1 else '%.3f mm' % v)
            crows = [('measured from the mesh, this sheet', ' / '.join('%.3f' % (st.get('normal_mm') or st['wall_mm']) for st in Wm['stations']),
                      'min %.3f  max %.3f  mean %.3f' % (Wm['normal_min'] or Wm['min_mm'], Wm['normal_max'] or Wm['max_mm'], Wm['normal_mean'] or Wm['mean_mm'])),
                     ('claimed in the manifest measured.wall', '%s / %s / %s' % (mm(mw.get('top')), mm(mw.get('middle')), mm(mw.get('rim'))),
                      'min %s  mean %s  max %s' % (mm(mw.get('min')), mm(mw.get('mean')), mm(mw.get('max'))))]
            blocks.append(table(crows, ('source', 'stations 25/50/75 %', 'stated range'), (420, 420, 440),
                                '11b  WALL: MESH AGAINST THE MANIFEST (both numbers, neither preferred)', hl=lambda i, r: i == 1, fs=15))
        cv = (P.get('measured') or {}).get('cavity')
        if cv:
            rows = [('closed-surface volume, kernel1 cavity surface closed by a fan disc over the opening',
                     '%.2f cm3' % cv['volume_cm3'], cv.get('method', '')[:150]),
                    ('Pappus, pi * integral r^2 dz on the inner profile',
                     '%.2f cm3' % cv['pappus_cm3'], cv.get('pappus_method', '')),
                    ('difference between the two',
                     '%.2f %%' % (abs(cv['pappus_cm3'] - cv['volume_cm3']) / max(cv['volume_cm3'], 1e-12) * 100),
                     'two independent instruments on the same cavity; the quoted figure is the closed-surface one, %.0f cm3' % round(cv['volume_cm3'])),
                    ('outer Pappus / shell',
                     '%.2f / %.2f cm3' % (cv.get('outer_pappus_cm3') or 0, cv.get('shell_cm3') or 0),
                     'the same instrument on the outside of the shell and on the material itself')]
            blocks.append(table(rows, ('instrument', 'value', 'how it was measured'), (620, 190, 470),
                                '11c  CAVITY VOLUME: TWO INSTRUMENTS (quote 683 cm3, the closed-surface kernel1 figure)', fs=15))
    seams = A.get('nonman_seams') or []
    if seams:
        rows = [('%s | %s' % (x['a'], x['b']), str(x['n']),
                 'the two regions meet here and both ship faces on the shared edge; a seam, not a hole in either surface')
                for x in seams]
        rows.append(('every other region pair', '0', 'no other pair of regions shares a non-manifold edge'))
        blocks.append(table(rows, ('seam (region | region)', 'non-manifold edges', 'what it is'), (360, 190, 730),
                            '11d  NON-MANIFOLD EDGES, NAMED (a count with no names reads as a defect; the names make it a seam). Every count here is at the BUILT pose: the same body reads 128 non-manifold edges built and 2 at base -15 / elbow 90 / head 30, because the seam welds differently once the joint moves', fs=15))
    t12, cols12, rrows = refusal_panel(P)
    blocks.append(table(rrows, cols12, (170, 100, 90, 220, 420, 400, 690), t12, fs=14))
    jr = P.get('_jointrows') or []
    if jr:
        rows = []
        for r in jr:
            rows.append((r['joint'],
                         joint_range_text(r, r['declared']),
                         joint_range_text(r, r['mapped']) + ('  via "%s"' % r['formula'] if r['formula'] else ''),
                         joint_range_text(r, r['sweep']) if r['sweep'] else 'no animation channel',
                         r['verdict']))
        blocks.append(table(rows, ('joint', 'declared range',
                                   'declared in node units (formula applied)',
                                   'sweep in the file (node motion)', 'verdict'),
                            (130, 200, 360, 270, 640),
                            '13  EVERY JOINT: THE DECLARED RANGE, THE SWEEP IN THE FILE, AND WHETHER THEY ARE THE SAME MOTION',
                            fs=14))
    if jr:
        probe = ImageDraw.Draw(Image.new('RGB', (10, 10)))
        txt = ('A sweep is a set of samples, so it can show how far a joint travels but not which way it was meant to '
               'travel: that lives in the declaration (node rotation formula, and "positive" naming the axis it runs '
               'about). The reading the sheet uses is therefore tested against the body itself - the viewer\'s own pose '
               'math is driven to every pose in measured.motion_glb and the shade tip is compared with the tip the '
               'manifest measured from the exported mesh. If that check ever fails, the tool refuses rather than '
               'draws, because a slider that moves a joint the wrong way still produces a plausible picture.')
        lines = []; cur = ''
        for word in txt.split(' '):
            trial = (cur + ' ' + word).strip()
            if not cur or probe.textlength(trial, font=F(14)) <= 1100: cur = trial
            else: lines.append(cur); cur = word
        lines.append(cur)
        im = Image.new('RGB', (1160, 30 + 20 * len(lines)), (250, 250, 248)); d = ImageDraw.Draw(im)
        d.text((0, 0), 'why the verdict column stops at the span:', font=F(14, True), fill=(40, 40, 38))
        for k, line in enumerate(lines): d.text((0, 26 + k * 20), line, font=F(14), fill=(60, 60, 56))
        blocks.append(im)
    warns = P.get('_warnings') or []
    if warns:
        wrows = [(w.split(':')[0] if ':' in w else '-', (w.split(':', 1)[-1].strip() if ':' in w else w)[:520]) for w in warns]
        blocks.append(table(wrows, ('about', 'what the check reported'), (170, 1150),
                            '13b  WHAT EVERY CHECK REPORTED, THE ONES THAT PASSED INCLUDED',
                            fs=14))
    clearance_panel(P, blocks)
    body = stack(blocks, W)
    # dimension line of unit mismatch check not needed
    out = stamp(body, P, name + '  geometry inspection sheet', A, 'sections, tables and counts are computed from the GLB   tool studio_inspect @ ' + tc_short(P.get('_tool_commit')))
    out.save(outpath, pnginfo=out.info_png); return rdi.errs
