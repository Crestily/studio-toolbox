"""Thin-feature width probe: current path vs sub-pixel coverage vs density floor vs both.
Straight wire, 600x600 ss=1 fov 30, camera distance solved from the requested px/m. Drawn width = INK: sum of
|pixel - background| across the row, divided by a flat quad's contrast at the same framing (so a partly covered
pixel counts its fraction). FWHM is printed too. True width = diameter x px/m by construction."""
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
W=H=600; FOV=30; L=0.4; DENS=0.0005
def pxm(d): return H/(2*d*np.tan(np.radians(FOV/2)))
def _img(img):
    if isinstance(img,tuple): img=img[0]
    img=np.asarray(img,float)
    return img if img.ndim==3 else np.stack([img]*3,-1)
def render(dia_mm,dist,cov=False,dens=False):
    V,N,F=tube(dia_mm/2000.0,L)
    cam=dict(pos=(0,-dist,L/2),target=(0,0,L/2),fov=FOV)
    return _img(shade1.render_parts([dict(verts=V,normals=N,colors=(0.03,0.03,0.03),faces=F)],cam,W,H,ss=1,
        point_budget=2_000_000,bloom=0.0,subpixel_coverage=cov,min_density_m=(DENS if dens else None),
        lights=[dict(dir=(0.5,-0.5,0.7),color=(1,1,1),intensity=2.0,shadow=False)],return_linear=True))
def quad(dist):
    V=np.array([[-0.1,0,-0.1],[0.1,0,-0.1],[0.1,0,0.1],[-0.1,0,0.1]],float)
    N=np.tile([0,-1,0],(4,1)).astype(float); F=np.array([[0,1,2],[0,2,3]])
    cam=dict(pos=(0,-dist,0.0),target=(0,0,0.0),fov=FOV)
    img=_img(shade1.render_parts([dict(verts=V,normals=N,colors=(0.03,0.03,0.03),faces=F)],cam,W,H,ss=1,
        point_budget=2_000_000,bloom=0.0,lights=[dict(dir=(0.5,-0.5,0.7),color=(1,1,1),intensity=2.0,shadow=False)],return_linear=True))
    bgv=np.median(img[:15,:15].reshape(-1,3),axis=0); p=np.abs(img-bgv).max(axis=2)
    return float(np.percentile(p[p>0.2],90))
def ink(img,full):
    bgv=np.median(img[:15,:15].reshape(-1,3),axis=0); p=np.abs(img-bgv).max(axis=2)
    rows=np.nonzero(p.max(1)>0.01)[0]
    if len(rows)==0: return 0.0,0.0
    lo,hi=rows.min(),rows.max(); span=hi-lo
    use=np.arange(lo+span//4,hi-span//4+1) if span>8 else np.arange(lo,hi+1)
    tot=np.array([p[y].sum() for y in use])/full
    fw=[]
    for y in use:
        pk=p[y].max(); fw.append((p[y]>0.5*pk).sum() if pk>0.02 else 0)
    return float(np.median(tot)), float(np.median(fw))
for dist in (0.772,3.75,27.0):
    P=pxm(dist); full=quad(dist)
    for dia in (1.0,2.0,10.0):
        res=[]
        for cov,dens in ((False,False),(True,False),(False,True),(True,True)):
            w,f=ink(render(dia,dist,cov,dens),full); res.append((w,f))
            if dist==3.75 and dia==1.0:
                im=(np.clip(render(dia,dist,cov,dens),0,1)**(1/2.2)*255).astype(np.uint8)
                Image.fromarray(im).save('/tmp/w/wire_%s%s.png'%('c' if cov else 'x','d' if dens else 'x'))
        print('RESULT px/m %7.1f wire %4.1f mm true %5.2f px | current %5.2f (x%5.2f) | coverage %5.2f (x%5.2f) | density %5.2f (x%5.2f) | both %5.2f (x%5.2f)'
              % (P,dia,dia/1000*P,res[0][0],res[0][0]/(dia/1000*P),res[1][0],res[1][0]/(dia/1000*P),
                 res[2][0],res[2][0]/(dia/1000*P),res[3][0],res[3][0]/(dia/1000*P)))
