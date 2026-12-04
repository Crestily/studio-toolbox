import numpy as np, time
from core9 import *
rng=np.random.default_rng(1); P0=rng.uniform([-2.6,-1,0],[2.6,1,1.5],(30000,3))
sph=lambda Q: vlen(Q-np.array([0,0,0.7]))-0.5
SIDE=[(0.0,0.2),(2.4,0.25),(2.42,0.95),(1.2,1.05),(0.2,0.7)]
TOP=[(0.0,-0.9),(2.0,-0.92),(2.42,-0.85),(2.42,0.85),(2.0,0.92),(0.0,0.9)]
T={
 'fair_curve': lambda: fair_curve([(0,0,0),(1,0.2,0),(2,0.2,0),(3,0,0),(4,0,0)],2),
 'curvature_of': lambda P: curvature_of(sph,P),
 'zebra_env': lambda: zebra_env(20).shape,
 'polygon_prism': lambda P: polygon_prism(P,TOP,'xy'),
 'view_solid': lambda P: view_solid(P,SIDE,TOP),
 'arch_cut': lambda P: arch_cut(sph(P),P,(1.43,0,0.345),0.372,0.352,0.26,0.01,0.004,0.03),
 'panel_gap': lambda P: panel_gap(sph(P),P,[(0.0,0.0,0.55),(0.0,0.0,0.9)],0.004,0.01,project='xy'),
 'deep_cut': lambda P: deep_cut(sph(P),P,(0.0,0.4,0.9),(1,0,0.2),(0,1,0),0.2,0.03,0.03),
 'flush_glass': lambda P: flush_glass(sph(P),P,canopy_shell(P,1.0,-1.2,1.0,1.4,0.8,0.55)),
 'silhouette_overlay': lambda: silhouette_overlay(np.zeros((36,64,3))+0.1,np.zeros((36,64,3))+0.2).shape,
 'contour_lines': lambda: contour_lines(np.random.rand(36,64,3)).shape,
}
def gn(f,Q,e=1e-3):
    g=0
    for i in range(3):
        o=np.zeros(3); o[i]=e; g=max(g,np.abs((f(Q+o)-f(Q-o))/(2*e)).max())
    return g
for k,f in T.items():
    try:
        t0=time.time(); r=f(P0); dt=(time.time()-t0)*1000
        if hasattr(r,'shape') and r.shape[0]==len(P0):
            print(f'{k:18s} finite={np.isfinite(r).all()} range=({r.min():.3f},{r.max():.3f}) grad={gn(f,P0[:2000]):.2f} {dt:.0f}ms')
        else: print(f'{k:18s} ok shape={getattr(r,"shape",r)} {dt:.0f}ms')
    except Exception as e: print(k,'ERR',repr(e)[:120])
print('TOOLS',tool_report())
