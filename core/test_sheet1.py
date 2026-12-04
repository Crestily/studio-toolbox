"""Pinned: the one sheet function's fixed parts - the verdict line's words and its UNSUPPORTED flag, the derived
view labels, the shared scale, the hash/commit corner. A sheet is the picture a person judges work by, so these
are the parts that must not drift between scenes."""
import sys, os, tempfile
import numpy as np
sys.path.insert(0, '.')
import sheet1
import bool1 as B
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

# 1. verdict line: both numbers (metres and cells), and a sub-1.5-cell PASS is flagged UNSUPPORTED
v = dict(folds=0, resolution_floor=dict(closest_m=0.0018, cell_m=0.0035, h_m=0.0035, ok=True),
         self_intersection=dict(verdict='PASS', n_crossing_pairs=0, n_duplicate_faces=0),
         creases=dict(fraction=0.004, count=12, angle_deg=25.0, h_m=0.0035))
line = sheet1.verdict_line(v)
chk('line carries metres and cells', '1.8 mm' in line and '0.51 cells' in line, line[:80])
chk('sub-1.5-cell PASS flagged UNSUPPORTED', 'UNSUPPORTED' in line)
v2 = dict(v, resolution_floor=dict(closest_m=0.012, cell_m=0.0035, h_m=0.0035, ok=True))
chk('supported PASS not flagged', 'UNSUPPORTED' not in sheet1.verdict_line(v2))
chk('missing measurements name themselves once, as PARTIAL', sheet1.verdict_line({}).startswith('PARTIAL, not verified:') and 'FOLDBACKS' in sheet1.verdict_line({}))

# 2. view labels derived from the bbox: widest axis is the span and FRONT looks along it
ext = np.array([2.0, 8.0, 0.5])                      # y widest -> FRONT along Y
_, _, _, order = sheet1._axes([(np.array([[0, 0, 0], [2, 8, 0.5]], float), np.zeros((0, 3), int))])
views = sheet1._views(ext, order)
chk('widest axis first, named by axis only', views[0][0] == 'along +Y', views[0][0])
chk('second axis next', views[1][0] == 'along +X', views[1][0])
chk('Z view called plan, never a role', views[2][0] == 'along +Z (plan)' and not any(('FRONT' in l or 'SIDE' in l or 'TOP' in l) for l, _ in views))

# 3. the sheet writes, the hash is the mesh's, the scale is one number shared by all panels
V, F = B._asmesh(B.box((0, 0, 0), (1, 1, 1)))
path = os.path.join(tempfile.mkdtemp(), 's.png')
im, scale, h8 = sheet1.make_sheet([(V, F)], v, path, title='pin', declared=[('side', 1.0, 'm')])
chk('sheet written', os.path.exists(path) and os.path.getsize(path) > 1000, '%d bytes' % os.path.getsize(path))
chk('hash is the mesh hash', h8 == sheet1.mesh_hash([(V, F)]) and len(h8) == 8)
chk('one shared scale', scale > 0 and im.size[0] == 2 * sheet1.CELL)
sec = dict(img=np.ones((40, 60)), caption='section at z = 1.0 m', area=(sheet1.CELL, sheet1.CELL))
im2, _, _ = sheet1.make_sheet([(V, F)], v, path.replace('.png', '_sec.png'), sections=[sec], cols=2)
chk('section panel placed, sheet grew a row', im2.size[1] > im.size[1], '%s vs %s' % (im2.size, im.size))
chk('footer bar names its scope on a mixed sheet', 'panels without [own scale]' in sheet1.bar_caption(20.0, True), sheet1.bar_caption(20.0, True))
chk('footer bar stays plain when every panel is shared', sheet1.bar_caption(20.0, False) == '20 m', sheet1.bar_caption(20.0, False))
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
