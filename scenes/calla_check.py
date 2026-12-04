"""Numbers for the calla: how the sheet clears itself where it closes (per height), and how the spadix clears the sheet.
Run from scenes/: python3 calla_check.py"""
import numpy as np, calla as F
from scipy.spatial import cKDTree
sh = F.make_sheet(); wr = lambda u: F.wrap_of(u)
print('u    wrap/pi  radius  edge-vs-other-layer  half-thickness-sum  verdict')
for i in range(0, 130, 10):
    u = sh.U[i, 0]; A = sh.P[i][sh.V[i] < -0.9]; mid = sh.P[i][(sh.V[i] > -0.5) & (sh.V[i] < 0.5)]
    if wr(u) <= 2 * np.pi: break
    d = cKDTree(mid).query(A)[0].min(); need = (sh.T[i, 0] + sh.T[i, sh.V.shape[1] // 2]) / 2
    print('%.2f  %.2f     %.3f   %.4f               %.4f              %s' % (u, wr(u) / np.pi, 2 * np.interp(u, np.linspace(0, 1, 9), F.WIDTH) / wr(u), d, need, 'clear' if d >= need else 'PENETRATES by %.4f' % (need - d)))
Vs, _ = F.spadix_mesh(); surf = sh.P.reshape(-1, 3); d = cKDTree(surf).query(Vs)[0]
print('spadix to sheet mid-surface: min %.4f (spadix needs radius + T/2 to be clear; radius at its base 0.016)' % d.min())
