"""geo2: UNVALIDATED AND CURRENTLY WRONG. DO NOT USE ITS NUMBERS.

STATE AT 19:47: the scheme UNDER-estimates, which a correct first-order upwind eikonal solver cannot do.
  flat plane 20 x 20 at 1 mm, corner to corner: 25.351 mm against an analytic 28.284 (-10.4 per cent), while the two
  axis distances are exact at 20.000 mm - so the error is in the diagonal, not in the propagation.
  cylinder R = 10 mm, helix: 17.993 / 16.586 / 15.781 / 15.622 mm against an analytic 18.621, i.e. it gets WORSE as the
  mesh refines, which is the opposite of a consistent scheme.
  oblique control (about 20 deg to the axial edges): 10.445 / 10.271 / 8.792 / 8.742 against 10.642.
Four candidate causes have been tried and none fixed it: a single-source start (nothing propagates at all - fixed by
seeding the 1-ring), the obtuse-triangle guard, and requiring both triangle partners to be ACCEPTED. The remaining suspect
is the local solve itself: the linear-interpolant formula T1 = T2 + alpha*x0 + y0*sqrt(1 - alpha^2) is the wave arriving
through the base edge, and taking min() over every triangle of the vertex mixes arrivals from triangles that are not in the
same upwind stencil, which can only lower the value.
NOTHING MAY USE THIS UNTIL THE PLANE CONTROL READS 28.284 +- 0.1 mm AND BOTH CYLINDER LADDERS FALL.

geo2: the geodesic distance across a triangle mesh, computed ACROSS triangles rather than along edges.

WHY NOT geo1: Dijkstra on the edge graph can only travel along edge directions, so on a uniformly refined quad mesh it
converges to the best broken line in those three directions, not to the surface's geodesic. Measured on a cylinder R = 10 mm
with the two points held at fixed physical positions: the error froze at +17.8 per cent across a 245-fold refinement
(21.934 / 21.938 / 21.939 / 21.939 / 21.939 mm against an analytic 18.621). A CONSTANT ERROR UNDER REFINEMENT IS NOT SMALL,
IT IS A DIFFERENT QUANTITY.

METHOD: fast marching (Kimmel-Sethian) with a first-order upwind update solved INSIDE each triangle. Within a triangle the
surface is Euclidean, so the interpolant of T over the triangle is linear and |grad T| = 1 gives T at the unknown vertex in
closed form:
    place the two known vertices at (0,0) and (a,0); the unknown at (x0, y0)
    alpha = (T3 - T2)/a
    T1 = T2 + alpha*x0 + y0*sqrt(1 - alpha^2)          when |alpha| < 1 and the result is upwind
    T1 = min(T2 + c, T3 + b)                            otherwise (1D fallback along the two edges)
The wave therefore crosses triangles in any direction, which is what geo1 could not do.

It is FIRST ORDER: the error falls with the cell size, so its ladder must FALL toward the analytic value and the answer is
the extrapolated limit, not the finest reading. Calibrate on a case whose answer is known before using it on one whose
answer is not.
"""
import heapq
import numpy as np


def _triangle_tables(V, F):
    """Per (triangle, unknown vertex): the two known vertices and the unfolded 2D geometry."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    tabs = []
    for t in range(len(F)):
        for u in range(3):
            i = F[t, u]
            j = F[t, (u + 1) % 3]
            k = F[t, (u + 2) % 3]
            Pj, Pk, Pi = V[j], V[k], V[i]
            a = np.linalg.norm(Pk - Pj)
            c = np.linalg.norm(Pi - Pj)
            b = np.linalg.norm(Pi - Pk)
            if a <= 0:
                continue
            x0 = (c * c + a * a - b * b) / (2.0 * a)
            y0 = np.sqrt(max(c * c - x0 * x0, 0.0))
            tabs.append((i, j, k, a, b, c, x0, y0))
    return tabs


def march(V, F, sources, return_T=True):
    """Fast marching from a set of source vertices. Returns T (metres) per vertex; inf where unreached."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    n = len(V)
    tabs = _triangle_tables(V, F)
    inc = [[] for _ in range(n)]
    adj = [set() for _ in range(n)]
    for (i, j, k, a, b, c, x0, y0) in tabs:
        inc[i].append((j, k, a, b, c, x0, y0))
        adj[i].update((j, k))
        adj[j].update((i, k))
        adj[k].update((i, j))
    T = np.full(n, np.inf)
    done = np.zeros(n, bool)
    heap = []
    src = np.asarray(sources, int)
    for s in src:
        T[s] = 0.0
        heapq.heappush(heap, (0.0, int(s)))
    # THE WAVE CANNOT START FROM A SINGLE KNOWN VERTEX. The triangle solve needs TWO known values, so with one source every
    # triangle holds at most one and nothing propagates at all (measured: every distance came back inf on every mesh).
    # Seed the 1-ring with the edge length - exact on a polyhedral surface, because an edge IS a surface path.
    for s in src:
        for m in adj[s]:
            dsm = float(np.linalg.norm(V[m] - V[s]))
            if dsm < T[m]:
                T[m] = dsm
                heapq.heappush(heap, (dsm, int(m)))

    def candidate(j, k, a, b, c, x0, y0):
        T2, T3 = T[j], T[k]
        if not (np.isfinite(T2) and np.isfinite(T3)):
            return np.inf
        one_d = min(T2 + c, T3 + b)
        # THE UNFOLDED SOLVE IS ONLY VALID WHEN THE UNKNOWN VERTEX PROJECTS ONTO THE BASE EDGE. If x0 falls outside
        # [0, a] the triangle is obtuse at the base and the linear-interpolant formula returns a distance SHORTER than any
        # path - measured on a flat plane as a 2.8 per cent UNDER-estimate (27.485 against an analytic 28.284 mm), which a
        # first-order upwind scheme can never produce.
        if x0 < 0.0 or x0 > a or y0 <= 0.0:
            return one_d
        alpha = (T3 - T2) / a
        if abs(alpha) >= 1.0:
            return one_d
        cand = T2 + alpha * x0 + y0 * np.sqrt(1.0 - alpha * alpha)
        if cand < max(T2, T3) - 1e-15:
            return one_d
        return min(cand, one_d)

    while heap:
        d, i = heapq.heappop(heap)
        if done[i] or d > T[i] + 1e-15:
            continue
        done[i] = True
        # WHEN A VERTEX IS ACCEPTED ITS NEIGHBOURS ARE UPDATED - not the vertex itself. The triangle solve gives the
        # value at the UNKNOWN vertex of a triangle, so the loop belongs on the neighbour, over every triangle it has.
        for m in adj[i]:
            if done[m]:
                continue
            best = T[m]
            for (j, k, a, b, c, x0, y0) in inc[m]:
                # THE TRIANGLE SOLVE NEEDS TWO ACCEPTED VALUES. Using tentative band values breaks causality and the
                # scheme then UNDER-estimates - which a correct upwind scheme cannot do (measured: 25.351 against 28.284
                # on a flat plane, and worse at every refinement).
                if not (done[j] and done[k]):
                    continue
                cand = candidate(j, k, a, b, c, x0, y0)
                if cand < best:
                    best = cand
            if best < T[m] - 1e-18:
                T[m] = best
                heapq.heappush(heap, (best, m))
    return T


def distance_to_set(V, F, sources, targets):
    """Geodesic distance from any source vertex to any target vertex, plus the argmin pair."""
    T = march(V, F, sources)
    targets = np.asarray(targets, int)
    d = T[targets]
    if not np.isfinite(d).any():
        return np.inf, -1
    j = int(np.argmin(d))
    return float(d[j]), int(targets[j])
