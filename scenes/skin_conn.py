"""Connection test: a branching organic body built only from a skeletal curve network. No object tool, no per-subject
branch: seven bones, one trunk with a bend in it, a neck and a head, and two pairs of limbs leaving the trunk at
different angles. Every form comes from the section curve (swell at the knee, flare and squaring at the hoof, taper
along the neck), never from a new part. Renderer world is z-up; x is forward, y is lateral.

  python3 scripts/render2.py scenes/skin_conn.py /tmp/conn 1600 1000 --ss 2 --clay --flat-bg --no-bloom
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]
import core41 as C, skin1 as S

H = float(os.environ.get('CH', '0.007'))
FILLET = float(os.environ.get('CFILLET', '0.75'))
MUSCLE = float(os.environ.get('CMUSCLE', '0.0'))


def trunk_section(u):
    u = np.asarray(u, float)
    g = np.sin(np.pi * np.clip(u, 0, 1)) ** 0.6
    return (0.085 + 0.035 * g, 0.070 + 0.028 * g, 2.1 + 0.25 * g)


def neck_section(u):
    u = np.asarray(u, float)
    return (0.070 - 0.028 * u, 0.062 - 0.026 * u, 2.0 + 0.3 * u)


def head_section(u):
    u = np.asarray(u, float)
    return (0.046 + 0.012 * np.sin(np.pi * u) ** 0.5 - 0.014 * u,
            0.040 + 0.008 * np.sin(np.pi * u) ** 0.5 - 0.012 * u, 2.4)


def limb_section(r0, r1, knee=0.5, amount=0.22, hoof=1.22, flat=0.9):
    def f(u):
        u = np.asarray(u, float)
        base = r0 + (r1 - r0) * u
        k = 1.0 + amount * np.exp(-((u - knee) / 0.11) ** 2)
        fl = 1.0 + (hoof - 1.0) * np.clip((u - 0.93) / 0.07, 0, 1) ** 1.4
        w = base * k * fl
        return (w, w * flat, 2.0 + 0.6 * np.clip((u - 0.90) / 0.10, 0, 1))
    return f


def bones():
    b = []
    b.append(S.Bone('trunk', [(-0.40, 0, 0.62), (-0.18, 0, 0.70), (0.06, 0, 0.70), (0.28, 0, 0.62)], trunk_section))
    b.append(S.Bone('neck', [(0.25, 0, 0.635), (0.40, 0, 0.75), (0.50, 0, 0.88), (0.48, 0, 0.99)], neck_section,
                    parent='trunk'))
    b.append(S.Bone('head', [(0.48, 0, 0.99), (0.60, 0, 1.00), (0.70, 0, 0.965)], head_section, parent='neck'))
    for s, nm in ((1.0, 'fore'), (-1.0, 'hind')):
        ctrl = [(0.17 * s, 0, 0.665 * 1.0), (0.17 * s + 0.05, 0.10 * s, 0.40), (0.17 * s + 0.02, 0.115 * s, 0.14),
                (0.17 * s + 0.06, 0.115 * s, 0.025)]
        b.append(S.Bone(nm + 'R', ctrl, limb_section(0.055, 0.024, knee=0.55, amount=0.20), up=(0, 0, 1), parent='trunk'))
        ctrl2 = [(x, -y, z) for (x, y, z) in ctrl]
        b.append(S.Bone(nm + 'L', ctrl2, limb_section(0.055, 0.024, knee=0.55, amount=0.20), up=(0, 0, 1), parent='trunk'))
    return b


def build(h=None, fillet=None, muscle=None, blend='fillet'):
    net = S.Network(bones(), h=h or H, fillet=FILLET if fillet is None else fillet,
                    muscle=MUSCLE if muscle is None else muscle, blend=blend)
    V, F = net.mesh()
    return net, V, F


if __name__ == '__main__':
    net, V, F = build()
    print('body: %d verts %d faces, volume %.4f' % (len(V), len(F), S.volume(V, F)))
    for (i, j, rho, q, reach, gate, bis, rm) in net.joints:
        print('  joint %-5s -> %-5s  rho %.4f  gate %.2f  at %s' % (net.bones[i].name, net.bones[j].name, rho, gate,
                                                                    np.round(q, 3)))
    for nm, i in (('foreR', 3),):
        sec = net.bones[i].section
        for u in (0.2, 0.5, 0.8, 0.95):
            print('  limb %s u=%.2f nominal area %.5f' % (nm, u, S.nominal_area(sec, u)))

_NET, _V, _F = build()
from core12 import mesh_normals
PARTS = [dict(verts=_V, normals=mesh_normals(_V, _F), colors=(0.72, 0.72, 0.72), rough=0.6, metal=0.0,
              spacing=H * 1.05)]
CAM = dict(pos=(0.95, -1.95, 0.88), target=(0.05, 0.0, 0.50), fov=30)
LIGHTS = None
ENV = {}
EXPOSURE = 1.0
