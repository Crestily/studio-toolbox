# run from scripts/. estimator validation, see docs/LOG_msc1.md
import sys; sys.path.insert(0,'.'); sys.path.insert(0,'../core')
import numpy as np, aniso_ratio as A
n=int(round(A.L/A.DX))+1; g=np.linspace(-A.L/2,A.L/2,n); X,Y=np.meshgrid(g,g,indexing='ij')
print("axis0=X (u), axis1=Y (v)")
for lu,lv in [(10,10),(10,5),(10,3.333),(4,12),(7.3,5.1),(10,5)]:
    for kind in ('axial','oblique'):
        if kind=='axial': h=np.sin(2*np.pi*X/lu)+np.sin(2*np.pi*Y/lv)
        else:  # plane waves on the ellipse at 6 random angles, fixed phases
            rng=np.random.default_rng(3); h=0
            for t in rng.uniform(0,np.pi,12):
                h=h+np.cos(2*np.pi*(np.cos(t)*X/lu+np.sin(t)*Y/lv)+rng.uniform(0,6.28))
        h=h-h.mean(); m=A.measure(h)
        print(f"{kind:8s} spec {lu}/{lv} ratio {lu/lv:.3f} | spec-read u {m['lam_u_mm']:.3f} v {m['lam_v_mm']:.3f} ratio {m['ratio']:.3f} ({100*(m['ratio']*lv/lu-1):+.1f}%) | ac {m['ac_u_mm']:.2f}/{m['ac_v_mm']:.2f}")
