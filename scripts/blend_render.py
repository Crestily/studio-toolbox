import sys, os, hashlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import numpy as np, formcheck1 as FC
from PIL import Image, ImageDraw
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

def crop(V, F, lo, hi):
    c = V[F].mean(1); m = np.all((c >= lo) & (c <= hi), 1)
    return V, F[m]

def section_segments(V, F, y0):
    P = V[F]; d = P[:, :, 1] - y0; segs = []
    for i in range(3):
        a, b = i, (i + 1) % 3
        pass
    out = []
    for t in range(len(F)):
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            da, db = d[t, a], d[t, b]
            if da * db < 0:
                s = da / (da - db); q = P[t, a] + s * (P[t, b] - P[t, a]); pts.append((q[0], q[2]))
        if len(pts) == 2: out.append(pts)
    return out

def sheet(V, F, tag, path, lo, hi, cell=420):
    Vc, Fc = crop(V, F, lo, hi)
    cen = (lo + hi) / 2; sc = cell * 0.95 / np.max(hi - lo) / 1.0
    tiles = []
    for view in ('front', 'left', 'top', 'three_quarter'):
        R = FC.camera((0, 0, 1), (0, -1, 0), view)
        r = FC.rasterise(Vc, Fc, R, cen, sc * 0.8, cell, 2)
        tiles.append(Image.fromarray((FC.shade(r) * 255).astype(np.uint8)))
    fig, ax = plt.subplots(figsize=(cell / 100, cell / 100), dpi=100)
    near = (np.abs(V[:, 1]) < 0.2)
    sub = F[(np.abs(V[F][:, :, 1]).min(1) < 0.2)]
    segs = section_segments(V, sub, 0.0)
    for (p, q) in segs: ax.plot([p[0], q[0]], [p[1], q[1]], 'k-', lw=0.8)
    ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[2], hi[2]); ax.set_aspect('equal'); ax.set_facecolor('#f0f0f0'); ax.set_title('section y=0', fontsize=8)
    fig.savefig(path + '_sec.png'); plt.close(fig)
    tiles.append(Image.open(path + '_sec.png').convert('L').resize((cell, cell)))
    W = Image.new('L', (cell * 5, cell + 24), 240)
    for i, t in enumerate(tiles): W.paste(t, (i * cell, 24))
    ImageDraw.Draw(W).text((6, 6), tag, fill=0)
    W.save(path)

if __name__ == '__main__':
    h = sys.argv[1]; d = np.load('/tmp/stair_%s.npz' % h)
    lo = np.array([-0.30, -0.30, 1.30]); hi = np.array([0.30, 0.30, 1.90])
    for k, name in (('0', 'before_hard_union'), ('1', 'after_blend_r0.020')):
        V, F = d['V' + k], d['F' + k]
        hh = hashlib.sha1(V.tobytes() + F.tobytes()).hexdigest()[:8]
        od = os.path.join(os.path.dirname(__file__), '..', 'renders', 'blend', 'p01_stair_h%s_%s' % (h, hh)); os.makedirs(od, exist_ok=True)
        sheet(V, F, 'p01 %s h=%s hash %s  views: front left top 3/4 + section' % (name, h, hh), os.path.join(od, name + '.png'), lo, hi)
        print(od, name)
