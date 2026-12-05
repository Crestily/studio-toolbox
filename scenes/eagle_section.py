"""THE SECTION PANEL: the wing cut at one station, so the sheet can show a section at all.

A section is not a view. No camera can produce one, because looking along the span projects the whole wing onto its
thickness and gives the planform edge-on. The operator that produces a section is bool1.cut_plane, and this scene is
the wing feather row cut by a plane perpendicular to the span, with the capped faces kept.

Exposes V, F for scenes/eagle_render.py. Also prints, per vane, the section's chord, thickness and area, so the caption
on the sheet carries numbers that came from the same geometry the picture shows.

  EH=0.010 python3 scenes/eagle_section.py            # the numbers
  EH=0.010 python3 scenes/eagle_render.py scenes/eagle_section.py 1 side --show body --w 560 --h 560 --ss 1
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
import bool1 as B                                     # noqa: E402

# A FIXED y IS NOT A FIXED PLACE ON EACH VANE. The vanes are different lengths, so y = 0.70 is 57 per cent of the
# outermost one's span and 119 per cent of the innermost one's - past its tip. Sectioning a row of unequal vanes at one
# y therefore mixes the along-vane lens with anything rank-dependent, and it produced a "thins inboard" that was mostly
# the lens being sampled nearer the tip. The cut is at a FRACTION of each vane's own span.
FRAC = float(os.environ.get('SECTION_FRAC', '0.5'))
Y = float(os.environ.get('SECTION_Y', '0'))
_spec = None


def _parts():
    import importlib.util
    spec = importlib.util.spec_from_file_location('eagle', os.path.join(HERE, 'eagle.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def section():
    """Cut every feather part that crosses the plane, keep the outboard piece, and report each section."""
    m = _parts()
    # THE SECTIONS COINCIDE IN PROJECTION. Looking along the span, six sections cut at six different y land on top of
    # each other and read as one silhouette, so the frame is not what makes a thickness unreadable - the overlap is.
    # Each piece is displaced in z by k * EXPLODE for legibility, and the caption says so.
    EXP = float(os.environ.get('SECTION_EXPLODE', '0.005'))
    out_v, out_f, rows, off = [], [], [], 0
    for k, (v, f) in enumerate(m.EXTRA_PARTS):
        v = np.asarray(v, float); f = np.asarray(f)
        # ONLY THE WING ROW. Every feather part is a band that straddles y, so cutting "every part at half its own
        # span" also cut the TAIL FAN in half and put it in the picture, where the caption claimed the primaries. The
        # wing row sits at |y| > 0.4 m; the fan is within 0.15 m of the centre line.
        if abs(v[:, 1].mean()) < 0.4:
            continue
        y0, y1 = v[:, 1].min(), v[:, 1].max()
        Yk = Y if Y else y0 + FRAC * (y1 - y0)
        if not (y0 < Yk < y1):
            continue
        sgn = 1.0 if v[:, 1].mean() > 0 else -1.0
        try:
            Vc, Fc = B.cut_plane((v, f), (0, Yk, 0), (0, sgn, 0), keep='below', cap=True)
        except Exception as e:
            print('part %d: cut refused (%s)' % (k, str(e)[:90]))
            continue
        tri = Vc[Fc]
        on = np.all(np.abs(tri[:, :, 1] - Yk) < 1e-5, axis=1)
        if on.sum():
            t = tri[on]; q = t.reshape(-1, 3); c = q.mean(0); X = q - c
            w, Vt = np.linalg.eigh(X[:, [0, 2]].T @ X[:, [0, 2]])
            a = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()
            rows.append((k, np.ptp(X[:, [0, 2]] @ Vt[:, np.argmax(w)]),
                         np.ptp(X[:, [0, 2]] @ Vt[:, np.argmin(w)]), a, 1000 * (y1 - y0), 100 * FRAC))
        Vc = Vc + np.array([0.0, 0.0, EXP * len(out_v)])
        out_v.append(Vc); out_f.append(Fc + off); off += len(Vc)
    for k, ch, th, a, span, pct in rows:
        print('part %2d: span %5.0f mm  cut at %.0f%% of it: chord %6.2f mm  thickness %.3f mm  area %6.2f mm2'
              % (k, span, pct, ch * 1e3, th * 1e3, a * 1e6))
    if not out_v:
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    return np.vstack(out_v), np.vstack(out_f)


V, F = section()
if __name__ == '__main__':
    print('section at y = %.3f m: %d parts, %d verts %d faces' % (Y, len(V) and 0 or 0, len(V), len(F)))
