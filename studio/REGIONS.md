# Best-so-far per region (regression guard)

Rule: a region only gets replaced when the new render is judged better than the snapshot held here.
When a region improves, copy the scene to best/<region>_<HHMM>.py and update this table.
Never let work on one region overwrite a better snapshot of another.

| region  | best snapshot | when | what was best about it | known worse versions |
|---------|---------------|------|------------------------|----------------------|
| front / nose | (being restored) | - | v1 hh2 (car_scene.py) front reads closest: kidneys taller and separated, nose tapers in plan, chin has real intakes | v3 st9-st13 nose widened by PLANW, front became a flat wide band |
| cabin / greenhouse | best/cabin_2130.py | 9:30 PM | straight tumblehome, tight roof edge, roof peak behind front seats | any pre-9:25 scene (domed roof) |
| wheels | best/wheels_2104.py | 9:04 PM | 20-fold thin double spokes, rim 0.292, 0.115 sidewall, tight arch gap | v1 (fat 5-spoke) |
| flanks | best/flanks_2118.py | 9:18 PM | hard shoulder line, door scoop, door gaps, sharp sill | v1 (soft, no gaps) |
| rear | (not yet improved) | - | v1 hh2 rear with deck lip and exhausts | v3 rear still plain |

## Dec 3 22:40 - structure pass rebuilt on the 117-tool core9 (M4)
- GAIN: nose plan taper (wid_s, 0.70 half-width at the tip) reads in front and 3/4 - the front face is no longer a wide flat wall.
- GAIN: proud kidney panel (50 mm, crease_join k=0.008) with taller pockets - the grille reads as a raised frame.
- GAIN (small): rolled arch lips (opening_lip) and the rear diffuser recess.
- REGRESSION FOUND AND REVERTED: plan_taper_above tumblehome (0.845 -> 0.615 above z=0.97) wrecked the greenhouse in side and rear 3/4 - the glass turned into bright wedges. The r3 loft already insets the cabin, so the lean was a second narrowing on top. Removed.
- FIXED: first lamp slot (wrapped_cut 30 mm wide, 30 mm deep) cut the front corner apart in the low view. Narrowed to 16 x 22 mm and moved forward; now a subtle blade line, not counted as a win.
- BUG FOUND in my own tool: crease_join was smax (intersection) and deleted the whole body when a proud panel was unioned. It is smin now.
- Best so far per region: front / front 3/4 = structure scene. Side, rear 3/4, rear, top = r3 scene (m4.py). Low front = r3 still reads better.
