# run from scripts/. per-seed spread of synthetic wave sets, stratified vs random angles. see docs/LOG_msc1.md
import sys; sys.path.insert(0,'.'); sys.path.insert(0,'../core')
import numpy as np, aniso_ratio as A
n=321; g=np.linspace(-80,80,n); X,Y=np.meshgrid(g,g,indexing='ij')
def mom(h):
    w=np.hanning(n); P=np.abs(np.fft.fft2((h-h.mean())*np.outer(w,w)))**2; f=np.fft.fftfreq(n,.5); KU,KV=np.meshgrid(f,f,indexing='ij')
    return np.sqrt((P*KV**2).sum()/(P*KU**2).sum())
for lu,lv in [(10,10),(10,3.333)]:
  for mode in ('param','rand'):
    for jit in (0,.15):
      r=[]
      for s in range(64):
        rng=np.random.default_rng(s); h=0
        for i in range(24):
            t=(i+rng.uniform())/24*2*np.pi if mode=='param' else rng.uniform(0,2*np.pi); k=1+jit*rng.uniform(-1,1)
            h=h+np.cos(2*np.pi*k*(np.cos(t)*X/lu+np.sin(t)*Y/lv)+rng.uniform(0,6.28))
        r.append(mom(h))
      r=np.array(r); print(f"synthetic {lu}/{lv} {mode:5s} jitter {jit}: sd/seed {100*r.std()/r.mean():.1f}%")
