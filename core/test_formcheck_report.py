"""Pinned: the formcheck report's floor line says WHICH condition the floor passed, not just the word.

scripts/formcheck.py used to print "resolution floor: PASS" and nothing else, so a body clearing the two-sample condition by
0.043 mm at exactly two samples per feature read the same as a body passing by a mile. The line now names the arm that decided
it, the samples per feature, and the margin to both landmarks: FLOOR_SAMPLES 2.0 (the decision's own "thr > 2 x spacing" arm, the
point below which content is not represented at all) and CLEAN_SAMPLES 6.0 (the multi-scale lane measured 1.66 samples per
wavelength aliasing and about 6 clean; subdivision measured 1.58 and 6.30). A word that cannot say which of the two it is is the
same defect as a counter that reports zero of zero.

SEVEN READINGS, EACH ITS OWN ASSERTION SITE, because six cases behind one assert is a pin that can silently run one of them. Every
branch of the sentence is reached, including the two nobody writes a test for: the fields the report does not carry, and a floor
key that is not there at all.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT, os.path.join(ROOT, 'scripts')]
import formcheck as F

ok = True


def chk(name, cond, note=''):
    global ok
    ok &= bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name, note)


SP = 0.002982

# 1 CLEANLY RESOLVED: the other arm of the same sentence. Without this reading, "AT THE FLOOR" could be the only thing the
# function can say and the pin would still pass.
clean = F.floor_line(dict(verdict='PASS', threshold=0.060, sample_spacing=SP, median_edge=0.060, n_pairs=0))
chk('clean body reads cleanly resolved', 'cleanly resolved' in clean and 'AT THE REPRESENTABILITY FLOOR' not in clean, clean[-48:])

# 2 AT THE FLOOR: the keeled body's own numbers, 6.0070 mm against 2.982 mm of sample spacing.
floor = F.floor_line(dict(verdict='PASS', threshold=0.006007, sample_spacing=SP, median_edge=0.006007, n_pairs=0))
chk('body at two samples per feature reads AT THE FLOOR', 'AT THE REPRESENTABILITY FLOOR, NOT RESOLVED' in floor, floor[:64])
chk('and it carries the margin to both landmarks', '0.7 per cent above the floor' in floor and 'below the 6.0 measured clean' in floor)

# 3 UNPROVEN: the word is already the verdict, so the line adds the numbers and no qualifier that would soften it.
unp = F.floor_line(dict(verdict='UNPROVEN', threshold=0.005, sample_spacing=SP, median_edge=0.006, n_pairs=0))
chk('UNPROVEN stays UNPROVEN with its numbers', unp.startswith('floor UNPROVEN at 1.68 samples per feature')
    and 'cleanly resolved' not in unp and 'AT THE REPRESENTABILITY FLOOR' not in unp, unp[:52])

# 4 NOT MEANINGFUL: the field is exactly zero, so there is no feature to resolve and the floor is not the question.
nm = F.floor_line(dict(verdict='PASS', not_meaningful=True, threshold=0.006, sample_spacing=SP, median_edge=0.006, n_pairs=0))
chk('a not-meaningful reading says so instead of PASS', 'NOT-MEANINGFUL reading' in nm and 'samples per feature' not in nm, nm[:60])

# 5 PAIRS UNDER THE THRESHOLD: FAIL carries the count, because the count is the evidence.
pairs = F.floor_line(dict(verdict='FAIL', threshold=0.006, sample_spacing=SP, median_edge=0.006, n_pairs=7))
chk('FAIL carries the pair count', pairs.startswith('floor FAIL') and '7 pair(s) under it' in pairs and 'cleanly resolved' not in pairs, pairs[:52])

# 6 THE FIELDS THE REPORT DOES NOT CARRY: the margin cannot be printed, and it says so rather than printing a quiet PASS.
miss = F.floor_line(dict(verdict='PASS'))
chk('missing fields refuse to print a margin', 'CANNOT be printed' in miss, miss[:70])

# 7 A FLOOR KEY THAT IS NOT THERE AT ALL: a dash reads as no problem, which is why the default is a word. Asserted on the report
# source, because the alternative is a synthetic report dict that has to satisfy every other section of the report to reach one line.
src = open(os.path.join(ROOT, 'scripts', 'formcheck.py')).read()
chk('a missing floor key says NOT REPORTED, not a dash',
    "vd.get('resolution_floor', 'NOT REPORTED')" in src and "vd.get('resolution_floor', '-')" not in src)

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
