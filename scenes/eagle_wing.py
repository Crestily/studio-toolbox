"""The wing panel with the row in it: the bird from skin1, plus ten inherited primaries on each hand bone.

The row is not a bone chain and not a union: it is ten sheets placed by the row law and made non-crossing by
inherit1.from_carrier, drawn in rank order. This scene exists only to put the two together in one camera.

  STAGE=3 WING=spread python3 scenes/eagle_render.py scenes/eagle_wing.py 20 side,front,three4,top --w 900 --h 900 --ss 2 --tag wing
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), ROOT, HERE]
import eagle as E            # noqa: E402
import eagle_nest as EN      # noqa: E402

M = E.NET.transforms()                                      # the transform each bone was GIVEN, in world space


def carry(meshes, bone):
    """Attach a part to a bone: apply the transform that bone received, so a pose carries the part with it.
    This is the general answer to a row built on one pose's bone and drawn in another - the row does not need to know
    the pose, it needs the transform the bone was given, and Network.transforms() is where skin1 keeps it."""
    Mx = M[bone]
    out = []
    for (Vv, Ff) in meshes:
        V4 = np.c_[np.asarray(Vv, float), np.ones(len(Vv))] @ Mx.T
        out.append((V4[:, :3], np.asarray(Ff, int)))
    return out


ROW = carry(EN.LAYERS, 'handR')                             # one mesh per blade, carried by the posed hand bone


def mirror(meshes):
    out = []
    for (Vv, Ff) in meshes:
        Vm = np.asarray(Vv, float).copy()
        Vm[:, 1] *= -1.0                                    # the other wing
        out.append((Vm, np.asarray(Ff, int)[:, ::-1]))       # winding flips with the mirror
    return out


BOTH = ROW + mirror(ROW)
V = np.vstack([E.V] + [m[0] for m in BOTH])
F = np.vstack([E.F] + [m[1] + (len(E.V) + sum(len(BOTH[k][0]) for k in range(j))) for j, m in enumerate(BOTH)])
LAYERS = [] if os.environ.get('NOLAYERS') else BOTH
EXTRA_PARTS = list(getattr(E, 'EXTRA_PARTS', []) or [])
print('wing panel: bird %d verts + %d blades (%d per wing), %d verts %d faces'
      % (len(E.V), len(BOTH), len(ROW), len(V), len(F)))
