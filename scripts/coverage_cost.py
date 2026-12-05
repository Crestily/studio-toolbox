"""Cost of the coverage scatter alone against point count: the coverage pass adds an np.add.at per splat offset.
Synthetic cloud, no scene build, so the number is about the scatter and not about the geometry."""
import sys, time; sys.path[:0]=['/tmp/studio-toolbox/core']
import numpy as np, shade1
from cam import _cam
W=H=800; ss=1
cam=dict(pos=(0,-3,0),target=(0,0,0),fov=30)
for n in (250_000, 500_000, 1_500_000, 3_000_000):
    rng=np.random.RandomState(0)
    P=rng.normal(size=(n,3))*0.6; P[:,1]*=0.3
    Nn=P/np.maximum(np.linalg.norm(P,axis=1,keepdims=True),1e-9)
    sp=np.full(n, 0.9*2*3*np.tan(np.radians(15))/H)   # ~0.9 px spacing at that depth
    t=time.time(); zb,vid,_=shade1.splat_cam(P,Nn,cam,W,H,sp,ss); t0=time.time()-t
    cov=np.zeros((H*ss)*(W*ss),np.float64)
    t=time.time(); shade1.splat_cam(P,Nn,cam,W,H,sp,ss,cov_acc=cov); t1=time.time()-t
    print('COST %8d points  splat %.2f s  splat+coverage %.2f s  (+%.0f%%)  covered px %.1f%%'
          % (n, t0, t1, 100*(t1-t0)/max(t0,1e-9), 100*(cov>0.5).mean()))
