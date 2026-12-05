"""patch_tri must keep every boundary sample it is given, including samples that are collinear in PARAMETER space.

Found 2026-12-05 building the curved-seam shell: the seam is a straight line in uv, so its 12 samples are collinear in uv but
up to 6.55 mm apart ON THE SURFACE. The collinear-collapse step reduced them away and the re-insertion lookup was keyed by
original loop indices while earclip returns positions, so the lookup almost never matched: the samples were dropped and the
curved seam silently became a straight chord. Both halves dropped it the same way, so nothing looked wrong locally.
"""
import sys, numpy as np
sys.path.insert(0, 'core')
import trimbool1 as tb
import bool1


class S:
    def point(self, u, v):
        return np.array([u, v, 10.0 + 0.5 * u])


def test_collinear_uv_samples_survive_on_a_curved_surface():
    # square with a chord at u = 1 whose 9 samples are collinear in uv but spread over z = 10.5 .. 14.5
    M = 9
    chord = [np.array([1.0, 0.0 + k / (M - 1.0) * 2.0]) for k in range(M)]
    loop = np.array(chord + [np.array([2.0, 2.0]), np.array([2.0, 0.0])])
    p = tb.patch_tri(S(), loop, refine=1)
    want = np.array([S().point(u, v) for u, v in chord])
    d = np.linalg.norm(want[:, None, :] - p['V'][None, :, :], axis=2)
    assert (d.min(axis=1) < 1e-12).all(), 'chord samples dropped: %d of %d present' % (int((d.min(axis=1) < 1e-12).sum()), M)
    # and the patch must be open with exactly the given boundary
    import bool1
    ck = bool1.check((p['V'], p['F']))
    assert ck['nonmanifold_edges'] == 0 and ck['flipped_edges'] == 0, ck
    assert ck['boundary_edges'] == len(loop), ck['boundary_edges']


    print('test_patch_tri: ok')


if __name__ == '__main__':
    test_collinear_uv_samples_survive_on_a_curved_surface()
