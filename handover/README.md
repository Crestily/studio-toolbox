# Handover: junction meshes for the blend agent

Three junction meshes as plain triangle data, so the blend agent can measure against the same geometry instead of
rebuilding it. Each `.npz` holds `V` (n,3 float, metres, z-up), `F` (m,3 int), `joint_centre`, `rho`, `h`, `collar`.

**CORE: every number below was built and measured with the surface kernel `core/core41.py` at `0b825e6`, clean tree, and with the cap as the sweep's own limit (`core41.SWEEP_CAP_LIMIT = 1`, set by the scene).** A number is only
comparable to another number built on the same core: `core/core41.py` changed at 15:36-15:39 tonight (rim band
6 mm -> 0.2 mm, SWEEP_CAP default 0) and moved the collar-on count from 18 of 4,374 (0.41%) to 16 of 4,371 (0.37%)
with no change to the scene. `core/provenance.py` now makes this mechanical: `require_clean()` refuses to write a
number from a dirty tree, and every npz carries `core_commit`, `core41_commit`, `tree_dirty` and `stamp_utc`. All three now carry `core41_commit 0b825e6` and were built on a clean tree at `c1f277b`.

**The ear row is cap-sensitive and the head-neck is not.** core41 9cf0e9f refuses `cap='round'` on a non-elliptical
section (this head: superellipse n = 2.15, 6.21 mm = 3.5% off its bounding ellipse against a 1% tolerance) and
otherwise silently degrades ROUND -> FLAT. The scene therefore sets `core41.SWEEP_CAP_LIMIT = 1`, which keeps a closed
dome. Measured at h 0.010, rho 0.090 on the head-neck: FLAT gives 194 of 5,529 (3.51%) with 8 fold-backs; the limit cap
gives 18 of 4,388 (0.41%) with 0. On the ear the ear band (z > 1.68) includes the ear tips, so the cap is inside the
measured region: the ellipsoid dome read 16 of 15,988 (0.10%) and the limit cap reads 79 of 15,982 (0.49%). Both are
fold-back 0 and UNSUPPORTED, but an ear number is only comparable to another ear number built with the same cap.

**Later kernel reading, for comparison:** on `core41 74391f2` the collar-on head-neck case reads 5,830 verts, 16 of
4,407 edges >25 (0.36%), fold-backs 0, closest 0.0065 m = 0.65 cells, with grid phase (0.000, 0.000, 0.000) at
(+0.7, -0.1, +1.3) m. The table below is the `0b825e6` build; the two are the same class and the collar comparison is
unchanged. The tools print the kernel hash and the grid phase beside every count, so a reader can tell which build a
number came from without asking.

**Compare the FRACTION, not the totals, across builds.** A count that moves with the tessellation is not a defect
count: the same case read 18 of 4,388 (0.41%) on `0b825e6`, 16 of 4,407 (0.36%) on `74391f2` and 18 of 4,409 (0.41%) on
`5a3116d` while the vertex count wandered from 5,716 to 5,830. If you measure a blend against one of these meshes and
compare edge TOTALS with a number from a different kernel, you will see the tessellation, not your blend. The npz carries
its kernel hash, so check it first.

**STATUS: UNSUPPORTED at these cell sizes.** Every row's closest approach is under the 1.5-cell line, so none of
the fold-back zeros is certified against a cell change. The column is the reason; read it before the count.

| file | what | h | verts | edges >25 deg in band | fold-backs | closest approach | status |
|---|---|---|---|---|---|---|---|
| `horse_headneck_collar_on.npz` | head-neck, collar on | 0.010 | 5,716 | 18 of 4,388 (0.41%) | 0 | 0.0061 m = 0.61 cells | UNSUPPORTED (<1.5 cells) |
| `horse_headneck_collar_off.npz` | head-neck, collar off | 0.010 | 5,496 | 66 of 4,913 (1.34%) | 5 | 0.0002 m = 0.02 cells | fold-backs real: two sheets 0.2 mm apart |
| `horse_ear.npz` | ear junction alone | 0.004 | 7,071 | 79 of 15,982 (0.49%) | 0 | 0.0027 m = 0.67 cells | UNSUPPORTED (<1.5 cells) |

The collar-off row is the baseline the collar exists to fix: 5 fold-backs with the sheets 0.2 mm apart. The
collar removes both the pinch and 46 of the 64 crease edges.

The ear row was rebuilt twice on the current core and hashes identically both times (7,072 verts, V
`56c5833b6382`): 16 of 15,988 (0.10%), against 7,077 and 12 of 15,996 (0.08%) from the old script. The ear numbers MOVED, so any ear figure quoted from the
single-process build is from a different geometry. V hash of the committed ear mesh: `56c5833b6382`, F `75f5356c214f`.

Builds are deterministic: the collar-off case run twice in fresh processes gives identical vertex and face hashes
(V `4066d2c17a73`, F `396b6f75e3a2`) and identical counts. An earlier 59-edge / 0-fold-backs reading came from
passing the collar AMPLITUDE (0.040) where the module wants a MULTIPLIER, so it was a collar-off build with a
vestigial collar - not from state leaking between builds, which was tested and does not happen (two builds of the
same case in one process hash identically). `build_junction_cases.py` still runs one case per process, as hygiene.

Band definitions are the ones in `core/measure_horse_head.py`: head-neck is edge midpoint x 0.85-1.00, z 1.45-1.75;
ears is z > 1.68, x > 0.82. `closest approach` is the smallest distance between two vertices of the band that do not
share an edge, i.e. the gap between the two sheets that could pinch.

**Read the closest-approach column before quoting a fold-back zero.** All three sit under 1.5 cells, so under the
house rule (a zero fold-back count is not a pass without its closest approach) none of these zeros is certified
against a cell change. At h 0.005 the same gaps would be 1.2-1.3 cells and the question is open.

    import numpy as np
    d = np.load('handover/horse_headneck_collar_on.npz'); V, F = d['V'], d['F']

Rebuild any of them with `python3 -u handover/build_junction_cases.py` (builds all three; ~70 s per case).

`scenes/skin_horse.py` takes `HCOLLAR=0` to switch the head-root collar off and `HCOLLAR=1` (default) for the
shipped 0.040 collar. The flag is a multiplier on the collar terms only; nothing else changes between the builds.
