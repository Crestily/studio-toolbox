"""Head proportion targets (ANSUR II male means, https://realworldappeal.com/en/blog/male-face-measurements and
https://ergoassessment.cam/ansur-2-data-explorer/) against the mesh, and the annotated sagittal+coronal section.
usage: python3 scripts/proportions.py OUT.png"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import head_masses as H
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
V, F = H.head(ears=False)
U = V[V[:, 2] > -0.085]
nz = lambda ymax, z0, z1: V[(V[:, 2] > z0) & (V[:, 2] < z1) & (V[:, 1] < ymax)]
S = V[np.abs(V[:, 0]) < 0.0015]
sell = S[(np.abs(S[:, 2] - 0.025) < 0.004)]; sell_y = sell[:, 1].min()
Z = nz(-0.03, -0.025, 0.02)
M = {  # name: (model mm, target mm)
 'head breadth (max width)': ((U[:, 0].max() - U[:, 0].min()) * 1e3, 154.3),
 'bizygomatic (face, y<-3cm)': ((Z[:, 0].max() - Z[:, 0].min()) * 1e3, 142.6),
 'head length (brow to back)': ((U[:, 1].max() - sell_y) * 1e3, 199.5),
 'menton-sellion': ((0.025 - V[V[:, 1] < -0.07][:, 2].min()) * 1e3, 122.6),
}
top = V[:, 2].max(); chin = V[V[:, 1] < -0.07][:, 2].min(); Hh = (top - chin) * 1e3
# neck: narrowest section below the chin to shoulder line
zs_ = np.arange(-0.30, -0.08, 0.01); wid = [(V[np.abs(V[:, 2] - z) < 0.002][:, 0].max() - 0 if False else np.ptp(V[np.abs(V[:, 2] - z) < 0.002][:, 0]) * 1e3) if (np.abs(V[:, 2] - z) < 0.002).any() else 0 for z in zs_]
print('crown-chin %.1f mm' % Hh)
for z, w in zip(zs_[::-1], wid[::-1]): print('  z=%6.0f mm  width %5.1f mm (%.2f of head width)' % (z * 1e3, w, w / M['head breadth (max width)'][0]))
M['bizygomatic / head breadth'] = (M['bizygomatic (face, y<-3cm)'][0] / M['head breadth (max width)'][0], 142.6 / 154.3)
rows = []
for k, (m, t) in M.items():
    f = (' %.3f vs %.3f' % (m, t)) if m < 5 else ('%.1f vs %.1f mm' % (m, t)); rows.append('%-30s %s' % (k, f)); print(rows[-1])
fig, ax = plt.subplots(1, 2, figsize=(9, 5.2), dpi=100)
for a, (axis, name, ix, c) in zip(ax, [(0, 'sagittal x=0', (1, 2), 0.0), (1, 'coronal y=-0.06', (0, 2), -0.06)]):
    p = V[F]; d = p[:, :, axis] - c
    for t in p[(d.min(1) < 0) & (d.max(1) > 0)]:
        dd = t[:, axis] - c; pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if dd[i] * dd[j] < 0: u = dd[i] / (dd[i] - dd[j]); pts.append((t[i] + u * (t[j] - t[i]))[list(ix)])
        if len(pts) == 2: a.plot(*zip(*pts), 'k-', lw=.6)
    a.set_aspect('equal'); a.set_title(name, fontsize=8); a.set_xlim(-0.14, 0.14); a.set_ylim(-0.2, 0.14)
fig.text(0.02, 0.01, '\n'.join(rows), family='monospace', fontsize=7)
plt.subplots_adjust(bottom=0.25); plt.savefig(sys.argv[1])
