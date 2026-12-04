# Bicycle agent log
## core41: direct-mesh kit and the race bicycle scene (2026-12-04 12:32 PST, bicycle agent)
core41.py: sweep (section moved along a spline, superellipse exponent, equal arc-length rings, capped), lathe,
plate (polar grid with outline fn and keep-mask), rods, array_polar, array_copies, along_path (copies riding a
curve), racetrack (hull belt round circles), curve1d, mirror_mesh, place/frame/rot. No object names in the tool code.
scenes/race_bike.py: frame, fork, cockpit, saddle, wheels (rim, tyre, hub, 28 spokes), disc rotors, chainrings,
11-speed cassette, cranks, pedals, chain links, rear and front derailleur: all from those tools. Renders in ~3 s;
scripts/hq.sh renders big at SS=1 to fit the 2 GB box (SS=2 at 1500x1000 is killed).
