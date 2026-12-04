import sys; sys.path[:0]=['/tmp/studio-toolbox/core']
import numpy as np, shade1
from cam import _cam
W,H=400,300; cam=dict(pos=(0,-10,0),target=(0,0,0),fov=30)
pos,fw,rt,up,sc=_cam(W,H,cam['pos'],cam['target'],cam['fov']); pix=10*sc/H
print('pixel size %.5f m'%pix)
rng=np.random.RandomState(0)
def plane(x0,x1,z0,z1,y,spacing,mask=None):
    n=int((x1-x0)*(z1-z0)/spacing**2*1.0)   # random (Poisson) samples, density 1 per spacing^2
    x=rng.uniform(x0,x1,n); z=rng.uniform(z0,z1,n)
    if mask is not None: k=mask(x,z); x,z=x[k],z[k]
    return np.stack([x,np.full(len(x),y),z],1)
def run(bar_px,gap_px,spacing_px,label):
    b=bar_px*pix; g=gap_px*pix; sp=spacing_px*pix; per=b+g
    x0,x1,z0,z1=-1.0,1.0,-0.6,0.6
    wall=plane(x0,x1,z0,z1,1.0,sp)               # far wall, 1 m behind
    lat=plane(x0,x1,z0,z1,0.0,sp,lambda x,z:((x-x0)%per)<b)   # vertical bars in front
    V=np.vstack([wall,lat]); N=np.tile([0,-1.0,0],(len(V),1)); S=np.full(len(V),sp)
    is_bar=np.r_[np.zeros(len(wall),bool),np.ones(len(lat),bool)]
    out={}
    for st in (False,True):
        zb,vid,_=shade1.splat_cam(V,N,cam,W,H,S,1,see_through=st)
        hit=vid>=0; bar=hit&is_bar[np.where(hit,vid,0)]; wl=hit&~bar
        # central region only
        sl=(slice(110,190),slice(100,300))
        out[st]=(wl[sl].sum(),bar[sl].sum(),hit[sl].size)
    a,c=out[False],out[True]
    print('%-26s wall(gap) px: off %5d on %5d (%.0f%% kept) | bar px off %5d on %5d'%(label,a[0],c[0],100*c[0]/max(a[0],1),a[1],c[1]))
for sp in (1.0,1.4):
  for bar,gap in ((3,1),(3,2),(3,3),(3,5),(2,2),(6,2),(1,5),(1,3),(1,8)):
    run(bar,gap,sp,'bar%d gap%d spc%.1fpx'%(bar,gap,sp))
