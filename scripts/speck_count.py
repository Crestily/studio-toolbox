#!/usr/bin/env python3
"""Count dark specks on a rendered surface, at thresholds a person can actually see.
usage: python3 scripts/speck_count.py IMG [IMG2 ...]
A speck is a pixel darker than the median of its 9x9 neighbourhood by a stated margin (local contrast),
so the count follows the eye rather than an absolute luma cut. Reports counts at three margins and the
absolute-luma count for continuity, plus the speck area distribution."""
import sys, numpy as np
from PIL import Image
from scipy import ndimage
for f in sys.argv[1:]:
    im = np.asarray(Image.open(f).convert('RGB')).astype(float) / 255
    lum = 0.2126 * im[..., 0] + 0.7152 * im[..., 1] + 0.0722 * im[..., 2]
    fg = np.abs(im - im[0, 0]).sum(2) > 0.02            # anything not the flat background
    med = ndimage.median_filter(lum, size=9)
    print('== %s  foreground px %d  mean luma %.3f' % (f.split('/')[-1], fg.sum(), lum[fg].mean()))
    for marg in (0.30, 0.15, 0.08, 0.05):
        m = fg & (med - lum > marg)
        lab, n = ndimage.label(m)
        sizes = ndimage.sum(m, lab, range(1, n + 1)) if n else np.array([])
        print('   local-contrast margin %.2f : %5d speck px in %4d clusters (median size %.1f px)' % (marg, int(m.sum()), n, np.median(sizes) if n else 0))
    for cut in (0.22, 0.35, 0.5):
        m = fg & (lum < cut)
        lab, n = ndimage.label(m)
        print('   absolute luma < %.2f          : %5d px in %4d clusters' % (cut, int(m.sum()), n))
