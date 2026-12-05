"""multires1: a hierarchy where detail is a FIELD on the Level 0 form, so a primary-form edit cannot evaporate it.

The document's four levels: 0 primary form, 1 secondary form, 2 fine geometry, 3 surface detail. This module builds the
first three and the restoration path; level 3 is not built.

WHY THIS IS A HIERARCHY AND NOT FOUR RESOLUTIONS OF ONE MESH: a primary-form edit moves the CAGE vertices only, and
Catmull-Clark subdivision has fixed combinatorics, so the level-L mesh of the edited cage has the same vertices in the same
order as the level-L mesh of the original. Detail stored as a per-vertex normal displacement on that mesh therefore has a
well-defined home after the edit - nothing is re-fitted, resampled or baked into a texture. The alternative, detail carried
in the vertices and the primary form edited afterwards, moves the detail with the deformation and cannot keep it.

  base(cage, level)            the Level 0 limit mesh (subdiv1), triangles, outward
  detail(V, F, fn)             the field: a signed amplitude per vertex, from a function of the vertex position
  apply(V, F, d)               the detailed surface, base + d * n
  displace(Vd, Vb, F)          recover the field from a detailed surface - the MEASUREMENT, not the storage
  stats(d)                     rms, max, min of a field
  survival(d0, d1)             the numbers Test 3 needs: amplitude ratio, relative L2 error, correlation

The measurement that matters is survival() on the field RECOVERED from the final geometry, not on the field that was stored:
a hierarchy that re-applies a field is trivially exact at the moment of application, and the question is whether the
geometry that comes out still carries it.
"""
import numpy as np

import subdiv1 as SD
import surf1
import bool1
import thick1 as TK


def base(V, Q, level=2, orient=True):
    """Level 0: the cage's limit mesh at `level`, triangles, outward."""
    Vc, Qc = SD.subdivide(V, Q, level)
    Vt, Ft = surf1.tri(Qc), None
    Vt = Vc
    Ft = surf1.tri(Qc)
    if orient:
        Vt, Ft = bool1.orient((Vt, Ft))
    return Vt, Ft


def detail(V, F, fn):
    """A signed amplitude per vertex from a function of position. Two bands in one field are fine; keep them separately if
    you want to measure them separately, which is what Test 3 asks for."""
    V = np.asarray(V, float)
    return np.asarray(fn(V), float)


def apply(V, F, d):
    """The detailed surface: base + amplitude along the base's own normal."""
    return np.asarray(V, float) + np.asarray(d, float)[:, None] * TK.vertex_normals(V, F), np.asarray(F, int)


def displace(Vd, Vb, F):
    """Recover the field from a detailed surface and its base: the component of the vertex offset along the base normal.
    This is how the measurement sees detail - a field that only exists in the code that applied it has not survived."""
    return np.einsum('ij,ij->i', np.asarray(Vd, float) - np.asarray(Vb, float), TK.vertex_normals(Vb, F))


def stats(d):
    d = np.asarray(d, float)
    return dict(rms=float(np.sqrt((d ** 2).mean())), max=float(d.max()), min=float(d.min()), samples=int(len(d)))


def survival(d0, d1):
    """How much of the field d0 is still there in d1. amplitude = rms(d1)/rms(d0); rel = ||d1-d0||/||d0||;
    corr = the cosine between the two fields (1.0 = same shape, whatever the amplitude)."""
    d0 = np.asarray(d0, float)
    d1 = np.asarray(d1, float)
    a0 = np.sqrt((d0 ** 2).mean())
    a1 = np.sqrt((d1 ** 2).mean())
    return dict(amplitude=float(a1 / max(a0, 1e-300)),
                rel=float(np.linalg.norm(d1 - d0) / max(np.linalg.norm(d0), 1e-300)),
                corr=float((d0 * d1).sum() / max(np.linalg.norm(d0) * np.linalg.norm(d1), 1e-300)))
