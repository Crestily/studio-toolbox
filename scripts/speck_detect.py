import sys, os, importlib.util, copy, numpy as np
ROOT='/tmp/studio-toolbox'; sys.path[:0]=[ROOT+'/core',ROOT+'/scenes',ROOT]
from scipy import ndimage
import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

def load(scene):
    spec=importlib.util.spec_from_file_location('m',scene); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def specks(img, thr=25/255., k=7):
    g=img.mean(2) if img.ndim==3 else img
    med=ndimage.median_filter(g,size=k)
    return (g<med-thr)
EDGE_MARGIN = 8   # px. Specks within this of the image border are an artefact of the detector, not geometry (trunk: 6 specks at rows 4-6 became 0
                  # with 40 px of padding; the padded frame had one at ITS row 4). The 4 px erosion alone is not enough.
def interior(hit, erode=4, margin=EDGE_MARGIN):
    m = ndimage.binary_erosion(hit, iterations=erode)
    m[:margin] = False; m[-margin:] = False; m[:, :margin] = False; m[:, -margin:] = False
    return m
def render(m,W,H,shadow=True,ss=1,**kw):
    lights=copy.deepcopy(getattr(m,'LIGHTS',None))
    if lights and not shadow:
        for l in lights: l['shadow']=False
    e=dict(getattr(m,'ENV',{})); e['bloom']=0.0
    lin,hit=shade1.render_parts(m.PARTS,m.CAM,W,H,ss=ss,lights=lights,return_linear=True,**e,**kw)
    return lin,hit
if __name__=='__main__':
    m=load(sys.argv[1]); W,H=int(sys.argv[2]),int(sys.argv[3])
    for sh in (True,False):
        lin,hit=render(m,W,H,shadow=sh)
        img=shade1.tonemap(lin*0+lin,0.63)
        mask=interior(hit if hit.shape==img.shape[:2] else ndimage.zoom(hit,1))
        s=specks(img)&mask
        lab,n=ndimage.label(s)
        print('shadow',sh,'specks px',int(s.sum()),'components',n)
