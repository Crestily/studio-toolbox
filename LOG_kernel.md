# LOG_kernel - the kernel/sweep work, owned by the kernel agent
Shared docs/LOG.md is written by a dozen agents and a rebase with -X theirs can drop entries silently, so every
kernel note lives here from now on. Append only.

## 14:57 - curve1d is pure; sweep metric v2 measures the superellipse exactly
- `curve1d` smoothing moved onto a fixed grid of its own: 5-tap binomial (1 4 6 4 1)/16, taps 0.01 apart in u, odd
  reflection at the end knots. It used to smooth over whatever sample array the caller handed in, so u = 0.5 read
  0.17348 with 101 samples and 0.18268 with 9. Every section built with curve1d moved about 0.5 mm. The contract is in
  the docstring; `scenes/curve_pure_test.py` pins it (probe u INSIDE the sorted array, `OLD=1` as a failing control).
- Nothing else in core41, skin1 or engine had that fault shape: a scan of roll/convolve/gradient/cumsum/median/mean/max/
  min/sort inside functions that take u found no hits, and the np.gradient and max calls in the frames and the sweep are
  path-based.
- `SWEEP_METRIC_VERSION` 2 is the default (`SWEEP_METRIC=1` restores v1, bit-identical on the regress set). The
  superellipse default now measures the exact distance to its outline: 0.01 mm against a brute-force reference and
  |grad| 1.000 at w/h 1.2 / 2.5 / 5 and n 2 / 2.6 / 3.2 / 5, where v1 was 2.3 mm median, 17 mm max and |grad| 0 to 4.2.
  Flat caps: max 0.5 mm within 3 mm of the end plane. RENDERS BEFORE V2 AND AFTER ARE NOT COMPARABLE.
- Known limit, unchanged by v2: the round cap's rim corner (dome meeting the section) is a blend, not a distance, up to
  13 mm wrong within 3 mm of the cap surface at w/h 4. The seam at the end plane is exact (0.0000 mm jump).
- The exact path built a (n, 128, 2) outline array for the whole query set, 391 MB at 200k points, which OOM-killed the
  horse build (skin_horse meshes at import). Chunked at 8192 points now; the v1 regress check after the change is still
  all 15 arrays identical.
- NEXT, top of queue: rings must stitch by ARC-LENGTH FRACTION of the outline, not by angular parameter. One cause, two
  symptoms: open boundary edges and crossings confined to a ring band, both appearing only when the outline's radius
  varies with the parameter. The angular rule is valid only for a radially scaled circle.
