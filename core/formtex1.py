"""formtex1: split the score into a FORM number and a TEXTURE number, using the terms that are already there.

Why. The score is one number over five terms, and a difference driven by texture reads exactly like a difference
driven by form. That error cost three passes in one session (the tree's dot stipple, the sunflower's dark gradient, the
fox's ground shadow were all texture pretending to be form). This module reports the two separately, always.

How, and what is NOT done. No weight changes. Every number below is a component the scorer already computes, put in
one of two buckets, then averaged with the weights it already had:

  FORM    silhouette (IoU + boundary distance), layout (10x10 mass correlation, centroid, fill, row/column profiles),
          the 8x8 edge DISTRIBUTION correlation inside the edge term, and the per-scale SPATIAL AGREEMENT inside the
          fine term. These ask "is the shape in the right place", not "is there enough detail".
  TEXTURE edge density, edge strength, edge orientation mix, the colour term (luminance histogram, palette, mean dE)
          and the fine term's energy ratios. These ask "how much detail and what tone", which is the part of the score
          that a photographic reference always wins, because a photograph carries sensor and texture noise no
          procedural surface has.

The identity holds exactly: overall = w_form * form + w_texture * texture, with w_form and w_texture the weight mass in
each bucket (0.58 and 0.42 at the current weights). If someone edits the internals of m_edge or m_fine, the constants
below stop matching; scripts/test_formtex1.py recomputes both terms from their own parts and fails loudly if they drift.
"""
import numpy as np

# These mirror the formulas inside core/score1.m_edge and core/score1.m_fine. The test pins them.
EDGE_DENSITY, EDGE_STRENGTH, EDGE_DISTRIBUTION, EDGE_ORIENTATION = 0.35, 0.15, 0.35, 0.15
FINE_RATIO, FINE_CORR = 0.6, 0.4
FINE_SCALE_W = (1.0, 1.0, 1.0, 0.8, 0.6)


def split(metrics, detail, weights):
    """-> dict(form, texture, w_form, w_texture, form_parts, texture_parts, overall_check).

    metrics: {term: 0..100}. detail: the score() detail dict. weights: the normalised weight dict on the panel."""
    m, d, w = metrics, detail, weights
    de, df = d["edge"], d["fine"]
    edge_form = 100.0 * EDGE_DISTRIBUTION * de["distribution_corr"]
    edge_tex = 100.0 * (EDGE_DENSITY * de["density_ratio"] + EDGE_STRENGTH * de["strength_ratio"]
                        + EDGE_ORIENTATION * de["orientation_match"])
    scales = df["scales"][:len(FINE_SCALE_W)]
    wsc = np.array(FINE_SCALE_W[:len(scales)])
    ratio = np.array([s["ratio"] for s in scales])
    corr = np.array([s["spatial_corr"] for s in scales])
    fine_form = 100.0 * FINE_CORR * float((wsc * corr).sum() / wsc.sum())
    fine_tex = 100.0 * FINE_RATIO * float((wsc * ratio).sum() / wsc.sum())
    form_parts = {"silhouette": w["sil"] * m["sil"],
                  "layout": w["layout"] * m["layout"],
                  "where the edges are": w["edge"] * edge_form,
                  "where the fine detail is": w["fine"] * fine_form}
    tex_parts = {"how much edge, how strong, which way": w["edge"] * edge_tex,
                 "tone and palette": w["color"] * m["color"],
                 "how much fine energy": w["fine"] * fine_tex}
    w_form = w["sil"] + w["layout"] + w["edge"] * EDGE_DISTRIBUTION + w["fine"] * FINE_CORR
    w_texture = (w["edge"] * (EDGE_DENSITY + EDGE_STRENGTH + EDGE_ORIENTATION) + w["color"]
                 + w["fine"] * FINE_RATIO)
    form = sum(form_parts.values()) / w_form
    texture = sum(tex_parts.values()) / w_texture
    return dict(form=form, texture=texture, w_form=w_form, w_texture=w_texture, form_parts=form_parts,
                texture_parts=tex_parts, overall_check=w_form * form + w_texture * texture,
                note="no weight was changed: every component already existed and kept the weight it had")


def gap(a, b):
    """Decompose the difference between two splits into form points and texture points."""
    dform = a["form"] - b["form"]
    dtex = a["texture"] - b["texture"]
    tot = a["overall_check"] - b["overall_check"]
    fp = a["w_form"] * dform
    tp = a["w_texture"] * dtex
    share_f = (fp / tot) if abs(tot) > 1e-9 else None
    return dict(overall=tot, form=dform, texture=dtex, form_points=fp, texture_points=tp,
                form_share=share_f, texture_share=(tp / tot) if abs(tot) > 1e-9 else None)


def report_lines(s, name="this score"):
    out = ["%s: FORM %.1f   TEXTURE %.1f   (overall = %.2f x form + %.2f x texture; no weight changed)"
           % (name, s["form"], s["texture"], s["w_form"], s["w_texture"])]
    out.append("  form comes from: " + ", ".join("%s %.2f" % (k, v) for k, v in s["form_parts"].items()))
    out.append("  texture comes from: " + ", ".join("%s %.2f" % (k, v) for k, v in s["texture_parts"].items()))
    return out


def gap_lines(g, name_a="A", name_b="B"):
    if g["form_share"] is None:
        return ["%s and %s score the same overall" % (name_a, name_b)]
    return ["%s - %s: overall %+.2f = form %+.2f points (%.0f%%) + texture %+.2f points (%.0f%%)"
            % (name_a, name_b, g["overall"], g["form_points"], 100 * g["form_share"], g["texture_points"],
               100 * g["texture_share"]),
            "  form is %.2f apart, texture is %.2f apart: %s" % (
                g["form"], g["texture"],
                "the difference is mostly texture" if abs(g["texture"]) > 2 * abs(g["form"])
                else "the difference is mostly form" if abs(g["form"]) > 2 * abs(g["texture"])
                else "form and texture both moved")]
