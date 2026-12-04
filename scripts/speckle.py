"""Measure the fine bright speckle field of a render, and measure what such a field is WORTH in score points.

Two modes.

  python3 scripts/speckle.py IMG [IMG ...]
      Report the speckle statistics of each image. This does not identify an artifact: a clean render and a speckled
      one overlap on every such statistic, and the reference photo measures higher than either. Read the numbers, do
      not read a verdict.

  python3 scripts/speckle.py --dose SRC --into DST --ref REF [--mask MASK] [--frac 0.25,0.5,1,2]
      Paint SRC's measured speckle field into DST at several densities, score each result against REF in the same
      pass, and print what each density is worth. This is the honest way to ask "how much of this render's score is
      sampling sparkle": the answer is the score delta at 1x, which needs no threshold and no fitted constant.

Measured on the tree (Dec 4, score1 v1.6): SRC tree_p32 (sparse) into DST tree_p33 (clean) at 1x = +1.48 points,
which was 80% of the 1.85-point gap between those two renders. The pay-off scaled with density and did not depend on
the random seed.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np  # noqa: E402
from core import speckle1 as SP  # noqa: E402
from core.score1 import load, score, jsonable  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="*")
    ap.add_argument("--dose", help="source image whose speckle field is painted into --into")
    ap.add_argument("--into", help="image that receives the speckle")
    ap.add_argument("--ref", help="reference photo for scoring the dose series")
    ap.add_argument("--mask", help="reference mask (white = subject), as for scripts/score.py")
    ap.add_argument("--frac", default="0.25,0.5,1,2")
    ap.add_argument("--size", type=int, default=384)
    ap.add_argument("--out", default="/tmp/score")
    a = ap.parse_args()

    if a.dose:
        if not (a.into and a.ref):
            ap.error("--dose needs --into and --ref")
        src = load(a.dose)
        dst = load(a.into)
        from PIL import Image as _I
        rm = (np.asarray(_I.open(a.mask).convert("L"), np.float32) / 255.) if a.mask else None
        print("speckle field from %s" % a.dose)
        for line in SP.report_lines(SP.stats(src), os.path.basename(a.dose)):
            print("  " + line)
        base = score(a.ref, dst, size=a.size, ref_mask=rm, inputs={"ours": os.path.basename(a.into)})
        print("\n%s alone: overall %.2f  (sil %.1f edge %.1f color %.1f fine %.1f layout %.1f)" % (
            os.path.basename(a.into), base["overall"],
            *[base["metrics"][k] for k in ("sil", "edge", "color", "fine", "layout")]))
        print("%-6s %8s %8s %8s %8s %8s %8s" % ("frac", "overall", "delta", "edge", "color", "fine", "layout"))
        for f in [float(x) for x in a.frac.split(",")]:
            img = SP.add_from(dst, src, frac=f, seed=7)
            r = score(a.ref, img, size=a.size, ref_mask=rm, inputs={"ours": "dose %.2fx" % f})
            print("%-6.2f %8.2f %+8.2f %8.1f %8.1f %8.1f %8.1f" % (
                f, r["overall"], r["overall"] - base["overall"], r["metrics"]["edge"], r["metrics"]["color"],
                r["metrics"]["fine"], r["metrics"]["layout"]))
        print("\nA gap smaller than the 1x delta can be entirely sampling sparkle: do not believe it until the "
              "artifact is removed at the render.")
        return

    if not a.images:
        ap.error("give at least one image, or --dose SRC --into DST --ref REF")
    for p in a.images:
        for line in SP.report_lines(SP.stats(load(p)), os.path.basename(p)):
            print(line)


if __name__ == "__main__":
    main()
