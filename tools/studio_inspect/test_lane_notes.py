"""PIN: the sheet's NOTES SLOT - an optional per-invocation qualifier from the calling lane, printed verbatim under the
caption, and byte-for-byte absent when nothing is supplied.

The chair lane owns a qualifier that has to sit beside the hub+arm fillet numbers (surface exact to 0.02 mm, depth not
certified in the last ~5 degrees of the arc, mesh unaffected). The caption is composed inside this tool and the calling
lane had no seam to fill, so the qualifier lived in the manifest and the log while the reader looked at a sheet that did
not carry it. This pin holds the two properties that make the slot worth having:

  1. VERBATIM. The string reaches the file exactly as passed and is drawn on ONE line: not wrapped, not truncated, not
     re-flowed. A line too wide for the sheet is REFUSED by name with its measured width instead of being fitted, because
     a qualifier mangled by the renderer still looks present.
  2. SILENCE IS SILENCE. With no note supplied there is no band, no empty line and no metadata chunk, and the sheet is
     BYTE-FOR-BYTE the sheet this printer drew before the slot existed - asserted against a FROZEN COPY of that printer
     (stamp_at_4c7c704d below), not against a promise.

No render, no GLB, no playwright: this file asserts the printer and the flag path. The note REACHING a real sheet is
test_lane_notes_render.py (one render, and NOT RUN on a box with no renderer).

SEEN FAILING BEFORE THE SLOT EXISTED: on 4c7c704d the checks that need the slot all fail there - the chunk is absent, the
band does not grow, the ink is not there, and a 500-character note is silently dropped instead of refused - while the
byte-identity checks pass there and must still pass here. That split is the point of the file: the default is a guard that
was already green, the slot is the new behaviour.
"""
import os, sys, io, hashlib, tempfile, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image, ImageDraw, PngImagePlugin
import sheets
from sheets import F, refusal_lines
import run as R

_ok = True


def chk(name, cond, extra=''):
    """THE HOUSE COUNTER, and it is not decoration: a comparison that exists only as `ok = ok and good` is invisible to the
    gate's site accounting, so the file reports zero check sites and is refused as uncountable rather than passed as clean."""
    global _ok
    _ok = _ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % (extra,)) if extra else ''))
    return bool(cond)


# ================= THE PRINTER AS IT STOOD AT 4c7c704d, FROZEN VERBATIM =================
# This is the oracle for "an empty slot changes nothing". It is a copy of the code that shipped before the slot existed and
# it must never be edited: editing it would make the identity check compare the new printer with itself.
def stamp_at_4c7c704d(img, P, title, A, extra=''):
    """burn the build identity onto the image: gate, commit, sha256, spec table, refusals"""
    B = P['build']; W = img.width; closed = B['gate'] == 'closed'
    lines = refusal_lines(P, W)
    notes = P.get('_notes') or []
    hh = 78 + 20 * len(lines) + (22 * len(notes) if notes else 0)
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
    for i, l in enumerate(lines): d.text((12, 86 + 20 * i - 6), l, font=F(14), fill=(179, 38, 30))
    for i, l in enumerate(notes): d.text((12, 86 + 20 * len(lines) + 22 * i - 6), l, font=F(14, True), fill=(138, 90, 0))
    tc = str(P.get('_tool_commit') or '')
    bad = tc.startswith('UNVERSIONED')
    foot = 'studio_inspect/0   built from the engine mesh %s   %s' % (B['mesh'], extra)
    d.text((12, out.height - 26), foot, font=F(13), fill=(90, 90, 86))
    if bad:
        d.text((12, out.height - 44), 'TOOL NOT NAMED: this copy of the tool is not in a git checkout, so this sheet cannot say which '
               'instrument drew it - the same defect class as a dirty tree', font=F(13, True), fill=(179, 38, 30))
    info = PngImagePlugin.PngInfo(); info.add_text('studio.commit', B['commit']); info.add_text('studio.mesh_sha256', B['mesh_sha256']); info.add_text('studio.spec_table', B['spec_table']); info.add_text('studio.gate', B['gate']); info.add_text('studio.tool_commit', str(P.get('_tool_commit') or ''))
    if notes: info.add_text('studio.manifest_notes', ' | '.join(notes))
    out.info_png = info; return out

# ======================================================================================


def body(w=sheets.SHEET_W, h=300):
    return Image.new('RGB', (w, h), (250, 250, 248))


def P0(**kw):
    """The smallest manifest P that stamp() reads: build identity, no regions, a named tool commit."""
    P = {'build': {'gate': 'open', 'commit': 'a' * 40, 'tree_clean': True, 'spec_table': 'spec_table.json',
                   'mesh': 'm.glb', 'mesh_sha256': 'b' * 64},
         'regions': [], '_tool_commit': 'c' * 40, '_refusals': []}
    P.update(kw); return P


def png(img):
    b = io.BytesIO(); img.save(b, format='PNG', pnginfo=img.info_png); return b.getvalue()


def chunk(img, key):
    """The chunk as it survives in the FILE, read back from the encoded bytes: PngInfo holds its entries in chunks and
    only fills .text on save, and a note that is in memory but not in the file is not on the sheet."""
    b = io.BytesIO(); img.save(b, format='PNG', pnginfo=img.info_png); b.seek(0)
    return Image.open(b).text.get(key)


def ink_groups(img, y0, y1, thresh=245):
    """Contiguous bands of rows that carry ink, each with its leftmost and rightmost inked column. A wrapped line is a
    second band; a line squeezed or re-flowed is a band of the wrong width."""
    g = img.convert('L').load(); out = []
    for y in range(y0, y1):
        xs = [x for x in range(img.width) if g[x, y] < thresh]
        if not xs: continue
        if out and out[-1][1] == y - 1:
            out[-1][1] = y; out[-1][2] = min(out[-1][2], min(xs)); out[-1][3] = max(out[-1][3], max(xs))
        else:
            out.append([y, y, min(xs), max(xs)])
    return out


def textw(t, fs, bold=True):
    return ImageDraw.Draw(Image.new('RGB', (10, 10))).textlength(t, font=F(fs, bold))


NOTE = 'surface exact to 0.02 mm; depth not certified in the last ~5 degrees of the arc; mesh unaffected'
TITLE = 'body  geometry inspection sheet'
REF = [{'text': 'refusal: the gate is open, so this body is provisional'}]

print('== 1. an empty slot leaves the sheet exactly as it was (the frozen printer is the oracle) ==')
for nm, P in [('nothing at all', P0()),
              ('a refusal line', P0(_refusals=REF)),
              ('manifest notes', P0(_notes=["a manifest note, amber, and not the lane's"])),
              ('a refusal and manifest notes', P0(_refusals=REF, _notes=['a manifest note'])),
              ('an explicitly empty notes list', P0(_lane_notes=[]))]:
    a = png(stamp_at_4c7c704d(body(), P, TITLE, {}, 'extra'))
    b = png(sheets.stamp(body(), P, TITLE, {}, 'extra'))
    chk('no band, no line, no chunk, and the same bytes as the printer before the slot: ' + nm, a == b,
        hashlib.sha256(a).hexdigest()[:16])

print('== 2. the note is printed verbatim, on one line, inside the sheet ==')
P = P0(_lane_notes=[NOTE])
img = sheets.stamp(body(), P, TITLE, {}, 'extra'); base = sheets.stamp(body(), P0(), TITLE, {}, 'extra')
chk('the file carries the note exactly as passed', chunk(img, 'studio.lane_notes') == NOTE,
    repr(chunk(img, 'studio.lane_notes'))[:70])
chk('a sheet with no note carries no lane-notes chunk at all', chunk(base, 'studio.lane_notes') is None)
chk('the band is one label and one line tall', img.height - base.height == sheets.LANE_LABEL_H + sheets.LANE_LINE_H,
    '%d px taller' % (img.height - base.height))
note_top = 50 + sheets.LANE_LABEL_H
gs = ink_groups(img, 47, note_top + sheets.LANE_LINE_H)   # 47: the gate chip's own border ends at y=46 and is not part of the slot
chk('the band holds the label and ONE line of note ink, not a wrapped second line', len(gs) == 2,
    '%d ink bands in the slot' % len(gs))
lw = textw(sheets.LANE_LABEL, 12, bold=False)
chk('the band says in words whose note it is and that the tool did not check it',
    bool(gs) and abs((gs[0][3] - gs[0][2]) - lw) <= 3,
    ('label drawn %d px, measured %.0f px' % (gs[0][3] - gs[0][2], lw)) if gs else 'no ink at all')
w = textw(NOTE, sheets.NOTE_FS)
gn = gs[-1] if gs else [0, 0, 0, 0]
chk('the drawn note is as wide as the string measures, so nothing was re-flowed or squeezed',
    abs((gn[3] - gn[2]) - w) <= 3, 'drawn %d px, measured %.0f px' % (gn[3] - gn[2], w))
chk('the note ends inside the sheet and is not clipped at the edge', gn[3] <= img.width - 12,
    'rightmost ink %d of %d px' % (gn[3], img.width))

print('== 3. a line that will not fit is refused, never fitted ==')
try:
    sheets.stamp(body(), P0(_lane_notes=['x' * 500]), TITLE, {}, 'extra'); raised = None
except sheets.LaneNoteTooWide as e:
    raised = str(e)
chk('a 500-character note raises instead of being wrapped, truncated or drawn off the sheet', raised is not None)
chk('the refusal names the measured width, the font, the width available and what it did NOT do',
    all(k in (raised or '') for k in ('px wide', 'px font', 'available', 'NOT wrapped', 'NOT truncated')),
    (raised or '')[:100])
chk('a caller-supplied newline is a line break, not a re-flow',
    sheets.lane_note_lines(['one\ntwo'], sheets.SHEET_W) == ['one', 'two'])
two = sheets.stamp(body(), P0(_lane_notes=['one', 'two']), TITLE, {}, 'extra')
chk('two notes are two lines and the band is taller by exactly one line', two.height - img.height == sheets.LANE_LINE_H,
    '%d px' % (two.height - img.height))

print('== 4. the flag reaches the printer, and a too-wide note refuses before anything is drawn ==')
pos, nm_, nt = R._argv(['--notes', 'a note', 'm.json', 'out', '--name', 'n'])
chk('the positionals stay the positionals when a flag comes first',
    pos == ['m.json', 'out'] and nm_ == 'n' and nt == ['a note'], repr(pos))
_, _, nt2 = R._argv(['m.json', 'out', '--notes', 'a', '--notes', 'b'])
chk('--notes is repeatable and every occurrence is kept in order', nt2 == ['a', 'b'], repr(nt2))
d = tempfile.mkdtemp(); buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rc = R.main('/nonexistent/provenance.json', d, 'x', ['y' * 500])
out = buf.getvalue()
chk('run.py returns 2 for a note too wide to print verbatim', rc == 2, 'rc %s' % rc)
chk('it refuses BEFORE the renderer check and BEFORE any artifact, so the same refusal happens on a box with no renderer',
    'notes too wide' in out and 'renderer' not in out.lower() and os.listdir(d) == [],
    out.strip().splitlines()[-1][:90] if out.strip() else 'no output')

print('ALL OK' if _ok else 'FAIL')
sys.exit(0 if _ok else 1)
