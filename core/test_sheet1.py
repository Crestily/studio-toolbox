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

# 4. parts-sum invariant: a merged copy is not the sum of its parts, and that refuses
chk('parts_total accepts a consistent file', sheet1.parts_total([500, 700], 1200) == 1200)
try:
    sheet1.parts_total([500, 700], 2400); chk('parts_total refuses a 2x merged copy', False)
except ValueError as e:
    chk('parts_total refuses a 2x merged copy', 'sum to 1200' in str(e), str(e)[:60])

# 5. per-surface tonal range: the surface's number first, the whole subject second, and a warning when the surface is flat
def _cube(lo, hi):
    """A small closed cube with outward winding, built here so the surface test does not depend on another module's
    box convention (bool1.box takes cells, not metres)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    P = np.array([[lo[0], lo[1], lo[2]], [hi[0], lo[1], lo[2]], [hi[0], hi[1], lo[2]], [lo[0], hi[1], lo[2]],
                  [lo[0], lo[1], hi[2]], [hi[0], lo[1], hi[2]], [hi[0], hi[1], hi[2]], [lo[0], hi[1], hi[2]]])
    Q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    Fc = []
    for a, b, c, d in Q:
        Fc += [(a, b, c), (a, c, d)]
    return P, np.array(Fc, np.int64)

Vb, Fb = _cube((0.4, 0.4, 1.0), (0.6, 0.6, 1.2))
Vm = np.vstack([V, Vb]); Fm = np.vstack([F, Fb + len(V)])
surf = {'along +Z (plan)': dict(name='cap face', box=((0.39, 0.39, 1.19), (0.61, 0.61, 1.21)))}
im3, sc3, h3, inf3 = sheet1.make_sheet([(Vm, Fm)], v, path.replace('.png', '_surf.png'), surfaces=surf, cell=300,
                                       parts=dict(total=len(Fm), parts=[len(F), len(Fb)]), return_info=True)
s3 = inf3['surfaces'].get('along +Z (plan)')
chk('the surface panel reports the surface first and the whole subject second', s3 and s3['name'] == 'cap face' and 'surface' in s3 and 'whole' in s3, s3)
# the warning branch on the chair's own numbers: the panel banded across 25.8 levels while the view said 137
wc = sheet1.tone_caption('back panel', 25.8, 137, 33)
chk('the surface number comes FIRST and the whole subject second', wc.startswith('back panel tonal 26 of 255 (whole subject 137)'), wc[:60])
chk('a surface under a fifth of the view range is WARNED', 'WARNING' in wc and '19% of the view' in wc, wc[-70:])
chk('a surface with the view\'s own range is not warned', 'WARNING' not in sheet1.tone_caption('cap face', 137, 137, 120))
chk('the panel reports a distinct-level count', s3['distinct'] > 0, s3['distinct'])
chk('the parts invariant is printed and holds', inf3['parts']['sum'] == len(Fm), inf3['parts'])
try:
    sheet1.make_sheet([(Vm, Fm)], v, path, surfaces={'along +Z (plan)': dict(box=((0, 0, 0), (1, 1, 1)))}, return_info=True)
    chk('an unnamed surface is refused', False)
except ValueError as e:
    chk('an unnamed surface is refused', 'needs a name' in str(e), str(e)[:50])

# 6. detail inset: its own scale, its own bar, and the locator drawn from the SAME numbers
ins = dict(name='cap detail', region=((0.35, 0.35, 0.95), (0.65, 0.65, 1.25)), view='along +Z (plan)', cell=300)
im4, sc4, h4, inf4 = sheet1.make_sheet([(Vm, Fm)], v, path.replace('.png', '_inset.png'), insets=[ins], cell=300, return_info=True)
i4 = inf4['insets'][0]
chk('the inset is at a higher resolution than the overview', i4['px_per_m'] > i4['overview_px_per_m'] * 1.5,
    (round(i4['px_per_m'], 2), round(i4['overview_px_per_m'], 2)))
chk('the inset states its calibration ratio', abs(i4['ratio'] - i4['px_per_m'] / i4['overview_px_per_m']) < 1e-9, round(i4['ratio'], 3))
x0, y0, x1, y1 = i4['locator']
chk('the locator sits inside the panel it marks', 0 <= x0 < x1 <= 300 and 0 <= y0 < y1 <= 300, i4['locator'])
chk('the locator is the region at the panel scale, not a guess',
    abs((x1 - x0) - 0.3 * i4['overview_px_per_m']) < 6 and abs((y1 - y0) - 0.3 * i4['overview_px_per_m']) < 6, i4['locator'])
chk('the sheet grew a panel for the inset', im4.size[0] * im4.size[1] > im3.size[0] * im3.size[1])
try:
    sheet1.make_sheet([(Vm, Fm)], v, path, insets=[dict(name='bad', region=((1, 1, 1), (1, 1, 1)))], return_info=True)
    chk('an inset with no extent is refused', False)
except ValueError as e:
    chk('an inset with no extent is refused', 'no extent' in str(e), str(e)[:40])

# ONE OPTIONAL PASSTHROUGH, after CREASES: the caller's own sentence, printed as given and never invented
_ok_v = dict(folds=0, resolution_floor=dict(closest_m=0.02, cell_m=0.01, verdict='OK'),
             self_intersection=dict(verdict='PASS', n_crossing_pairs=0, n_duplicate_faces=0),
             creases=dict(fraction=0.01, count=3, angle_deg=30.0, h_m=0.0035))
LINE = 'opening depth, declared 0.350 m; measured 0.349 m, range 0.346 to 0.372, over 88 openings; 88 through, 0 niche, 0 blocked; local wall 0.349 m (range 0.346 to 0.372); 1174 rays left the building'
base = sheet1.verdict_line(dict(_ok_v))
with_open = sheet1.verdict_line(dict(_ok_v, opening_line=LINE))
chk('with no opening_line the verdict is exactly what it was', 'opening depth' not in base, base[-60:])
chk('the passthrough is printed AFTER CREASES', with_open.index('CREASES') < with_open.index('opening depth'), with_open[-90:])
chk('and it is printed verbatim, so a number on the sheet is a number the caller measured', LINE in with_open, with_open[-60:])


# split self-intersection / duplicate geometry (tower: 0 crossings, 26 duplicate faces must not read "SELF-INTERSECTION FAIL")
_sv = dict(self_intersection=dict(verdict='PASS', n_crossing_pairs=0, n_duplicate_faces=26, dup_verdict='FAIL', dup_note='open fold item'),
           resolution_floor=dict(closest_m=1.97, cell_m=0.5, h_m=0.5, ok=True), folds='0 of 10 edges', creases=dict(fraction=0.0, count=0, angle_deg=20, h_m=0.5))
_l = sheet1.verdict_line(_sv)
chk('split form: crossings PASS and duplicates FAIL are two statements', 'SELF-INTERSECTION PASS (0 crossing pairs)' in _l and 'DUPLICATE GEOMETRY FAIL (26 faces; open fold item)' in _l and 'SELF-INTERSECTION FAIL' not in _l, _l[-120:])
_o = sheet1.verdict_line(dict(self_intersection=dict(verdict='FAIL', n_crossing_pairs=3, n_duplicate_faces=1)))
chk('old form unchanged without dup_verdict', 'SELF-INTERSECTION FAIL (3 crossing pairs, 1 duplicate faces)' in _o and 'DUPLICATE GEOMETRY' not in _o, _o[-90:])

# caveat_line: a third optional passthrough, printed last, absent by default
_v2 = dict(folds=0, resolution_floor=dict(closest_m=0.02, cell_m=0.01, h_m=0.01, ok=True),
           self_intersection=dict(verdict='PASS', n_crossing_pairs=0, dup_verdict='FAIL', n_duplicate_faces=26),
           creases=dict(fraction=0.001, count=2, angle_deg=30.0, h_m=0.01))
_c = sheet1.verdict_line(dict(_v2, caveat_line='column phase is not set by the rule'))
chk('caveat_line prints LAST', _c.endswith('column phase is not set by the rule'), _c[-70:])
chk('no caveat_line, no extra claim', 'column phase' not in sheet1.verdict_line(_v2), sheet1.verdict_line(_v2)[-50:])


def test_content_tag_names_the_file_after_what_is_in_it():
    """The body hash says what was measured; the content hash names the file the reader opens. A caption change must make a new file."""
    import hashlib, os, tempfile
    import numpy as np
    import sheet1
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
    F = np.array([[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6], [0, 4, 5], [0, 5, 1], [1, 5, 6], [1, 6, 2],
                  [2, 6, 7], [2, 7, 3], [3, 7, 4], [3, 4, 0]], np.int64)
    d = tempfile.mkdtemp()
    p1 = os.path.join(d, 'sheet.png')
    img, scale, h8 = sheet1.make_sheet((V, F), {'pass_no': 1}, p1, title='t', content_tag=True)
    assert not os.path.exists(p1), 'the untagged name must not survive: the reader would see two sheets under one name'
    tagged = img.info['path']
    assert tagged.endswith('_%s.png' % img.info['content_hash']) and os.path.exists(tagged), tagged
    with open(tagged, 'rb') as fh:
        assert hashlib.sha256(fh.read()).hexdigest()[:8] == img.info['content_hash'], 'the tag must be the hash of the file itself'
    p2 = os.path.join(d, 'plain.png')
    img2, _, _ = sheet1.make_sheet((V, F), {'pass_no': 1}, p2, title='t')
    assert os.path.exists(p2) and img2.info['path'] == p2, 'without content_tag the name is exactly what the caller asked for'


def test_ownership_line_prints_after_the_duplicate_count():
    """Two numbers can have two owners: on the tower the duplicate faces are the repair's and the fold-backs are not. The sheet says so,
    immediately after the count, so a reader who takes the two numbers as one defect cannot. Absent key, nothing is printed."""
    import sheet1
    base = dict(folds='659 FAIL', creases={'fraction': 0.032, 'count': 3942, 'angle_deg': 25.0, 'h_m': 0.4603},
                resolution_floor={'closest_m': 1.97, 'cell_m': 0.5, 'h_m': 0.4603, 'ok': True},
                self_intersection={'verdict': 'PASS', 'n_crossing_pairs': 0, 'dup_verdict': 'FAIL', 'n_duplicate_faces': 12,
                                   'dup_note': 'at a 9.21 mm tolerance'})
    without = sheet1.verdict_line(dict(base))
    with_ = sheet1.verdict_line(dict(base, ownership_line="the fold-backs are the geometry's"))
    assert 'ownership' not in without and "the geometry's" not in without, 'the line must not appear when the caller did not set it'
    assert with_.index('DUPLICATE GEOMETRY') < with_.index("the geometry's"), 'ownership must follow the count it is about'
    # IMMEDIATELY after the count, which is what the contract says - "endswith" was wrong, because CREASES is printed after the duplicate
    # block and the ownership sentence belongs inside that block. The assertion had never run (it sat behind the early sys.exit), so the
    # first thing it did when it finally executed was fail: a check that has never run is a check whose claim nobody has tested.
    _segs = [s.strip() for s in with_.split('|')]
    _di = [i for i, s in enumerate(_segs) if s.startswith('DUPLICATE GEOMETRY')]
    assert _di and _segs[_di[0] + 1] == "the fold-backs are the geometry's", (
        'ownership must be the segment immediately after the duplicate count: %r' % (_segs[_di[0]:_di[0] + 2],))

def test_build_profile_refusal():
    """A SHEET THAT WOULD RECORD NUMBERS FROM A FLOORED BUILD EITHER SAYS SO OR IS NOT WRITTEN.

    STUDIO_MIN_DENSITY_M floors the point spacing: the same subject is 703633 points at the default and 1155 with a floor, and the
    build exits 0 either way. The number then reaches a sheet, and a sheet is what gets quoted, so the knob has to be visible IN the
    sheet or the sheet has to not exist. Both ways out are asserted here, and so is the default-valued knob, because a guard that
    fires on the default is a guard everybody learns to unset."""
    import sheet1
    _saved = {k: os.environ.get(k) for k in sheet1.PROFILE_KNOBS}
    try:
        for k in sheet1.PROFILE_KNOBS:
            os.environ.pop(k, None)
        assert sheet1.profile_refusal() is None, 'no knob set, no refusal'
        os.environ['STUDIO_COV_KERNEL'] = '3'
        assert sheet1.profile_refusal() is None, 'the DEFAULT value of a knob is not a profile: 3 is what it is when unset'
        os.environ.pop('STUDIO_COV_KERNEL')
        os.environ['STUDIO_MIN_DENSITY_M'] = '0.02'
        _r = sheet1.profile_refusal()
        assert _r and 'STUDIO_MIN_DENSITY_M=0.02' in _r, 'the refusal must name the knob AND its value: %r' % (_r,)
        assert 'unset STUDIO_MIN_DENSITY_M' in _r and 'profile=' in _r, (
            'the refusal must offer exactly the two ways out, and this one offers %r' % (_r,))
        assert sheet1.profile_refusal('min_density_m=0.02') is None, 'a DECLARED profile is allowed - the sheet carries it'
        _p = os.path.join(tempfile.mkdtemp(), 'refused.png')
        _fired = None
        try:
            sheet1.make_sheet((V, F), {}, _p, title='t')
        except SystemExit as e:
            _fired = str(e)
        # ONE ASSERTION THAT ALWAYS RUNS, not `assert False` in a branch that only runs when the guard fails: a check site that can
        # never execute is a check nobody has tested, and it reads as an unexecuted site to the pin counter for exactly that reason.
        assert _fired and 'STUDIO_MIN_DENSITY_M' in _fired, (
            'make_sheet wrote a sheet under an undeclared build profile (refusal was %r)' % (_fired,))
        assert not os.path.exists(_p), 'the refusal must fire BEFORE anything is drawn, so no half-sheet is left on disk'
    finally:
        for k, v in _saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# THE SUMMARY IS THE LAST THING IN THE FILE, NOT THE MIDDLE OF IT. It sat at line 114 while eleven check sites were appended after it,
# so those sites never executed and the pin was green over them - a green covering 31 of 42 sites is a partial run reported as a pass,
# which is the same fault as a check whose failure condition nobody can satisfy. Every site below now runs, and so do the two test
# functions that were only ever DEFINED here.
for _t in (test_content_tag_names_the_file_after_what_is_in_it, test_ownership_line_prints_after_the_duplicate_count,
           test_build_profile_refusal):
    _t()
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
