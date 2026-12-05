import numpy as np
from PIL import Image
from scipy import ndimage
z=np.load('/tmp/studio-toolbox/exports/twr1_mesh.npz')
import sys; sys.path.insert(0,'/tmp/studio-toolbox/scripts')
from mesh_npz import load_mesh_npz
V=load_mesh_npz('/tmp/studio-toolbox/exports/twr1_mesh.npz')[0]  # merged groups; asserts merged == sum of pieces
lo,hi=V.min(0),V.max(0); c=(lo+hi)/2; r=np.linalg.norm(hi-lo)/2
fov=30; d=r/np.tan(np.radians(fov/2))*1.08
a,e=np.radians(18),np.radians(10)
cam=c+d*np.array([np.cos(e)*np.sin(a),-np.cos(e)*np.cos(a),np.sin(e)])
n_=lambda x:x/np.linalg.norm(x); fw=n_(c-cam); rt=n_(np.cross(fw,[0,0,1])); up=np.cross(rt,fw)
def proj(P,ss=1):
    fpx=0.5*780*ss/np.tan(np.radians(fov/2)); X=P-cam
    return 390*ss+fpx*(X@rt)/(X@fw), 390*ss-fpx*(X@up)/(X@fw), X@fw
fpx1=0.5*780/np.tan(np.radians(fov/2))
def track(R,y0):
    H,W=R.shape; cost=np.full((H,W),-1e9); cost[y0,0]=R[y0,0]; bp=np.zeros((H,W),int)
    for x in range(1,W):
        for dd in (-1,0,1):
            prev=np.roll(cost[:,x-1],dd); cand=prev+R[:,x]
            m=cand>cost[:,x]; cost[m,x]=cand[m]; bp[m,x]=-dd
    y=int(np.argmax(cost[:,-1])); path=[y]
    for x in range(W-1,0,-1): y=int(np.clip(y+bp[y,x],0,H-1)); path.append(y)
    return np.array(path[::-1])
I2=np.asarray(Image.open('/tmp/w/rb_deliv_ss2.png').convert('L'),float)
x0,x1,y0,y1=335,455,235,370; w=I2[y0:y1,x0:x1]
R=np.abs(w[:-2]-2*w[1:-1]+w[2:]); R=np.vstack([R[:1],R,R[-1:]])
rm=ndimage.uniform_filter1d(R.mean(1),5); cands=[i for i in range(3,len(rm)-3) if rm[i]==rm[i-3:i+4].max() and rm[i]>0.5*rm.max()][:4]
lines=cands[:2]
for L in lines:
    row=y0+L
    kb=min(range(31),key=lambda k:abs(proj(z['frame%d_V'%k].astype(float).mean(0)[None,:])[1][0]-row))
    P=z['frame%d_V'%kb].astype(float); ring=P.reshape(400,-1,3).mean(1)
    step=float(np.median(np.linalg.norm(np.diff(ring,axis=0),axis=1)))
    sx,sy,dep=proj(ring)
    vis=(sx>=x0)&(sx<x1)&(np.abs(sy-row)<4)
    order=np.argsort(np.arctan2(ring[:,1]-c[1],ring[:,0]-c[0]))
    sv=[(sx[i],sy[i]) for i in order if vis[i]]
    spx=float(np.median(np.hypot(np.diff([p[0] for p in sv]),np.diff([p[1] for p in sv])))) if len(sv)>3 else float('nan')
    print('=== line row %d = band frame%d (z %.2f, loop step %.4f m); projected ring-center spacing on the visible arc: %.2f delivered px (%d centers)'%(row,kb,P.mean(0)[2],step,spx,len(sv)))
    for ss in (2,3,4):
        D=np.asarray(Image.open('/tmp/w/rb_drawn_ss%d.png'%ss).convert('L'),float)
        ya,yb=(row-6)*ss,(row+7)*ss; xa,xb=x0*ss,x1*ss
        wc=D[ya:yb,xa:xb]
        Rc=np.abs(wc[:-2]-2*wc[1:-1]+wc[2:]); Rc=np.vstack([Rc[:1],Rc,Rc[-1:]])
        seed=int(np.argmax(Rc.mean(1)))
        p=track(Rc,seed); resp=Rc[p,np.arange(Rc.shape[1])]; med=np.median(resp)
        cont=(resp>0.5*med).mean(); cv=resp.std()/max(resp.mean(),1e-9)
        sig=wc[p,np.arange(wc.shape[1])].astype(float)
        s=sig-ndimage.uniform_filter1d(sig,15*ss,mode='nearest'); s=s-s.mean()
        n=len(s); ac=np.correlate(s,s,'full')[n-1:]; ac/=ac[0]
        pks=[(i,round(float(ac[i]),2)) for i in range(2,n//2) if ac[i]>=ac[max(0,i-1):i+2].max()-1e-9 and ac[i]>0.10]
        pks=sorted(pks,key=lambda t:-t[1])[:4]
        fr=np.abs(np.fft.rfft(s)); fr[0]=0
        fdom=int(np.argmax(fr[1:]))+1; per=float(n)/fdom
        print('  ss%d: cont %.2f CV %.2f | autocorr top lags (drawn px,r): %s | FFT dom %.1f drawn px | = delivered px %s | metres %s'%(
            ss,cont,cv,pks,per,['%.2f'%(i/ss) for i,_ in pks],['%.3f'%(i/ss/spx*step) for i,_ in pks]))
