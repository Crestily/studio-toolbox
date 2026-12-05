import sys,os; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core','/tmp/studio-toolbox/scripts']; os.chdir('/tmp/studio-toolbox')
import numpy as np, capital as S, mass1, wall_ray as W
h=0.0045
V,F=mass1.fillet_fuse([S.leaf('lower',fold=False)],[0.012],h=h,slabs=1)
R=W.wall_ray_faces(V,F); t=R['thickness']; ok=~np.isnan(t)
p=np.percentile(t[ok],[0.5,1,5,50,95])*1e3
print('RES faces %d  accepted crossings %d  misses %d  glancing-first-hit rejected %d'%(R['n_faces'],ok.sum(),R['n_miss'],R['n_rejected_first_hit']))
rd=R['rejected_dist']; print('RES rejected first-hit distance mm: min %.2f median %.2f max %.2f'%(rd.min()*1e3,np.median(rd)*1e3,rd.max()*1e3) if len(rd) else 'RES none rejected')
print('RES wall (accepted): min %.2f p0.5 %.2f p1 %.2f p5 %.2f median %.2f p95 %.2f max %.2f mm; min = %.2f cells at h 4.5; p5 = %.2f cells'%(t[ok].min()*1e3,*p,t[ok].max()*1e3,t[ok].min()/h,p[2]/1e3/h))
for q,name in ((np.nanargmin(t),'MIN'),(np.nanargmax(t),'MAX')):
    c=R['centroids'][q]; hp=R['hit_points'][q]
    print('RES %s wall %.2f mm at face centroid (%.4f,%.4f,%.4f) hit (%.4f,%.4f,%.4f)'%(name,t[q]*1e3,*c,*hp))
# where are the thinnest 20 (below 2 cells): rim or interior?  rim = |y|/halfwidth_built > 0.9
wmax=np.abs(V[:,1]).max(); C=R['centroids']
thin=np.nonzero(ok&(t<2*h))[0]
print('RES faces with wall < 2 cells: %d of %d; |y|/w of those: p50 %.2f max %.2f; fraction at rim (|y|/w>0.9): %.2f'%(len(thin),ok.sum(),np.median(abs(C[thin,1])/wmax) if len(thin) else 0,(abs(C[thin,1])/wmax).max() if len(thin) else 0,(abs(C[thin,1])/wmax>0.9).mean() if len(thin) else 0))
for lim,name in ((1.0,'< 1 cell'),(1.5,'< 1.5 cells')):
    s=np.nonzero(ok&(t<lim*h))[0]; Cs=C[s]
    print('RES faces with wall %s: %d'%(name,len(s)))
    if len(s):
        from scipy.cluster.hierarchy import fcluster, linkage
        lab=fcluster(linkage(Cs,'single'),0.012,'distance') if len(s)>1 else np.array([1])
        for L in np.unique(lab)[:12]:
            m=lab==L; c=Cs[m].mean(0); print('RES   cluster of %2d faces at (%.3f,%.3f,%.3f) |y|/w %.2f min wall %.2f mm'%(m.sum(),*c,abs(c[1])/wmax,t[s][m].min()*1e3))
