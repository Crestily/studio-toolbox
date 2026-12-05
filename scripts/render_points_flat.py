import sys, os, numpy as np
sys.path[:0]=['/tmp/tb/core']; sys.path.insert(0,os.environ.get('SHDIR','/tmp/tb/core'))
import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

from PIL import Image
# usage: rend.py P_npz out_prefix W H [flags]  ; flat neutral bg, no sky/ground/bloom
d=np.load(sys.argv[1]); P,N,C,sp=d['P'],d['N'],d['C'],float(d['sp'])
pre=sys.argv[2]; W,H=int(sys.argv[3]),int(sys.argv[4]); mode=sys.argv[5] if len(sys.argv)>5 else 'both'
BG=(0.5,0.5,0.5)
cam=dict(pos=(1.15,-1.25,0.62),target=(0.02,0.0,0.29),fov=30.)
lights=[dict(dir=(0.5,-0.6,0.65),color=(1,.95,.88),intensity=1.15,shadow=True),dict(dir=(-0.6,0.5,0.35),color=(.55,.65,.9),intensity=.3,shadow=False)]
def go(name,colors,**kw):
    img=shade1.render_parts([dict(verts=P,normals=N,colors=colors,rough=0.85,spacing=sp)],cam,W,H,ss=2,lights=lights,sky=BG,ground=BG,bg=BG,bloom=0.0,**kw)
    Image.fromarray((np.clip(img,0,1)*255).astype(np.uint8)).save(pre+'_'+name+'.png')
clay=np.full(P.shape,0.7)
if mode in('both','clay'): go('clay',clay)
if mode in('both','color'): go('color',C)
if mode=='ns': go('clay_noshadow',clay,shadow=False)
if mode=='na': go('clay_noao',clay,ao=0.0)
if mode=='exp': go('clay_noshadow_noao',clay,shadow=False,ao=0.0)
