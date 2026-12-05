"""p02 renders: the chair leg-seat junction, before (hard union) and after (blend r = cap), shape only, clay,
flat neutral background, four orthographic views plus a cross-section through the leg."""
import sys, os, hashlib
sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.insert(0, '..'); sys.path.append('../scenes')
import numpy as np
import chair_moulded as CM
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
h = float(sys.argv[2]) if len(sys.argv) > 2 else 0.003
r = 0.022
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
if sys.argv[1] == 'build':
    import blend1 as BL, core41 as C, bool1 as BOOL
    from core12 import mesh_extract
    a, b = BL._union(seat), BL._union(leg)
    lo = np.minimum(a.bmin, b.bmin) - 0.03; hi = np.maximum(a.bmax, b.bmax) + 0.03
    d0 = lambda Q: np.minimum(a(Q), b(Q))
    d1 = lambda Q: C._runion(a(Q), b(Q), r)
    for tag, d, box in (('0', d0, hi), ('1', d1, hi + r)):
        V, F = mesh_extract(d, lo, box, h=h)[:2]
        V, F = np.asarray(V, float), np.asarray(F, int)
        V, F, _ = C.fix_pinch(V, F, field=d); V, F = BOOL.weld((V, F), 0.15 * h)
        np.savez('/tmp/chair_%s_%g.npz' % (tag, h), V=V, F=F)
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
    lo = np.array([cx - 0.075, cy - 0.075, 0.335]); hi = np.array([cx + 0.075, cy + 0.075, 0.445])
    for k, name in (('0', 'before_hard_union'), ('1', 'after_blend_r%.3f' % r)):
        d = np.load('/tmp/chair_%s_%g.npz' % (k, h)); V, F = d['V'], d['F']
        hh = hashlib.sha1(V.tobytes() + F.tobytes()).hexdigest()[:8]
        od = os.path.join('..', 'renders', 'blend', 'p02_chair_h%g_%s' % (h, hh)); os.makedirs(od, exist_ok=True)
        cell = 480; cen = (lo + hi) / 2; sc = cell * 0.95 / np.max(hi - lo) * 0.8
        Vc, Fc = V, F          # full mesh: a box crop leaves sawtooth cut edges that read as a bad surface
        tiles = []
        views = [('front', FC.camera((0, 0, 1), (0, -1, 0), 'front'), cen),
                 ('left', FC.camera((0, 0, 1), (0, -1, 0), 'left'), cen),
                 ('bottom', FC.camera((0, 0, -1), (0, -1, 0), 'top'), cen + np.array([0.0, 0.0, 0.045])),
                 ('three_quarter', FC.camera((0, 0, 1), (0, -1, 0), 'three_quarter'), cen)]
        for view, R, cc in views:
            rr = FC.rasterise(Vc, Fc, R, cc, sc, cell, 2)
            tiles.append(Image.fromarray((FC.shade(rr) * 255).astype(np.uint8)))
        sub = F[(np.abs(V[F][:, :, 1] - cy).min(1) < 0.5 * h)]
        segs = section_segments(V, sub, cy)
        fig, ax = plt.subplots(figsize=(cell / 100, cell / 100), dpi=100)
        for (p, q) in segs: ax.plot([p[0], q[0]], [p[1], q[1]], 'k-', lw=0.8)
        ax.set_xlim(lo[0], hi[0]); ax.set_ylim(0.385, 0.432); ax.set_aspect('equal')
        ax.set_facecolor('#f0f0f0'); ax.set_title('section y=%.3f' % cy, fontsize=8)
        pth = os.path.join(od, name + '.png'); fig.savefig(pth + '_sec.png'); plt.close(fig)
        tiles.append(Image.open(pth + '_sec.png').convert('L').resize((cell, cell)))
        W = Image.new('L', (cell * 5, cell + 24), 240)
        for i, t in enumerate(tiles): W.paste(t, (i * cell, 24))
        lab = ('p02 %s  h %g  hash %s  r 0.022  |  per-population added material vs the arc at its own angle: '
               'A 90 deg 1.07, B 38.9 deg 0.21 (p27)  |  front left BOTTOM 3/4 + section y=%.3f' % (name, h, hh, cy))
        ImageDraw.Draw(W).text((6, 6), lab, fill=0)
        W.save(pth); print(pth, flush=True)
