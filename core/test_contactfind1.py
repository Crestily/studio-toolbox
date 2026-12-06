"""Pin: contactfind1 finds a planted contact, reports a POSITIVE floor where the coarse bound merely flagged a cell, does
not invent a contact on a clear body, and needs its bias allowance to stay conservative. Closed-form distances only, so
the expected answers are arithmetic, not a reference implementation of the same thing.

Falsifications run in the same file, and each one repeats an assertion that must then FAIL:
  A. bias_mm=0 on a surrogate that overestimates by 5 mm must MISS the planted contact that bias_mm=5 finds.
  B. a minimiser given no budget (max_sur_evals=1, max_ex_evals=1) must report the cell centre, not the floor.
  C. chunked/resumed runs must reproduce the one-shot answer, so a call limit costs a chunk and not the run.
"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contactfind1 as CF

R = 10.0                      # sum of the two sphere radii
SPAN = 8.0                    # each parameter sweeps 8 units
LO = {k: 0.0 for k in 'abc'}
HI = {k: 1.0 for k in 'abc'}
LIP = SPAN * np.sqrt(3.0)     # |dP/dq| bound for P(q) = SPAN*q - SPAN/2


def make(cx, bias=0.0):
    def dist(q):
        P = np.array([q['a'] * SPAN - SPAN / 2, q['b'] * SPAN - SPAN / 2, q['c'] * SPAN - SPAN / 2])
        return float(np.linalg.norm(P - np.array([cx, 0.0, 0.0])) - R + bias)
    return dist


def bound(half):
    return LIP * max(half.values())


fails = []


def check(name, cond, detail):
    if not cond:
        fails.append('%s: %s' % (name, detail))
    print('  %-52s %s  %s' % (name, 'ok' if cond else 'FAIL', detail))


def run(dsur, dex, **kw):
    """Drive the finder to completion the way a caller must: one chunk per call, state carried between calls."""
    st, c, done = CF.find_contacts(dsur, dex, bound, LO, HI, verbose=False, zero_is_floor=False, **kw)
    calls = 1
    while not done:
        st, c, done = CF.find_contacts(dsur, dex, bound, LO, HI, state=st, verbose=False,
                                       zero_is_floor=False, **kw)
        calls += 1
    return st, c, done, calls


# 1. planted interference: P ranges over [-4,4]^3, closest point to (12,0,0) is P=(4,0,0) -> d = |8| - 10 = -2
d1 = make(12.0)
st1, m1, done1, calls1 = run(d1, d1, coarse_deg=25.0, min_step_deg=0.002)
exact = abs(SPAN / 2 - 12.0) - R
check('finds the planted contact', len(m1) == 1, '%d results, done=%s, %d calls' % (len(m1), done1, calls1))
check('planted floor matches the closed form', bool(m1) and abs(m1[0]['d_ex'] - exact) < 1e-6,
      ('%.9f vs %.9f' % (m1[0]['d_ex'], exact)) if m1 else 'none')
q1 = m1[0]['q'] if m1 else {}
check('planted pose reaches the closed-form corner', bool(m1) and abs(q1['a'] - np.degrees(1.0)) < 1.0
      and abs(q1['b'] - np.degrees(0.5)) < 1.0,
      'q in degrees ' + str({k: round(v, 3) for k, v in q1.items()}))
check('contact is labelled, not left to the reader', bool(m1) and 'CROSSING' in m1[0]['cls'],
      m1[0]['cls'] if m1 else 'none')
check('band is reported on the surrogate', bool(m1) and set(m1[0]['band']) == set('abc'),
      str(m1[0]['band']) if m1 else 'none')

# 2. clear body: closest approach |4 - 20| = 16 -> d = 6.0, and the coarse bound must prune every cell
d2 = make(20.0)
st2, m2, _, _ = run(d2, d2, coarse_deg=25.0, min_step_deg=0.002)
check('clear body reports no contact', len(m2) == 0 and st2['flagged'] == [],
      '%d results, %d flagged' % (len(m2), len(st2['flagged'])))

# 3. clear but flagged: a body whose coarse cells DO flag, so the minimiser runs and must report a POSITIVE floor
d3 = make(15.0)
st3, m3, _, _ = run(d3, d3, coarse_deg=25.0, min_step_deg=0.002)
exact3 = abs(SPAN / 2 - 15.0) - R
check('flagged-but-clear reports its true floor', len(m3) == 1 and abs(m3[0]['d_ex'] - exact3) < 1e-6,
      ('%.9f vs %.9f' % (m3[0]['d_ex'], exact3)) if m3 else 'no result')
check('flagged-but-clear floor is positive', bool(m3) and m3[0]['d_ex'] > 0.5,
      ('%.6f' % m3[0]['d_ex']) if m3 else 'none')

# 4. A. the bias allowance is load-bearing: surrogate = exact + 5 mm, cell bound only ~2 mm
dsur5, dex5 = make(12.0, bias=5.0), make(12.0)
sta, m5a, _, _ = run(dsur5, dex5, coarse_deg=10.0, min_step_deg=0.002, bias_mm=0.0)
check('bias_mm=0 MISSES the contact (falsification)',
      len(m5a) != 1 or abs(m5a[0]['d_ex'] - exact) > 1e-3,
      '%d results, %d flagged' % (len(m5a), len(sta['flagged'])))
stb, m5b, _, _ = run(dsur5, dex5, coarse_deg=10.0, min_step_deg=0.002, bias_mm=5.0)
check('bias_mm=5 finds the same contact', len(m5b) == 1 and abs(m5b[0]['d_ex'] - exact) < 1e-6,
      ('%.9f vs %.9f' % (m5b[0]['d_ex'], exact)) if m5b else 'no result')

# 5. B. a surrogate whose own minimum is displaced from the exact one: the exact polish is what has to walk to the floor,
#    so a polish given one evaluation must report the displaced pose's distance and fail the SAME assertion.
def skewed(q):
    return d1(q) + 8.0 * (q['a'] - 0.2) ** 2


_st, m6, _, _ = run(skewed, d1, coarse_deg=28.0, min_step_deg=0.002)
check('displaced surrogate still reaches the floor', bool(m6) and abs(m6[0]['d_ex'] - exact) < 1e-6,
      ('%.9f vs %.9f' % (m6[0]['d_ex'], exact)) if m6 else 'no result')
_s6, m7, _, _ = run(skewed, d1, coarse_deg=28.0, min_step_deg=0.002, max_ex_evals=1)
check('exact polish with no budget fails that assertion', not m7 or abs(m7[0]['d_ex'] - exact) > 1e-3,
      ('%d results, first %.6f vs %.6f' % (len(m7), m7[0]['d_ex'], exact)) if m7 else 'no result')

# 6. C. chunked and resumed reproduces the one-shot answer: a call limit costs a chunk, not the run
stc, cc, _donec, n_calls = run(d1, d1, coarse_deg=15.0, min_step_deg=0.002, starts_per_chunk=1)
sto, co, _doneo, _no = run(d1, d1, coarse_deg=15.0, min_step_deg=0.002, starts_per_chunk=10 ** 6)
cc_s = sorted(cc, key=lambda r: r['d_ex']); co_s = sorted(co, key=lambda r: r['d_ex'])
same = len(cc_s) == len(co_s) and all(abs(a['d_ex'] - b['d_ex']) < 1e-9 and
                                      all(abs(a['q'][k] - b['q'][k]) < 1e-6 for k in 'abc')
                                      for a, b in zip(cc_s, co_s))
check('chunked run needed more than one call', n_calls > 1,
      '%d calls for %d flagged starts' % (n_calls, len(stc['flagged'])))
check('chunked result equals one-shot result', same and bool(cc),
      '%d vs %d results, floors %s vs %s' % (len(cc), len(co), [round(r['d_ex'], 6) for r in cc_s],
                                             [round(r['d_ex'], 6) for r in co_s]))
check('state is JSON-serialisable', bool(json.dumps(stc)), '%d keys' % len(stc))

# 7. D. the cheap prefilter: a cell it skips must be provably clear, so a correct skip changes no answer, and a skip that
#    touches the cell holding the contact must lose it. That pair is what makes the prefilter a check and not a guess.
def skip_exact(q, b):
    return d1(q) - b > 0.0            # exact lower bound: legitimate, and it must not change the answer


sts, ms, _, _ = run(d1, d1, coarse_deg=25.0, min_step_deg=0.002, cheap_skip=skip_exact)
check('a sound cheap prefilter changes no answer',
      len(ms) == len(m1) and bool(ms) and abs(ms[0]['d_ex'] - m1[0]['d_ex']) < 1e-9,
      '%d vs %d results, %d cells skipped' % (len(ms), len(m1), sts['skipped']))
stu, mu, _, _ = run(d1, d1, coarse_deg=25.0, min_step_deg=0.002, cheap_skip=lambda q, b: q['a'] > 0.4)
check('an unsound skip loses the contact (falsification)',
      not mu or abs(mu[0]['d_ex'] - exact) > 1e-3,
      '%d results, %d skipped' % (len(mu), stu['skipped']))

# 8. E. the coarse grid chunks like everything else: one cell per call must give the one-shot answer
stg, mg, _, ng = run(d1, d1, coarse_deg=25.0, min_step_deg=0.002, cells_per_chunk=1)
check('coarse grid chunks without changing the answer',
      len(mg) == len(m1) and bool(mg) and abs(mg[0]['d_ex'] - m1[0]['d_ex']) < 1e-9,
      '%d calls, %d vs %d results' % (ng, len(mg), len(m1)))


print('FAILED: %s' % '; '.join(fails) if fails else 'all checks green')
sys.exit(1 if fails else 0)
