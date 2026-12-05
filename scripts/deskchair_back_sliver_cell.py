"""deskchair_back_sliver_cell: is the collapsed cell a property of the (x,y) map or of the height? Area ratio of the two persistent cells
across START values, and whether the corner folds of the shipped grid are the same cells. Harness."""
import sys, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, deskchair_back_rim_scan as B, deskchair_parts as P
BA,BB,BN=212.0,235.0,3.2
g=np.linspace(-1,1,25); s,t=np.meshgrid(g,g,indexing='ij'); x,y=P.rounded_rect_map(s,t,BA,BB,BN)
def nrm(V,F):
    D=V[F]; return np.cross(D[:,1]-D[:,0],D[:,2]-D[:,0])
# 1. the map alone at the two cells: nu=288 -> row/col of the flagged triangles
nu=288
# reproduce the same (x,y) sampling the mesh uses
def xy_cell(row,col):
    a=np.linspace(-1,1,nu+1); ss,tt=a[row],a[col]
    return P.rounded_rect_map(np.array([[ss]]),np.array([[tt]]),BA,BB,BN)
for (row,col,lab) in ((285,3,'A'),(0,286,'B')):
    pts=[]
    for (r,c) in ((row,col),(row+1,col),(row+1,col+1)):
        xq,yq=xy_cell(r,c); pts.append([float(xq.ravel()[0]),float(yq.ravel()[0])])
    pts=np.array(pts); e1=pts[1]-pts[0]; e2=pts[2]-pts[0]
    cr=e1[0]*e2[1]-e1[1]*e2[0]; print('map cell %s (row %d col %d): |cross_xy| %.3e mm2  sin %.3e'%(lab,row,col,cr,abs(cr)/(np.linalg.norm(e1)*np.linalg.norm(e2))))
# 2. area ratio of the two faces across START
for (st,dr) in ((0.8,14),(0.75,14),(0.7,14),(0.6,14),(0.85,14),(0.8,8)):
    V,F=B.build(st,dr,288); N=sw.vertex_normals(V,F); n0=nrm(V,F); A=0.5*np.linalg.norm(n0,axis=1); med=np.median(A)
    Vo=V-24.0*N; n1=nrm(Vo,F)
    cos=(n0*n1).sum(1)/np.maximum(np.linalg.norm(n0,axis=1)*np.linalg.norm(n1,axis=1),1e-300)
    bad=np.where(cos<0)[0]
    print('START %g DROP %g nu 288 t=24: median %.3f  cell A 82082 area %.2e (%.2e of med) cos %+.3f | cell B 82655 area %.2e (%.2e) cos %+.3f | flagged %d  of which A/B: %s %s'%(
        st,dr,med,A[82082],A[82082]/med,cos[82082],A[82655],A[82655]/med,cos[82655],len(bad),82082 in bad,82655 in bad))
    if len(bad) and st==0.85:
        rr=(F[bad,0]//(nu+1)); cc=(F[bad,0]%(nu+1))
        print('   shipped-grid folds: %d  rows %d..%d cols %d..%d  area/med min %.3f med %.3f max %.3f'%(len(bad),rr.min(),rr.max(),cc.min(),cc.max(),(A[bad]/med).min(),np.median(A[bad]/med),(A[bad]/med).max()))
        print('   of them in the corner cells (row<6 or row>282) & (col<6 or col>282): %d'%np.sum(((rr<6)|(rr>282))&((cc<6)|(cc>282))))
