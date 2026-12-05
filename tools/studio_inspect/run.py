#!/usr/bin/env python3
"""studio_inspect: GLB + provenance.json -> viewer.html, clay sheet, inspection sheet, inspection.json, artifacts.json.
usage: python3 run.py <provenance.json> <outdir> [--name NAME]   (the GLB is build.mesh next to provenance.json)"""
import sys, os, json, shutil, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from glbio import read_glb
from topo import analyze
from prov import load, validate, sha256
from pack import build_data, write_viewer
import sheets

def main(provp, outdir, name=None):
    P = load(provp); glb = os.path.join(os.path.dirname(os.path.abspath(provp)), P['build']['mesh'])
    regs, names, js = read_glb(glb)
    err, warn = validate(P, glb, names)
    for w in warn: print('WARN ', w)
    if err:
        for e in err: print('ERROR', e)
        print('contract violated: no artifacts written'); return 2
    name = name or os.path.splitext(os.path.basename(glb))[0]; outdir = os.path.abspath(outdir); os.makedirs(outdir, exist_ok=True)
    A = analyze(regs, {r['id']: r['part'] for r in P['regions']})
    for f in (provp, glb): shutil.copy(f, os.path.join(outdir, os.path.basename(f) if f != provp else 'provenance.json'))
    vp = os.path.join(outdir, name + '_viewer.html'); D = build_data(P, A, name); sz = write_viewer(D, vp)
    e1 = sheets.clay_sheet(vp, P, A, name, os.path.join(outdir, name + '_clay_sheet.png'))
    e2 = sheets.inspection_sheet(vp, P, A, name, os.path.join(outdir, name + '_inspection_sheet.png'))
    rep = {k: A[k] for k in ('bbox', 'tris', 'verts', 'edges', 'boundary_edges', 'nonmanifold_edges', 'inconsistent_edges', 'boundary_loops', 'n_sharp', 'volume', 'area', 'comps', 'regions')}
    rep['build'] = P['build']; json.dump(rep, open(os.path.join(outdir, name + '_inspection.json'), 'w'), indent=1)
    art = {'build': P['build'], 'artifacts': {}}
    for f in sorted(os.listdir(outdir)):
        if f != name + '_artifacts.json': art['artifacts'][f] = {'sha256': sha256(os.path.join(outdir, f)), 'bytes': os.path.getsize(os.path.join(outdir, f))}
    json.dump(art, open(os.path.join(outdir, name + '_artifacts.json'), 'w'), indent=1)
    print('viewer %d bytes; page errors: %s' % (sz, e1 + e2)); return 0
if __name__ == '__main__':
    a = sys.argv[1:]; nm = a[a.index('--name') + 1] if '--name' in a else None
    sys.exit(main(a[0], a[1], nm))
