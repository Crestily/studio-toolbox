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
try:
    print(prov.stamp(prov.snapshot()), flush=True)
except Exception as e:
    print('(stamp unavailable: %s)' % e, flush=True)
sys.stdout.flush(); os._exit(0)
