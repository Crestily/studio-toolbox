"""Figure: the module at the seam, both modes, with the seam placed at one azimuth on all four drums."""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path[:0] = ['/downloads', '/downloads/core']
ns = {}
exec(open('/downloads/scenes/probe_module_twr1.py').read().split("print('[module] module")[0], ns)
loop_at = ns['loop_at']
MODULE, OPEN_W, PIER = 3.00, 2.40, 0.60
SEAM_AZ = -141.0
try:
    F1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 15)
    F2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
    F3 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 13)
except Exception:
    F1 = F2 = F3 = ImageFont.load_default()
rows = []
for Z, nm in ((15, 'drum 1  z 0-30'), (45, 'drum 2  z 30-60'), (75, 'drum 3  z 60-90'), (105, 'drum 4  z 90-120')):
    P = loop_at(float(Z)); sg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
    per = float(sg.sum()); n = int(np.floor((per - OPEN_W) / MODULE + 1.0 + 1e-9))
    m = (per - OPEN_W - PIER) / (n - 1); dev = 100.0 * (m - MODULE) / MODULE
    n0 = int(np.floor(per / MODULE)); pier_fixed = per - (n0 - 1) * MODULE - OPEN_W
    rows.append((nm, P, per, n, m, dev, n0, pier_fixed))
W, H = 1560, 700
img = Image.new('RGB', (W, H), 'white'); dr = ImageDraw.Draw(img)
dr.text((24, 14), 'twr1  module at the seam  |  input exports/twr1_mesh_cut.npz  |  one seam azimuth %+.1f deg on all four drums' % SEAM_AZ, font=F1, fill='black')
S = 320
PITCH = 400
# ONE WORLD FRAME: all four loops drawn about a shared centre at one scale, so drum 4 is visibly inside drum 1 and the
# seam, at one azimuth in the model, is ONE line on the page. Four panels each fitted to their own loop would draw the
# same azimuth at four angles and the caption would be claiming something the picture contradicts.

allP = np.vstack([r[1] for r in rows]); cw = allP.mean(0)
rmax = max(np.linalg.norm(r[1] - cw, axis=1).max() for r in rows)
sc = (S * 0.46) / rmax
ox, oy = 24, 56
dr.rectangle([ox, oy, ox + S, oy + S], outline='#bbb')
COLS = [(40, 40, 40), (200, 120, 30), (30, 120, 60), (150, 40, 150)]
for k, (nm, P, per, n, m, dev, n0, pier_fixed) in enumerate(rows):
    q = np.column_stack([ox + S / 2 + (P[:, 0] - cw[0]) * sc, oy + S / 2 - (P[:, 1] - cw[1]) * sc])
    dr.polygon([tuple(v) for v in q], outline=COLS[k])
    dr.text((ox + 4, oy + S + 6 + k * 17), '%s  P %.2f m' % (nm.split('  ')[0], per), font=F2, fill=COLS[k])
a = np.radians(SEAM_AZ)
dr.line([(ox + S / 2 + np.cos(a) * 10, oy + S / 2 - np.sin(a) * 10),
         (ox + S / 2 + np.cos(a) * S * 0.5, oy + S / 2 - np.sin(a) * S * 0.5)], fill='#c00', width=3)
dr.text((ox, oy - 20), 'all four drums in ONE frame at one scale: %.2f px/m' % sc, font=F3, fill='black')
dr.text((ox, oy + S + 76), 'red: the seam at %+.1f deg, one line for all four' % SEAM_AZ, font=F2, fill='#c00')
tx = 30 + S + 40
dr.text((tx, 56), 'stretched module (chosen)', font=F1, fill='black')
for i, (nm, P, per, n, m, dev, n0, pier_fixed) in enumerate(rows):
    dr.text((tx, 84 + i * 22), nm.split('  ')[0], font=F2, fill='#333')
    if abs(dev) <= 2.0:
        dr.text((tx + 80, 84 + i * 22), 'n %d   module %.4f m   %+.2f%%   pier 0.600' % (n, m, dev), font=F2, fill='black')
    else:
        dr.text((tx + 80, 84 + i * 22), 'n %d   NOT USED: %+.2f%% is over the 2%% line' % (n, dev), font=F2, fill='#c00')
dr.text((tx, 196), 'constant module (used where the stretch is over 2%)', font=F1, fill='black')
for i, (nm, P, per, n, m, dev, n0, pier_fixed) in enumerate(rows):
    dr.text((tx, 224 + i * 22), nm.split('  ')[0], font=F2, fill='#333')
    dr.text((tx + 80, 224 + i * 22), 'n %d   module 3.0000 m   seam pier %.3f m%s' % (n0, pier_fixed, '   <- drum 4 uses this' if abs(dev) > 2.0 else ''), font=F2, fill='#333' if abs(dev) > 2.0 else '#999')
dr.text((tx, 330), 'rule: n = largest count with a non-negative pier at the nominal', font=F2, fill='#555')
dr.text((tx, 348), 'module, then m = (P - 2.400 - 0.600) / (n - 1) so the seam pier', font=F2, fill='#555')
dr.text((tx, 366), 'equals 0.600 exactly. floor(P / module) is one short on drums 1 and 4:', font=F2, fill='#555')
dr.text((tx, 384), 'it chooses the count from the perimeter and dumps the residue into one', font=F2, fill='#555')
dr.text((tx, 402), '3.2 m pier, a 5.3x defect.   red line: the seam, one azimuth.', font=F2, fill='#c00')
img.save('/downloads/renders_adv1/twr_p50_seam.png'); print('[fig] saved', img.size)
