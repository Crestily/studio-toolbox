import numpy as np
from PIL import Image
from scipy import ndimage
def track(R, y0):
    H,W=R.shape; cost=np.full((H,W),-1e9); cost[:,0]=-1e9; cost[y0,0]=R[y0,0]; bp=np.zeros((H,W),int)
    for x in range(1,W):
        for d in (-1,0,1):
            prev=np.roll(cost[:,x-1],d); cand=prev+R[:,x]
            m=cand>cost[:,x]; cost[m,x]=cand[m]; bp[m,x]=-d
    y=int(np.argmax(cost[:,-1])); path=[y]
    for x in range(W-1,0,-1): y=y+bp[y,x]; path.append(y)
    return np.array(path[::-1])
res={}
for ss in (2,3,4):
    I=np.asarray(Image.open('/tmp/w/twr_full_sv_ss%d.png'%ss).convert('L'),float)
    x0,x1,y0,y1=335,455,235,370; w=I[y0:y1,x0:x1]
    R=np.abs(w[:-2]-2*w[1:-1]+w[2:]); R=np.vstack([R[:1],R,R[-1:]])
    # strongest horizontal-ish line candidates by row-mean response
    rm=ndimage.uniform_filter1d(R.mean(1),5); cands=[i for i in range(3,len(rm)-3) if rm[i]==rm[i-3:i+4].max() and rm[i]>0.5*rm.max()][:4]
    out=[]
    for c in cands:
        p=track(R,c); resp=R[p,np.arange(R.shape[1])]; med=np.median(resp)
        cont=(resp>0.5*med).mean(); gaps=(resp<0.35*np.median(resp[resp>0])).mean()
        # across-line width: FWHM of mean profile around the path
        prof=np.array([np.mean([w[min(max(p[x]+k,0),w.shape[0]-1),x] for x in range(w.shape[1])]) for k in range(-4,5)]); base=np.median(prof[[0,1,7,8]]); amp=prof-base; pk=amp[np.argmax(np.abs(amp))]
        fw=(np.abs(amp)>0.5*abs(pk)).sum()
        # bead metric: coefficient of variation of the line response along the line
        cv=resp.std()/max(resp.mean(),1e-9)
        out.append((c,round(float(cont),2),round(float(cv),2),int(fw),round(float(pk),1)))
    res[ss]=out; print('ss',ss,'lines (row, continuity, response CV along line, FWHM px, peak contrast):',out)
