"""Three shading states on ONE mesh at ONE declared window, measured and pictured side by side.

The flag is not flat versus smooth. It is flat, smooth, and smooth at a declared split angle, and the split angle is a
PER-SHEET declaration: it defaults to CREASE_DEG (the angle the exam's crease figure is quoted at) and this script prints
the angle it used, with the number of edges that split leaves hard.

Everything here is measured at the SAME window, camera, scale, light and mesh, so the three columns differ in exactly one
variable. The numbers a sheet has been printing since before this change (grazing fraction, tonal range) are re-measured
per mode here, because they are render-derived and they move when the shading mode moves.

usage: python3 scripts/chair_shading.py [mesh.npz]        (SPLIT_DEG overrides the split angle)
"""
import sys, os, json, hashlib
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import formcheck1 as FC
from PIL import Image, ImageDraw

NPZ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'renders', 'chair', 'measure_moulded_p6_4e40ffd5', 'mesh_h4.0mm.npz')
SPLIT = FC.shading_split_deg()
COVE = np.array([-0.202, -0.192, 0.425])          # front-left leg-seat cove: leg axis at |x| 202 mm, |y| 192 mm, just under the seat mid-plane
DIR = np.array([-0.55, -0.75, 0.36])              # viewer direction: front-left, above the cove
SCALE, SIZE, SS = 2800.0, 480, 2                  # 480 px at 2800 px/m = 171 mm across

z = np.load(NPZ)
M = FC.Mesh(z['V'].astype(float), z['F'].astype(int))
h = float(os.environ.get('H', '0.004'))
H8 = hashlib.sha256(np.round(M.V, 6).astype(np.float32).tobytes() + M.F.astype(np.int32).tobytes()).hexdigest()[:8]
D = os.path.join(ROOT, 'renders', 'chair', 'shading_%gdeg_%s' % (SPLIT, H8)); os.makedirs(D, exist_ok=True)

# camera: x_c right, y_c up, z_c toward the viewer
d = DIR / np.linalg.norm(DIR)
u = np.array([0.0, 0.0, 1.0]); u = u - (u @ d) * d; u /= np.linalg.norm(u)
R = np.stack([np.cross(u, d), u, d])
hard, nedge, frac = FC.hard_edges(M, SPLIT)
print('mesh %s  h=%.1f mm  V=%d F=%d' % (H8, 1000 * h, len(M.V), len(M.F)))
print('split %g deg: %d edges hard of %d (%.2f%%)' % (SPLIT, hard, nedge, 100 * frac))

modes = [('flat', None), ('smooth', FC.sheet_normals(M, 'smooth')), ('split', FC.sheet_normals(M, 'split', SPLIT))]
res, imgs = {}, {}
for mode, Nc in modes:
    rr = FC.rasterise(M.V, M.F, R, COVE, SCALE, SIZE, SS, shading=mode, Nc=Nc)
    im = FC.shade(rr)
    imgs[mode] = im
    m = rr['mask']
    if m.shape[0] != im.shape[0]:
        m = m.reshape(im.shape[0], SS, im.shape[1], SS).all(axis=(1, 3))
    n = rr['nrm'][rr['mask']]
    graz = float((np.abs(n[:, 2]) < np.sin(np.radians(15.0))).mean())
    res[mode] = dict(grazing=round(graz, 4), tonal_range=float(255 * np.ptp(im[m])),
                     visible_px=int(m.sum()), split_deg=(None if mode == 'flat' else (180.0 if mode == 'smooth' else SPLIT)))
    print('%-6s grazing %5.1f%%  tonal range %5.0f of 255  visible %d px' % (mode, 100 * graz, res[mode]['tonal_range'], m.sum()))
for mode in ('smooth', 'split'):
    res[mode]['mean_abs_diff_from_flat'] = float(np.abs(imgs[mode] - imgs['flat'])[m].mean() * 255)
    res[mode]['max_abs_diff_from_flat'] = float(np.abs(imgs[mode] - imgs['flat'])[m].max() * 255)
    print('%-6s vs flat: mean %.2f levels, max %.0f levels' % (mode, res[mode]['mean_abs_diff_from_flat'], res[mode]['max_abs_diff_from_flat']))

# ---- picture: three panels at 1:1 with their numbers, then a 3x strip of the same window, then the difference map
lab = {'flat': 'flat (face normals)', 'smooth': 'smooth (split 180 deg)', 'split': 'smooth at split %g deg' % SPLIT}
rng = np.random.default_rng(12345)
def eight(a):
    return np.clip(a * 255.0 + (rng.random(a.shape) - 0.5), 0, 255).astype(np.uint8)
panels = []
for mode, _ in modes:
    p = Image.fromarray(eight(imgs[mode])).convert('L')
    pd = ImageDraw.Draw(p)
    pd.text((6, 4), lab[mode], fill=40, font=FC._font(13))
    pd.text((6, 20), 'grazing %.1f%%   tonal %.0f/255' % (100 * res[mode]['grazing'], res[mode]['tonal_range']), fill=60, font=FC._font(11))
    panels.append(p)
sheet = Image.new('L', (3 * SIZE, SIZE + 34), int(FC.BG * 255))
for i, p in enumerate(panels):
    sheet.paste(p, (i * SIZE, 34))
sd = ImageDraw.Draw(sheet)
sd.text((6, 8), 'one mesh %s, one window, one light: the three shading states.  split %g deg, %d edges hard of %d (%.2f%%).  window 480 px at %.0f px/m = %.0f mm across, centred on the front-left leg-seat cove'
        % (H8, SPLIT, hard, nedge, 100 * frac, SCALE, 1000 * SIZE / SCALE), fill=30, font=FC._font(12))
sheet.save(os.path.join(D, 'shading_%s_three_up.png' % H8))

# 3x nearest strip: the cove itself, so a facet boundary is visible as a facet boundary
crop = (int(SIZE * 0.28), int(SIZE * 0.22), int(SIZE * 0.72), int(SIZE * 0.62))
strip = Image.new('L', (3 * 3 * (crop[2] - crop[0]), 3 * (crop[3] - crop[1]) + 22), int(FC.BG * 255))
for i, (mode, _) in enumerate(modes):
    c = panels[i].crop(crop).resize((3 * (crop[2] - crop[0]), 3 * (crop[3] - crop[1])), Image.NEAREST)
    strip.paste(c, (i * c.width, 22))
std = ImageDraw.Draw(strip)
std.text((6, 4), '3x nearest, same crop: flat | smooth | split %g deg' % SPLIT, fill=30, font=FC._font(12))
strip.save(os.path.join(D, 'shading_%s_cove_3x.png' % H8))

diff = np.abs(imgs['split'] - imgs['flat'])
dm = np.clip(diff / max(diff.max(), 1e-9), 0, 1)
Image.fromarray((dm * 255).astype(np.uint8)).resize((SIZE, SIZE), Image.NEAREST).save(os.path.join(D, 'shading_%s_diff_split_minus_flat.png' % H8))

json.dump(dict(mesh=NPZ, mesh_hash=H8, h_mm=1000 * h, split_deg=SPLIT, hard_edges=hard, edges=nedge, hard_fraction=frac,
               window=dict(centre=COVE.tolist(), dir=(DIR / np.linalg.norm(DIR)).tolist(), px=SIZE, scale_px_per_m=SCALE,
                           width_mm=1000 * SIZE / SCALE, ss=SS),
               modes=res), open(os.path.join(D, 'shading_%s_numbers.json' % H8), 'w'), indent=1)
print('wrote', os.path.relpath(D, ROOT))
