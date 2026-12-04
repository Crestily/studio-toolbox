# Donkey three ways at one camera: all field (fused), all kernel (owned parts, no blend), hybrid (field for thick fused parts,
# kernel for thin ones). Also measures the junction: normal spread within 15 mm of where a leg meets the body.
# python3 scenes/surf1_donkey_scene.py out.png
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
src = open(os.path.join(HERE, 'surf1_donkey.py')).read().split("rows = []; kernels = []")[0]
__file__ = os.path.join(HERE, 'surf1_donkey.py'); sys.argv = [sys.argv[0], '/tmp/dkx'] + sys.argv[1:] if len(sys.argv) < 2 else sys.argv
exec(compile(src, 'surf1_donkey', 'exec'))
from PIL import Image, ImageDraw
from surf_view import render
outpng = sys.argv[1] if sys.argv[1].endswith('.png') else '/tmp/surf1_donkey_scene.png'
H = 0.008; THICK = [0, 1, 2, 3, 6, 7, 8, 9]; THIN = [4, 5, 10, 11]
rot = lambda V: np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
t = time.time(); Va, Fa = C.fuse(F, k=K, h=H, coarse=4); ta = time.time() - t
t = time.time(); Vh, Fh = C.fuse([F[i] for i in THICK], k=[K[i] for i in THICK], h=H, coarse=4); th = time.time() - t
kp = [kernel_part(rec[i]) for i in range(len(rec))]
t = time.time(); Vk, Fk, own, fown = S.merge_owned(kp); tk = time.time() - t
kt = [kp[i] for i in THIN]; Vt, Ft, ownt, _ = S.merge_owned(kt)
Vm, Fm = S.merge(( Vh, Fh), (Vt, Ft)); nh = len(Vh)
print('field all: %d tris %.1fs | kernel all: %d tris %.2fs | hybrid: %d tris, field part %.1fs' % (len(Fa), ta, len(Fk), tk, len(Fm), th))
# junction metric: for points where a leg surface meets the body surface, spread of normals within 15 mm
def vn(V, Fq): return S.normals(V, Fq)
def spread(V, Fq, pts, r=0.015):
    N = vn(V, Fq); tr = cKDTree(V); out = []
    for p in pts:
        ix = tr.query_ball_point(p, r)
        if len(ix) < 3: continue
        m = N[ix].mean(0); m /= max(np.linalg.norm(m), 1e-9); out.append(np.degrees(np.arccos(np.clip(N[ix] @ m, -1, 1))).max())
    return np.array(out)
body = samples(*kp[0]); leg = samples(*kp[6]); d, j = cKDTree(body).query(leg); jp = leg[d < 0.002]
print('junction points', len(jp))
sa = spread(Va, Fa, jp[::max(1, len(jp) // 300)]); sk = spread(Vk, Fk, jp[::max(1, len(jp) // 300)])
print('normal spread within 15mm of leg/body junction (deg, median/p90): field fused %.0f/%.0f  kernel union %.0f/%.0f' % (np.median(sa), np.percentile(sa, 90), np.median(sk), np.percentile(sk, 90)))
# colours: owner tint for kernel parts
pal = np.array([[.55, .47, .40]] * 12) * np.array([1.0] * 12)[:, None]
tint = {4: (.25, .20, .18), 5: (.25, .20, .18), 10: (.20, .17, .15), 11: (.18, .15, .13)}
for i, c in tint.items(): pal[i] = c
colk = pal[own]; colh = np.vstack([np.tile(pal[0], (nh, 1)), pal[THIN][ownt]]); cola = np.tile(pal[0], (len(Va), 1))
views = {'full': dict(az=35, el=9, fov=30, target=(0.2, 0.0, 0.88), dist=3.6), 'head': dict(az=40, el=8, fov=30, target=(0.85, 0.0, 1.35), dist=1.3), 'hind': dict(az=-35, el=10, fov=30, target=(-0.6, 0.0, 0.65), dist=1.7)}
sets = [('field fused h=8mm', rot(Va), Fa, cola), ('kernel: owned parts, no blend', rot(Vk), Fk, colk), ('hybrid: field body+legs, kernel ears/tail/mane', rot(Vm), Fm, colh)]
w, h = 480, 380; sheet = Image.new('RGB', (w * 3, (h + 24) * 3), (255, 255, 255)); dr = ImageDraw.Draw(sheet)
for r_, (vn_, v, f, col) in enumerate([('full', ) + (None,) * 3, ('head',) + (None,) * 3, ('hind',) + (None,) * 3]):
    for c_, (nm, V_, F_, col_) in enumerate(sets):
        im = render(V_, F_, size=(w, h), ss=2, tintfn=(lambda VV, cc=col_: cc), **views[vn_])
        x, y = c_ * w, r_ * (h + 24); sheet.paste(Image.fromarray(im), (x, y + 24)); dr.text((x + 6, y + 6), '%s | %s | %d tris' % (vn_, nm, len(S.tri(F_))), fill=(0, 0, 0))
sheet.save(outpng); print('saved', outpng)
