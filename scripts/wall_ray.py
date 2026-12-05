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


def wall_ray_faces(V, F, max_t=0.05, max_angle_deg=30.0):
    """Wall by ray from FACE CENTROIDS along the inward FACE normal; first hit on any other face. A hit counts as a wall crossing only when the
    angle between the ray and the hit face's normal is within max_angle_deg (a graze is rejected and counted). Returns dict with
    centroids, thickness (nan = miss or only rejected hits), n_miss, n_rejected_first_hit, rejected distances, and hit points."""
    A = V[F[:, 0]]; E1 = V[F[:, 1]] - A; E2 = V[F[:, 2]] - A
    fn = np.cross(E1, E2); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-30)
    C = V[F].mean(1); lo = V[F].min(1); hi = V[F].max(1)
    cosmax = np.cos(np.radians(max_angle_deg))
    th = np.full(len(F), np.nan); rej = []; hitp = np.full((len(F), 3), np.nan); nrej = 0
    for i in range(len(F)):
        D = -fn[i]; p = C[i]; q = p + D * max_t
        sel = np.nonzero(((np.minimum(p, q) <= hi).all(1)) & ((np.maximum(p, q) >= lo).all(1)))[0]
        sel = sel[sel != i]
        if not len(sel): continue
        e1 = E1[sel]; e2 = E2[sel]; pv = np.cross(D, e2); det = (e1 * pv).sum(1)
        ok = np.abs(det) > 1e-18; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tv = p - A[sel]; u = (tv * pv).sum(1) * inv; qv = np.cross(tv, e1); v = (D @ qv.T) * inv if False else (qv @ D) * inv
        t = (e2 * qv).sum(1) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-5)
        if not hit.any(): continue
        ts = np.where(hit, t, np.inf); order = np.argsort(ts)
        j = order[0]; cosang = abs(float(fn[sel[j]] @ D))
        if cosang >= cosmax: th[i] = ts[j]; hitp[i] = p + D * ts[j]
        else: nrej += 1; rej.append(ts[j])
    return dict(centroids=C, thickness=th, normals=fn, n_faces=len(F), n_miss=int(np.isnan(th).sum()) - nrej, n_rejected_first_hit=nrej,
                rejected_dist=np.array(rej), hit_points=hitp)
