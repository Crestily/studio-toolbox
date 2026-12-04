"""Achieved thickness of a thin solid from its own mesh: for each vertex, the nearest vertex facing the opposite way
(normal dot < -0.9, and the pair vector roughly along the normal), reported against a declared value. Sampling resolution = median edge."""
import numpy as np
from scipy.spatial import cKDTree
def vnormals(V,F):
    fn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); N=np.zeros_like(V)
    for k in range(3): np.add.at(N,F[:,k],fn)
    return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-30)
def thickness(V,F,reach):
    N=vnormals(V,F); t=cKDTree(V); out=[]
    for i,nb in enumerate(t.query_ball_point(V,reach)):
        nb=np.array(nb); d=V[nb]-V[i]; L=np.linalg.norm(d,axis=1)
        ok=(N[nb]@N[i]<-0.9)&(L>1e-9)&(np.abs(d@N[i])>0.8*L)
        if ok.any(): out.append(L[ok].min())
    return np.array(out)
