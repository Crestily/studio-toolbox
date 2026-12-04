"""Envelope construction: the pinned cases. Run: python3 core/test_form2.py"""
import sys, os
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import form2 as E
import form1 as F
import formcheck1 as K

SPINE = np.array([[0, 0, 0], [0.22, 0.055, 0.075], [0.50, 0.030, 0.115], [0.76, -0.055, 0.070], [0.98, -0.020, -0.020]])


def opened(f=0.45):
    s = SPINE.copy(); s[:, 1:] = SPINE[:, 1:] * f; return s


def test_contains_a_real_surface():
    """An envelope round the freeform mass contains every one of its vertices, and the mass is a valid closed mesh."""
    V = np.load('renders/form1/freeform.npz')['V']
    m, rep = E.fit(opened(), V[::5], n_keys=7, margin=0.01)
    ok, out, worst, clear = E.contains(m, V)
    assert ok and out == 0, (out, worst)
    # KNOWN SHORTFALL: the requested margin is not the achieved clearance. contains() reports the distance to the nearest
    # surface point, which for a point offset from the section centre is shorter than the radial gap the fit solves for, so
    # the achieved clearance lands at 0.87x the margin here (0.0087 m against 0.010 m) and 0.90x in the straight case.
    # Assert the contract that matters (contained, with a clearance of the same order as the margin) and print the ratio;
    # closing the 10-13% by a correction pass in fit() is a separate job, not a test tweak.
    assert clear >= 0.99 * 0.01, clear   # fit() now corrects on the measured clearance; before that correction it landed at 0.88x
    VV, Fc = m.mesh(h=0.008, k=0.01)
    M = K.Mesh(VV, Fc)
    assert M.all_closed and M.n_boundary_edges == 0, (M.all_closed, M.n_boundary_edges)
    assert K.self_intersections(M)['verdict'] == 'PASS'
    assert M.volume > 0
    print('  contains the mass: %d points inside, min clearance %.4f m = %.2fx the requested margin, envelope volume %.4f m3' % (
        len(V), clear, clear / 0.01, M.volume))


def test_negative_control():
    """A point outside must read outside. The instrument has to fail when the thing it measures is absent."""
    V = np.load('renders/form1/freeform.npz')['V']
    m, _ = E.fit(opened(), V[::5], n_keys=7, margin=0.01)
    ok, out, worst, _ = E.contains(m, np.array([[5.0, 5.0, 5.0]]))
    assert not ok and out == 1 and worst > 1.0, (ok, out, worst)
    print('  negative control: a point 5 m away reads outside (%.3f m out)' % worst)


def test_straight_case():
    """A straight spine and a straight run of points: contained, and the envelope is a valid closed solid."""
    spine = np.array([[0, 0, 0], [0.3, 0, 0], [0.6, 0, 0]])
    t = np.linspace(0.02, 0.58, 200)
    pts = np.stack([t, 0.02 * np.sin(t * 9), 0.015 * np.cos(t * 7)], 1)
    m, rep = E.fit(spine, pts, n_keys=5, margin=0.005)
    ok, out, _, clear = E.contains(m, pts)
    assert ok and out == 0 and clear >= 0.99 * 0.005, (out, clear)   # fit() corrects on the measured clearance
    VV, Fc = m.mesh(h=0.01, k=0.01)
    M = K.Mesh(VV, Fc)
    assert M.all_closed and K.self_intersections(M)['verdict'] == 'PASS'
    print('  straight case: contained, min clearance %.4f m = %.2fx the requested margin, closed %s' % (clear, clear / 0.005, M.all_closed))


def test_fixture_is_current():
    """The committed freeform fixture must be what the script produces today. A fixture that outlives its generator makes a
    containment test pass on geometry that no longer exists - it did: 25,752 verts on disk against 57,966 from the script."""
    import hashlib, json
    meta = json.load(open('renders/form1/freeform.meta.json'))
    src = hashlib.sha256(open('scripts/form1_freeform.py', 'rb').read()).hexdigest()
    assert meta['script_sha256'] == src, ('renders/form1/freeform.npz is STALE: scripts/form1_freeform.py has changed since the '
                                          'fixture was written. Rerun the script and commit the npz with it.')
    V = np.load('renders/form1/freeform.npz')['V']
    assert meta['V_sha256'] == hashlib.sha256(np.ascontiguousarray(V, np.float64).tobytes()).hexdigest(), 'npz does not match its meta'
    print('  fixture is current: %d verts, script hash %s' % (len(V), src[:12]))


if __name__ == '__main__':
    test_contains_a_real_surface()
    test_negative_control()
    test_straight_case()
    test_fixture_is_current()
    print('form2: all tests pass')
