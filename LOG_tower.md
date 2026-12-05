
## Duplicate faces and folds on the 120 m tower, with the tolerance that produced the count

Measured on the merged body in exports/twr1_mesh_cut.npz (180 078 verts, 360 154 faces, one body after the boolean,
written by scenes/exp_cut_twr1.py which reopens and counts its own file): median edge of THIS mesh 0.4101 m, edge length
p1 0.0323 m and p99 1.6044 m. The wide edge range is why the tolerance has to be stated.

  tolerance 0.5 per cent of the median edge (0.0021 m):  0 duplicate faces of 360 154
  tolerance 2.0 per cent of the median edge (0.0082 m):  2 duplicate faces of 360 154 (0.0006 per cent)
  tolerance 10.0 per cent of the median edge (0.0410 m): 2 duplicate faces of 360 154

So the count is 2, and it is stable from 2 to 10 per cent, which is what makes it a real pair rather than a hash
artefact: a hash cell shared by two slivers shows up at a loose tolerance and disappears at a tight one, and this one
does not. The pair sits at (-3.531, -11.718, 33.600) m, faces 360 144 and 360 149 - the z = 33.600 plane, which is the
soffit of the opening, i.e. the top edge of the recess where the cutter's top face meets the wall it was cut from.
At 0.5 per cent it is not detected, so the pair's separation is between 0.0021 and 0.0082 m.

Topology of the same body: closed True, manifold True, boundary edges 0, non-manifold edges 0, flipped edges 0, volume
84 819.48 m3. So the 2 duplicates do not tear the mesh: they are a zero-thickness fold inside a closed, manifold body,
which is why nothing downstream has ever failed on them.

THE CAVEAT THAT MAKES THE NUMBER COMPARABLE TO NOTHING ELSE: the detector hashes vertices into cells of tol_factor x the
tested mesh's own median edge, so this count is on the merged body and is not comparable to a count per drum (each drum
has its own median edge), and it is not comparable to a count on the same tower at another sampling density. Any quoted
duplicate count from this repo must carry its tolerance and its mesh. The count at 0.5 per cent is 0 and the count at
2 per cent is 2, and both are true statements about the same mesh.
