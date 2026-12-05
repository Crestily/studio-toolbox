"""Clay sheet and inspection sheet. Renders come from the SAME viewer page (orthographic, one px/m for every view); text from the analysis."""
import numpy as np, io, math
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
from playwright.sync_api import sync_playwright
from topo import section
FD = '/usr/share/fonts/truetype/dejavu/'
def F(sz, b=False, mono=False):
    return ImageFont.truetype(FD + ('DejaVuSansMono-Bold.ttf' if b else 'DejaVuSansMono.ttf') if mono else FD + ('DejaVuSans-Bold.ttf' if b else 'DejaVuSans.ttf'), sz)
PI = math.pi
VIEWS = [('FRONT', PI, .0), ('SIDE', PI / 2, .0), ('REAR', 0.0, .0), ('TOP', PI, PI / 2 - .001), ('THREE-QUARTER', PI - PI / 4, .4)]
VIEW_NOTE = {'FRONT': 'camera on -y, x right, z up', 'SIDE': 'camera on +x, y right, z up', 'REAR': 'camera on +y', 'TOP': 'camera on +z, x right, y up', 'THREE-QUARTER': 'camera on +x -y, 45 deg, 23 deg up'}
PW = 720
STATEC = {'user': (107, 143, 184), 'rule': (115, 168, 110), 'assumed': (219, 163, 64), 'unresolved': (179, 38, 30)}

class Renderer:
    def __init__(self, html, size=PW, noaa=False):
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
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

def stamp(img, P, title, A, extra=''):
    """burn the build identity onto the image: gate, commit, sha256, spec table, refusals"""
    B = P['build']; W = img.width; closed = B['gate'] == 'closed'
    lines = []
    if closed:
        for r in B.get('gate_refusal', []): lines.append(r)
    hh = 78 + 20 * len(lines)
    out = Image.new('RGB', (W, img.height + hh + 34), (250, 250, 248)); out.paste(img, (0, hh))
    d = ImageDraw.Draw(out)
    chip = 'GATE CLOSED  PROVISIONAL' if closed else 'GATE OPEN'
    d.rounded_rectangle((12, 10, 12 + d.textlength(chip, F(22, True)) + 22, 46), 6, fill=(179, 38, 30) if closed else (46, 125, 50))
    d.text((23, 14), chip, font=F(22, True), fill='white')
    x = 40 + d.textlength(chip, F(22, True)); d.text((x, 12), title, font=F(24, True), fill=(40, 40, 38))
    d.text((12, 50), 'commit %s%s   spec %s   mesh %s' % (B['commit'][:12], '' if B['tree_clean'] else ' (tree dirty)', B['spec_table'], B['mesh']), font=F(15, mono=True), fill=(50, 50, 48))
    d.text((12, 66 - 2 + 0), '', font=F(10))
    y = 66
    d.text((12, y), 'sha256 ' + B['mesh_sha256'], font=F(13, mono=True), fill=(50, 50, 48))
    for i, l in enumerate(lines): d.text((12, 86 + 20 * i - 6), 'refusal: ' + l, font=F(14), fill=(179, 38, 30))
    d.text((12, out.height - 26), 'studio_inspect/0   built from the engine mesh %s   %s' % (B['mesh'], extra), font=F(13), fill=(90, 90, 86))
    info = PngImagePlugin.PngInfo(); info.add_text('studio.commit', B['commit']); info.add_text('studio.mesh_sha256', B['mesh_sha256']); info.add_text('studio.spec_table', B['spec_table']); info.add_text('studio.gate', B['gate'])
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
    """rows: list of tuples of str; returns an image"""
    rh = fs + 9; W = sum(widths) + 20; H = rh * (len(rows) + 2) + (30 if title else 6)
    im = Image.new('RGB', (W, H), (250, 250, 248)); d = ImageDraw.Draw(im); y = 4
    if title: d.text((10, y), title, font=F(18, True), fill=(40, 40, 38)); y += 28
    x = 10
    for c, w in zip(cols, widths): d.text((x, y), c, font=F(fs, True), fill=(40, 40, 38)); x += w
    y += rh; d.line((10, y - 3, W - 10, y - 3), fill=(120, 118, 112))
    for i, r in enumerate(rows):
        x = 10; col = (50, 50, 48)
        if hl and hl(i, r): col = (179, 38, 30)
        for v, w in zip(r, widths): d.text((x, y), str(v), font=F(fs, mono=False), fill=col); x += w
        y += rh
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
    W = PW * 3 + 40; sheet = Image.new('RGB', (W, PW * 2 + 30), (250, 250, 248))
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
    out = stamp(sheet, P, name + '  five-view clay sheet', A, 'orthographic, identical scale and camera')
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
    im = Image.new('RGB', (size, size), (250, 250, 248)); d = ImageDraw.Draw(im); cw = (size - 30) // 2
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

def inspection_sheet(html, P, A, name, outpath):
    lo, hi = np.array(A['bbox'][0]), np.array(A['bbox'][1]); c = (lo + hi) / 2; Rb = np.linalg.norm(hi - lo) / 2
    ppm = 0.78 * PW / (2 * Rb); az, el = VIEWS[4][1], VIEWS[4][2]
    rd = Renderer(html); S = []
    def p(mode, title, sub, clip=None, a=az, e=el):
        im = rd.shot(a, e, ppm, mode, clip); caption(im, title, sub); scalebar(im, ppm); return im
    S.append(p('wire', '1  WIREFRAME', 'every triangle edge, %d triangles' % A['tris']))
    S.append(p('edges', '2  EDGE DISPLAY', 'dark: crease > %d deg (%d)  red: open (%d)  magenta: non-manifold (%d)' % (A['sharp_deg'], A['n_sharp'], A['boundary_edges'], A['nonmanifold_edges'])))
    im = p('regions', '3  PART BOUNDARIES', 'colour = region, teal = region seam (%d), orange = part seam (%d)' % (len(A['seg_region']), len(A['seg_part'])))
    proxy_labels(im, P, c, az, el, ppm); S.append(im)
    S.append(p('clay', '4  CUTAWAY (look inside)', 'plane z = %.3f, upper half removed' % c[2], clip={'axis': 2, 'val': 0.0, 'flip': False}, a=PI - .55, e=.75))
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
    W = PW * 3 + 40; grid = Image.new('RGB', (W, PW * 3 + 40), (250, 250, 248))
    order = [S[0], S[1], S[2], S[3], S[4], S[5], dim_imgs[0], dim_imgs[1], dim_imgs[2]]
    for i, im in enumerate(order): grid.paste(im, (10 + (i % 3) * (PW + 10), 10 + (i // 3) * (PW + 10)))
    # tables
    dims = hi - lo; srt = sorted(dims, reverse=True)
    prop = table([('bounding box (m)', 'x %.4f   y %.4f   z %.4f' % tuple(dims)), ('ratios long : mid : short', '%.3f : %.3f : %.3f' % (srt[0] / srt[2], srt[1] / srt[2], 1.0)),
                  ('mesh volume (m3), signed sum', '%.5f' % A['volume']), ('surface area (m2)', '%.5f' % A['area']), ('volume / bbox volume', '%.4f' % (A['volume'] / float(np.prod(dims)))),
                  ('triangles / vertices / edges', '%d / %d / %d' % (A['tris'], A['verts'], A['edges'])),
                  ('open edges / non-manifold / winding-inconsistent', '%d / %d / %d' % (A['boundary_edges'], A['nonmanifold_edges'], A['inconsistent_edges'])), ('boundary loops (holes in the skin)', str(A['boundary_loops'])),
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
    ptab = table([(r['id'], r['state'], r.get('rule') or '-', '-' if r.get('confidence') is None else r['confidence'], (r.get('note') or '')[:95]) for r in P['regions']],
                 ('region', 'state', 'rule', 'conf', 'note from the provenance'), (200, 110, 190, 70, 700), '10  PROVENANCE OF EVERY REGION', hl=lambda i, r: r[1] == 'unresolved', fs=14)
    body = stack([grid, prop, ct, rt, ptab], W)
    # dimension line of unit mismatch check not needed
    out = stamp(body, P, name + '  geometry inspection sheet', A, 'sections, tables and counts are computed from the GLB')
    out.save(outpath, pnginfo=out.info_png); return rdi.errs
