#!/usr/bin/env python3
"""Topology audit of the CURRENT eagle scene, at the commit it is built from.

  python3 scripts/kernel_eagle_audit.py            # builds scenes/eagle.py at the tree's HEAD and audits it

WHY THIS EXISTS. A mesh audited from an older build is evidence about a file that is no longer there. This records the
commit, the working-tree state and the build cell alongside the counts, so the numbers belong to a build that can be
reproduced: `EH=<cell> python3 scripts/eagle.py` at that commit.

The build costs 90 s at EH 0.008 and over 110 s at 0.0035 (scenes/eagle_cached.py says so), which is longer than one
call window, so the cell is an argument and the script prints which one it used.
"""
import importlib.util
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'scenes'), os.path.join(ROOT, 'core')]

import formcheck1 as FC                                        # noqa: E402


def git(*a):
    try:
        return subprocess.run(['git', '-C', ROOT] + list(a), capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return 'no-git'


def audit(V, F, label):
    V = np.asarray(V, float); F = np.asarray(F, np.int64)
    if len(F) == 0:
        return dict(part=label, V=0, F=0, boundary=None, nonmanifold=None, components=None)
    F3 = FC._tri(F) if hasattr(FC, '_tri') else F
    T = FC.edge_table(F3)
    b = int((T['cnt'] == 1).sum())
    nm = int((T['cnt'] > 2).sum())
    n, _ = FC.components(F3, int(F3.max()) + 1)
    return dict(part=label, V=int(len(V)), F=int(len(F3)), boundary=b, nonmanifold=nm, components=int(n))


def main():
    cell = os.environ.get('EH', '0.008')
    os.environ['EH'] = cell
    spec = importlib.util.spec_from_file_location('eagle_scene', os.path.join(ROOT, 'scenes', 'eagle.py'))
    mod = importlib.util.module_from_spec(spec)
    sys.modules['eagle_scene'] = mod
    spec.loader.exec_module(mod)                                # the module builds lazily; touch its names
    V = np.asarray(mod.V, float); F = np.asarray(mod.F, np.int64)
    parts = list(mod.EXTRA_PARTS or [])

    commit = git('rev-parse', 'HEAD')
    short = git('rev-parse', '--short', 'HEAD')
    dirty = git('status', '--porcelain', '--', 'scenes/eagle.py', 'core/')
    head = git('log', '-1', '--format=%s', '--', 'scenes/eagle.py')
    print('=' * 108)
    print('EAGLE TOPOLOGY AUDIT - the current scenes/eagle.py, built here, audited here')
    print('=' * 108)
    print('  commit            %s (%s)' % (short, commit))
    print('  last eagle change %s' % head[:96])
    print('  working tree      %s' % (('DIRTY: ' + dirty.replace(chr(10), ' | ')) if dirty else 'clean for scenes/eagle.py and core/'))
    print('  build cell        EH %s m, STAGE %s, WING %s' % (cell, os.environ.get('STAGE', '5'), os.environ.get('WING', 'spread')))
    print()
    rows = [audit(V, F, 'body (net.mesh)')]
    for i, (P, Q) in enumerate(parts):
        rows.append(audit(P, Q, 'part %d' % i))
    print('  %-22s %8s %8s %10s %14s %10s' % ('mesh', 'verts', 'faces', 'boundary', 'non-manifold', 'components'))
    print('  ' + '-' * 78)
    for r in rows:
        print('  %-22s %8d %8d %10s %14s %10s' % (r['part'], r['V'], r['F'], r['boundary'], r['nonmanifold'], r['components']))
    tot_b = sum(r['boundary'] for r in rows)
    open_parts = [r['part'] for r in rows if r['boundary']]
    print()
    print('  TOTAL boundary edges %d across %d meshes; open meshes: %s' % (tot_b, len(rows), open_parts or 'none'))
    print('  A separate part is a separate mesh: a part with boundary edges is not a solid, and a boolean against it has')
    print('  no inside to work with. That is a topology fact about this build, not a shading artefact.')
    print()
    print('JSON ' + json.dumps(dict(commit=commit, cell=cell, stage=os.environ.get('STAGE', '5'),
                                   wing=os.environ.get('WING', 'spread'), dirty=dirty, rows=rows), default=int))


if __name__ == '__main__':
    main()
