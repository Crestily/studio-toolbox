# Defect families

Shared, cross-lane. A family entry states the mechanism in general terms; each lane lists its own instances under it with the
commit where it was fixed. No lane owns a family entry and no lane gets to quote it as "their" defect.

---

## F1. An identifier used after the thing it indexes has been rebuilt

An index, offset, key or position is produced against one array (or ring, or record set), the array is then rebuilt, reduced,
filtered or reordered, and the identifier is used against the new array as if nothing had moved. The failure is silent
whenever the stale identifier still lands inside the new array: nothing raises, a value is read from the wrong element, and
every local check on the result can pass. It is not an off-by-one and not a bounds bug - the numbers are all in range and all
plausible.

The general test: for every identifier that crosses a rebuild, say which array it is an index INTO, and check that the two
arrays have the same length and the same order. If the answer is "it was built from the same polygon", check whether the
polygon was reduced in between.

### Instances, boolean lane
1. An id resolved outside the array the record was written from.
2. Coordinates read as ids (a position passed where an index was expected).
3. A face index surviving a rebuild of the face list.
   (Commits for these three belong to the boolean lane's own record, docs/LOG_bool1.md; not filled in here.)

### Instances, trim/boolean-surface lane
4. `trimbool1.patch_tri` keyed its collinear-boundary-sample table by ORIGINAL loop indices, while ear-clipping returns
   POSITIONS in the reduced ring. The lookup almost never matched, the samples between reduced vertices were dropped, and a
   seam that is straight in parameter space but curved in 3D became a straight chord. Both halves of a two-patch shell dropped
   it the same way, so neither half looked wrong on its own. Fixed eccedb7 (local 4367bda), pinned by core/test_patch_tri.py.
