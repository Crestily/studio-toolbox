"""Report a score as FORM and TEXTURE, and decompose the difference between two renders.

    python3 scripts/formtex.py --ref REF --a A.png --b B.png [--mask MASK] [--size 384]

Both renders are scored against the same reference in one pass, so the two numbers are comparable. No weight is
changed: the five terms keep their weights and are split into a form bucket (silhouette, layout, where the edges are,
where the fine detail is) and a texture bucket (how much edge energy, tone and palette, how much fine energy). The
overall is exactly w_form * form + w_texture * texture.

Use it before believing a score gap. A gap carried by texture says the renders differ in detail and tone, which is the
part of the score a photographic reference always wins; a gap carried by form says the shape is actually different.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from core import formtex1 as FT  # noqa: E402
from core.score1 import score  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--mask")
    ap.add_argument("--size", type=int, default=384)
    a = ap.parse_args()
    rm = (np.asarray(Image.open(a.mask).convert("L"), np.float32) / 255.) if a.mask else None
    ra = score(a.ref, a.a, size=a.size, ref_mask=rm, inputs={"ours": os.path.basename(a.a)})
    rb = score(a.ref, a.b, size=a.size, ref_mask=rm, inputs={"ours": os.path.basename(a.b)})
    sa = FT.split(ra["metrics"], ra["detail"], ra["weights"])
    sb = FT.split(rb["metrics"], rb["detail"], rb["weights"])
    print("scorer %s   reference mask %s" % (ra["scorer"], ra["ref_mask_used"]))
    print("")
    for s, r, name in ((sa, ra, a.a), (sb, rb, a.b)):
        print("%s   overall %.2f" % (name, r["overall"]))
        for line in FT.report_lines(s):
            print("    " + line)
    print("")
    for line in FT.gap_lines(FT.gap(sa, sb), "A", "B"):
        print(line)


if __name__ == "__main__":
    main()
