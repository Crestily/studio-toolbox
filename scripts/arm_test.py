# One arm built the old way (a chain of capsules) beside one arm built the new way
# (one continuous sweep whose section changes along the length). Same camera, same size,
# each arm rendered alone so the two panels are directly comparable.
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'subjects'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scenes'))
from core11 import *
from human_rig import rig_load, rig_landmarks, rig_arm
from core import develop
from PIL import Image, ImageDraw, ImageFont

RIG = rig_load('/downloads/rigs/naruto.json')
L = rig_landmarks(RIG)
S = np.array(L['shoulder_joint'], float)   # shoulder joint, metres
E = np.array(L['elbow'], float)
W = np.array(L['wrist'], float)
R = L['radii']

# The new arm: one sweep from the top of the deltoid to the wrist. Same skeleton as the
# chain, plus the shapes a chain of capsules cannot make: the deltoid cap, a bicep swell,
# a narrow elbow and a forearm that is wide at the top and flat at the wrist.
# (t, cx, cy, cz, half_u = lateral, half_v = depth, roll_deg, power)
def _lerp(a, b, f):
    return tuple(np.array(a) + (np.array(b) - np.array(a)) * f)

ARM = [
    (0, S[0] - 0.002, S[1] - 0.006, S[2] + 0.018, 0.049, 0.049, 0, 2.0),
    (1, S[0] + 0.000, S[1] + 0.004, S[2] - 0.030, 0.049, 0.047, 1, 2.2),
    (2, S[0] + 0.003, S[1] + 0.010, S[2] - 0.095, 0.045, 0.046, 4, 2.1),
    (3, S[0] + 0.006, S[1] + 0.015, S[2] - 0.175, 0.039, 0.041, 6, 2.2),
    (4, E[0] + 0.000, E[1] - 0.004, E[2] + 0.026, 0.035, 0.037, 6, 2.4),
    (5, E[0] + 0.002, E[1] + 0.002, E[2] - 0.008, 0.038, 0.036, 4, 2.5),
    (6, _lerp(E, W, 0.28)[0], _lerp(E, W, 0.28)[1], _lerp(E, W, 0.28)[2], 0.040, 0.032, 0, 2.6),
    (7, _lerp(E, W, 0.62)[0], _lerp(E, W, 0.62)[1], _lerp(E, W, 0.62)[2], 0.031, 0.025, -2, 2.8),
    (8, W[0] + 0.002, W[1] + 0.002, W[2] + 0.010, 0.024, 0.019, -4, 3.0),
]


def new_arm(P):
    return swept_loft(P, stations=ARM, cap=0.0, safety=0.62, dome=(1.0, 0.0))


def old_arm(P):
    return rig_arm(P, RIG)


CLAY = plastic((0.42, 0.42, 0.44), rough=0.45)
lights = Lights3([(0.55, 1.10, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1),
                  (np.radians(120), 0.25, 0.30, 0.28, 1.4, 1), (np.radians(-115), 0.55, 0.10, 0.60, 3.0, 1, 0.45),
                  (np.radians(70), 0.50, 0.10, 0.55, 2.2, 1, 0.40), (np.radians(170), 0.45, 0.12, 0.55, 2.6, 1)])
BB = ((-0.20, 0.02, 0.74), (0.20, 0.32, 1.40))
S_OLD = Scene([Obj('arm', old_arm, CLAY)], lights, bbox=BB, floor_pool=0.0, floor_gloss=0.0)
S_NEW = Scene([Obj('arm', new_arm, CLAY)], lights, bbox=BB, floor_pool=0.0, floor_gloss=0.0)

TGT = (0.01, 0.166, 1.075)
VIEWS = {
    'front': dict(pos=(1.05, -0.70, 1.19), target=TGT, fov=30),
    'side': dict(pos=(1.28, 0.166, 1.19), target=TGT, fov=30),
}

if __name__ == '__main__':
    Wd, Ht = int(sys.argv[1]), int(sys.argv[2])
    view = sys.argv[3] if len(sys.argv) > 3 else 'front'
    panels = [('CHAIN OF CAPSULES  (what we have)', S_OLD), ('ONE SWEEP  (new)', S_NEW)]
    imgs = []
    for name, sc in panels:
        hdr = np.minimum(sc.render(Wd, Ht, VIEWS[view]), 60.0)
        p = '/downloads/_arm_%d.png' % len(imgs)
        develop(hdr, p)
        imgs.append((name, Image.open(p).convert('RGB')))
        print(name, 'done', flush=True)
    F = '/usr/share/fonts/truetype/dejavu/'
    fb = lambda s: ImageFont.truetype(F + 'DejaVuSans-Bold.ttf', s)
    BAR = 26
    sheet = Image.new('RGB', (Wd * len(imgs), Ht + BAR), (16, 16, 18))
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(imgs):
        sheet.paste(im, (i * Wd, BAR))
        d.rectangle([i * Wd, 0, (i + 1) * Wd - 1, BAR - 1], fill=(34, 34, 38))
        d.text((i * Wd + 8, 7), name, font=fb(13), fill=(235, 235, 240))
    sheet.save('/downloads/arm_test_%s.png' % view)
    print('sheet /downloads/arm_test_%s.png' % view, sheet.size)
