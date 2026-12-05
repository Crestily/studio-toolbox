"""EXACT fan coverage by polygon boolean (shapely), validated on a known annulus: no raster.

Kept in the tree: a claim's evidence must not live in /tmp. Run from the repo root with EH=0.013.
"""
import sys
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
import scenes.eagle as E
# THE DEPENDENCY IS PART OF THE INSTRUMENT: shapely 2.1.2, not installed in a fresh box by default. An instrument whose
# dependency is not recorded cannot be rebuilt, and a silent fallback to the raster would produce a plausible number from
# the very code path this instrument exists to check. So it fails loudly and names the requirement.
try:
    import shapely
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
except ImportError:                     # pragma: no cover
    raise SystemExit('fanexact1: needs shapely (validated on 2.1.2). Install it: pip install shapely==2.1.2. '
                     'There is deliberately NO fallback: the raster is the instrument this one checks, not a substitute.')

def plane():
    p0 = np.array(E.TAIL_BASE); p1 = np.array([-0.410, 0.0, 0.108]); p1 = p0 + (p1 - p0) * E.TAIL_SCALE
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    up = np.array([0.0, 0.0, 1.0]); lat = np.cross(up, ax); lat /= np.linalg.norm(lat)
    wid = up - (up @ ax) * ax; wid /= np.linalg.norm(wid)
    ax = ax * np.cos(np.radians(E.TAIL_DROOP)) + wid * (-np.sin(np.radians(E.TAIL_DROOP)))
    return ax / np.linalg.norm(ax), lat

def coverage_exact(rects, ax, lat):
    polys = []
    for V, F in rects:
        V = np.asarray(V, float)
        P = np.stack([V @ ax, V @ lat], 1)
        for f in np.asarray(F, int):
            t = P[f]
            try:
                g = Polygon(t)
                if not g.is_valid: g = g.buffer(0)
                if not g.is_empty and g.area > 0: polys.append(g)
            except Exception:
                pass
    u = unary_union(polys)
    outline = Polygon(u.exterior) if u.geom_type == 'Polygon' else unary_union([Polygon(g.exterior) for g in u.geoms])
    outline = outline.buffer(0)
    unc = outline.difference(u)
    return u.area, outline.area, unc.area, (len(unc.geoms) if unc.geom_type == 'MultiPolygon' else (0 if unc.is_empty else 1)), unc

# VALIDATION on a case with a known uncovered area: three unit triangles inside a square outline
# a square annulus: outer 10x10, hole 4x4 = 16, built from 8 triangles that touch, so the union is connected
tris = []
def quad(p):
    tris.append(Polygon([p[0], p[1], p[2]])); tris.append(Polygon([p[0], p[2], p[3]]))
quad([(0,0),(10,0),(10,3),(0,3)]); quad([(0,7),(10,7),(10,10),(0,10)])
quad([(0,3),(3,3),(3,7),(0,7)]);  quad([(7,3),(10,3),(10,7),(7,7)])
known = 16.0
u = unary_union(tris); outline = Polygon(u.exterior)
got = outline.area - u.area
print('VALIDATION: outline %.4f, covered %.4f, uncovered %.4f, known %.4f -> %s'
      % (outline.area, u.area, got, known, 'OK' if abs(got - known) < 1e-9 else 'MISMATCH'))

ax, lat = plane()
rects = E.tail_fan_carrier()
cov, out, unc, n, geom = coverage_exact(rects, ax, lat)
print('EXACT COVERAGE, fan as it stands: covered %.4f mm2, outline %.4f mm2, UNCOVERED %.6f mm2 in %d pieces'
      % (1e6 * cov, 1e6 * out, 1e6 * unc, n))
if n:
    areas = sorted([g.area for g in (geom.geoms if geom.geom_type == 'MultiPolygon' else [geom])], reverse=True)
    print('  largest uncovered pieces mm2:', ['%.6f' % (1e6 * a) for a in areas[:8]])
