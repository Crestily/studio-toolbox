
## Dec 3 22:40 - structure pass rebuilt on the 117-tool core9 (M4)
- GAIN: nose plan taper (wid_s, 0.70 half-width at the tip) reads in front and 3/4 - the front face is no longer a wide flat wall.
- GAIN: proud kidney panel (50 mm, crease_join k=0.008) with taller pockets - the grille reads as a raised frame.
- GAIN (small): rolled arch lips (opening_lip) and the rear diffuser recess.
- REGRESSION FOUND AND REVERTED: plan_taper_above tumblehome (0.845 -> 0.615 above z=0.97) wrecked the greenhouse in side and rear 3/4 - the glass turned into bright wedges. The r3 loft already insets the cabin, so the lean was a second narrowing on top. Removed.
- FIXED: first lamp slot (wrapped_cut 30 mm wide, 30 mm deep) cut the front corner apart in the low view. Narrowed to 16 x 22 mm and moved forward; now a subtle blade line, not counted as a win.
- BUG FOUND in my own tool: crease_join was smax (intersection) and deleted the whole body when a proud panel was unioned. It is smin now.
- Best so far per region: front / front 3/4 = structure scene. Side, rear 3/4, rear, top = r3 scene (m4.py). Low front = r3 still reads better.
