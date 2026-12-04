#!/usr/bin/env python3
"""score.py: measure how close a render is to a reference image. Uses core/score1.py.

  python scripts/score.py PAIR.png                       # side-by-side, reference LEFT, ours RIGHT
  python scripts/score.py PAIR.png --split tb            # reference on top
  python scripts/score.py --ref REF.png --ours OURS.png  # two files
  python scripts/score.py --ref REF.png --ours NEW.png --prev OLD.png   # did the edit help?
  options: --out DIR (default /tmp/score)  --size 384  --align bbox|none  --trim (crop label margins)
           --gutter 0.02 (drop seam)  --margin 0.06 (cut label strips off every side of each half)  --part name=x0,y0,x1,y1 (normalised, repeatable)  --json
           --history FILE.jsonl (append a row; prints delta vs the previous row for the same tag) --tag NAME
Writes DIR/score.json and DIR/score_panel.png (ref | ours | silhouette diff | gap heatmap + numbers).
In python: from core.score1 import score, heat_panel, compare
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from core.score1 import score, heat_panel, compare, split_pair, load, jsonable, composite_reason, file_sha1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pair", nargs="?")
    ap.add_argument("--ref"); ap.add_argument("--ours"); ap.add_argument("--prev")
    ap.add_argument("--split", default="auto"); ap.add_argument("--gutter", type=float, default=0.0)
    ap.add_argument("--trim", action="store_true"); ap.add_argument("--cuts", help="comma fractions: panel boundaries, e.g. 0.34,0.67 -> ref=first panel, ours=second, rest ignored"); ap.add_argument("--margin", type=float, default=0.0)
    ap.add_argument("--size", type=int, default=384); ap.add_argument("--align", default="bbox")
    ap.add_argument("--out", default="/tmp/score"); ap.add_argument("--part", action="append", default=[])
    ap.add_argument("--history"); ap.add_argument("--tag", default="default")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ref-mask", help="subject mask PNG for the reference (white = subject), made with scripts/make_mask.py; use for photos")
    ap.add_argument("--ours-mask")
    ap.add_argument("--allow-composite", action="store_true")
    ap.add_argument("--pockets", action="store_true", help="count enclosed see-through holes as background")
    a = ap.parse_args()
    if a.pockets:
        import core.score1 as _c; _c.POCKETS = True
    os.makedirs(a.out, exist_ok=True)
    inputs = {}
    if a.pair:
        sinfo = {}
        ref, ours = split_pair(a.pair, a.split, a.gutter, a.trim, a.margin, [float(x) for x in a.cuts.split(",")] if a.cuts else None, sinfo)
        inputs = dict(file=a.pair, file_sha1=file_sha1(a.pair), **sinfo)
        # --json must print ONE json object on stdout, so the split diagnostic goes to stderr in that mode
        print("split:", sinfo["how"], "| ref box", sinfo["ref_box"], "ours box", sinfo["ours_box"],
              file=(sys.stderr if a.json else sys.stdout))
    elif a.ref and a.ours:
        if os.path.abspath(a.ref) == os.path.abspath(a.ours):
            sys.exit("REFUSED: --ref and --ours are the same file. Pass the reference photo and the raw render.")
        ref, ours = load(a.ref), load(a.ours)
        inputs = dict(ref=a.ref, ref_sha1=file_sha1(a.ref), ours=a.ours, ours_sha1=file_sha1(a.ours))
        bad = [x for x in (composite_reason(ref, "--ref " + os.path.basename(a.ref)), composite_reason(ours, "--ours " + os.path.basename(a.ours))) if x]
        if bad and not a.allow_composite:
            sys.exit("REFUSED: " + "; ".join(bad) + ".\nPass the RAW render (one image) to --ref and --ours, or give the glued side-by-side as the single PAIR argument "
                     "(the tool splits it at the gutter). --allow-composite overrides.")
    else:
        ap.error("give PAIR.png or --ref and --ours")
    boxes = None
    if a.part:
        boxes = {}
        for p in a.part:
            n, v = p.split("=")
            boxes[n] = tuple(float(x) for x in v.split(","))
    kw = dict(size=a.size, align=a.align, boxes=boxes)
    t0 = time.time()
    from PIL import Image as _I
    import numpy as _np
    rm = _np.asarray(_I.open(a.ref_mask).convert("L")) / 255. if a.ref_mask else None
    om = _np.asarray(_I.open(a.ours_mask).convert("L")) / 255. if a.ours_mask else None
    if a.ref_mask:
        inputs["ref_mask"] = a.ref_mask
        inputs["mask_sha1"] = file_sha1(a.ref_mask)
    res = score(ref, ours, inputs=inputs, ref_mask=rm, ours_mask=om, **kw)
    from core import formtex1 as _FT
    from core import shift1 as _SH
    res["form_texture"] = _FT.split(res["metrics"], res["detail"], res["weights"])
    # attached HERE, not inside score(): the scorer id hashes the body of score(), so a diagnostic computed there
    # would move the id without moving a single score. This is a measurement, not a term.
    _A = res["_arrays"]
    res["shift"] = _SH.profile(_A["MR"], _A["MO"])
    panel = heat_panel(res, title=a.tag if a.tag != "default" else "")
    panel.save(os.path.join(a.out, "score_panel.png"))
    out = jsonable(res)
    if a.prev:
        d, _, _ = compare(ref, load(a.prev), ours, **kw)
        out["vs_prev"] = d
    if a.history:
        prev = None
        if os.path.exists(a.history):
            for ln in open(a.history):
                r = json.loads(ln)
                if r.get("tag") == a.tag:
                    prev = r
        row = dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), tag=a.tag, scorer=res["scorer"], inputs=inputs, mask=res["ref_mask_used"], overall=res["overall"], metrics=res["metrics"])
        open(a.history, "a").write(json.dumps(row) + "\n")
        if prev and prev.get("scorer") != res["scorer"]:
            out["vs_history"] = dict(incomparable=True, prev_scorer=prev.get("scorer", "unversioned"), now_scorer=res["scorer"])
        elif prev and prev.get("mask") != res["ref_mask_used"]:
            out["vs_history"] = dict(incomparable=True, prev_scorer="same scorer but DIFFERENT REFERENCE MASK (%s)" % prev.get("mask"), now_scorer=res["scorer"])
        elif prev and (prev.get("inputs", {}).get("ref_box"), prev.get("inputs", {}).get("ours_box")) != (inputs.get("ref_box"), inputs.get("ours_box")):
            out["vs_history"] = dict(incomparable=True, prev_scorer="same scorer but DIFFERENT CROP BOXES", now_scorer=res["scorer"])
        elif prev:
            out["vs_history"] = dict(prev_overall=prev["overall"], delta=res["overall"] - prev["overall"],
                                     metric_delta={k: res["metrics"][k] - prev["metrics"][k] for k in res["metrics"]})
    json.dump(out, open(os.path.join(a.out, "score.json"), "w"), indent=1)
    if a.json:
        print(json.dumps(out))
        return
    print("OVERALL %.1f   [%s]   (%.1fs)" % (res["overall"], res["scorer"], time.time() - t0))
    for _l in _FT.report_lines(res["form_texture"]):
        print(_l)
    print("  " + "  ".join("%s %.1f" % kv for kv in res["metrics"].items()))
    for k, v in sorted(res["parts"].items(), key=lambda kv: kv[1]["score"]):
        print("  part %-14s %5.1f  iou %.2f edge %.2f fine %.2f col %.2f" % (k, v["score"], v["iou"], v["edge_ratio"], v["fine_ratio"], v["colour"]))
    for k, v in res["colour_parts"].items():
        print("  tone %-14s %5.1f  iou %.2f area %.2f fine %.2f" % (k, v["score"], v["iou"], v["area_ratio"], v["fine_ratio"]))
    if res.get("bands"):
        b = res["bands"]
        print("  BAND PROFILE (diagnostic, not in the overall; band 1 = TOP of the silhouette): mean width error %.2f of silhouette height = %.0f%% of the reference's mean band width; worst band %d of %d: ours %.2f vs ref %.2f, %s"
              % (b["mean_err"], 100 * b["rel_err"], b["worst_band"], b["n"], b["worst_ours"], b["worst_ref"], b["direction"]))
        print("  per-band error:", " ".join("%.2f" % e for e in b["err"]))
    if res.get("base"):
        tb = res["base"]
        print("  TRUNK / BASE (diagnostic, not in the overall): widest mass in the lowest quarter is %.2f of silhouette height in ours vs %.2f in the reference, %s"
              % (tb["ours_width"], tb["ref_width"], tb["direction"]))
        print("    widest run is %s; trunk width at the very bottom: ours %.2f vs ref %.2f of silhouette height"
              % (tb["where"], tb["ours_trunk_width"], tb["ref_trunk_width"]))
    if res.get("shift", {}).get("ok"):
        from core import shift1 as _SH2
        for _l in _SH2.report_lines(res["shift"]):
            print(_l)
    for w_ in res["warnings"][:3]:
        print("  WARNING:", w_)
    for h in res["hints"]:
        print("  -", h)
    if "vs_prev" in out:
        v = out["vs_prev"]
        print("  vs prev: %.1f -> %.1f (%+.1f) %s" % (v["overall_old"], v["overall_new"], v["overall_delta"], v["verdict"]))
    if "vs_history" in out:
        v = out["vs_history"]
        if v.get("incomparable"):
            print("  vs history[%s]: INCOMPARABLE, scorer changed (%s -> %s); no delta reported" % (a.tag, v["prev_scorer"], v["now_scorer"]))
        else:
            print("  vs history[%s]: %.1f -> %.1f (%+.1f)  same scorer" % (a.tag, v["prev_overall"], res["overall"], v["delta"]))
    print("panel:", os.path.join(a.out, "score_panel.png"))


if __name__ == "__main__":
    main()
