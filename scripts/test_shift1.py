"""Regression test for core/shift1.py on synthetic silhouettes where the shift is known exactly.
Run: python3 scripts/test_shift1.py
"""
import math
import sys
import numpy as np

sys.path.insert(0, ".")
from core import shift1 as SH  # noqa: E402

fails = []


def check(name, got, want, tol):
    ok = got is not None and abs(got - want) <= tol
    print("  %-56s got %-11.5f want %-11.5f %s" % (name, got if got is not None else float("nan"), want,
                                                   "ok" if ok else "FAIL"))
    if not ok:
        fails.append(name)


H = W = 240


def ellipse(cx=120, cy=120, rx=50, ry=90):
    yy, xx = np.mgrid[0:H, 0:W]
    return ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1.0


ref = ellipse()
print("1. the same silhouette is in place")
d = SH.profile(ref, ref.copy())
check("identical: crown offset", d["crown_offset"], 0.0, 1e-9)
check("identical: mass offset", d["mass_offset"], 0.0, 1e-9)
check("identical: worst band", d["worst_offset"], 0.0, 1e-9)
check("identical: vertical", d["dy_mass"], 0.0, 1e-9)

print("2. a horizontal shift of 8 px reads as 8 px of width, with the right sign")
d = SH.profile(ref, ellipse(cx=128))
# offsets are in fractions of the silhouette's MEAN width per row: area / height = pi*rx*ry / (2*ry)
want = 8.0 / (math.pi * 50 * 90 / 180)
check("shift right: crown offset", d["crown_offset"], want, 0.02)
check("shift right: mass offset", d["mass_offset"], want, 0.02)
check("shift right: worst band agrees", d["worst_offset"], want, 0.03)
d = SH.profile(ref, ellipse(cx=112))
check("shift left: mass offset", d["mass_offset"], -want, 0.02)
check("shift left: verdict says LEFT", 1 if "LEFT" in d["verdict"] else 0, 1, 0)
d = SH.profile(ref, ellipse(cx=128))
check("shift right: every band reads as shifted", d["n_shifted"], d["n"], 0)

print("3. a vertical shift shows up vertically, not horizontally")
d = SH.profile(ref, ellipse(cy=126))
check("shift down: horizontal stays zero", d["mass_offset"], 0.0, 0.02)
check("shift down: vertical is 6/240", d["dy_mass"], 6.0 / H, 0.01)

print("4. a wider silhouette is NOT a shift (this is what band_profile already measured)")
wide = ellipse(rx=60)
d = SH.profile(ref, wide)
check("wider: crown offset", d["crown_offset"], 0.0, 0.02)
check("wider: mass offset", d["mass_offset"], 0.0, 0.02)

print("5. a leaning crown is caught per band, and the crown offset is the larger one")
yy, xx = np.mgrid[0:H, 0:W]
lean = ref & ~(((yy < 120) & (xx < 90)))        # cut the top-left quadrant
d = SH.profile(ref, lean)
check("lean: crown moves right", d["crown_offset"] > 0.02, 1, 1)
check("lean: worst band is in the crown", d["worst_band"] <= 6, 1, 1)
check("lean: mean absolute offset is reported", d["mean_abs"] > 0.0, 1, 1)

print("6. extra mass on one side is a width difference, NOT a displacement")
bar = np.zeros_like(ref)
bar[150:176, 20:121] = True                     # a limb sticking out to the left at trunk height
d = SH.profile(ref, ref | bar)
wb = [b for b in d["bands"] if b["band"] == d["worst_band"]][0]
check("extra mass: no band is called a shift", d["n_shifted"], 0, 0)
check("extra mass: worst band is not a shift", 1 if wb["kind"] != "shifted" else 0, 1, 1)
check("extra mass: crown still in place", abs(d["crown_offset"]), 0.0, 0.03)
check("extra mass: worst offset is large", abs(d["worst_offset"]) > 0.2, 1, 1)
print("   worst band %d kind=%s dl=%+.2f dr=%+.2f" % (wb["band"], wb["kind"], wb["dl"], wb["dr"]))

print("\n%d failure(s)" % len(fails))
if fails:
    print("failed:", ", ".join(fails))
sys.exit(1 if fails else 0)
