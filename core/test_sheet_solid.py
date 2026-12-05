"""sheet_from_grid: a closed thin solid, checked by the two things that cannot be fooled.

1. Zero inconsistent-winding edges: every edge shared by two faces is traversed in opposite directions. That is what
   bool1.validate refuses a part for, and it is what makes an inside undefined.
2. Signed volume = area * thickness. This needs no reference and no walk; it is the check that catches a rim loop
   turned the wrong way round, because the volume comes out at a fraction of the right number.
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import inherit1 as I


def winding(V, F):
    d = {}
    for tri in F:
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            d.setdefault((min(a, b), max(a, b)), []).append((a, b))
    inc = sum(1 for l in d.values() if len(l) == 2 and l[0][0] == l[1][0] and l[0][1] == l[1][1])
    nm = sum(1 for l in d.values() if len(l) != 2)
    return inc, nm


def volume(V, F):
    tri = V[F]
    return np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0


def case(name, P, T, area, want=None):
    V, F = I.sheet_from_grid(P, T)
    inc, nm = winding(V, F)
    vol = volume(V, F) * 1e9
    # On a CURVED sheet the two offsets do not have the same area, so area * thickness is an approximation there and
    # not an identity: the tolerance is 0.1 per cent, and the flat case is the one that holds to 1e-9.
    # area * mean(T) is only right when T is uniform: with a lens-shaped thickness the area is concentrated where the
    # sheet is thickest, so the expectation is summed per quad over the four corner thicknesses.
    if want is None:
        want = area * float(np.mean(T)) * 1e9
    ok = bool(inc == 0 and nm == 0 and abs(vol - want) <= 1e-3 * abs(want))
    print('%-22s faces %4d  inconsistent %d  non-manifold %d  volume %10.3f mm3  expected %10.3f  %s'
          % (name, len(F), inc, nm, vol, want, 'PASS' if ok else 'FAIL'))
    return ok


def main():
    ok = True
    u = np.linspace(0, 1, 5); v = np.linspace(0, 1, 4)
    U, Vv = np.meshgrid(u, v, indexing='ij')
    ok &= case('flat 5x4', np.dstack([U, Vv, np.zeros_like(U)]), 0.0012, 1.0)
    u = np.linspace(0, 1, 26); v = np.linspace(-1, 1, 8)
    U, Vv = np.meshgrid(u, v, indexing='ij')
    P = np.dstack([0.3 * U, 0.03 * Vv, 0.02 * np.sin(3 * U)])
    # the area of this patch is not 0.3 * 0.06 exactly; measure it instead of assuming it
    a = 0.0
    for i in range(P.shape[0] - 1):
        for j in range(P.shape[1] - 1):
            t = [P[i, j], P[i + 1, j], P[i + 1, j + 1], P[i, j + 1]]
            a += 0.5 * np.linalg.norm(np.cross(t[2] - t[0], t[3] - t[1]))
    ok &= case('curved 26x8', P, 0.0012, a)
    # a varying thickness, as a lens-shaped feather uses
    Tv = 0.0012 * np.sqrt(np.clip(1.0 - (2 * Vv - 1) ** 2, 0, 1)) + 0.000144
    want = 0.0
    for i in range(P.shape[0] - 1):
        for j in range(P.shape[1] - 1):
            t = [P[i, j], P[i + 1, j], P[i + 1, j + 1], P[i, j + 1]]
            tq = [Tv[i, j], Tv[i + 1, j], Tv[i + 1, j + 1], Tv[i, j + 1]]
            want += 0.5 * np.linalg.norm(np.cross(t[2] - t[0], t[3] - t[1])) * float(np.mean(tq))
    ok &= case('curved, lens T', P, Tv, a, want * 1e9)
    print('sheet_from_grid:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
