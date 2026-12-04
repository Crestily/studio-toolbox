# Handover: junction meshes for the blend agent

Three junction meshes as plain triangle data, so the blend agent can measure against the same geometry instead of
rebuilding it. Each `.npz` holds `V` (n,3 float, metres, z-up), `F` (m,3 int), `joint_centre`, `rho`, `h`, `collar`.

**STATUS: UNSUPPORTED at these cell sizes.** Every row's closest approach is under the 1.5-cell line, so none of
the fold-back zeros is certified against a cell change. The column is the reason; read it before the count.

| file | what | h | verts | edges >25 deg in band | fold-backs | closest approach | status |
|---|---|---|---|---|---|---|---|
| `horse_headneck_collar_on.npz` | head-neck, collar on | 0.010 | 5,709 | 18 of 4,374 (0.41%) | 0 | 0.0065 m = 0.65 cells | UNSUPPORTED (<1.5 cells) |
| `horse_headneck_collar_off.npz` | head-neck, collar off | 0.010 | 5,494 | 64 of 4,889 (1.31%) | 5 | 0.0002 m = 0.02 cells | fold-backs real: two sheets 0.2 mm apart |
| `horse_ear.npz` | ear junction alone | 0.004 | 7,072 | 16 of 15,988 (0.10%) | 0 | 0.0027 m = 0.67 cells | UNSUPPORTED (<1.5 cells) |

The collar-off row is the baseline the collar exists to fix: 5 fold-backs with the sheets 0.2 mm apart. The
collar removes both the pinch and 46 of the 64 crease edges.

The ear row was rebuilt in a fresh process: 7,072 verts and 16 of 15,988 (0.10%), against 7,077 and 12 of 15,996
(0.08%) from the old single-process script. The ear numbers MOVED, so any ear figure quoted from the
single-process build is from a different geometry. V hash of the committed ear mesh: `56c5833b6382`, F `75f5356c214f`.

Builds are deterministic: the collar-off case run twice in fresh processes gives identical vertex and face hashes
(V `4066d2c17a73`, F `396b6f75e3a2`) and identical counts. An earlier 59-edge / 0-fold-backs reading came from
building the collar-off case second in the same process as the collar-on case; module state leaked between them.
`build_junction_cases.py` now runs one case per process.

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
