# Bicycle agent log
## core41: direct-mesh kit and the race bicycle scene (2026-12-04 12:32 PST, bicycle agent)
core41.py: sweep (section moved along a spline, superellipse exponent, equal arc-length rings, capped), lathe,
plate (polar grid with outline fn and keep-mask), rods, array_polar, array_copies, along_path (copies riding a
curve), racetrack (hull belt round circles), curve1d, mirror_mesh, place/frame/rot. No object names in the tool code.
scenes/race_bike.py: frame, fork, cockpit, saddle, wheels (rim, tyre, hub, 28 spokes), disc rotors, chainrings,
11-speed cassette, cranks, pedals, chain links, rear and front derailleur: all from those tools. Renders in ~3 s;
scripts/hq.sh renders big at SS=1 to fit the 2 GB box (SS=2 at 1500x1000 is killed).

## pass 7: smooth union (core41.sweep_field + core41.fuse)
sweep_field(ctrl, section, ...) = the solid a sweep() would wrap, as a signed distance function. fuse(fields, k, h) = polynomial smooth-min of any fields with fillet radius k, meshed by core12.mesh_extract. General (tubes, branches, beams, ribs). Frame is now one fused shell (FK=0.014). Proportions re-measured from the reference image: wheelbase, head height, top tube, saddle height and setback, fork slimmer/straighter.
Score 79.5 (raw render _bike14_side.png vs bike_ref.png, scorer commit 582b52f).

## pass 8: hoods and levers, hose routes, tube mass, fork fused into frame
Fork blades and crown are now fields in the same fuse() call as the frame (one shell). Hoods longer with a raised nose, longer curved levers, hoses routed along the down tube and chain stay with computed points. Down tube, head tube, seat tube heavier.
