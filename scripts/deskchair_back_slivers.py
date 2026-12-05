"""deskchair_back_slivers START DROP NU t: list the faces the fold test flags at thickness t (offset face normal reversed against the original), with area of the original face,
edge-length ratio and local (x,h) position. No threshold is applied to the detector. Same form as deskchair_back_rim_scan.py. Harness."""
import sys, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, deskchair_back_rim_scan as B
st,dr,nu,t=float(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]),float(sys.argv[4])
V,F=B.build(st,dr,nu); N=sw.vertex_normals(V,F); Vo=V-t*N
def fn(X):
    T=X[F]; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); return n
n0=fn(V); n1=fn(Vo); A=0.5*np.linalg.norm(n0,axis=1); A1=0.5*np.linalg.norm(n1,axis=1)
cos=(n0*n1).sum(1)/np.maximum(np.linalg.norm(n0,axis=1)*np.linalg.norm(n1,axis=1),1e-300); bad=np.where(cos<0)[0]
T=V[F]; L=np.stack([np.linalg.norm(T[:,1]-T[:,0],axis=1),np.linalg.norm(T[:,2]-T[:,1],axis=1),np.linalg.norm(T[:,0]-T[:,2],axis=1)],1)
print('START %g DROP %g nu %d t=%g: median face area %.3f mm2, flagged %d'%(st,dr,nu,t,np.median(A),len(bad)))
for i in bad: 
    c=T[i].mean(0); print('  face %d  area %.5f mm2 (%.2e of median)  offset area %.5f  cos %.3f  edge min/max %.4f  at (x,h)=(%.1f,%.1f)  in-patch tri vertex ids %s'%(i,A[i],A[i]/np.median(A),A1[i],cos[i],L[i].min()/L[i].max(),c[0],c[1],F[i].tolist()))
