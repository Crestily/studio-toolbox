"""What a dark dot in a render actually is: cast its own pixel ray into the field.

A dot on a smooth, watertight surface has three possible causes and the picture cannot tell them apart: a hole (the ray
passes through), a crease or backfacing patch (the ray hits, but the surface there is not smooth), or a shading artefact
in the render path (the ray hits exactly where its neighbours hit). This decides it by geometry, using the SAME camera
that produced the image - a ray cast through a different matrix would miss and look like a proof.

Projection is core/cam.py's, inverted:
    px = (xc/zc/sc)*Hf + Wf/2 - 0.5      py = Hf/2 - 0.5 - (yc/zc/sc)*Hf

    python3 -u core/ray_probe.py <image.png> <px> <py> [<px> <py> ...]
Reported: for each dot and for the ring of pixels around it, the first surface hit along the ray and how far it is, so
"the centre hits 4 mm behind its neighbours" (a dent) and "the centre hits nothing" (a hole) are different answers.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import prov1 as prov
import skin1 as S
import skin_horse as HH
from cam import _cam

prov.assert_clean(None, 'core/ray_probe.py')
st = prov.stamp_fields()
img = sys.argv[1]
W, H = 1100, 750
pix = [(int(sys.argv[i]), int(sys.argv[i + 1])) for i in range(2, len(sys.argv) - 1, 2)]
CFG = dict(cap_follow=True, cap=HH.HORSE_CAP, tip_search=__import__('core41').SWEEP_TIP_SEARCH, fillet=HH.FILLET,
           muscle=HH.MUSCLE, collar_d=HH.COLLAR_D, collar_w=HH.COLLAR_W, joint_k_head=HH.JOINT_K['head'],
           joint_k_jaw=HH.JOINT_K.get('jaw', 'derived'), view=HH.VIEW, h=HH.H)
print('config ' + ' '.join('%s=%s' % kv for kv in sorted(CFG.items())), flush=True)

net = S.Network(HH.bones(), h=HH.H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K,
                cap_follow=True)
pose, _ = HH.plant(net); net.pose(pose)
Fld = net.field
pos, fw, rt, up, sc = _cam(W, H, HH.CAM['pos'], HH.CAM['target'], HH.CAM['fov'], HH.CAM.get('up'))
print('camera %s pos %s target %s fov %s  sc %.4f' % (HH.VIEW, HH.CAM['pos'], HH.CAM['target'], HH.CAM['fov'], sc), flush=True)


def ray(px, py):
    xc = ((px + 0.5 - W / 2.0) / H) * sc
    yc = ((H / 2.0 - 0.5 - py) / H) * sc
    d = fw + rt * xc + up * yc
    return d / np.linalg.norm(d)


def first_hit(d, t0=0.05, t1=6.0, n=600):
    ts = np.linspace(t0, t1, n)
    P = pos[None, :] + ts[:, None] * d[None, :]
    v = np.asarray(Fld(P), float).reshape(-1)
    neg = v < 0
    if not neg.any():
        return None, None
    k = int(np.argmax(neg))                       # first sample inside the material
    if k == 0:
        return ts[0], P[0]
    a, b = ts[k - 1], ts[k]
    for _ in range(30):
        m = 0.5 * (a + b)
        if float(np.asarray(Fld((pos + m * d)[None, :]), float)[0]) < 0:
            b = m
        else:
            a = m
    t = 0.5 * (a + b)
    return t, pos + t * d


print('image %s' % img, flush=True)
for (px, py) in pix:
    t, P = first_hit(ray(px, py))
    print('dot (%d, %d): first surface at t = %s m  point %s' % (px, py, '%.4f' % t if t else 'NONE - the ray never '
          'enters the material', np.round(P, 4) if P is not None else '-'), flush=True)
    # the ring: what the same ray does one pixel and five pixels away decides whether the dot is local
    for r in (1, 3, 6):
        ring = []
        for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
            tt, _ = first_hit(ray(px + dx, py + dy))
            ring.append(tt)
        ok = [x for x in ring if x is not None]
        print('    ring r=%d px: t = %s' % (r, ', '.join('%.4f' % x if x is not None else 'NONE' for x in ring)), flush=True)
        if ok and t is not None and r == 1:
            print('    depth of the dot against its own ring: %+.1f mm' % (1000 * (t - float(np.median(ok)))), flush=True)
# THE POINT COUNT AT THE PIXEL. In an opaque 1 px splat path a pixel's colour is the winning point's shaded colour, so
# adding points cannot brighten a pixel and missing points can only darken one. A dark dot is then a pixel with no point
# in it, and that is a count, not another image. Same camera, same radius rule as shade1.
V = np.concatenate([np.asarray(p['verts'], float) for p in HH.PARTS])
SP = np.concatenate([np.broadcast_to(np.asarray(p.get('spacing', 0.005), float), (len(p['verts']),)) for p in HH.PARTS])
vv = V - pos
zc = vv @ fw; xc, yc = vv @ rt, vv @ up
sel = zc > 0.1
px = np.round((xc[sel] / zc[sel] / sc) * H + W / 2 - 0.5).astype(np.int64)
py = np.round(H / 2 - 0.5 - (yc[sel] / zc[sel] / sc) * H).astype(np.int64)
rv = np.clip(np.ceil(SP[sel] * 0.9 / (zc[sel] * sc / H)), 1, 24).astype(np.int64)
print('points projected: %d of %d in front of the camera; splat radius px median %d' % (int(sel.sum()), len(V), int(np.median(rv))), flush=True)
cover = np.zeros((H, W), np.int32)
for dx, dy in ((0, 0),):        # exact-centre count first: a point covers its own pixel
    ok = (px + dx >= 0) & (px + dx < W) & (py + dy >= 0) & (py + dy < H)
    np.add.at(cover, (py[ok] + dy, px[ok] + dx), 1)
for (pxx, pyy) in pix:
    win = cover[max(0, pyy - 3):pyy + 4, max(0, pxx - 3):pxx + 4]
    print('dot pixel (%d, %d): %d point centres in its own pixel; 7x7 window: min %d median %d max %d'
          % (pxx, pyy, int(cover[pyy, pxx]), int(win.min()), int(np.median(win)), int(win.max())), flush=True)
    ring = [int(cover[pyy + dy, pxx + dx]) for dx in range(-2, 3) for dy in range(-2, 3) if (dx, dy) != (0, 0)]
    print('    its 5x5 ring: min %d median %d max %d' % (min(ring), int(np.median(ring)), max(ring)), flush=True)
try:
    print(prov.stamp(prov.snapshot()), flush=True)
except Exception as e:
    print('(stamp unavailable: %s)' % e, flush=True)
sys.stdout.flush(); os._exit(0)
