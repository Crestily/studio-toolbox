"""deskchair_back_sliver_scan START DROP NU t...: for each t, count faces whose offset face normal is reversed, list them, and print the geometry
and vertex normals of the persistent flagged cell. Harness."""
import sys, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, deskchair_back_rim_scan as B
st,dr,nu=float(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]); ts=[float(a) for a in sys.argv[4:]]
V,F=B.build(st,dr,nu); N=sw.vertex_normals(V,F)
T=V[F]
def nrm(X):
    D=X[F]; return np.cross(D[:,1]-D[:,0],D[:,2]-D[:,0])
n0=nrm(V); A=0.5*np.linalg.norm(n0,axis=1); med=np.median(A)
print('START %g DROP %g nu %d  verts %d faces %d  median area %.3f mm2'%(st,dr,nu,len(V),len(F),med))
for t in ts:
    Vo=V-t*N; n1=nrm(Vo)
    cos=(n0*n1).sum(1)/np.maximum(np.linalg.norm(n0,axis=1)*np.linalg.norm(n1,axis=1),1e-300)
    bad=np.where(cos<0)[0]
    print('  t=%-5g flagged %d  %s'%(t,len(bad),' '.join('%d(a=%.2e,cos=%.3f)'%(i,A[i]/med,cos[i]) for i in bad[:8])))
# geometry of the persistent cells
for i in (82082,82655):
    if i>=len(F): continue
    p=T[i]; nn=N[F[i]]
    print('face %d vertices (x,y,h):'%i)
    for k in range(3): print('   v%d (%.4f, %.4f, %.4f)  n (%.4f, %.4f, %.4f)'%(F[i][k],p[k][0],p[k][1],p[k][2],nn[k][0],nn[k][1],nn[k][2]))
    e=[np.linalg.norm(p[(k+1)%3]-p[k]) for k in range(3)]
    print('   edges %.5f %.5f %.5f  longest-minus-sum-other2 %.3e  normal-dot-pair %.4f %.4f %.4f'%(e[0],e[1],e[2],max(e)-sum(e)+max(e),*(nn[0]*nn[1],nn[1]*nn[2],nn[2]*nn[0])))
