"""Is there a facet within 2 cm of the jamb/sill junction? A chamfer would be geometry doing its job; a shared normal
would be a triangulation defect. Answers both, on the CUT export, in the probe's own wall frame."""
import sys, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
foot = np.array([-4.0469, -11.4848]); wn = np.array([-0.510, -0.860]); ex = np.array([-0.860, 0.510])
tri = V[F]; cen = tri.mean(1)
fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); A = 0.5 * np.linalg.norm(fn, axis=1)
fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
vn = np.zeros_like(V)
for k in range(3): np.add.at(vn, F[:, k], fn * A[:, None])
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
T3 = np.array([ex[0], ex[1], 0.]); Z3 = np.array([0., 0., 1.])
nt = fn @ T3; nz = fn @ Z3
ct = (cen[:, :2] - foot) @ ex; cw = (cen[:, :2] - foot) @ wn; cz = cen[:, 2]
vt = (V[:, :2] - foot) @ ex; vz = V[:, 2]; vw = (V[:, :2] - foot) @ wn
L = np.array([0.45, -0.55, 0.72]); L /= np.linalg.norm(L)
print('[corner] sill plane z=32.4, jamb planes t=+-1.2005; a facet within 2 cm would show as a face whose normal is')
print('         neither the jamb (+-t) nor the sill (+z), i.e. |nt| and |nz| both in 0.3..0.95')
for s in (-1.0, 1.0):
    c = (np.abs(vt - s * 1.2005) < 0.02) & (np.abs(vz - 32.4) < 0.02) & (vw < 0.05) & (vw > -0.95)
    near = (np.abs(ct - s * 1.2005) < 0.06) & (np.abs(cz - 32.4) < 0.06) & (cw < 0.05) & (cw > -0.95)
    ch = near & (np.abs(nt) > 0.3) & (np.abs(nt) < 0.95) & (np.abs(nz) > 0.3)
    print('[corner] t=%+.4f: %d vertices within 2 cm; %d faces within 6 cm; CHAMFER-LIKE faces %d' % (s * 1.2005, c.sum(), near.sum(), ch.sum()))
    if near.sum():
        sp = []
        for i in np.where(near)[0]:
            nv = vn[F[i]]
            sp.append((max(np.degrees(np.arccos(np.clip(nv[a] @ nv[b], -1, 1))) for a, b in ((0, 1), (1, 2), (2, 0))), i))
        sp.sort(reverse=True)
        for ang, i in sp[:3]:
            nv = vn[F[i]]
            print('    face %d area %.6f m2  vertex-normal spread %.1f deg  dot(n,L) %s'
                  % (i, A[i], ang, np.round(nv @ L, 2).tolist()))
print('[corner] the sill itself: a horizontal face has dot(n, L) = %.3f; anything brighter than the sill needs a normal')
print('         with a LARGER dot product than that, which is what a blended normal across a sharp edge can produce')
