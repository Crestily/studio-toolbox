# run from scripts/. estimator validation, see docs/LOG_msc1.md
import sys; sys.path.insert(0,'.'); sys.path.insert(0,'../core')
import numpy as np, aniso_ratio as A, aniso1
n=int(round(A.L/A.DX))+1; g=np.linspace(-A.L/2,A.L/2,n); X,Y=np.meshgrid(g,g,indexing='ij')
def moments(h):
    w=np.hanning(n); W=np.outer(w,w); H=np.fft.fft2((h-h.mean())*W)
    P=np.abs(H)**2; f=np.fft.fftfreq(n,A.DX); KU,KV=np.meshgrid(2*np.pi*f,2*np.pi*f,indexing='ij')
    ku2=(P*KU**2).sum()/P.sum(); kv2=(P*KV**2).sum()/P.sum()
    return 2*np.pi/np.sqrt(ku2), 2*np.pi/np.sqrt(kv2)   # rms wavelengths
def waves(lu,lv,N,mode,seed,jit=0.0):
    rng=np.random.default_rng(seed); h=0; s_u=s_v=0
    for i in range(N):
        t = (i+rng.uniform())/N*2*np.pi if mode=='param' else rng.uniform(0,2*np.pi)
        r=1+jit*rng.uniform(-1,1)
        ku=2*np.pi/lu*np.cos(t)*r; kv=2*np.pi/lv*np.sin(t)*r
        h=h+np.cos(ku*X+kv*Y+rng.uniform(0,6.2832)); s_u+=ku*ku; s_v+=kv*kv
    return h, np.sqrt(s_v/s_u)   # truth ratio lam_u/lam_v = rms ku / rms kv ... defined below
print("truth = rms-k ratio of the wave list actually summed (lam_u/lam_v = sqrt(sum ku^2 / sum kv^2) inverted)")
worst=0
for lu,lv in [(10,10),(10,5),(10,3.333),(4,12),(7.3,5.1),(9.1,2.9)]:
  for mode,N,seed in [('param',400,1),('param',24,2),('rand',24,3),('rand',12,4),('rand',12,5)]:
    h,tv=waves(lu,lv,N,mode,seed); u,v=moments(h)
    truth=tv   # sqrt(sum kv^2/sum ku^2) = lam_u/lam_v
    got=u/v; e=100*(got/truth-1); worst=max(worst,abs(e))
    print(f"{lu}/{lv} {mode:5s} N={N:3d} truth {truth:.4f} read {got:.4f} err {e:+.2f}%  spec {lu/lv:.3f}")
print("WORST err vs wave-list truth: %.2f%%"%worst)
print("axial sinusoids off-bin:")
for lu,lv in [(10,5),(7.3,5.1),(9.1,2.9),(4,12)]:
    u,v=moments(np.sin(2*np.pi*X/lu+.3)+np.sin(2*np.pi*Y/lv+1)); print(lu,lv,"ratio",round(u/v,4),"spec",round(lu/lv,4),f"{100*(u/v/(lu/lv)-1):+.2f}%")
print("\nSEED STATISTICS (30 seeds, N=24 param waves): err of read vs the wave-list truth, and vs spec")
for lu,lv in [(10,10),(10,5),(10,3.333),(4,12),(9.1,2.9)]:
    e1=[];e2=[]
    for s in range(30):
        h,tv=waves(lu,lv,24,'param',100+s); u,v=moments(h); e1.append(100*(u/v/tv-1)); e2.append(100*(u/v/(lu/lv)-1))
    print(f"{lu}/{lv}: vs list truth mean {np.mean(e1):+.2f}% sd {np.std(e1):.2f}%  | vs spec mean {np.mean(e2):+.2f}% sd {np.std(e2):.2f}%")
