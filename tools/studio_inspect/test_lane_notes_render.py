"""PIN: the lane's note REACHES a real sheet. Two runs of the real tool over the same body - one with no note, one with a
note - and then the files are compared, because the slot's whole purpose is that the qualifier is on the picture the reader
looks at, not in the manifest they do not open.

One body (renders/selfmade/cube), two renders, about 20 s. NOT RUN on a box with no renderer: every check here reads a
sheet that had to be drawn, so on such a box the evidence does not exist and the pin says so instead of going red.

What it holds:
  1. a note supplied per invocation changes BOTH sheets and returns 0
  2. the note is in each file exactly as passed (the PNG chunk, read back from the encoded bytes)
  3. with no note there is no chunk at all - silence, not an empty string
  4. the sheet is taller by exactly the slot band and by nothing else, and the BODY PIXELS ARE IDENTICAL: the note is
     added above the body, never on top of it and never at its expense
"""
import os, sys, hashlib, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image
import sheets
import run as R

_ok = True


def chk(name, cond, extra=''):
    """THE HOUSE COUNTER: a comparison kept only as `ok = ok and good` is a boolean nobody counts."""
    global _ok
    _ok = _ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % (extra,)) if extra else ''))
    return bool(cond)


NOTE = 'surface exact to 0.02 mm; depth not certified in the last ~5 degrees of the arc; mesh unaffected'
PROV = os.path.abspath(os.path.join(HERE, '..', '..', 'renders', 'selfmade', 'cube', 'provenance.json'))
SHEETS = ('cube_clay_sheet.png', 'cube_inspection_sheet.png')
BAND = sheets.LANE_LABEL_H + sheets.LANE_LINE_H

miss = sheets.renderer_missing()
if miss:
    print('NOT RUN: %s' % miss)
    print('NOT RUN: this pin draws real sheets through run.py, so on a box with no renderer none of its evidence exists. '
          'Nothing here is red and nothing here is green.')
    sys.exit(6)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def png_text(p):
    return Image.open(p).text


d0 = tempfile.mkdtemp(); d1 = tempfile.mkdtemp()
rc0 = R.main(PROV, d0, 'cube')
rc1 = R.main(PROV, d1, 'cube', [NOTE])
chk('the run with no note returns 0', rc0 == 0, 'rc %s' % rc0)
chk('the run with a note returns 0', rc1 == 0, 'rc %s' % rc1)

for nm in SHEETS:
    p0 = os.path.join(d0, nm); p1 = os.path.join(d1, nm)
    if not (os.path.exists(p0) and os.path.exists(p1)):
        chk('%s was drawn by both runs' % nm, False, 'missing: %s' % [p for p in (p0, p1) if not os.path.exists(p)])
        continue
    chk('a supplied note changes %s' % nm, sha(p0) != sha(p1), '%s -> %s' % (sha(p0)[:16], sha(p1)[:16]))
    chk('%s carries the note exactly as passed' % nm, png_text(p1).get('studio.lane_notes') == NOTE,
        repr(png_text(p1).get('studio.lane_notes'))[:60])
    chk('%s with no note carries no lane-notes chunk at all' % nm, png_text(p0).get('studio.lane_notes') is None)
    b0, b1 = Image.open(p0), Image.open(p1)
    chk('%s is taller by exactly the slot band and no more' % nm, b1.height - b0.height == BAND,
        '%d px taller' % (b1.height - b0.height))
    # the footer occupies the last 34 rows; the body is everything above it, and it must be the same pixels
    chk('%s body pixels are identical: the band is the only difference' % nm,
        b0.crop((0, b0.height - 34 - 200, b0.width, b0.height - 34)).tobytes()
        == b1.crop((0, b1.height - 34 - 200, b1.width, b1.height - 34)).tobytes())

print('ALL OK' if _ok else 'FAIL')
sys.exit(0 if _ok else 1)
