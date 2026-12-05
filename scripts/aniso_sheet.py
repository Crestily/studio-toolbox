# run from scripts/. p02 sheet: moment estimator, ensemble mean per case, samples per wavelength on every panel.
import sys, os, json, hashlib; sys.path.insert(0,'.'); sys.path.insert(0,'../core')
import numpy as np, aniso_ratio as A, aniso1
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S=int(sys.argv[1]); DX=A.DX; V,F,n=A.patch()
def ratio(z):
    w=np.hanning(n); P=np.abs(np.fft.fft2((z-z.mean())*np.outer(w,w)))**2; f=np.fft.fftfreq(n,DX); KU,KV=np.meshgrid(f,f,indexing='ij')
    return float(np.sqrt((P*KV**2).sum()/(P*KU**2).sum()))
cases=[('metric 1:1',dict(lam_u=10.,lam_v=10.),1,'m'),('metric 2:1',dict(lam_u=10.,lam_v=5.),2,'m'),('metric 3:1',dict(lam_u=10.,lam_v=10/3),3,'m'),
 ('metric 1:3',dict(lam_u=4.,lam_v=12.),1/3,'m'),('metric 3:1, 2 oct',dict(lam_u=10.,lam_v=10/3,octaves=2),3,'m'),
 ('metric 3:1, 3 oct',dict(lam_u=10.,lam_v=10/3,octaves=3),3,'m'),('STACKED ISOTROPIC 3 oct',dict(lam_min=10/3,lam_max=10.,octaves=3),1,'s')]
rows=[]; zs=[]
for name,kw,spec,kind in cases:
    mk=(lambda s: aniso1.metric_field(A.AMP,seed=s,**kw)) if kind=='m' else (lambda s: aniso1.stacked_isotropic(A.AMP,seed=s,**kw))
    r=[]
    for s in range(S):
        z=A.height(A.apply(V,F,mk(s)),n); r.append(ratio(z))
        if s==3: zs.append(z)
    r=np.array(r); lv=(kw.get('lam_v',kw.get('lam_min'))/2**(kw.get('octaves',1)-1)); lv=kw['lam_min'] if kind=='s' else lv
    rows.append(dict(case=name,spec=float(spec),mean=float(r.mean()),sd_patch=float(r.std()),se=float(r.std()/np.sqrt(S)),seeds=S,finest_spp=float(lv/DX)))
    print(rows[-1],flush=True)
blob=json.dumps(rows,sort_keys=True).encode(); h=hashlib.sha256(blob).hexdigest()[:8]
out='../renders/aniso/p02_%s'%h; os.makedirs(out,exist_ok=True); json.dump(rows,open(out+'/ratio.json','w'),indent=1)
fig,ax=plt.subplots(2,4,figsize=(17,9.4),constrained_layout=True)
for a,z,r in zip(ax.ravel(),zs,rows):
    a.imshow(z.T,origin='lower',cmap='gray',extent=[-80,80,-80,80]); a.tick_params(labelsize=7)
    flag='  [BELOW 2 spp: NOT REPRESENTED]' if r['finest_spp']<2 else ''
    a.set_title("%s\nspec %.2f  ensemble ratio %.3f +/- %.3f (%d seeds, sd/patch %.0f%%)\nfinest octave %.1f samples/wavelength%s"%(r['case'],r['spec'],r['mean'],r['se'],r['seeds'],100*r['sd_patch']/r['mean'],r['finest_spp'],flag),fontsize=8)
ax.ravel()[-1].axis('off')
fig.suptitle('anisotropic relief on the mesh (seed 3 shown). Ratio = sqrt(<kv^2>/<ku^2>), Hann-windowed 2-D power, mean over seeds. Single patch scatters ~15%.',fontsize=10)
fig.savefig(out+'/ratio.png',dpi=90); print(out)
