# Dependencies

What the repo needs beyond the Python standard library, with the version each was validated at. AN INSTRUMENT WHOSE
DEPENDENCY IS NOT RECORDED CANNOT BE REBUILT ON A FRESH BOX - the record does not determine the result - so every module
that needs something here names it in its import and fails loudly when it is missing. No silent fallbacks: a fallback that
produces a plausible number is worse than an import error.

| package | version validated | used by | why |
| --- | --- | --- | --- |
| numpy | 1.26 (box default) | everything | arrays, the whole engine |
| scipy | 1.x (box default) | core/fancover1.py, core/fanchord1.py, core/skin1.py where labelled; tools/studio_inspect/pack.py (spatial.cKDTree) | distance transforms, component labelling, sparse graphs; the joint-contact check, which refuses by name (exit 3, no artifacts) rather than reporting no contacts when it cannot run |
| shapely | 2.1.2 | core/fanexact1.py | EXACT polygon-boolean coverage for closure claims - the independent route that shares no code with the raster |
| matplotlib | 3.x (box default) | render probes | tail/plate/feet renders |
| Pillow | 9.x (box default) | scenes/eagle_render.py, tools/studio_inspect | four-view sheets, inspection sheets |
| playwright | 1.x (pip) + Chrome at /usr/bin/google-chrome or $STUDIO_CHROME | tools/studio_inspect/sheets.py | renders the viewer page into the clay and inspection sheets; imported only when a sheet is drawn and checked before any artifact is written (exit 3 names it) |

Install for a fresh box: `pip install numpy scipy shapely==2.1.2 matplotlib pillow playwright`.

core/fanexact1.py raises SystemExit with a named message when shapely is absent and deliberately does not fall back to
the raster, because the raster is the instrument it checks rather than a substitute for it.
