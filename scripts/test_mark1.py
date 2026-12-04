"""Regression test for core/mark1.py on a synthetic swept tube, where every answer is known exactly.

Each case states the number the ruler must produce. The tube is a cylinder: u is the axial fraction 0..1, theta the
angle in radians, so a marking painted at a known (u, theta) has a known distance from the region that was asked for.
Run: python3 scripts/test_mark1.py
"""
import math
import sys

import numpy as np

sys.path.insert(0, ".")
from core.mark1 import Region, measure, report_lines, swept_tube  # noqa: E402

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

print("\n%d failure(s)" % len(fails))
if fails:
    print("failed:", ", ".join(fails))
sys.exit(1 if fails else 0)
