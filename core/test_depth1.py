# Hand-worked cases for depth1. python3 core/test_depth1.py
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import numpy as np, bool1 as B, depth1 as D
fails = []
def chk(name, ok, detail): 
    print('%s %-58s %s' % ('PASS' if ok else 'FAIL', name, detail)); 
    if not ok: fails.append(name)
def mat(z):
    M = np.eye(4); M[2, 3] = z; return M[None]
W, H = 1.1, 1.8
plate = B.box((0, 0, 0), (10, 10, 0.35)); zf = 0.175                        # outer face z = +0.175, wall 0.35
niche = B.subtract(plate, [B.box((0, 0, zf + 0.10), (W, H, 0.4))])          # cutter spans z 0.075 to 0.475: a 0.10 m niche
r = D.opening_depths(niche[0], niche[1], mat(zf), (W, H))[0]
chk('niche 0.10 m in a 0.35 m wall', abs(r['depth'] - 0.10) < 1e-6 and abs(r['wall'] - 0.35) < 1e-6 and r['cls'] == 'niche' and abs(r['ratio'] - 0.10 / 0.35) < 1e-6,
    'depth %.4f wall %.4f ratio %.4f class %s (want 0.10, 0.35, 0.2857, niche)' % (r['depth'], r['wall'], r['ratio'], r['cls']))
hole = B.subtract(plate, [B.box((0, 0, 0), (W, H, 1.0))])
r = D.opening_depths(hole[0], hole[1], mat(zf), (W, H))[0]
chk('hole through a plate: nothing behind it, rays leave', r['cls'] == 'through' and abs(r['depth'] - 0.35) < 1e-6 and r['n_open_ended'] == 25,
    'depth %.4f wall %.4f class %s open-ended %d of 25 (want 0.35, 0.35, through, 25)' % (r['depth'], r['wall'], r['cls'], r['n_open_ended']))
room = B.subtract(B.box((0, 0, 0), (10, 10, 10)), [B.box((0, 0, 5), (W, H, 1.0))])      # openings into the SOLID first, then hollow (hollow-then-cut is the pinned bool1 failure)
room = B.subtract(room, [B.box((0, 0, 0), (9.3, 9.3, 9.3))])
r = D.opening_depths(room[0], room[1], mat(5.0), (W, H))[0]
chk('hole into a room: void run is the room, depth is the wall', r['cls'] == 'through' and abs(r['depth'] - 0.35) < 1e-6 and abs(r['void_run'] - 9.65) < 1e-6,
    'depth %.4f void run %.4f class %s (want 0.35, 9.65, through)' % (r['depth'], r['void_run'], r['cls']))
for dz in (-0.2, 0.0, 0.3):                                                  # the frame's height along the normal must not change the answer: the jamb sets the outer surface
    r = D.opening_depths(niche[0], niche[1], mat(zf + dz), (W, H))[0]
    chk('frame moved %+.1f m along the normal: same niche depth' % dz, abs(r['depth'] - 0.10) < 1e-6 and r['cls'] == 'niche', 'depth %.4f class %s' % (r['depth'], r['cls']))
res = D.opening_depths(niche[0], niche[1], np.repeat(mat(zf), 3, 0), (W, H))
v = D.depth_verdict(res, declared=0.10)
chk('verdict computed from the results', 'measured 0.100 m' in v and '3 niche' in v and 'declared 0.100 m' in v and 'ALONG THE OPENING AXIS 0.350 m' in v and 'along the surface normal 0.350 m' in v and 'over 3 openings' in v, v)
print('FAILED: %s' % fails if fails else 'all pass'); sys.exit(1 if fails else 0)
