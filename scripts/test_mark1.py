"""Regression test for core/mark1.py on a synthetic swept tube, where every answer is known exactly.

Each case states the number the ruler must produce. The tube is a cylinder: u is the axial fraction 0..1, theta the
angle in radians, so a marking painted at a known (u, theta) has a known distance from the region that was asked for.
Run: python3 scripts/test_mark1.py
"""
import math
import sys

import numpy as np

sys.path.insert(0, ".")
from core.mark1 import (Parallelogram, PredicateRegion, Region, circular_region, measure,  # noqa: E402
                        report_lines, swept_tube)

BASE = [0.50, 0.50, 0.50]
MARK = [0.80, 0.10, 0.10]
fails = []


def check(name, got, want, tol):
    ok = got is not None and abs(got - want) <= tol
    print("  %-46s got %-9s want %-9s %s" % (name, _fmt(got), _fmt(want), "ok" if ok else "FAIL"))
    if not ok:
        fails.append(name)


def _fmt(x):
    return "none" if x is None else ("%.4f" % x)


def paint(t, u_lo, u_hi, t_lo=None, t_hi=None, jag=0.0):
    u, th = t["u"], t["theta"]
    inside = (u >= u_lo) & (u < u_hi)
    if t_lo is not None:
        tt = np.mod(th, 2 * math.pi)
        inside &= (tt >= t_lo) & (tt < t_hi)
    if jag:
        inside &= (u >= u_lo + jag * (np.mod(th, 2 * math.pi) > math.pi))
    return [MARK if m else BASE for m in inside]


t = swept_tube()
print("swept tube: %d points, radius %.1f, length %.1f" % (t["n"], t["radius"], t["length"]))

print("\n1. a band painted exactly where it was asked for")
r = measure(t["u"], t["theta"], paint(t, 0.60, 0.80), Region((0.60, 0.80)), MARK)
check("placement du", r["placement"]["du"], 0.0, 0.005)
check("precision", r["precision"], 1.0, 0.001)
check("recall", r["recall"], 1.0, 0.001)
check("boundary rms (quantisation only)", r["boundary"]["u"]["lo"]["rms"], 0.008, 0.01)
check("boundary jaggedness", r["boundary"]["u"]["lo"]["jaggedness"], 0.0, 1e-9)

print("\n2. a band painted 0.05 low: asked 0.60-0.80, painted 0.55-0.75")
r = measure(t["u"], t["theta"], paint(t, 0.55, 0.75), Region((0.60, 0.80)), MARK)
check("placement du", r["placement"]["du"], -0.05, 0.005)
check("precision (overlap 0.15 of 0.20 painted)", r["precision"], 0.75, 0.03)
check("recall (overlap 0.15 of 0.20 asked)", r["recall"], 0.75, 0.03)
check("status", 0 if r["status"] == "ok" else 1, 0, 0)

print("\n3. a band in the right place with a jagged lower edge (one step of 0.02)")
r = measure(t["u"], t["theta"], paint(t, 0.60, 0.80, jag=0.02), Region((0.60, 0.80)), MARK)
check("placement du (half the step, half the circumference)", r["placement"]["du"], 0.005, 0.004)
check("boundary spread (the step, visible as roughness)", r["boundary"]["u"]["lo"]["spread"], 0.01, 0.006)
print("  %-46s %s" % ("boundary rms", _fmt(r["boundary"]["u"]["lo"]["rms"])))

print("\n4. nothing painted at all")
r = measure(t["u"], t["theta"], [BASE] * t["n"], Region((0.60, 0.80)), MARK)
print("  status:", r["status"])
check("status", 0 if r["status"] == "no point carries the marking colour" else 1, 0, 0)
check("no division by zero (precision is None)", 0 if r["precision"] is None else 1, 0, 0)

print("\n5. asked region beyond the end of the part")
r = measure(t["u"], t["theta"], paint(t, 0.60, 0.80), Region((1.20, 1.40)), MARK)
print("  status:", r["status"])
check("status", 0 if r["status"] == "asked region owns zero vertices" else 1, 0, 0)

print("\n6. the donkey case: asked for u above 0.93, painted at 0.41 to 0.58")
r = measure(t["u"], t["theta"], paint(t, 0.41, 0.58), Region((0.93, 1.001)), MARK)
print("  status:", r["status"])
for ln in report_lines(r):
    print("   " + ln)
check("status", 0 if r["status"] == "marking lands entirely outside the asked region" else 1, 0, 0)
check("zero points in range", r["n_in_both"], 0, 0)
check("placement du (how far off)", r["placement"]["du"], -0.44, 0.03)

print("\n7. a theta patch painted 0.20 rad late: asked theta 0 to 1.571, painted 0.20 to 1.771")
tf = swept_tube(nt=180)
r = measure(tf["u"], tf["theta"], paint(tf, 0.0, 1.001, t_lo=0.20, t_hi=1.771), Region(theta_range=(0.0, math.pi / 2)), MARK)
check("placement dtheta (rad), 180-angle tube", r["placement"]["dtheta"], 0.20, 0.02)
check("theta boundary rms", r["boundary"]["theta"]["lo"]["rms"], 0.20, 0.03)


# ---------------------------------------------------------------- the donkey's three findings
def tube_rings(nu=61, nt=48, radius=1.0, length=1.0):
    """Tube whose last ring sits at exactly u = 1.0, so an end cap can be asked for exactly."""
    us = np.linspace(0.0, 1.0, nu)
    ts = (np.arange(nt) + 0.5) * (2 * math.pi / nt)
    U, T = np.meshgrid(us, ts, indexing="ij")
    return dict(u=U.ravel(), theta=T.ravel(), n=U.size, radius=radius, length=length)


print("\n8. an end cap asked for exactly: region 0.935 to 1.0, the last ring sits at u = 1.0")
tr = tube_rings()
cap = (tr["u"] >= 0.935)
col = [MARK if m else BASE for m in cap]
half = measure(tr["u"], tr["theta"], col, Region((0.935, 1.0), closed="none"), MARK)
full = measure(tr["u"], tr["theta"], col, Region((0.935, 1.0)), MARK)
print("  before, half-open [0.935, 1.0): precision %.0f%%, asked %d points" % (100 * half["precision"], half["n_asked"]))
print("  after,  closed     [0.935, 1.0]: precision %.0f%%, asked %d points" % (100 * full["precision"], full["n_asked"]))
check("after: every marked point is inside", full["precision"], 1.0, 1e-9)
check("after: the cap ring is counted", full["n_asked"] - half["n_asked"], 48, 0)
print("  %-46s %s" % ("before: precision on the same marking", _fmt(half["precision"])))

print("\n9. a stripe crossing theta zero, theta supplied in [-pi, pi]")
tw = swept_tube(nt=120)
th_signed = (tw["theta"] + math.pi) % (2 * math.pi) - math.pi     # what a caller with signed angles hands in
band = np.abs(th_signed) < 0.20
col = [MARK if m else BASE for m in band]
r = measure(tw["u"], th_signed, col, Region(theta_range=(-0.20, 0.20)), MARK)
print("  signed theta: dtheta %+.4f rad, theta boundary rms %.4f, precision %.2f, recall %.2f"
      % (r["placement"]["dtheta"], r["boundary"]["theta"]["lo"]["rms"], r["precision"], r["recall"]))
check("signed theta: placement", r["placement"]["dtheta"], 0.0, 0.02)
check("signed theta: boundary rms is radians, not nonsense", r["boundary"]["theta"]["lo"]["rms"], 0.0, 0.02)
shift = measure(tw["u"], tw["theta"], col, Region(theta_range=(-0.20, 0.20)), MARK)
print("  unshifted theta (the old workaround): dtheta %+.4f, rms %.4f"
      % (shift["placement"]["dtheta"], shift["boundary"]["theta"]["lo"]["rms"]))
check("both frames agree", abs(shift["placement"]["dtheta"] - r["placement"]["dtheta"]), 0.0, 0.02)

print("\n10. a round marking on a long thin part: u_length 4.0 m, radius 0.5 m")
tu = swept_tube(nu=80, nt=120, radius=0.5, length=4.0)
du_m = tu["u"] * 4.0 - 2.0
dt_m = ((np.mod(tu["theta"], 2 * math.pi) + math.pi) % (2 * math.pi) - math.pi) * 0.5   # centred on theta 0
eye = (du_m ** 2 + dt_m ** 2) <= 0.10 ** 2               # a real 0.20 m circle on the surface
col = [MARK if m else BASE for m in eye]
naive = Region((0.45, 0.55), (-0.10, 0.10))               # equal u and theta widths, asked in fractions
circ = circular_region(0.50, 0.0, 0.20, u_length=4.0, radius=0.5)
a = measure(tu["u"], tu["theta"], col, naive, MARK, u_length=4.0, radius=0.5)
b = measure(tu["u"], tu["theta"], col, circ, MARK, u_length=4.0, radius=0.5)
print("  before, asked in fractions: asked aspect %.2f, got %.2f, roundness %.2f"
      % (a["shape"]["asked_aspect"], a["shape"]["actual_aspect"], a["shape"]["roundness"]))
print("  after,  asked in metres   : asked aspect %.2f, got %.2f, roundness %.2f"
      % (b["shape"]["asked_aspect"], b["shape"]["actual_aspect"], b["shape"]["roundness"]))
check("before: the fraction rectangle is 4x longer than wide", a["shape"]["asked_aspect"], 4.0, 0.05)
check("after: asked aspect is 1 (a circle)", b["shape"]["asked_aspect"], 1.0, 0.02)
check("after: roundness within the lattice (before was 0.20)", b["shape"]["roundness"], 0.9, 0.15)
check("after: placement in metres", b["placement"]["dist_m"], 0.0, 0.03)


print("\n11. a stripe painted across a part seam at half weight (the donkey's shoulder stripe)")
ts = swept_tube(nu=60, nt=48)
stripe = (ts["u"] >= 0.60) & (ts["u"] < 0.80)
col = [MARK if m else BASE for m in stripe]
rng = np.random.default_rng(0)
# the seam hands 92% of the stripe to the neighbouring part, so argmax counting misses it
w = np.ones(ts["n"])
owner = np.where(stripe & (rng.random(ts["n"]) < 0.92), 0.45, 0.55)
w[stripe] = owner[stripe]
no_w = measure(ts["u"], ts["theta"], col, Region((0.60, 0.80)), MARK)
with_w = measure(ts["u"], ts["theta"], col, Region((0.60, 0.80)), MARK, weights=w)
print("  before, no weights: argmax %.0f%%, by weight %.0f%%" % (100 * no_w["coverage"]["argmax"],
                                                                 100 * no_w["coverage"]["by_weight"]))
print("  after,  with weights: argmax %.0f%%, by weight %.0f%%, gap %.0f points"
      % (100 * with_w["coverage"]["argmax"], 100 * with_w["coverage"]["by_weight"],
         100 * with_w["coverage"]["gap"]))
if with_w["coverage"].get("note"):
    print("  note:", with_w["coverage"]["note"])
check("argmax counting misses the seam", with_w["coverage"]["argmax"], 0.08, 0.04)
check("weighted coverage sees it", with_w["coverage"]["by_weight"], 1.0, 0.01)
check("the gap is named", with_w["coverage"]["gap"], 0.92, 0.05)
check("no weights supplied: the two agree", no_w["coverage"]["argmax"] - no_w["coverage"]["by_weight"], 0.0, 1e-9)


print("\n12. a stripe that slants across the parameter space: a box is the wrong shape for it")
ts = swept_tube(nu=160, nt=320)
SLOPE, CU, CT0, HW, WIN = 0.50, 0.60, 1.05, 0.02, 0.15
dth = np.mod(ts["theta"] - CT0 + math.pi, 2 * math.pi) - math.pi
inside_window = np.abs(dth) <= WIN
stripe = inside_window & (np.abs(ts["u"] - (CU + SLOPE * dth)) <= HW)
col = [MARK if m else BASE for m in stripe]
box_tight = Region((CU - HW, CU + HW), (CT0 - WIN, CT0 + WIN))
par = Parallelogram(CU, CT0, HW, slope=SLOPE, half_theta=WIN)
rb = measure(ts["u"], ts["theta"], col, box_tight, MARK)
rp = measure(ts["u"], ts["theta"], col, par, MARK)
print("  asked as a box the caller would write (u %.3f-%.3f, theta +-%.2f): precision %.0f%%, recall %.0f%%"
      % (CU - HW, CU + HW, WIN, 100 * rb["precision"], 100 * rb["recall"]))
print("  asked as the stripe's own parallelogram        : precision %.0f%%, recall %.0f%%, du %+.4f, edge rms %.4f"
      % (100 * rp["precision"], 100 * rp["recall"], rp["placement"]["du"], rp["boundary"]["u"]["lo"]["rms"]))
check("box: it cuts the slanted paint (precision)", rb["precision"], 0.27, 0.08)
check("parallelogram: precision", rp["precision"], 1.0, 1e-9)
check("parallelogram: recall", rp["recall"], 1.0, 1e-9)
check("parallelogram: placement", rp["placement"]["du"], 0.0, 0.01)
check("parallelogram: boundary rms", rp["boundary"]["u"]["lo"]["rms"], 0.0, 0.01)

fat = inside_window & (np.abs(ts["u"] - (CU + SLOPE * dth)) <= 3 * HW)
col_fat = [MARK if m else BASE for m in fat]
box_hold = Region((CU - (SLOPE * WIN + 3 * HW), CU + (SLOPE * WIN + 3 * HW)), (CT0 - WIN, CT0 + WIN))
rf_box = measure(ts["u"], ts["theta"], col_fat, box_hold, MARK)
rf_par = measure(ts["u"], ts["theta"], col_fat, par, MARK)
print("  a stripe 3x too wide, asked as a box that holds it : precision %.0f%%, recall %.0f%%  (silent)"
      % (100 * rf_box["precision"], 100 * rf_box["recall"]))
print("  the same stripe, asked as the parallelogram        : precision %.0f%%, recall %.0f%%  (caught)"
      % (100 * rf_par["precision"], 100 * rf_par["recall"]))
check("box: blind to the width", rf_box["precision"], 1.0, 0.05)
check("parallelogram: catches the width", rf_par["precision"], 0.34, 0.10)

print("\n13. a stripe that curves: no box and no parallelogram describes it, so give a predicate")
tc = swept_tube(nu=160, nt=320)
dth = np.mod(tc["theta"] - CT0 + math.pi, 2 * math.pi) - math.pi
curve = CU + 0.06 * np.sin(3 * dth)
band = np.abs(tc["u"] - curve) <= 0.015
col = [MARK if m else BASE for m in band]
pred = PredicateRegion(lambda u, t: np.abs(u - (CU + 0.06 * np.sin(3 * (np.mod(t - CT0 + math.pi, 2 * math.pi) - math.pi)))) <= 0.015,
                       name="sinusoidal stripe (3 waves)", centre=(CU, CT0), u_extent=(0.0, 1.0))
box = Region((CU - 0.06, CU + 0.06), (CT0 - 0.15, CT0 + 0.15))
rb = measure(tc["u"], tc["theta"], col, box, MARK)
rp = measure(tc["u"], tc["theta"], col, pred, MARK)
print("  box: precision %.0f%%, recall %.0f%%" % (100 * rb["precision"], 100 * rb["recall"]))
print("  predicate: precision %.0f%%, recall %.0f%%, placement du %+.4f"
      % (100 * rp["precision"], 100 * rp["recall"], rp["placement"]["du"]))
print("  predicate boundary (numeric): %s" % (rp["boundary"].get("numeric")))
check("box: a curved stripe does not fit (precision)", rb["precision"], 0.05, 0.10)
check("box: a curved stripe does not fit (recall)", rb["recall"], 0.25, 0.20)
check("predicate: precision", rp["precision"], 1.0, 0.02)
check("predicate: recall", rp["recall"], 1.0, 0.02)
check("predicate: a numeric boundary is reported", 1 if rp["boundary"].get("numeric") else 0, 1, 0)


print("\n14. a thin region: the raster adapts to it, and refuses when even the finest cannot resolve it")
gu = np.linspace(CU - 0.10, CU + 0.10, 901)   # 901 so CU is an exact sample
gt = np.linspace(0.0, 2 * math.pi, 720)
GU, GT = np.meshgrid(gu, gt, indexing="ij")
tu = GU.ravel(); tt = GT.ravel()
paint_hw = 0.0002                             # the marking is 0.0004 wide everywhere
col = [MARK if abs(x - CU) <= paint_hw else BASE for x in tu]


def band(hw, name):
    return PredicateRegion(lambda u, t: np.abs(u - CU) <= hw, name=name, centre=(CU, CT0),
                           u_extent=(CU - 0.10, CU + 0.10))


r = measure(tu, tt, col, band(0.001, "1.6-cell stripe"), MARK)
nb = r["boundary"].get("numeric") or {}
print("  region 1.6 cells at 160: status %s, raster %d, %.1f cells across, mean %.5f u (truth 0.0008 u)"
      % (nb.get("status", "ok"), nb.get("nbins", 0), nb.get("width_cells", -1), nb.get("mean", float("nan"))))
check("thin region: measured, not refused", 1 if nb.get("status", "ok") != "refused" else 0, 1, 0)
check("thin region: raster grew past the default", nb.get("nbins", 0), 320, 0)
check("thin region: at least 3 cells across", nb.get("width_cells", 0), 3.2, 1.0)
check("thin region: edge distance in u units", nb.get("mean", -1), 0.0008, 0.0009)

r2 = measure(tu, tt, col, band(0.0002, "sub-3-cell stripe"), MARK)
nb2 = r2["boundary"].get("numeric") or {}
print("  region under 3 cells at 800: status %s, raster %d, reason: %s"
      % (nb2.get("status"), nb2.get("nbins", 0), (nb2.get("reason") or "")[:110]))
check("too-coarse region refuses", 1 if nb2.get("status") == "refused" else 0, 1, 0)
check("refusal names the raster", 1 if "too coarse" in (nb2.get("reason") or "") else 0, 1, 0)
check("refusal reports no number", 1 if nb2.get("mean") is None else 0, 1, 0)

r3 = measure(tu, tt, col, band(0.00005, "sub-cell stripe"), MARK)
nb3 = r3["boundary"].get("numeric") or {}
print("  region thinner than a cell: status %s, reason: %s" % (nb3.get("status"), (nb3.get("reason") or "")[:110]))
check("sub-cell region refuses", 1 if nb3.get("status") == "refused" else 0, 1, 0)
check("sub-cell refusal reports no number", 1 if nb3.get("mean") is None else 0, 1, 0)


print("\n15. every number carries its unit, and theta is always radians")
t15 = swept_tube(nu=80, nt=80)
col15 = paint(t15, 0.40, 0.60)
reg15 = Region((0.42, 0.58), (0.20, 1.00))
r15 = measure(t15["u"], t15["theta"], col15, reg15, MARK, u_length=4.0, radius=0.5)
lines15 = report_lines(r15)
txt = "\n".join(lines15)
for line in lines15:
    print("   " + line)
check("units line is present", 1 if "theta in radians" in txt else 0, 1, 0)
import re as _re
deg_numbers = [l for l in lines15 if _re.search(r"[-+]?\d+(\.\d+)?\s*(deg|\u00b0)", l) and not l.startswith("units:")]
check("no degree numbers anywhere", 0 if deg_numbers else 1, 1, 0)
check("wrapped marking: no theta boundary claimed",
      0 if any(l.startswith("boundary (theta edge") for l in lines15) else 1, 1, 0)
check("wrapped marking: the note explains it", 1 if "covers the whole angular span" in txt else 0, 1, 0)
check("metres given when scales are supplied", 1 if " m)" in txt else 0, 1, 0)
check("boundary rms carries a unit", 1 if "rms " in txt and " u (" in txt else 0, 1, 0)
raw15 = measure(t15["u"], t15["theta"], col15, reg15, MARK)
txt2 = "\n".join(report_lines(raw15))
check("unscaled report says RAW", 1 if "RAW" in txt2 else 0, 1, 0)
check("unscaled report claims no metres", 1 if " m)" not in txt2 else 0, 1, 0)
off15 = measure(t15["u"], t15["theta"], paint(t15, 0.40, 0.60, t_lo=0.30, t_hi=1.10), reg15, MARK,
                u_length=4.0, radius=0.5)
op = off15["placement"]
check("distance is formed in metres, never mixed", op["dist_m"],
      math.hypot(op["du"] * 4.0, op["dtheta"] * 0.5), 1e-9)
check("distance line is in metres",
      1 if any("distance" in l and l.rstrip().endswith("m") for l in report_lines(off15)) else 0, 1, 0)
pred15 = PredicateRegion(lambda u, t: (np.abs(u - 0.50) <= 0.08) & (np.abs(np.mod(t, 2 * math.pi) - 0.60) <= 0.40),
                         name="raw band", centre=(0.50, 0.60), u_extent=(0.42, 0.58))
txt3 = "\n".join(report_lines(measure(t15["u"], t15["theta"], col15, pred15, MARK)))
check("numeric boundary is labelled RAW without scales", 1 if "RAW" in txt3 else 0, 1, 0)


print("\n16. paint outside the region is split into solid marking, a soft ramp and a third colour")
gu = np.linspace(0.30, 0.70, 401)
gt = np.linspace(0.0, 2 * math.pi, 200)
GU, GT = np.meshgrid(gu, gt, indexing="ij")
su_ = GU.ravel(); st_ = GT.ravel()
base = np.array(BASE); mark = np.array(MARK); third = np.array([0.10, 0.30, 0.85])
strength = np.zeros(su_.size)
d = su_ - 0.50
strength[np.abs(d) <= 0.02] = 1.0
strength[(d < -0.02) & (d >= -0.03)] = 1.0
ramp = (d > 0.02) & (d <= 0.05)
strength[ramp] = 1.0 - 0.85 * (d[ramp] - 0.02) / 0.03
col16 = base[None, :] + strength[:, None] * (mark - base)[None, :]
oth = (d > 0.05) & (d <= 0.055)
col16[oth] = third
marked16 = (strength > 0.15) | oth
reg16 = Region((0.48, 0.52), (0.0, 2 * math.pi))
r16 = measure(su_, st_, col16, reg16, MARK, marked=marked16)
sp = r16.get("spill") or {}
print("  outside %d: solid %d, ramp %d (mean %.2f), third colour %d; precision %.0f%%, solid-only %.0f%%"
      % (sp.get("n_outside", 0), sp.get("solid", 0), sp.get("ramp", 0), sp.get("mean_ramp") or 0,
         sp.get("other", 0), 100 * (r16["precision"] or 0), 100 * (sp.get("precision_solid") or 0)))
for line in report_lines(r16):
    if "outside the region" in line or "counting only solid" in line:
        print("   " + line)
check("spill: solid overshoot counted", 1 if sp.get("solid", 0) > 0 else 0, 1, 0)
check("spill: soft ramp counted", 1 if sp.get("ramp", 0) > 0 else 0, 1, 0)
check("spill: third colour counted", 1 if sp.get("other", 0) > 0 else 0, 1, 0)
check("spill: ramp is softer than solid", sp.get("mean_ramp") or 1.0, 0.5, 0.35)
check("spill: solid-only precision is higher",
      1 if (sp.get("precision_solid") or 0) > (r16["precision"] or 0) else 0, 1, 0)
check("spill: the report says so", 1 if any("outside the region" in l for l in report_lines(r16)) else 0, 1, 0)


print("\n%d failure(s)" % len(fails))
if fails:
    print("failed:", ", ".join(fails))
sys.exit(1 if fails else 0)
