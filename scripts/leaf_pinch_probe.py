import sys; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core','/tmp/studio-toolbox/scripts']
import capital as S, numpy as np, mass1, wall_thickness as W
from scipy.spatial import cKDTree
h=0.0045
V,F=mass1.fillet_fuse([S.leaf('lower',fold=False)],[0.012],h=h)
e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]).astype(np.int64),1); u,c=np.unique(e,axis=0,return_counts=True)
bad=u[c>2]; mid=V[bad].mean(1)
print('verts',len(V),'nonmanifold edges',len(bad),'edge multiplicity counts',dict(zip(*np.unique(c[c>2],return_counts=True))))
N=W.vnormals(V,F); t=cKDTree(V)
# local opposite-facing distance for each defect edge endpoint
res=[]
for p in np.unique(bad.ravel()):
    nb=np.array(t.query_ball_point(V[p],0.03)); d=V[nb]-V[p]; L=np.linalg.norm(d,axis=1)
    ok=(N[nb]@N[p]<-0.5)&(L>1e-9)
    res.append(L[ok].min() if ok.any() else np.nan)
res=np.array(res); print('defect vertices',len(res),'opposite-facing (dot<-0.5) distance mm: min %.2f p50 %.2f max %.2f, nan %d ; in cells min %.2f p50 %.2f'%(np.nanmin(res)*1e3,np.nanmedian(res)*1e3,np.nanmax(res)*1e3,np.isnan(res).sum(),np.nanmin(res)/h,np.nanmedian(res)/h))
# same for all vertices
allr=[]
for p in range(0,len(V),7):
    nb=np.array(t.query_ball_point(V[p],0.03)); d=V[nb]-V[p]; L=np.linalg.norm(d,axis=1)
    ok=(N[nb]@N[p]<-0.5)&(L>1e-9); allr.append(L[ok].min() if ok.any() else np.nan)
allr=np.array(allr); print('all vertices (1/7 sample) min %.2f p5 %.2f p50 %.2f mm'%(np.nanmin(allr)*1e3,np.nanpercentile(allr,5)*1e3,np.nanmedian(allr)*1e3))
# where are defects along the rail (r,z) and across (|y|)
print('defect mid r range %.3f-%.3f z %.3f-%.3f |y| p50 %.3f max %.3f'%(np.hypot(mid[:,0],mid[:,1]).min(),np.hypot(mid[:,0],mid[:,1]).max(),mid[:,2].min(),mid[:,2].max(),np.median(abs(mid[:,1])),abs(mid[:,1]).max()))
# edges: face count per bad edge and the faces' normal angles
f_of={}
for i,f in enumerate(F):
    for a,b in ((f[0],f[1]),(f[1],f[2]),(f[2],f[0])):
        f_of.setdefault((min(a,b),max(a,b)),[]).append(i)
fn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fn/=np.maximum(np.linalg.norm(fn,axis=1,keepdims=True),1e-30)
dots=[]
for a,b in bad[:60]:
    fs=f_of[(a,b)]; m=fn[fs]; dots.append((m@m.T)[np.triu_indices(len(fs),1)].min())
print('min pairwise face-normal dot at non-manifold edges: min %.2f median %.2f (near +1 = coincident same-sheet faces, near -1 = opposed sheets pinching)'%(min(dots),np.median(dots)))
