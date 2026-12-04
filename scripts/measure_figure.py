# Measure a rendered figure against a target sheet, in numbers.
# python3 scripts/measure_figure.py <render.png> <rig.json> <view> [--target targets/name.json]
# The render is measured from its silhouette: landmark heights come from the rig, the widths are
# read off the image. Nothing here knows about Naruto; any rig and any render work.
import sys, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def load(path):
    a = np.asarray(Image.open(path).convert('RGB')).astype(int)
    bg = np.array([237, 242, 249])                     # the studio background
    return a, (np.abs(a - bg).sum(2) > 24)

def projection(H, view):
    """pixels per metre and the row of the target height, from the camera in the scene's VIEWS."""
    d = float(view.get('dist', 4.4)); fov = float(view.get('fov', 26.0))
    sc = (H / 2.0) / (d * math.tan(math.radians(fov / 2.0)))
    return sc, H / 2.0, float(view.get('tz', 0.84))

def runs(row):
    idx = np.where(row)[0]
    out = []
    if len(idx) == 0: return out
    x0 = idx[0]
    for i in range(1, len(idx)):
        if idx[i] != idx[i - 1] + 1:
            out.append((x0, idx[i - 1])); x0 = idx[i]
    out.append((x0, idx[-1]))
    return out

def run_width(row, torso=False):
    """The row's runs. torso=True picks the run through the middle (the body between the arms)."""
    rs = runs(row)
    if not rs: return None
    if not torso or len(rs) == 1: return rs[0] if not torso else max(rs, key=lambda r: r[1] - r[0])
    mid = len(row) / 2.0
    inside = [r for r in rs if r[0] <= mid <= r[1]]
    if inside: return inside[0]
    return max(rs, key=lambda r: r[1] - r[0])

def main():
    png, rigp, viewname = sys.argv[1], sys.argv[2], sys.argv[3]
    tgt = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else {}
    sys.path[:0] = ['core', 'subjects']
    from human_rig import rig_landmarks
    rig = json.load(open(rigp)); L = rig_landmarks(rig)
    a, fig = load(png); H, W = fig.shape
    sc, cy, tz = projection(H, tgt.get('view', {}))
    zrow = lambda z: cy - (z - tz) * sc
    rows = [('crown', L['crown'][2]), ('chin', L['chin'][2]), ('shoulder', L['shoulder'][2]),
            ('chest', L['chest'][2]), ('waist', L['waist'][2]), ('hip', L['hip'][2]),
            ('crotch', L['crotch_z']), ('knee', L['knee_joint'][2]), ('ankle', L['ankle_joint'][2])]
    meas = {}
    for n, z in rows:
        r = int(round(zrow(z)))
        w = run_width(fig[r], torso=(n not in ('shoulder',))) if 0 <= r < H else None
        meas[n] = None if w is None else round((w[1] - w[0]) / sc, 3)
    hw = L['head_w']
    out = {'height_m': 1.72, 'heads': round(1.72 / L['head_h'], 2),
           'legs_pct': round(100 * L['crotch_z'] / 1.72, 1),
           'widths_m': meas, 'widths_heads': {k: (None if v is None else round(v / hw, 2)) for k, v in meas.items()},
           'head_w': round(hw, 3), 'head_h': round(L['head_h'], 3)}
    errs = []
    for k, t in tgt.get('expect', {}).items():
        if k == 'heads': got = out['heads']
        elif k == 'legs_pct': got = out['legs_pct']
        elif k in out['widths_heads']: got = out['widths_heads'][k]
        else: continue
        if got is None: continue
        errs.append(dict(name=k, got=got, want=t, error=round(got - t, 3)))
    out['errors'] = errs
    print(json.dumps(out, indent=2))
    S = 2
    big = Image.open(png).convert('RGB').resize((W * S, H * S), Image.LANCZOS); d = ImageDraw.Draw(big)
    try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
    except Exception: f = ImageFont.load_default()
    for n, z in rows:
        y = zrow(z) * S
        rr = int(round(zrow(z)))
        w = run_width(fig[rr], torso=(n not in ('shoulder',))) if 0 <= rr < H else None
        d.line([(0, y), (W * S, y)], fill=(210, 0, 120), width=1)
        d.text((4, y - 19), n, fill=(210, 0, 120), font=f)
        if w: d.text((w[1] * S + 6, y - 19), '%.2f' % ((w[1] - w[0]) / sc), fill=(0, 80, 190), font=f)
    d.rectangle([W * S / 2 - hw / 2 * sc * S, zrow(L['crown'][2]) * S, W * S / 2 + hw / 2 * sc * S, zrow(L['chin'][2]) * S],
                outline=(0, 140, 0), width=2)
    d.text((W * S / 2 - 40, zrow(L['crown'][2]) * S + 6), 'head', fill=(0, 140, 0), font=f)
    dst = png.replace('.png', '_measured.png')
    big.save(dst); print('overlay', dst)

main()
