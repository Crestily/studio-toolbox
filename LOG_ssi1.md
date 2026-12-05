# LOG_ssi1: capability 2, surface-surface intersection
Files: core/ssi1.py, scenes/ssi1_bodies.py (core/freeform1.py gained grid_fast and flip_b). Run: python3 scenes/ssi1_bodies.py, about 45 s, 0 failed.
METHOD: SAMPLED THEN REFINED, NOT MARCHED. All triangle pairs are intersected, endpoints merged and chained, every point Newton-refined to ~1e-13, densified to a chord tolerance. Nothing is seeded, so a second loop cannot be skipped the way a seeded marcher skips it. Price: anything smaller than a mesh cell is invisible, and the engine does not know.
LOOP COUNT KNOWN INDEPENDENTLY: scipy.ndimage.label region counting on a 1200x1200 analytic height grid (loops = regions above + regions below - 1), plus the analytic saddle height. Shares no code with ssi1.
LIMIT DEMONSTRATED: a 0.22 mm loop on a 2.5 mm cell is missed at n and 2n and verify says stable. Engine 0, truth 1.
NEAR-SADDLE BAND (measured, not a pass): count wrong at c-saddle +0.05 and +0.01 at n=48 (merged hills). The verify rerun flagged both unstable, +0.01 by length change (counts equal at 1/1), not by count. A silent wrong row exists somewhere closer to the saddle; the band was not swept finer.
PREDICTION that landed: wrong at n for c-saddle < 0.1, right at 2n down to ~0.03: +0.05 wrong at n, right at 2n.
NOT DONE: tangential contact classification, branch points/self-intersection beyond reporting 'junction', trimmed surfaces (capability 3), exact (not chord-tolerance) curves.
