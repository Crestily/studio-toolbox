"""Pinned: surf1.ring_at resolves a station by distance and REFUSES rather than guessing when two candidate rings
sit within the tolerance, and precond1.nudge_off_grid moves a query off an exact coincidence with the sampling and
says so. Both are the same family: a number that looks right and is not."""
import sys
import numpy as np
sys.path.insert(0, '.')
import surf1
import precond1 as P
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

def tube(zs, r=0.02, n=48):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.vstack([np.stack([r * np.cos(a), r * np.sin(a), np.full(n, z)], 1) for z in zs])

V = tube((0.0, 0.1, 0.2, 0.3)); M = (V, np.zeros((0, 3), int))
idx, exact, info = surf1.ring_at(M, [0, 0, 0.1], 0.005)
chk('clean station resolves to one ring', exact and len(idx) == 48, 'n=%d d_ring=%.4f d_next=%.3f' % (len(idx), info['d_ring'], info['d_next']))
chk('ring is the station asked for', np.allclose(V[idx, 2], 0.1))
idx2, exact2, info2 = surf1.ring_at(M, [0, 0, 0.1005], 0.006)
chk('a station 0.5 mm off still resolves (distance, not a window)', exact2 and len(idx2) == 48)
Va = tube((0.0, 0.004, 0.1)); Ma = (Va, np.zeros((0, 3), int))
idx3, exact3, info3 = surf1.ring_at(Ma, [0, 0, 0.0], 0.005)
chk('two rings within tol REFUSE', (not exact3) and len(idx3) == 0, 'd_ring %.4f d_next %.4f' % (info3['d_ring'], info3['d_next']))
chk('refusal reports both distances', info3['d_ring'] is not None and info3['d_next'] is not None and info3['d_next'] > info3['d_ring'])
# WHICH CHECK CATCHES IT. The refusal above comes from the all-vertices-in-tol guard. The other two-station case - a shell that
# is not everything, but spans a slab - is the SVD check, and it reports `thickness` so the caller can see it. The branch that
# used to refuse "distances within tol" was deleted as unreachable; this asserts the case is still caught, by the check that
# actually does it.
Vs = tube((0.0, 0.004, 0.3)); Ms = (Vs, np.zeros((0, 3), int))
idxs, exacts, infos = surf1.ring_at(Ms, [0, 0, 0.0], 0.005)
chk('a shell spanning a slab REFUSES (not all vertices, but two stations)', (not exacts) and len(idxs) == 0,
    'd_ring %.4f d_next %.4f' % (infos['d_ring'], infos['d_next']))
chk('and the refusal comes from the SVD slab check, which reports the thickness it saw',
    infos.get('thickness') is not None and infos['thickness'] > 0, infos.get('thickness'))
idx4, exact4, _ = surf1.ring_at((np.zeros((0, 3)), np.zeros((0, 3), int)), [0, 0, 0], 0.005)
chk('empty mesh refuses, empty set', (not exact4) and len(idx4) == 0)
chk('nudge moves an exact cell multiple', abs(P.nudge_off_grid(0.012, 0.0015, 'wall') - 0.012555) < 1e-9)
chk('nudge leaves a clean value alone', abs(P.nudge_off_grid(0.012857, 0.0015, 'wall') - 0.012857) < 1e-9)
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
