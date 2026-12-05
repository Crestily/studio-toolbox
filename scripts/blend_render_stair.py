"""p01 renders redone to the p02 standard: stair tread root, hard union and blend r 0.020, full mesh, four views plus a
section, header carrying only the numbers that survived."""
import sys, os, hashlib
sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.insert(0, '..')
import numpy as np
import blend_stair as S
h = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0047
r = 0.020
if sys.argv[1] == 'build':
    import blend1 as BL, core41 as C, bool1 as BOOL
    from core12 import mesh_extract
    a, b = BL._union(S.cyl), BL._union(S.treads)
    lo = np.minimum(a.bmin, b.bmin) - h; hi = np.maximum(a.bmax, b.bmax) + h
    for tag, d, box in (('0', lambda Q: np.minimum(a(Q), b(Q)), hi), ('1', lambda Q: C._runion(a(Q), b(Q), r), hi + r)):
        V, F = mesh_extract(d, lo, box, h=h)[:2]
        V, F = np.asarray(V, float), np.asarray(F, int)
        V, F, _ = C.fix_pinch(V, F, field=d); V, F = BOOL.weld((V, F), 0.15 * h)
        np.savez('/tmp/stair_%s_%g.npz' % (tag, h), V=V, F=F)
        print('saved', tag, len(V), len(F), flush=True)
else:
    import formcheck1 as FC
    from PIL import Image, ImageDraw
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    def section_segments(V, F, y0):
        P3 = V[F]; d = P3[:, :, 1] - y0; out = []
        for t in range(len(F)):
            pts = []
            for i, j in ((0, 1), (1, 2), (2, 0)):
                da, db = d[t, i], d[t, j]
                if da * db < 0:
                    s = da / (da - db); q = P3[t, i] + s * (P3[t, j] - P3[t, i]); pts.append((q[0], q[2]))
            if len(pts) == 2: out.append(pts)
        return out
    lo = np.array([-0.30, -0.30, 1.28]); hi = np.array([0.30, 0.30, 1.92])
    for k, name in (('0', 'before_hard_union'), ('1', 'after_blend_r%.3f' % r)):
        d = np.load('/tmp/stair_%s_%g.npz' % (k, h)); V, F = d['V'], d['F']
        hh = hashlib.sha1(V.tobytes() + F.tobytes()).hexdigest()[:8]
        od = os.path.join('..', 'renders', 'blend', 'p01_stair_h%g_%s' % (h, hh)); os.makedirs(od, exist_ok=True)
        cell = 480; cen = (lo + hi) / 2; sc = cell * 0.95 / np.max(hi - lo) * 0.8
        views = [('front', FC.camera((0, 0, 1), (0, -1, 0), 'front'), cen),
                 ('left', FC.camera((0, 0, 1), (0, -1, 0), 'left'), cen),
                 ('top', FC.camera((0, 0, 1), (0, -1, 0), 'top'), cen),
                 ('three_quarter', FC.camera((0, 0, 1), (0, -1, 0), 'three_quarter'), cen)]
        tiles = []
        for view, R, cc in views:
            rr = FC.rasterise(V, F, R, cc, sc, cell, 2)
            tiles.append(Image.fromarray((FC.shade(rr) * 255).astype(np.uint8)))
        sub = F[(np.abs(V[F][:, :, 1]).min(1) < 0.5 * h)]
        segs = section_segments(V, sub, 0.0)
        fig, ax = plt.subplots(figsize=(cell / 100, cell / 100), dpi=100)
        for (p, q) in segs: ax.plot([p[0], q[0]], [p[1], q[1]], 'k-', lw=0.8)
        ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[2], hi[2]); ax.set_aspect('equal')
        ax.set_facecolor('#f0f0f0'); ax.set_title('section y=0', fontsize=8)
        pth = os.path.join(od, name + '.png'); fig.savefig(pth + '_sec.png'); plt.close(fig)
        tiles.append(Image.open(pth + '_sec.png').convert('L').resize((cell, cell)))
        W = Image.new('L', (cell * 5, cell + 24), 240)
        for i, t in enumerate(tiles): W.paste(t, (i * cell, 24))
        lab = ('p01 %s  h %g  hash %s  r %.3f = cap  |  concave >25 deg in the newel band 1368-1496 -> 167-184 at 4 '
               'phases  |  junction length 2.9337 m vs 3.0002 m oracle (0.978)  |  front left top 3/4 + section' % (name, h, hh, r))
        ImageDraw.Draw(W).text((6, 6), lab, fill=0)
        W.save(pth); print(pth, flush=True)
