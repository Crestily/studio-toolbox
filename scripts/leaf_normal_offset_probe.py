"""One variable: the SAME crescent with the wall defined along the outline NORMAL (10 mm in metres at every u) instead of 10 mm vertically.
Keys (u, outline, w, h): outline in unit coords, true metre-space normal offset computed per u from that u's width."""
import sys; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core','/tmp/studio-toolbox/scripts']
import numpy as np, capital as S, mass1, core12, core41 as K41
rec={}; orig=core12.mesh_extract
def spy(f,b,*a,**k): rec['o']=np.array(b,float); return orig(f,b,*a,**k)
core12.mesh_extract=spy
h=0.0045; cup=S.LEAF_CUP; T=S.LEAF_THICK
pts,w0,lobes,off=S.LEAF_ROWS['lower']; ctrl=np.array([[r,0.0,z] for r,z in pts])
def wfun(u):
    env=np.clip(np.sin(np.pi*np.clip(u*0.9+0.04,0,1)**0.7),0.12,1.0); return w0*env*(1+S.LEAF_SCALLOP*np.cos(2*np.pi*lobes*u))
def outline(w,m=100,normal=True):
    x=np.linspace(-1,1,m//2); X=x*w; Y=cup*(1-x**2)
    dY=np.gradient(Y,X); n=np.stack([-dY,np.ones_like(dY)],1); n/=np.linalg.norm(n,axis=1,keepdims=True)
    top=np.stack([X,Y],1); bot=top-T*n if normal else top-np.array([0,T])
    P=np.concatenate([top,bot[::-1]],0)
    return np.stack([P[:,0]/w,P[:,1]/cup],1)
def run(normal,label):
    us=np.linspace(0,1,81); keys=[(float(u),outline(wfun(u),normal=normal),float(wfun(u)),cup) for u in us]
    sec=lambda u:(np.zeros_like(u),np.zeros_like(u),np.full(np.shape(u),2.0))
    base=K41.sweep_field(ctrl,sec,up=(0,1,0),cap='flat',shape=keys); res=[]
    for fx in (0.0,0.2,0.4,0.6,0.8,0.5,0.9):
        d=np.array([fx*h,fx*h*0.5,0.0]); g=lambda P: base(np.asarray(P,float)); g.bmin=base.bmin-d; g.bmax=base.bmax.copy()
        V,F=mass1.fillet_fuse([g],[0.012],h=h)
        e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]).astype(np.int64),1); u,c=np.unique(e,axis=0,return_counts=True)
        res.append('%d/%d'%((c==1).sum(),(c>2).sum()))
    print('RES %-30s boundary/nonmanifold over 7 phases: %s (verts %d)'%(label,' '.join(res),len(V)),flush=True)
if __name__=='__main__':
    run(False,'keys, VERTICAL 10 mm (control)'); run(True,'keys, NORMAL 10 mm')
