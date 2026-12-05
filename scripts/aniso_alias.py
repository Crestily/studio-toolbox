# run from scripts/. aliasing test for the finest octave, and the per-seed spread question. see docs/LOG_msc1.md
import sys; sys.path.insert(0,'.'); sys.path.insert(0,'../core')
import numpy as np, aniso_ratio as A, aniso1
def run(dx,S,kw,spec):
    A.DX=dx; V,F,n=A.patch(); r=[]
    for s in range(S):
        z=A.height(A.apply(V,F,aniso1.metric_field(A.AMP,seed=s,**kw)),n)
        w=np.hanning(n); P=np.abs(np.fft.fft2((z-z.mean())*np.outer(w,w)))**2
        f=np.fft.fftfreq(n,dx); KU,KV=np.meshgrid(f,f,indexing='ij')
        r.append(np.sqrt((P*KV**2).sum()/(P*KU**2).sum()))
    r=np.array(r); return r.mean(),r.std()/r.mean(),r.std()/r.mean()/np.sqrt(S)
S=int(sys.argv[1])
for name,kw in [('3:1 1 oct',dict(lam_u=10.,lam_v=10/3)),('3:1 2 oct',dict(lam_u=10.,lam_v=10/3,octaves=2)),('3:1 3 oct',dict(lam_u=10.,lam_v=10/3,octaves=3))]:
    for dx in (0.5,0.25):
        m,sd,se=run(dx,S,kw,3.0); lv=10/3/2**(kw.get('octaves',1)-1)
        print(f"{name} dx {dx}: finest lam_v {lv:.2f} mm = {lv/dx:.2f} samples/wavelength | ratio {m:.3f} ({100*(m/3-1):+.1f}%) sd/seed {100*sd:.1f}% se {100*se:.1f}%",flush=True)
