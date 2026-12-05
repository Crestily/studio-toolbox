import sys; sys.path[:0]=['/tmp/studio-toolbox/core']
import numpy as np, shade1
from PIL import Image
def tube(r,L,n=26,m=240):
    th=np.linspace(0,2*np.pi,n,endpoint=False); z=np.linspace(0,L,m)
    V=np.array([[r*np.cos(t),r*np.sin(t),zz] for zz in z for t in th]); F=[]
    for k in range(m-1):
        for j in range(n):
            a=k*n+j;b=k*n+(j+1)%n;c=(k+1)*n+j;d=(k+1)*n+(j+1)%n; F+=[[a,b,c],[b,d,c]]
    N=V.copy();N[:,2]=0;N/=np.linalg.norm(N,axis=1,keepdims=True); return V,N,np.array(F)
W=H=600; FOV=30; L=0.4
def pxm(d): return H/(2*d*np.tan(np.radians(FOV/2)))
def render(dia_mm, dist, cov):
    V,N,F=tube(dia_mm/2000.0,L)
    cam=dict(pos=(0,-dist,L/2),target=(0,0,L/2),fov=FOV)
    img=shade1.render_parts([dict(verts=V,normals=N,colors=(0.03,0.03,0.03),faces=F)],cam,W,H,ss=1,
        point_budget=2_000_000,bloom=0.0,subpixel_coverage=cov,
        lights=[dict(dir=(0.5,-0.5,0.7),color=(1,1,1),intensity=2.0,shadow=False)],return_linear=True)
    if isinstance(img,tuple): img=img[0]
    return np.asarray(img,float)
def profile_rows(img):
    if img.ndim==2: img=np.stack([img]*3,-1)
    bgv=np.median(img[:15,:15].reshape(-1,3),axis=0)
    p=np.abs(img-bgv).max(axis=2)
    rows=np.nonzero(p.max(1)>0.02)[0]
    if len(rows)==0: return p, np.array([])
    lo,hi=rows.min(),rows.max(); span=hi-lo
    use=np.arange(lo+span//4, hi-span//4+1) if span>8 else np.arange(lo,hi+1)
    return p, use
def ink(img, full):
    p,use=profile_rows(img)
    if len(use)==0: return 0.0,0.0
    tot=np.array([p[y].sum() for y in use])
    fw=[]
    for y in use:
        pk=p[y].max(); fw.append((p[y]>0.5*pk).sum() if pk>0.02 else 0)
    return float(np.median(tot))/full, float(np.median(fw))
def peak_contrast(img):
    p,_=profile_rows(img)
    return float(p.max())
def quad(dist):
    V=np.array([[-0.1,0,-0.1],[0.1,0,-0.1],[0.1,0,0.1],[-0.1,0,0.1]],float)
    N=np.tile([0,-1,0],(4,1)).astype(float); F=np.array([[0,1,2],[0,2,3]])
    cam=dict(pos=(0,-dist,0.0),target=(0,0,0.0),fov=FOV)
    img=shade1.render_parts([dict(verts=V,normals=N,colors=(0.03,0.03,0.03),faces=F)],cam,W,H,ss=1,
        point_budget=2_000_000,bloom=0.0,lights=[dict(dir=(0.5,-0.5,0.7),color=(1,1,1),intensity=2.0,shadow=False)],return_linear=True)
    if isinstance(img,tuple): img=img[0]
    img=np.asarray(img,float); bgv=np.median(img[:15,:15].reshape(-1,3),axis=0)
    p=np.abs(img-bgv).max(axis=2); return float(np.percentile(p[p>0.2],90))
for dist in (0.772, 3.75, 27.0):
    P=pxm(dist)
    full=quad(dist)   # a flat quad of the same colour at the same framing sets full contrast
    for dia in (1.0, 2.0, 10.0):
        a=render(dia,dist,False); b=render(dia,dist,True)
        wa,fa=ink(a,full); wb,fb=ink(b,full)
        print('RESULT px/m %7.1f  wire %5.1f mm  true %5.2f px | current: ink %5.2f px (%.2f mm, x%.2f) FWHM %3.0f | coverage: ink %5.2f px (%.2f mm, x%.2f) FWHM %3.0f'
              % (P, dia, dia/1000*P, wa, wa/P*1000, (wa/P*1000)/dia, fa, wb, wb/P*1000, (wb/P*1000)/dia, fb))
        if dist==3.75 and dia in (1.0,10.0):
            for tag,img in (('cur',a),('cov',b)):
                im=(np.clip(img,0,1)**(1/2.2)*255).astype(np.uint8)
                Image.fromarray(im).save('/tmp/w/sub_%s_%gmm.png'%(tag,dia))
