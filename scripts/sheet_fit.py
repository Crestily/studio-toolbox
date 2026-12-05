"""sheet_fit: does the sheet's footer fit inside its own canvas? Measured on the pixels, not judged by eye.

AN INSPECTION THAT CAN PASS A CLIPPED FOOTER IS NOT AN INSPECTION. The eye reads "AT MO" at the right margin as the end of a
line, because lines do end; only a measurement knows that the next word was cut off. This walks the bottom band of a rendered
sheet row by row and reports the rightmost ink against the canvas width.

Usage: python3 scripts/sheet_fit.py <sheet.png> [band_px] [margin_px]
"""
import sys
import numpy as np
from PIL import Image

path = sys.argv[1]
band = int(sys.argv[2]) if len(sys.argv) > 2 else 120
margin = int(sys.argv[3]) if len(sys.argv) > 3 else 6
im = np.asarray(Image.open(path).convert('L'), dtype=float)
H, W = im.shape
bg = float(np.median(im[-band:])) if band < H else float(np.median(im))
ink = np.abs(im[-band:] - bg) > 25
rows = np.nonzero(ink.any(axis=1))[0]
if len(rows) == 0:
    print('sheet_fit: no text found in the bottom %d px' % band)
    raise SystemExit(0)
# group rows into text lines
lines = []
start = rows[0]
for a, b in zip(rows[:-1], rows[1:]):
    if b - a > 2:
        lines.append((start, a))
        start = b
lines.append((start, rows[-1]))
worst = 0
for k, (r0, r1) in enumerate(lines):
    cols = np.nonzero(ink[r0:r1 + 1].any(axis=0))[0]
    right = int(cols.max())
    worst = max(worst, right)
    print('  line %d (rows %d-%d): ink to x=%d of %d, gap to the right edge %d px%s'
          % (k + 1, r0 + (H - band), r1 + (H - band), right, W, W - 1 - right,
             '   <-- CLIPPED: it runs into the margin' if W - 1 - right < margin else ''))
print('sheet_fit: %d text lines in the bottom %d px; widest ink at x=%d of %d; %s'
      % (len(lines), band, worst, W, 'FITS' if W - 1 - worst >= margin else 'CLIPS THE MARGIN'))
