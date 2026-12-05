"""Force bool1's repair ON for a build, and hand back the repair's own line verbatim.

WHY THIS FILE EXISTS. bool1.REPAIR_ON_DEFECT is off by default, and with it off the stair's newel/tread union raises on
a THREE-FACE HOLE at the tread root. With it on the body builds closed and the repair reports what it did:
  "+3 faces, volume change 2.05e-16 relative (raw 0 non-manifold / 0 flipped / 9 boundary)"
A 2e-16 volume delta means the repair closed a hole in the triangulation and did not move the object. That line belongs
on every sheet drawn from a repaired build: it is the difference between "this body needed repairing" and "this body is a
different body". Import this module AFTER core/ is on sys.path and BEFORE the build is called.
"""
import bool1

bool1.REPAIR_ON_DEFECT = True
