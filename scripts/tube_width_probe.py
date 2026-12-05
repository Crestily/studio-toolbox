import sys; sys.path[:0]=['/tmp/studio-toolbox/core']
import numpy as np, shade1
# PATH PIN: every number this file prints is derived from a render, so the render path is NAMED here, not inherited.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

def tube(r,L,n=26,m=40):
    th=np.linspace(0,2*np.pi,n,endpoint=False); z=np.linspace(0,L,m)
    V=np.array([[r*np.cos(t),r*np.sin(t),zz] for zz in z for t in th]); F=[]
    for k in range(m-1):
        for j in range(n):
            a=k*n+j;b=k*n+(j+1)%n;c=(k+1)*n+j;d=(k+1)*n+(j+1)%n; F+=[[a,b,c],[b,d,c]]
    N=V.copy();N[:,2]=0;N/=np.linalg.norm(N,axis=1,keepdims=True); return V,N,np.array(F)
for r in (0.003,0.0125):
    V,N,F=tube(r,1.0)
    cam=dict(pos=(0,-4.0,0.5),target=(0,0,0.5),fov=30)   # 400 px height over ~2.1 m -> about 190 px/m
    shade1.render_parts([dict(verts=V,normals=N,colors=(0.7,0.7,0.7),faces=F,radius=np.full(len(V),r)*(1-0.5*V[:,2]))],cam,300,400,ss=1,point_budget=1_500_000,bloom=0.0,lights=[dict(dir=(0.5,-0.5,0.7),color=(1,1,1),intensity=2.0,shadow=False)],return_linear=True)
    print('^^ radius',r,'m (diameter px at ~',round(400/ (2*4.0*np.tan(np.radians(15))),0),'px/m:',round(2*r*400/(2*4.0*np.tan(np.radians(15))),2),')')
