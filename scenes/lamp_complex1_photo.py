"""Render the real lamp meshes (painter's algorithm, flat Lambert shading). Usage: lamp_complex1_photo.py OUT.png base elbow head [title]"""
import os, sys, pickle, numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import kinem1 as K, lamp_complex1_g4b as G
COL = {'base': (120, 120, 130), 'arm1': (70, 120, 190), 'arm2': (60, 170, 120), 'shade': (230, 170, 50)}
def render(out, qd, title, az=35, el=22, S=900, centre=None, span=None):
    links = pickle.load(open('/tmp/lamp_links.pkl', 'rb')); asm, _ = G.setup(links)
    q = {'j_base': np.radians(qd[0]), 'j_elbow': np.radians(qd[1]), 'j_head': np.radians(qd[2])}
    P, _c = asm.pose(q)
    meshes = {n: (K.apply(P[n], np.asarray(links[n][0], float)), np.asarray(links[n][1])) for n in links}
    allv = np.vstack([m[0] for m in meshes.values()])
    ctr = (allv.min(0) + allv.max(0)) / 2 if centre is None else np.asarray(centre, float)
    a, e = np.radians(az), np.radians(el)
    Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(e), -np.sin(e)], [0, np.sin(e), np.cos(e)]])
    M = Rx.T @ Rz  # world -> view (x right, y depth, z up)
    tris = []
    for n, (V, F) in meshes.items():
        W = (V - ctr) @ M.T; T = W[F]
        nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nl = np.linalg.norm(nrm, axis=1) + 1e-12; nrm /= nl[:, None]
        # orient normals outward-ish toward viewer for two-sided shading
        s = np.abs(nrm @ np.array([-0.4, -0.7, 0.55]) / np.linalg.norm([-0.4, -0.7, 0.55]))
        for t, sh, dep in zip(T, s, T[:, :, 1].mean(1)): tris.append((dep, n, t, sh))
    tris.sort(key=lambda x: -x[0])
    ext = (max(np.ptp(allv, 0)) * 0.6) if span is None else span / 2.0; sc = S / (2 * ext) * 0.9
    im = Image.new('RGB', (S, S), (245, 245, 245)); d = ImageDraw.Draw(im)
    for dep, n, t, sh in tris:
        c = tuple(int(min(255, ch * (0.35 + 0.65 * sh))) for ch in COL[n])
        d.polygon([(S / 2 + p[0] * sc, S / 2 - p[2] * sc) for p in t], fill=c)
    f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 22)
    d.text((14, 10), title, font=f, fill=(20, 20, 20))
    d.text((14, 40), 'base grey, arm1 blue, arm2 green, shade amber  (view az %d el %d)' % (az, el), font=f, fill=(90, 90, 90))
    im.save(out); print(out, 'bbox mm', np.round(allv.min(0)), np.round(allv.max(0)))
if __name__ == '__main__':
    o = sys.argv[1]; qd = [float(x) for x in sys.argv[2:5]]
    centre = span = None
    if len(sys.argv) > 7:
        centre = [float(x) for x in sys.argv[6].split(',')]
        span = float(sys.argv[7])
    render(o, qd, sys.argv[5] if len(sys.argv) > 5 else 'lamp base %g elbow %g head %g deg' % tuple(qd),
           centre=centre, span=span)
