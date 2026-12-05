"""Wall thickness by RAY: from each vertex cast along the inward (negative area-weighted vertex) normal and take the first hit on the mesh
(Moller-Trumbore, faces containing the vertex skipped). Independent of vertex sampling. Returns distances (nan = no hit)."""
import numpy as np
def vnormals(V,F):
    fn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); N=np.zeros_like(V)
    for k in range(3): np.add.at(N,F[:,k],fn)
    return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-30)
def wall_ray(V,F,max_t=0.05,chunk=300):
    N=vnormals(V,F); A=V[F[:,0]]; E1=V[F[:,1]]-A; E2=V[F[:,2]]-A
    out=np.full(len(V),np.nan)
    lo=V[F].min(1); hi=V[F].max(1)
    for s in range(0,len(V),chunk):
        idx=np.arange(s,min(s+chunk,len(V))); O=V[idx]; D=-N[idx]
        # candidate faces: bbox of the ray segment overlaps the face bbox
        for k,i in enumerate(idx):
            p=O[k]; q=p+D[k]*max_t
            sel=np.nonzero(((np.minimum(p,q)<=hi).all(1))&((np.maximum(p,q)>=lo).all(1)))[0]
            sel=sel[~((F[sel]==i).any(1))]
            if not len(sel): continue
            e1=E1[sel]; e2=E2[sel]; pv=np.cross(D[k],e2); det=(e1*pv).sum(1)
            ok=np.abs(det)>1e-18; inv=np.where(ok,1/np.where(ok,det,1),0)
            tv=p-A[sel]; u=(tv*pv).sum(1)*inv; qv=np.cross(tv,e1); v=(D[k]*qv).sum(1)*inv; t=(e2*qv).sum(1)*inv
            hit=ok&(u>=0)&(v>=0)&(u+v<=1)&(t>1e-5)
            if hit.any(): out[i]=t[hit].min()
    return out
