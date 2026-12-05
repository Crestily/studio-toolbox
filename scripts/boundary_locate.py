"""Print the position of every boundary edge of a mesh, and for a swept leaf its rail parameter and rim position."""
import sys; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core']
import numpy as np
def boundary_edges(V,F):
    e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]).astype(np.int64),1)
    u,c=np.unique(e,axis=0,return_counts=True); return u[c==1],u[c>2]
if __name__=='__main__':
    import capital as S, mass1, core12
    rec={}; orig=core12.mesh_extract
    def spy(f,b,*a,**k): rec['o']=np.array(b,float); return orig(f,b,*a,**k)
    core12.mesh_extract=spy
    h=float(sys.argv[1]); th=float(sys.argv[2]); fx=float(sys.argv[3]) if len(sys.argv)>3 else 0.0
    S.LEAF_THICK=th; S.LEAF_SCALLOP=float(sys.argv[4]) if len(sys.argv)>4 else S.LEAF_SCALLOP; base=S.leaf('lower',fold=False)
    g=lambda P: base(np.asarray(P,float)); d=np.array([fx*h,fx*h*0.5,0.0]); g.bmin=base.bmin-d; g.bmax=base.bmax.copy()
    V,F=mass1.fillet_fuse([g],[0.012],h=h)
    b,nm=boundary_edges(V,F)
    print('h %.1f thick %.0f verts %d boundary %d nonmanifold %d phase %s'%(h*1e3,th*1e3,len(V),len(b),len(nm),np.round((rec['o']/h)%1,3)))
    pts,w0,lobes,off=S.LEAF_ROWS['lower']; rail=np.array([[r,0,z] for r,z in pts])
    # centreline resampled
    from surf1 import catmull
    t=np.linspace(0,1,400)
    try: cl=np.array(catmull(rail,400))
    except Exception: cl=np.stack([np.interp(t,np.linspace(0,1,len(rail)),rail[:,i]) for i in range(3)],1)
    u=np.linspace(0,1,len(cl))
    for name,E in(('boundary',b),('nonmanifold',nm)):
        if not len(E): continue
        M=V[E].mean(1); i=np.argmin(((M[:,None,:]-cl[None])**2).sum(2),1)
        w=np.abs(M[:,1]); wmax=np.abs(V[:,1]).max()
        print(name,len(E),'edges: u along rail',np.round(u[i],2).tolist(),'\n   |y|/halfwidth_built',np.round(w/wmax,2).tolist(),'\n   z',np.round(M[:,2],3).tolist(),'\n   edge length mm',np.round(1e3*np.linalg.norm(V[E[:,0]]-V[E[:,1]],axis=1),1).tolist())
