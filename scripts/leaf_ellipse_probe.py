import sys; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core','/tmp/studio-toolbox/scripts']
import numpy as np, capital as S, mass1, core12, core41 as K41
rec={}; orig=core12.mesh_extract
def spy(f,b,*a,**k): rec['o']=np.array(b,float); return orig(f,b,*a,**k)
core12.mesh_extract=spy
h=0.0045
pts,w0,lobes,off=S.LEAF_ROWS['lower']; ctrl=np.array([[r,0.0,z] for r,z in pts])
def make(scal,ell):
    def section(u):
        u=np.asarray(u,float)
        env=np.clip(np.sin(np.pi*np.clip(u*0.9+0.04,0,1)**0.7),0.12,1.0)
        w=w0*env*(1+scal*np.cos(2*np.pi*lobes*u))
        hh=np.full(np.shape(u),0.005 if ell else S.LEAF_CUP)
        return w,hh,np.full(np.shape(u),2.0)
    if ell: return K41.sweep_field(ctrl,section,up=(0,1,0),cap='flat')
    return K41.sweep_field(ctrl,section,up=(0,1,0),cap='flat',shape=S.leaf_outline())
for name,scal,ell in (('ellipse lobes 0.16',0.16,True),('ellipse no lobes',0.0,True),('crescent no lobes',0.0,False)):
    base=make(scal,ell); res=[]
    for fx in (0.0,0.2,0.4,0.6,0.8,0.5,0.9):
        d=np.array([fx*h,fx*h*0.5,0.0]); g=lambda P: base(np.asarray(P,float)); g.bmin=base.bmin-d; g.bmax=base.bmax.copy()
        V,F=mass1.fillet_fuse([g],[0.012],h=h)
        e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]).astype(np.int64),1); u,c=np.unique(e,axis=0,return_counts=True)
        res.append('%d/%d'%((c==1).sum(),(c>2).sum()))
    print('RES %-20s boundary/nonmanifold over 7 phases: %s  (verts %d)'%(name,' '.join(res),len(V)),flush=True)
