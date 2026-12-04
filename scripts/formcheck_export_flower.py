import sys,os,numpy as np
sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core']
import flower_legend as FL
V,skins,t=FL.build()
Vs,Fs=[],[]; off=0
def quad(a,b,c,d): return [[a,b,c],[a,c,d]]
for (sh,M,ti,hue) in skins:
    nu,nv=sh.P.shape[:2]
    pa=sh.skin(1,M)[0].reshape(nu,nv,3); pb=sh.skin(-1,M)[0].reshape(nu,nv,3)
    P=np.concatenate([pa.reshape(-1,3),pb.reshape(-1,3)]); n=nu*nv
    ia=np.arange(n).reshape(nu,nv); ib=ia+n
    F=[]
    for I,flip in ((ia,0),(ib,1)):
        a,b,c,d=I[:-1,:-1],I[1:,:-1],I[1:,1:],I[:-1,1:]
        q=np.stack([a,b,c,a,c,d],-1).reshape(-1,3)
        F.append(q[:,[0,2,1]] if flip else q)
    # side walls along the perimeter
    per=[ia[0,:],ia[:,-1],ia[-1,::-1],ia[:,0][::-1]]
    for ring in per:
        r2=ring+n
        a,b=ring[:-1],ring[1:]; a2,b2=r2[:-1],r2[1:]
        F.append(np.stack([a,b,b2,a,b2,a2],-1).reshape(-1,3))
    F=np.concatenate(F)
    Vs.append(P); Fs.append(F+off); off+=len(P)
V=np.concatenate(Vs); F=np.concatenate(Fs)
np.savez('/tmp/forms/flower.npz',V=V,F=F)
print('flower',len(skins),'petals',len(V),len(F))
