"""Pinned case for the cell-aligned isosurface: a declared offset that is an exact multiple of the cell.
A flat slab of thickness t with a two-sided wall `wall` has its cavity isosurface exactly on a grid plane when
wall/h is an integer, which used to give zero-area faces and 180 deg edges (measured h=0.0015, wall 12 mm = 8.000
cells: 2712 faces under 1e-10 m2, 4 non-manifold edges, all centroids on the plane z = 0.438).
Assert: 0 degenerate faces, 0 non-manifold edges, at the coincident cell AND at a non-coincident one."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, core12 as C, formcheck1 as FC

def chk(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    assert ok, name


T, WALL = 0.044, 0.012
def slab_wall(Q):
    f = np.abs(Q[:, 2] - 0.45) - T / 2          # slab centred at 0.450, thickness 44 mm
    return np.maximum(f, -(f + WALL))           # two-sided wall band
lo, hi = np.array([-0.06, -0.06, 0.39]), np.array([0.06, 0.06, 0.51])
ok = True
for h in (0.0015, 0.0014):                       # 8.000 cells (coincident) and 8.571 (not)
    V, F, N = C.mesh_extract(slab_wall, lo, hi, h=h)
    tri = V[F]; A = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    M = FC.Mesh(V, F); ang = FC.edge_dihedrals(M)[0]
    deg = int((A < 1e-10).sum()); nm = int(M.n_nonmanifold_edges); peak = float(np.abs(ang).max())
    # COUNTABLE, NOT JUST PRINTED. The comparisons used to exist only as `ok &= good`, which pinrun cannot see (no assert, no chk),
    # so this file reported 0 check sites and the gate had to carry it as a named exception. Same two comparisons, same printed
    # line, same exit path - now each one is a site the counter can watch execute.
    chk('h=%.4f (wall/h = %.3f cells): no degenerate faces' % (h, WALL / h), deg == 0, 'degenerate %d' % deg)
    chk('h=%.4f (wall/h = %.3f cells): no non-manifold edges' % (h, WALL / h), nm == 0, 'non-manifold %d' % nm)
    good = deg == 0 and nm == 0
    ok &= good
    print('h=%.4f (wall/h = %.3f cells) F %d degenerate %d non-manifold %d peak %.1f  %s' % (h, WALL / h, len(F), deg, nm, peak, 'PASS' if good else 'FAIL'))
print('CELL ALIGNED ISOSURFACE:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
