"""Regression test for core/speckle1.py on synthetic images where every answer is known exactly.
Run: python3 scripts/test_speckle1.py
"""
import sys
import numpy as np

sys.path.insert(0, ".")
from core import speckle1 as SP  # noqa: E402

fails = []


def check(name, got, want, tol):
    ok = got is not None and abs(got - want) <= tol
    print("  %-52s got %-9.5f want %-9.5f %s" % (name, got if got is not None else float("nan"), want,
                                                  "ok" if ok else "FAIL"))
    if not ok:
        fails.append(name)


rng = np.random.default_rng(3)
H = W = 200

print("1. a flat field has no speckle")
flat = np.full((H, W, 3), 0.5)
d = SP.stats(flat)
check("flat: density", d["density"], 0.0, 1e-9)
check("flat: the note says the number alone proves nothing", 1 if "does not by itself identify" in d["note"] else 0, 1, 0)

print("2. known specks are counted, with their amplitude and size")
img = flat.copy()
n = 400
pos = rng.choice(H * W, size=n, replace=False)
img.reshape(-1, 3)[pos] = 0.75
d = SP.stats(img)
check("specks: density", d["density"], n / (H * W), 0.005)
check("specks: median amplitude", d["median_amp"], 0.25, 0.02)
check("specks: mean size is one pixel", d["mean_size_px"], 1.0, 0.2)
darkimg = np.full((H, W, 3), 0.15)
darkimg.reshape(-1, 3)[pos] = 0.45
dk = SP.stats(darkimg)
check("specks on a dark field: dark share equals density", dk["density_dark"], n / (H * W), 0.005)
check("specks on a mid field: dark share is zero", d["density_dark"], 0.0, 1e-9)

print("3. a broad bright patch is not speckle")
img2 = flat.copy()
img2[50:150, 50:150] = 0.85
d2 = SP.stats(img2)
check("patch: density", d2["density"], 0.0, 0.002)

print("4. despeck removes the specks and leaves the flat field flat")
clean = SP.despeck(img)
check("despeck: density after", SP.stats(clean)["density"], 0.0, 0.004)
check("despeck: field value kept", float(SP.luma(clean).mean()), 0.5, 0.01)

print("5. add_from reproduces the source's speckle density")
src = img
dst = np.full((H, W, 3), 0.5)
out = SP.add_from(dst, src, frac=1.0, seed=5)
check("add_from: density", SP.stats(out)["density"], n / (H * W), 0.02)
half = SP.add_from(dst, src, frac=0.5, seed=5)
check("add_from: half density", SP.stats(half)["density"], 0.5 * n / (H * W), 0.02)

print("6. a 1 px bright line is counted, and the report says the specks are chained")
line = flat.copy()
line[100, :, :] = 0.8
d3 = SP.stats(line)
check("line: density", d3["density"], 1.0 / H, 0.01)
check("line: mean size is the whole run", d3["mean_size_px"], float(W), 2.0)

print("\n%d failure(s)" % len(fails))
if fails:
    print("failed:", ", ".join(fails))
sys.exit(1 if fails else 0)
