#!/usr/bin/env python3
"""score_views.py: score one subject from several cameras. Every view is reported, the worst view is named, and
headline = worst view, no average. A view with a reference photo is scored like score.py; a view without one gets
reference-free checks (sliver, fill, consistency with the front view) capped at 70.
  python scripts/score_views.py --view front=OURS_FRONT.png,REF.png --view side=OURS_SIDE.png --view q34=OURS_Q34.png \
         --expect side=0.6 --out /tmp/mv        (expect = this view's width as a fraction of the front view's, from your numbers)
Render all views at the SAME scale so widths are comparable. Writes OUT/views.json and OUT/views_sheet.png."""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from core.score1 import score_views, views_sheet, load
ap = argparse.ArgumentParser()
ap.add_argument("--view", action="append", required=True, help="NAME=OURS[,REF]")
ap.add_argument("--front"); ap.add_argument("--expect", action="append", default=[]); ap.add_argument("--out", default="/tmp/mv")
a = ap.parse_args()
views, imgs = [], {}
for v in a.view:
    n, p = v.split("=", 1)
    parts = p.split(",")
    views.append(dict(name=n, ours=parts[0], ref=(parts[1] if len(parts) > 1 else None)))
    imgs[n] = parts[0]
ex = {e.split("=")[0]: float(e.split("=")[1]) for e in a.expect}
res = score_views(views, a.front, ex)
os.makedirs(a.out, exist_ok=True)
json.dump(res, open(os.path.join(a.out, "views.json"), "w"), indent=1, default=str)
views_sheet(res, imgs).save(os.path.join(a.out, "views_sheet.png"))
print("WORST VIEW %s %.1f  (views are reported separately, never averaged)  [%s]" % (res["worst_view"], res["worst_score"], res["scorer"]))
for r in res["views"]:
    print("  %-8s %5.1f %-14s %s" % (r["name"], r["score"], r["kind"], "; ".join(r["hints"][:3])))
