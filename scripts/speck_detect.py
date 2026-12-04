import sys, os, importlib.util, copy, numpy as np
ROOT='/tmp/studio-toolbox'; sys.path[:0]=[ROOT+'/core',ROOT+'/scenes',ROOT]
from scipy import ndimage
import shade1
def load(scene):
    spec=importlib.util.spec_from_file_location('m',scene); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def specks(img, thr=25/255., k=7):
    g=img.mean(2) if img.ndim==3 else img
    med=ndimage.median_filter(g,size=k)
    return (g<med-thr)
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
        mask=ndimage.binary_erosion(hit if hit.shape==img.shape[:2] else ndimage.zoom(hit,1),iterations=4)
        s=specks(img)&mask
        lab,n=ndimage.label(s)
        print('shadow',sh,'specks px',int(s.sum()),'components',n)
