import sys
import numpy as np
from collections import Counter
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scenes')]
import bool1 as B
import lamp_complex1_links as L
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

B.RECORD_DUPE_GEOMETRY = True
Z = L.ARM2_L + L.NECK
KNUCKLE = L.cyl((0, L.HUB_L / 2 + 0.6, 0), (0, L.HUB_L / 2 + 19.0, 0), L.HUB_R)
TUBE = L.cyl((0, L.ARM2_Y, 0), (0, L.ARM2_Y, Z), L.TUBE_R)
ROUND_BAR = B.cylinder((-7.5, L.ARM2_Y, Z), (37.5, L.ARM2_Y, Z), 8.5, 48)
A = B.union(KNUCKLE, TUBE)
org = np.minimum(np.asarray(A[0], float).min(0), np.asarray(ROUND_BAR[0], float).min(0))
B.STRICT_OUTPUT = False
M = B._bool2(A, ROUND_BAR, 'union')
V = np.asarray(M[0], float); F = np.asarray(M[1], int)
c = B.check(M)
cnt = Counter()
for f in F:
    for i in range(3):
        cnt[(int(f[i]), int(f[(i + 1) % 3]))] += 1
open_e = [e for e in cnt if (e[1], e[0]) not in cnt]
mids = np.array([(V[a] + V[b]) / 2.0 for a, b in open_e])
centre = mids.mean(axis=0)

def ar(t):
    t = np.asarray(t, float)
    return 0.5 * float(np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])))

rows = []
for d in B.FIX_LAST.get('dupe_geometry', []):
    tri = np.asarray(d['tri_xyz'], float) + org
    if np.linalg.norm(tri.mean(axis=0) - centre) < 3.0:
        rows.append((ar(tri), tri, np.asarray(d['matched_xyz'], float) + org, d['tri'], d.get('matched')))
rows.sort(key=lambda r: -r[0])
ref = rows[0]
tot = sum(np.linalg.norm(V[a] - V[b]) for a, b in open_e)

fig, (ax, ax2) = plt.subplots(1, 2, figsize=(15, 6.6))
def draw(ax, win, title, show_pieces):
    sel = F[np.linalg.norm(V[F].mean(axis=1) - centre, axis=1) < win]
    for f in sel:
        t = V[f]
        ax.plot(np.append(t[:, 1], t[0, 1]), np.append(t[:, 2], t[0, 2]), '-', color='0.65', lw=0.6)
    first = True
    for a, b in open_e:
        ax.plot([V[a, 1], V[b, 1]], [V[a, 2], V[b, 2]], '-', color='red', lw=3.2,
                label='open edge: %d in total, %.4f mm of boundary' % (len(open_e), tot) if first else None)
        first = False
    if show_pieces:
        ax.add_patch(Polygon(ref[1][:, 1:3], closed=True, facecolor='orange', edgecolor='k', alpha=0.95,
                             label='refused patch %s, %.2e mm2' % (str(ref[3]), ref[0])))
        ax.add_patch(Polygon(ref[2][:, 1:3], closed=True, facecolor='deepskyblue', edgecolor='k', alpha=0.95,
                             label='the piece that vetoed it %s, %.2e mm2' % (str(ref[4]), ar(ref[2]))))
    ax.set_aspect('equal'); ax.set_xlabel('y (mm)'); ax.set_ylabel('z (mm)')
    ax.set_title(title, fontsize=9); ax.legend(fontsize=7, loc='best'); ax.grid(alpha=0.25)

draw(ax, 6.0, 'A  the seam on y-z: %d open edges, the body reads %d boundary edges' % (len(open_e), c['boundary_edges']), False)
draw(ax2, 1.0, 'B  the patch and the sliver at their own scale (0.5 mm box)', True)
_all = np.vstack([ref[1], ref[2], np.array([[V[a] for a, b in open_e] + [V[b] for a, b in open_e]]).reshape(-1, 3)])
ax2.set_xlim(_all[:, 1].min() - 0.05, _all[:, 1].max() + 0.05)
ax2.set_ylim(_all[:, 2].min() - 0.05, _all[:, 2].max() + 0.05)
fig.suptitle('bool1.union((knuckle u tube), round bar): the patch is PRODUCED, then refused by dupe_directed_edge because a\n'
             '%.1e mm2 sliver already holds one of its directed edges. Measured on lamp-complex1 85dc9227, 1 vCPU.' % ar(ref[2]),
             fontsize=9)
fig.tight_layout(rect=[0, 0, 1, 0.92])
fig.savefig('/downloads/lamp_seam_provenance.png', dpi=150)
print('## wrote /downloads/lamp_seam_provenance.png  refused %s %.3e mm2 vs partner %s %.3e mm2  open boundary %.4f mm'
      % (str(ref[3]), ref[0], str(ref[4]), ar(ref[2]), tot))
