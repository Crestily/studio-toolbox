# SHEET: one sheet function for every scene

`core/sheet1.py` draws the picture of record. A scene calls it; a scene never composes its own layout.

```python
import sheet1
im, scale, h8 = sheet1.make_sheet(
    meshes,                     # (V, F) or a list of them
    verdict,                    # see keys below
    'renders/x_p3_%s.png' % h8, # path
    title='x pass 3',
    declared=[('cell', 0.0035, 'm')],   # or leave None: gate.declare records automatically
)
```

verdict keys (missing ones print as "not measured"):
```python
dict(folds=0,
     resolution_floor=dict(closest_m=..., cell_m=..., h_m=..., ok=True),
     self_intersection=dict(verdict='PASS', n_crossing_pairs=0, n_duplicate_faces=0),
     creases=dict(fraction=..., count=..., angle_deg=25.0, h_m=...),
     pass_no=3)
```

The sheet, top to bottom: verdict line in fixed words (a PASS under 1.5 cells prints UNSUPPORTED inside the
line); DECLARED VALUES block; views at one shared scale with a scale bar; hash, source commit and pass number
in the corner. View labels state only which axis the view looks along ("along +Z (plan)", "along +X", "along
+Y", "ISO (orthographic)") plus the extents under each panel: a bbox cannot know which way is front, so no
label claims one.

More panels:
- `views=[(label, R), ...]` - your own cameras; R rows are right, up, depth. Default: one per axis plus ISO.
- `sections=[dict(img=<PIL or array>, caption='section at z = 1.14 m', area=(520, 520)), ...]` - PRE-RENDERED
  panels. sheet1 places them and prints their captions; it never computes a section.

Pinned in `core/test_sheet1.py`: verdict words, the UNSUPPORTED flag, axis-only labels, the shared scale, the
hash, section placement.
