"""deskchair_seat_onset NU...: fold onset of the seat net (25x25 NURBS, superellipse n=3) at mesh nu: the largest t (bisection lo=4, hi=60,
8 iterations, as shell_wall.fold_onset) with no inverted offset face (face normal of V - t N against V, angle-weighted N). Lean in memory. Harness."""
import sys, time, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, deskchair_seat_grid as G, deskchair_parts as P
def fn(X,F,c0,c1):
    T=X[F[c0:c1]]; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); return n/np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-300)
def count(V,F,N,t):
    Vo=V-t*N; c=0
    for a in range(0,len(F),100000):
        b=min(a+100000,len(F)); c+=int(((fn(V,F,a,b)*fn(Vo,F,a,b)).sum(1)<0).sum())
    return c
for nu in (map(int, sys.argv[1:]) if __name__=="__main__" else []):
    t0=time.time(); V,F=P.face_up(*G.S.mesh(nu,nu),(0,0,1)); V,F=P.collapse_corners(V,F,nu)[:2]; N=sw.vertex_normals(V,F); lo,hi=4.0,60.0
    for _ in range(8):
        mid=.5*(lo+hi)
        if count(V,F,N,mid)==0: lo=mid
        else: hi=mid
    print('fold onset nu=%d: %.2f  at t=24: %d folded faces  (%d s)'%(nu,lo,count(V,F,N,24.0),time.time()-t0),flush=True)
