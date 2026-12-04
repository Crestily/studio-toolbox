"""Regression test for core/formtex1.py: the split must be an exact decomposition, and its constants must match the
formulas actually used inside m_edge and m_fine. Run: python3 scripts/test_formtex1.py
"""
import sys
import numpy as np

sys.path.insert(0, ".")
from core import formtex1 as FT  # noqa: E402
from core import score1 as S  # noqa: E402

fails = []


def check(name, got, want, tol):
    ok = got is not None and abs(got - want) <= tol
    print("  %-56s got %-11.6f want %-11.6f %s" % (name, got if got is not None else float("nan"), want,
                                                   "ok" if ok else "FAIL"))
    if not ok:
        fails.append(name)


print("1. the edge term's own parts rebuild its score (the split's edge constants are the live ones)")
rng = np.random.default_rng(2)
H = 160
MR = np.zeros((H, H), bool); MR[40:120, 40:120] = True
MO = np.zeros((H, H), bool); MO[42:118, 38:122] = True
R = np.clip(rng.normal(0.5, 0.15, (H, H, 3)), 0, 1)
O = np.clip(R + rng.normal(0, 0.08, (H, H, 3)), 0, 1)
se, de, _ = S.m_edge(R, O, MR, MO)
rebuilt = 100 * (FT.EDGE_DENSITY * de["density_ratio"] + FT.EDGE_STRENGTH * de["strength_ratio"]
                 + FT.EDGE_DISTRIBUTION * de["distribution_corr"] + FT.EDGE_ORIENTATION * de["orientation_match"])
check("edge: parts rebuild the term", rebuilt, 100 * se, 1e-6)

print("2. the fine term's own parts rebuild its score")
sf, df, _ = S.m_fine(R, O, MR, MO)
scales = df["scales"]
wsc = np.array(FT.FINE_SCALE_W[:len(scales)])
rebuilt = 100 * float((wsc * (FT.FINE_RATIO * np.array([s["ratio"] for s in scales])
                              + FT.FINE_CORR * np.array([s["spatial_corr"] for s in scales]))).sum() / wsc.sum())
check("fine: parts rebuild the term", rebuilt, 100 * sf, 1e-6)

print("3. the split is an exact decomposition of the overall")
w = {"sil": 0.28, "edge": 0.20, "color": 0.17, "fine": 0.20, "layout": 0.15}
metrics = {"sil": 58.86, "edge": 100 * se, "color": 46.02, "fine": 100 * sf, "layout": 82.97}
s = FT.split(metrics, dict(edge=de, fine=df), w)
overall = sum(w[k] * metrics[k] for k in w)
check("overall = w_form*form + w_texture*texture", s["overall_check"], overall, 1e-6)
check("weights sum to one", s["w_form"] + s["w_texture"], 1.0, 1e-9)

print("4. a change in silhouette moves form only, a change in tone moves texture only")
m2 = dict(metrics); m2["sil"] = metrics["sil"] - 5.0
s2 = FT.split(m2, dict(edge=de, fine=df), w)
check("silhouette change: form moves", s2["form"], s["form"] - 5.0 * w["sil"] / s["w_form"], 1e-6)
check("silhouette change: texture still", s2["texture"], s["texture"], 1e-9)
m3 = dict(metrics); m3["color"] = metrics["color"] + 5.0
s3 = FT.split(m3, dict(edge=de, fine=df), w)
check("tone change: texture moves", s3["texture"], s["texture"] + 5.0 * w["color"] / s["w_texture"], 1e-6)
check("tone change: form still", s3["form"], s["form"], 1e-9)

print("5. a gap decomposes into the two buckets and they add up")
g = FT.gap(s3, s)
check("gap: overall", g["overall"], s3["overall_check"] - s["overall_check"], 1e-9)
check("gap: form points + texture points = overall", g["form_points"] + g["texture_points"], g["overall"], 1e-9)
check("gap: shares sum to one", g["form_share"] + g["texture_share"], 1.0, 1e-9)

print("\n%d failure(s)" % len(fails))
if fails:
    print("failed:", ", ".join(fails))
sys.exit(1 if fails else 0)
