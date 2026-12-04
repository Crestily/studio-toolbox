"""own1: ownership channel for smooth-union fusion. Which input field owns each output vertex, and how strongly.

fuse_owned(fields, k, h, coarse) -> (V, F, owner, blend, W)
  owner  (nV,) int32   index of the field with the largest weight at the vertex
  blend  (nV,) float32 weight of that owner, 1 = deep inside one part, ~0.5 = middle of a fillet between two
  W      (nV, nF) float32 full partition of unity (rows sum to 1); only returned when full=True
The weights replay the exact smooth-min recurrence used to build the surface: folding field i into the running
union with t = clip(0.5 + 0.5 (f_i - run) / k_i, 0, 1) gives the running union weight t and the new field 1 - t, so
weights of earlier fields are multiplied by t. Works for any number of fields. No world coordinates, no names.
Cost: zero extra triangles; one extra evaluation of every field at the output vertices (nV points, not grid points),
only when requested. fuse() in core41 calls this only when return_owner=True; otherwise nothing here runs."""
import numpy as np


def ownership(fields, ks, P):
    """Weights (len(P), nF) of each field at points P. ks: one smooth radius per field."""
    P = np.asarray(P, float); n = len(P)
    run = fields[0](P); W = np.ones((n, len(fields)), np.float64)
    W[:, 1:] = 0.0
    for i in range(1, len(fields)):
        b = fields[i](P); k = ks[i]
        if k <= 0: t = (run <= b).astype(float); run = np.minimum(run, b)
        else:
            t = np.clip(0.5 + 0.5 * (b - run) / k, 0, 1)
            run = b + (run - b) * t - k * t * (1 - t)
        W[:, :i] *= t[:, None]; W[:, i] = 1 - t
    return W


def fuse_owned(fields, k=0.01, h=0.002, coarse=4, full=False, fuse_fn=None):
    """fuse() plus the ownership channel. fuse_fn: the plain mesher (defaults to core41.fuse)."""
    if fuse_fn is None:
        import core41; fuse_fn = core41.fuse
    V, F = fuse_fn(fields, k=k, h=h, coarse=coarse)
    ks = list(k) if isinstance(k, (list, tuple)) else [k] * len(fields)
    W = ownership(fields, ks, V)
    owner = W.argmax(1).astype(np.int32)
    blend = W[np.arange(len(V)), owner].astype(np.float32)
    return V, F, owner, blend, (W.astype(np.float32) if full else None)


def blend_by_part(owner, blend, W, values, smooth=True):
    """Per-vertex attribute that follows the part: values[i] (scalar or RGB) for field i, mixed by the full weights W.
    smooth=False uses owner only (hard seams)."""
    values = np.asarray(values, float)
    if not smooth: return values[owner]
    return np.tensordot(W.astype(float), values, axes=(1, 0))
