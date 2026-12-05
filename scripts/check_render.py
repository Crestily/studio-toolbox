"""check_render.py: does this render's frame match the background the renderer DECLARED?

A corner pixel is not a background probe. The corner can be subject, it can be a vignette, it can be the sheet's white
paper if the image was cropped or resampled, and it can be right while every other edge pixel is wrong. So this reads the
background the renderer itself declares - the default of core16.soft_render's bg argument, via inspect.signature, not a
constant retyped here - and then measures the image against THAT number.

It reports, per image:
  * the declared background, as 0..1 and as 8-bit, and where it came from;
  * the median of the four frame edges (the probe a corner pixel would have been, printed for comparison only);
  * the count and share of pixels that differ from the declared background by more than --tol;
  * PASS if the frame edge agrees with the declaration within the same tolerance, FAIL if it does not.

A FAIL is a real finding, not a nuisance: it means either the renderer drew something the declaration does not describe
(a gradient, a vignette, a different path), or the image was altered after rendering (cropped, resampled onto a sheet,
padded with paper). Both are cases where a background taken from a corner would silently be the wrong number.
"""
import argparse
import inspect
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, '/downloads/core')   # core16 imports 'cam' as a top-level module, so core/ must be on the path
import core16


def declared_bg(scene_path):
    """The background the SCENE declares for its clay renders, read from the scene file itself.

    core16.soft_render has a default bg, but a scene that passes CLAY_KW overrides it - this one does, and with a
    VERTICAL GRADIENT (bg at the top, bg_bottom at the foot). So "the background" is not one colour here: it is a
    function of the row, and a corner sample, or any single probe, is wrong by up to the gradient's own span. The scene
    is the declaration, so the scene file is what is read; if either colour is missing the checker refuses rather than
    guessing a field.
    """
    import re
    txt = open(scene_path).read()
    mb = re.search(r"'bg'\s*:\s*\(([-\d.,\s]+)\)", txt)
    mt = re.search(r"'bg_bottom'\s*:\s*\(([-\d.,\s]+)\)", txt)
    if not mb:
        raise SystemExit('check_render: %s declares no bg; refusing to guess the field' % scene_path)
    top = tuple(float(x) for x in mb.group(1).split(','))
    bot = tuple(float(x) for x in mt.group(1).split(',')) if mt else top
    return top, bot, scene_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('images', nargs='+')
    ap.add_argument('--tol', type=int, default=6, help='8-bit per-channel tolerance against the declared background')
    ap.add_argument('--scene', default='/downloads/scenes/twr1.py', help='the scene whose declaration is the background')
    a = ap.parse_args()
    bg01, bg01b, where = declared_bg(a.scene)
    bg8 = np.array([int(round(255.0 * c)) for c in bg01])
    bg8b = np.array([int(round(255.0 * c)) for c in bg01b])
    print('[check] declared background %s -> %s (8-bit), top to bottom, from %s' % (tuple(int(x) for x in bg8),
          tuple(int(x) for x in bg8b), where))
    bad = 0
    for p in a.images:
        im = Image.open(p).convert('RGB')
        x = np.asarray(im).astype(int)
        H = x.shape[0]
        model = np.stack([bg8 + (bg8b - bg8) * (r / float(H - 1)) for r in range(H)], 0)     # the declared gradient
        dev = np.abs(x - model[:, None, :]).max(axis=2)
        nonbg = int((dev > a.tol).sum())
        share = nonbg / float(x.shape[0] * x.shape[1])
        # the frame edge, measured against the declared gradient AT ITS OWN ROW - not one corner, and not one median
        edge = np.concatenate([x[0, :, :] - model[0], x[-1, :, :] - model[-1], x[:, 0, :] - model, x[:, -1, :] - model])
        edge_dev = int(np.abs(edge).max())
        ok = edge_dev <= a.tol
        print('[check] %-30s %dx%d  frame off the declared gradient by at most %d  non-background %d px = %.3f  %s'
              % (p.split('/')[-1], im.width, im.height, edge_dev, nonbg, share,
                 'PASS' if ok else 'FAIL: THE FRAME DOES NOT FOLLOW THE DECLARED BACKGROUND'))
        if not ok:
            bad += 1
    if bad:
        print('[check] %d of %d image(s) failed: the background these pixels sit on is not the one the renderer declares, '
              'so any mask, crop or pixel count taken against a corner sample is measuring the wrong field.' % (bad, len(a.images)))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
