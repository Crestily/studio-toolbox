import sys; sys.path[:0]=['/tmp/studio-toolbox/core']
import numpy as np, shade1
# PATH PIN: every number this file prints is derived from a render, so the render path is NAMED here, not inherited.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

def tube(r,L,n=26,m=200):
    th=np.linspace(0,2*np.pi,n,endpoint=False); z=np.linspace(0,L,m)
    V=np.array([[r*np.cos(t),r*np.sin(t),zz] for zz in z for t in th]); F=[]
    for k in range(m-1):
        for j in range(n):
            a=k*n+j;b=k*n+(j+1)%n;c=(k+1)*n+j;d=(k+1)*n+(j+1)%n; F+=[[a,b,c],[b,d,c]]
    N=V.copy();N[:,2]=0;N/=np.linalg.norm(N,axis=1,keepdims=True); return V,N,np.array(F)
W=H=600; FOV=30; L=0.4
def pxm(d): return H/(2*d*np.tan(np.radians(FOV/2)))
def widths(img):
    if isinstance(img,tuple): img=img[0]
    img=np.asarray(img,float)
    if img.ndim==2: img=np.stack([img]*3,-1)
    bgv=np.median(img[:15,:15].reshape(-1,3),axis=0)
    p=np.abs(img-bgv).max(axis=2)
    rows=np.nonzero(p.max(1)>0.05)[0]
    if len(rows)==0: return None
    lo,hi=rows.min(),rows.max(); span=hi-lo
    use=range(lo+span//4, hi-span//4+1) if span>8 else range(lo,hi+1)
    out=[]
    for y in use:
        prof=p[y]; pk=prof.max()
        if pk>0.05: out.append((prof>0.5*pk).sum())
    if not out: return None
    return float(np.median(out)), float(np.mean(out)), len(out)
def run(part_kw, cam, label, true_mm, P):
    img=shade1.render_parts([part_kw],cam,W,H,ss=1,point_budget=2_000_000,bloom=0.0,
        lights=[dict(dir=(0.5,-0.5,0.7),color=(1,1,1),intensity=2.0,shadow=False)],return_linear=True)
    r=widths(img)
    if r is None:
        print('RESULT %-22s true %5.2f px | NOTHING DRAWN' % (label, true_mm/1000*P)); return
    med,mean,n=r
    print('RESULT %-22s true %5.2f px | drawn %4.1f px (mean %.1f, n=%d) = %6.2f mm  ratio %.2f'
          % (label, true_mm/1000*P, med, mean, n, med/P*1000, (med/P*1000)/true_mm))
for dia_mm in (1.0, 2.0):
  for dist in (0.772, 3.75, 27.0):
    P=pxm(dist); V,N,F=tube(dia_mm/2000.0,L)
    cam=dict(pos=(0,-dist,L/2),target=(0,0,L/2),fov=FOV)
    run(dict(verts=V,normals=N,colors=(0.03,0.03,0.03),faces=F),cam,'faces/pixel 1px',dia_mm,P)
  for dist in (0.772, 3.75):
    P=pxm(dist); V,N,F=tube(dia_mm/2000.0,L,n=40,m=400)
    cam=dict(pos=(0,-dist,L/2),target=(0,0,L/2),fov=FOV)
    run(dict(verts=V,normals=N,colors=(0.03,0.03,0.03),spacing=0.0001),cam,'cloud/metre 0.1mm',dia_mm,P)
  for dist in (0.772, 3.75):
    P=pxm(dist); V,N,F=tube(dia_mm/2000.0,L,n=40,m=400)
    cam=dict(pos=(0,-dist,L/2),target=(0,0,L/2),fov=FOV)
    run(dict(verts=V,normals=N,colors=(0.03,0.03,0.03),spacing=0.005),cam,'cloud/metre 5mm',dia_mm,P)
