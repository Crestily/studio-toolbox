"""deskchair_assembled_sheet: the ASSEMBLED chair - every body posed through core/kinem1.py Assembly - as a two-panel clay sheet:
rest three-quarter and one posed three-quarter (seat swivel, column up, casters swivelled and rolled). Writes renders/desk_chair/assembled_sheet.png.
usage: deskchair_assembled_sheet.py [OUT]"""
import os, sys, json, hashlib
import numpy as np
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import kinem1 as K
from deskchair_sheet import render
from deskchair_buildid import load, build_hash   # one place says which build this is; the GLB and both sheets use it
D = os.path.join(ROOT, 'data', 'desk_chair')
spec, A, rep = load()
A.check_connected()
print('bodies %d dof %d' % (len(A.bodies), A.dof()), flush=True)
# column_travel stays 0 in this pose on purpose: see the note in the caption - the rod starts above the sleeve top, so any
# extension opens a modelling gap that is a named defect, not something to render over.
POSED = {'column_travel': 0.0, 'seat_swivel': np.radians(34.0)}
for i in range(5):
    POSED['swivel%d' % i] = np.radians(24.0 * (1 if i % 2 == 0 else -1)); POSED['roll%d' % i] = np.radians(40.0 * (1 if i % 2 == 0 else -1))
def posed_meshes(q):
    P, clamped = A.pose(q)
    return [A.mesh(b, P) for b in A.bodies], clamped
rest, c0 = posed_meshes({}); mov, c1 = posed_meshes(POSED)
print('posed clamp: rest %s posed %s' % (c0, c1), flush=True)
allv = np.vstack([m[0] for m in rest]); lo, hi = allv.min(0), allv.max(0); c = (lo + hi) / 2
az, el = np.radians(35.0), np.radians(20.0)
ez = np.array([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)])
ex = np.cross(np.array([0, 0, 1.0]), ez); ex /= np.linalg.norm(ex); ey = np.cross(ez, ex)
W, H = 620, 700; sc = min(W, H) / (np.max(hi - lo) * 1.10) * 0.98
ims = []
for meshes, lab in ((rest, 'rest pose'), (mov, 'posed: seat swivel 34 deg, casters swivelled 24 deg and rolled 40 deg (column held at 0 - see note)')):
    im = render(meshes, ex, ey, W, H, sc, c)
    ImageDraw.Draw(im).text((10, 8), lab, fill=20); ims.append(im)
h = build_hash(rest)
S = Image.new('L', (W * 2 + 24, H + 168), 236)
for i, im in enumerate(ims): S.paste(im, (i * (W + 24), 0))
d = ImageDraw.Draw(S)
d.text((10, H + 10), 'DESK CHAIR, ASSEMBLED - 22 bodies, 12 joints, seat rim B (START 0.60) and back rim B (START 0.75), wall 24 mm, meshed nu=72', fill=10)
d.text((10, H + 30), 'build hash %s   parts %d   tris %d   posed through core/kinem1.py Assembly only' % (h, len(rest), sum(len(m[1]) for m in rest)), fill=40)
for k, s in enumerate([
    '13 of 13 motions CLEAR, 204 cross-link pairs, tol 1e-4 m: column travel, seat swivel at column 0 and 0.1, caster swivel x5, caster roll x5.',
    'Seat and back: NO triangle of either within 30 mm of the other, in either direction. They do not meet; the spine is the only connection. Seat-back min distance 96.966 mm, labelled BOUND (vertex sampling).',
    'Rest gaps: 12 pairs under 5 mm, both directions agreeing, all labelled BOUNDS - agreement is not promotion to a measured surface distance.',
    'Single-joint motions are certified by the profile bound (rolls 183 iterations / 21 pairs at 0; swivels 164 / 40, both identical on all five casters); combined motions run on conservative advancement - different instruments, not one certificate.',
    'Combined path carries a negative control that fires: same path at tol 0.6 mm reports CONTACT at t=0 on exactly arm0-4/fork0-4 and column_inner/mech.',
    'Named gap, not modelled and not tested: downward column travel. Column range is 0 to 0.1 m, extend only.',
    'Column held at 0 in the posed view: the rod (column_inner) starts at z 307, above the sleeve top at 306, so extension opens a 61 mm gap between them. The sleeve has no modelled bore. Named modelling defect, not rendered over.']):
    d.text((10, H + 52 + 17 * k), s, fill=30)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'renders', 'desk_chair', 'assembled_sheet.png')
S.save(out); print('wrote', out, 'hash', h)
