import sys, warnings, numpy as np
sys.path.insert(0,'/home/sandbox/w/studio-toolbox/core')
import bool1 as B, test_bool1_stack as T
warnings.simplefilter('ignore')
nu,nv=(int(sys.argv[1]),int(sys.argv[2])) if len(sys.argv)>2 else (64,18)
T.NU,T.NV,T.LIFT=nu,nv,1.6
rows,grids=T.build_row(); ms=[T.solid(P,np.full(P.shape[:2],T.TH)) for P,U,V in grids]
acc=ms[0]
def bad_edges(V,F):
    E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); fid=np.tile(np.arange(len(F)),3)
    key=np.sort(E,1); k=key[:,0]*len(V)+key[:,1]
    u,inv,cnt=np.unique(k,return_inverse=True,return_counts=True)
    out={}
    out['nm']=np.nonzero(cnt>2)[0]; out['open']=np.nonzero(cnt==1)[0]
    dk=E[:,0]*len(V)+E[:,1]; ud,dc=np.unique(dk,return_counts=True)
    dup=set(ud[dc>1].tolist()); out['flip']=np.array(sorted({int(np.where(u==np.sort(np.array([d//len(V),d%len(V)]))[0]*len(V)+np.sort(np.array([d//len(V),d%len(V)]))[1])[0][0]) for d in dup})) if dup else np.array([],int)
    return u,out
for i in range(1,len(ms)):
    A=acc; Bm=ms[i]
    r=B._bool_once(A,Bm,'union'); V,F=r
    d=B._defects(r); c=B.check(r)
    Vf,Ff,nf=B.drop_fins(r)
    sc=B._scale(B._asmesh(A),B._asmesh(Bm)); wt=max(B.WTOL_REL*sc,2*B.TOL_REL*sc)
    line='step %d: nm %d flip %d open %d | fin pairs %d | wtol %.2e'%(i,c['nonmanifold_edges'],c['flipped_edges'],c['boundary_edges'],nf,wt)
    if d:
        u,o=bad_edges(V,F)
        for nm_,idx in o.items():
            if len(idx)==0: continue
            kk=u[idx]; a=kk//len(V); b=kk%len(V); mid=0.5*(V[a]+V[b]); L=np.linalg.norm(V[a]-V[b],axis=1)
            # distance from edge midpoints to the nearest A-input vertex and B-input vertex
            from scipy.spatial import cKDTree
            dA=cKDTree(A[0]).query(mid)[0]; dB=cKDTree(Bm[0]).query(mid)[0]
            line+='\n    %s: %d edges, len %.1e..%.1e, mid dist to A verts %.1e..%.1e, to B verts %.1e..%.1e; first at %s'%(nm_,len(idx),L.min(),L.max(),dA.min(),dA.max(),dB.min(),dB.max(),np.round(mid[0],4).tolist())
        # nearest-vertex gaps: vertices of result closer than 5*wtol but not merged
        t=cKDTree(V); pr=t.query_pairs(8*wt,output_type='ndarray'); 
        line+='\n    near-duplicate vertex pairs within 8*wtol: %d, min gap %.2e'%(len(pr), (np.linalg.norm(V[pr[:,0]]-V[pr[:,1]],axis=1).min() if len(pr) else -1))
    continue
    # nudge outcomes
    v0=B.volume(r); rng=np.random.default_rng(7); res=[]
    if d:
        for k in range(4):
            off=rng.normal(size=3); off=off/np.linalg.norm(off)*1e-5*sc*(k+1)
            rr=B._bool_once(A,(Bm[0]+off,Bm[1]),'union'); res.append((B._defects(rr),(B.volume(rr)-v0)/max(B.volume(A),B.volume(Bm))))
        line+='\n    nudge k=1..4: (defects, dV/max operand) '+str([(a,'%.1e'%b) for a,b in res])
    print(line,flush=True)
    acc=B.union(A,Bm)
