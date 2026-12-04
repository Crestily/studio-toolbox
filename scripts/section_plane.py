"""A section of any mesh by any plane, drawn as outline, title carries the pass tag. General tool.
python3 scripts/section_plane.py MESH.npz OUT.png --origin 0,0,0 --normal 1,-1,0 --up 0,0,1 --title 'p01 a1b2c3d4 ...' [--window u0,u1,v0,v1]
Axes: horizontal = normal x up, vertical = up component (the plane's own two directions)."""
import sys, argparse, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
ap = argparse.ArgumentParser(); ap.add_argument('mesh'); ap.add_argument('out')
ap.add_argument('--origin', default='0,0,0'); ap.add_argument('--normal', default='1,0,0'); ap.add_argument('--up', default='0,0,1')
ap.add_argument('--title', default=''); ap.add_argument('--window', default='')
a = ap.parse_args(); vec = lambda s: np.array([float(x) for x in s.split(',')])
d = np.load(a.mesh); V = d['V']; F = d['F']
n = vec(a.normal); n /= np.linalg.norm(n); up = vec(a.up); up -= n * (up @ n); up /= np.linalg.norm(up); hz = np.cross(up, n); o = vec(a.origin)
sd = (V - o) @ n; tri = V[F]; s = sd[F]
sel = (s.min(1) < 0) & (s.max(1) > 0)
fig, ax = plt.subplots(figsize=(8, 8))
for t, ss in zip(tri[sel], s[sel]):
    pts = []
    for i in range(3):
        b, c = i, (i + 1) % 3
        if ss[b] * ss[c] < 0:
            w = ss[b] / (ss[b] - ss[c]); pts.append(t[b] + w * (t[c] - t[b]))
    if len(pts) == 2:
        p, q = pts; ax.plot([(p - o) @ hz, (q - o) @ hz], [(p - o) @ up, (q - o) @ up], 'k-', lw=0.5)
ax.set_aspect('equal'); ax.set_title(a.title, fontsize=9)
if a.window: u0, u1, v0, v1 = [float(x) for x in a.window.split(',')]; ax.set_xlim(u0, u1); ax.set_ylim(v0, v1)
ax.grid(alpha=0.3); fig.savefig(a.out, dpi=110, facecolor='#f0f0f0')
