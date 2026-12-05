# run from scripts/. estimator validation, see docs/LOG_msc1.md
import sys,time; sys.path.insert(0,'.'); sys.path.insert(0,'../core')
import numpy as np, aniso_ratio as A, aniso1
exec(open('/tmp/mom.py').read().split("print(\"truth")[0].split("def moments")[1].join(["def moments",""])) if False else None
n=int(round(A.L/A.DX))+1
def moments(h):
    w=np.hanning(n); W=np.outer(w,w); P=np.abs(np.fft.fft2((h-h.mean())*W))**2
    f=np.fft.fftfreq(n,A.DX); KU,KV=np.meshgrid(2*np.pi*f,2*np.pi*f,indexing='ij')
    return 2*np.pi/np.sqrt((P*KU**2).sum()/P.sum()), 2*np.pi/np.sqrt((P*KV**2).sum()/P.sum())
V,F,_=A.patch(); t=time.time(); S=int(sys.argv[1])
cases=[('1:1',dict(lam_u=10.,lam_v=10.),1),('2:1',dict(lam_u=10.,lam_v=5.),2),('3:1',dict(lam_u=10.,lam_v=10/3),3),('1:3',dict(lam_u=4.,lam_v=12.),1/3),('3:1 3oct',dict(lam_u=10.,lam_v=10/3,octaves=3),3)]
for name,kw,spec in cases:
    r=[];lu=[];lv=[]
    for s in range(S):
        z=A.height(A.apply(V,F,aniso1.metric_field(A.AMP,seed=s,**kw)),n); u,v=moments(z); r.append(u/v);lu.append(u);lv.append(v)
    r=np.array(r); print(f"{name}: spec {spec:.3f} mean ratio {r.mean():.3f} ({100*(r.mean()/spec-1):+.1f}%) sd/seed {100*r.std()/r.mean():.1f}% se {100*r.std()/r.mean()/np.sqrt(S):.1f}% | rms lam_u {np.mean(lu):.2f} lam_v {np.mean(lv):.2f}",flush=True)
c=[]
for s in range(S):
    z=A.height(A.apply(V,F,aniso1.stacked_isotropic(A.AMP,lam_min=10/3,lam_max=10.,octaves=3,seed=s)),n); u,v=moments(z); c.append(u/v)
c=np.array(c); print(f"STACKED ISO: mean ratio {c.mean():.3f} sd {100*c.std()/c.mean():.1f}% se {100*c.std()/c.mean()/np.sqrt(S):.1f}%  ({time.time()-t:.0f}s)")
