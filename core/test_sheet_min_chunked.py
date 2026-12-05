"""Pinned: scripts/sheet_min_chunked.py returns what formcheck1.sheet_separation returns, field for field, on meshes
where the instrument can be run itself. The chunked runner exists because the instrument's pair filter materialises
every pair inside 3 x threshold at once and is killed by memory at its own default sample count on a 1.9 GB box
(measured on the stair: 14.7M pairs at n = 100000). A surrogate that has never been diffed against the instrument is
a second opinion, not a driver, so this diffs it: same threshold, same sample count, same spacing, same pair count,
same closest approach, same verdict, on a thin shell that FAILS and on a thicker one that PASSES, with the pair set
split across several chunks in the failing case.

Also asserted here: 'pairs_within_threshold' means what the instrument means by it (the RAW pair count inside
WIDE x threshold), not what its name says. That field is misnamed in the instrument; the count the name describes is
reported beside it as 'pairs_inside_threshold'. A count carries three names - what it counts, the stage, and the
instrument - and this one has been carrying the wrong first name.
"""
import os
import sys

import numpy as np

sys.path.insert(0, '.')
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(_HERE), 'core'), os.path.join(os.path.dirname(_HERE), 'scripts')]

import formcheck1 as FC
import sheet_min_chunked as SMC

ok = True


def chk(name, cond, note=''):
    global ok
    ok &= bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name, note)


def slab(t, Wx=0.040, Wy=0.040, n=40):
    """Two parallel sheets t apart, each an (n+1)^2 grid, wound away from each other. Not closed: a wall, which is what
    the floor test is about. A 1 mm grid over a 40 mm plate puts the median edge well under 5% of the diagonal, so the
    instrument's not-meaningful branch is not taken and the threshold is the grid edge."""
    def grid(z):
        xs = np.linspace(-Wx / 2, Wx / 2, n + 1)
        ys = np.linspace(-Wy / 2, Wy / 2, n + 1)
        return np.array([[x, y, z] for x in xs for y in ys])
    top, bot = grid(t), grid(0.0)
    V = np.vstack([top, bot])
    F = []
    for base, flip in ((0, False), (len(top), True)):
        for i in range(n):
            for j in range(n):
                a = base + i * (n + 1) + j
                b = a + 1
                c = a + (n + 1)
                d = c + 1
                F.extend([[a, b, c], [b, d, c]] if flip else [[a, c, b], [b, c, d]])
    return FC.Mesh(np.asarray(V, float), np.asarray(F, np.int64))


FIELDS = ['verdict', 'threshold', 'samples', 'sample_spacing', 'n_pairs', 'pairs_within_threshold', 'min_separation']


def diff(M, n, chunk):
    got = SMC.chunked(M, n, chunk, verbose=False)
    ref = FC.sheet_separation(M, n=n)
    bad = []
    for f in FIELDS:
        x, y = got.get(f), ref.get(f)
        if isinstance(x, float) or isinstance(y, float):
            same = (x is not None and y is not None and abs(float(x) - float(y)) <= 1e-12 * max(abs(float(x)), abs(float(y)), 1.0))
        else:
            same = x == y
        if not same:
            bad.append('%s: chunked %r vs instrument %r' % (f, x, y))
    return got, ref, bad


# A 2.0 mm WALL AGAINST A 1.0 mm THRESHOLD: the two sheets are further apart than the threshold, so nothing is found
M1 = slab(0.0020)
got1, ref1, bad1 = diff(M1, 20000, 2000000)
chk('thick wall: chunked agrees with the instrument on all %d fields' % len(FIELDS), not bad1, '; '.join(bad1))
chk('thick wall: the instrument itself PASSes it', ref1['verdict'] == 'PASS', ref1['verdict'])
chk('thick wall: the closest approach IS the wall, and it is above the threshold',
    ref1.get('min_separation') is not None and ref1['min_separation'] >= ref1['threshold'],
    '%.4f mm vs thr %.4f mm' % (1e3 * ref1['min_separation'], 1e3 * ref1['threshold']))

# A 0.5 mm WALL AGAINST THE SAME THRESHOLD: two opposite sheets closer than the threshold, so it FAILS
M2 = slab(0.0005)
got2, ref2, bad2 = diff(M2, 20000, 5000)      # chunk 5000 so the pair set is split, which is the point
chk('thin wall: chunked agrees with the instrument across %d chunks'
    % max(1, int(np.ceil(got2['pairs_within_threshold'] / 5000.0))), not bad2, '; '.join(bad2))
chk('thin wall: the instrument itself FAILs it', ref2['verdict'] == 'FAIL', ref2['verdict'])
chk('thin wall: the pair count is the count of pairs closer than the threshold',
    got2['n_pairs'] > 0 and got2['pairs_inside_threshold'] >= got2['n_pairs'],
    '%d pairs, %d pairs inside threshold, %d raw' % (got2['n_pairs'], got2['pairs_inside_threshold'],
                                                    got2['pairs_within_threshold']))
chk('the raw pair count is the search radius, not the threshold: it exceeds the pairs inside the threshold',
    got2['pairs_within_threshold'] > got2['pairs_inside_threshold'],
    '%d raw vs %d inside' % (got2['pairs_within_threshold'], got2['pairs_inside_threshold']))
chk('chunk size does not move the answer',
    got1['min_separation'] == ref1['min_separation'] and got2['min_separation'] == ref2['min_separation'])

# THE RESULT ITSELF, NOT ONLY THE AGREEMENT. Everything above pins the driver against the instrument; two wrong things
# agreeing would pass all of it. What was unprotected is the stair's own floor number: the threshold (which is the 40 mm
# plate, because the threshold IS the mesh's median edge), the word at two sample counts, the count of pairs, and the
# closest approach - asserted as the distance, not as the ratio, because a ratio is recomputed from whatever pair set
# the next change produces and the distance is the thing that was measured.
STAIR = os.path.join(os.path.dirname(_HERE), 'renders', 'stair_rail', 'p01_1a8318f6', 'mesh_stair_coarse.npz')
chk('the saved stair mesh is present', os.path.exists(STAIR), STAIR)
if os.path.exists(STAIR):
    Ms = SMC.load_mesh(STAIR)
    for n_s, word in ((60000, 'UNPROVEN'), (95000, 'PASS')):
        g = SMC.chunked(Ms, n_s, 2000000, verbose=False)
        chk('stair n %d: the word is %s' % (n_s, word), g['verdict'] == word, g['verdict'])
        chk('stair n %d: the threshold is 40.0000 mm' % n_s, abs(g['threshold'] - 0.040000) < 5e-7,
            '%.4f mm' % (1e3 * g['threshold']))
        chk('stair n %d: nothing is closer than the threshold' % n_s, g['n_pairs'] == 0, '%d pairs' % g['n_pairs'])
        chk('stair n %d: the closest opposite-facing pair is the plate itself, 40.000 mm' % n_s,
            g['min_separation'] is not None and abs(g['min_separation'] - 0.040000) < 5e-6,
            '%.4f mm' % (1e3 * g['min_separation']))

# the sizing is the instrument's own, so a sample count it would clip is clipped here too
thr, n_eff, sp = SMC.sizing(M1, 120000)
chk('sizing clips to the instrument default', n_eff <= 120000 and n_eff >= 20000, 'n_eff %d' % n_eff)
chk('sizing reports the spacing the verdict rule uses', abs(sp - np.sqrt(M1.area / n_eff)) < 1e-15)

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
