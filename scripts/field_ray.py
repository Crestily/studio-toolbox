"""Wall by FIELD cast: from each face centroid, march the inward face normal through the RAW field and report the distance at which the field
first returns from negative to positive (the wall exit), refined by bisection. Also the deepest value reached (how far inside the solid it gets).
The field is the ground truth; the mesh is the approximation."""
import numpy as np
def field_wall(field, C, Nrm, step=2.5e-4, max_t=0.03, start=6e-4):
    n = int(max_t / step); ts = start + np.arange(n) * step
    out = np.full(len(C), np.nan); deep = np.full(len(C), np.nan); bad = 0
    for s in range(0, len(C), 2000):
        c = C[s:s+2000]; d = -Nrm[s:s+2000]
        P = c[:, None, :] + ts[None, :, None] * d[:, None, :]
        v = np.asarray(field(P.reshape(-1, 3))).reshape(len(c), n)
        deep[s:s+2000] = v.min(1)
        pos = v > 0; neg = v < 0
        # first index where the ray has been inside (neg) and then is positive
        seen_neg = np.maximum.accumulate(neg, axis=1)
        exit_ = pos & seen_neg
        has = exit_.any(1); j = np.argmax(exit_, 1)
        for i in np.nonzero(has)[0]:
            lo_t, hi_t = ts[max(j[i]-1, 0)], ts[j[i]]
            for _ in range(30):
                mid = 0.5*(lo_t+hi_t); fv = float(np.asarray(field((c[i] + mid*d[i])[None]))[0])
                if fv > 0: hi_t = mid
                else: lo_t = mid
            out[s+i] = 0.5*(lo_t+hi_t)
    return out, deep
