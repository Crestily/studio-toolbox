# Can the field match thin parts if it is fine only locally? adapt1.fuse_adaptive (per-field cell) vs hybrid1 sweeps.
# Same part paths (scenes/donkey_agent.py), reference = each part's own field at 4 mm. Surface error in mm, mean / p99, plus tris/time.
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
src = open(os.path.join(HERE, 'surf1_donkey.py')).read().split("rows = []; kernels = []")[0]
__file__ = os.path.join(HERE, 'surf1_donkey.py'); sys.argv = [sys.argv[0], '/tmp/dka']
exec(compile(src, 'surf1_donkey', 'exec'))
import adapt1
THIN = [4, 5, 10, 11]; refs = {}
for i in THIN:
    vr, fr, _ = extract(F[i], 0.004); R = samples(vr, fr)
    # score only the EXPOSED part of the reference: points buried in the other solids (a root inside the head) are not visible, so no route is judged on them
    others = [F[j] for j in range(len(F)) if j != i and not (names[j] == names[i] and j != i and False)]
    refs[i] = R[np.min(np.stack([f(R) for f in others if f is not F[i]], 0), 0) > 0.004]
def report(tag, V, Fq, own_fn, dt):
    A = samples(V, Fq); n = len(S.tri(Fq)); out = []
    for i in THIN:
        d_rec = cKDTree(A).query(refs[i])[0]                                  # reference -> mesh: is the part there?
        near = own_fn(A, i); d_pre = cKDTree(refs[i]).query(A[near])[0] if near.any() else np.array([0.0])  # mesh near part -> reference
        out.append('%s %.2f/%.2f' % (names[i] + str(i), 0.5 * (d_rec.mean() + d_pre.mean()) * 1000, max(np.percentile(d_rec, 99), np.percentile(d_pre, 99)) * 1000))
    print('%-34s %7d tris %6.2fs | %s' % (tag, n, dt, ' | '.join(out)), flush=True)
# a mesh point belongs to thin part i if it is within 4 mm of that part's reference surface (so the fused body does not count against it)
own = lambda A, i: cKDTree(refs[i]).query(A)[0] < 0.004
K_ = K
for hs_tag, hs in (('adaptive thick 16mm / thin 8mm', [0.016 if j not in THIN else 0.008 for j in range(len(F))]),
                   ('adaptive thick 16mm / thin 4mm', [0.016 if j not in THIN else 0.004 for j in range(len(F))]),
                   ):
    t = time.time(); V, Fa, info = adapt1.fuse_adaptive(F, hs, k=K_); dt = time.time() - t
    report(hs_tag, V, Fa, own, dt)
t = time.time(); V, Fu = C.fuse(F, k=K_, h=0.008, coarse=4); report('uniform fine 8mm', V, Fu, own, time.time() - t)
kp = {i: kernel_part(rec[i]) for i in THIN}
V, Fk, _, _ = S.merge_owned([kp[i] for i in THIN]); report('kernel sweeps (thin parts alone)', V, Fk, own, 0.01)
